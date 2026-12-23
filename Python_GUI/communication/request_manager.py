"""Thread-safe FIFO request queue with 8-bit seq numbering, slider coalescing, and response matching."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Optional

from communication.protocol import CmdId, Packet

COALESCE_CMDS = frozenset(
    {
        int(CmdId.SET_CURTAIN_POS),
        int(CmdId.SET_HVAC_POWER),
        int(CmdId.SET_TEMP),
    }
)


@dataclass
class PendingRequest:
    cmd: int
    seq: int
    payload: bytes
    created_at: float
    timeout_s: float = 2.0
    sent_at: Optional[float] = None


class RequestManager:
    """Thread-safe command queue with 8-bit sequence IDs and slider coalescing."""

    def __init__(self, default_timeout_s: float = 2.0) -> None:
        self._lock = threading.Lock()
        self._queue: deque[PendingRequest] = deque()
        self._inflight: dict[int, PendingRequest] = {}
        self._seq: int = 0
        self._default_timeout_s = float(default_timeout_s)

    def _next_seq(self) -> int:
        seq = self._seq
        self._seq = (self._seq + 1) & 0xFF
        return seq

    def enqueue(
        self,
        cmd: int,
        payload: bytes = b"",
        timeout_s: Optional[float] = None,
        coalesce: bool = True,
    ) -> int:
        """Enqueue a command. Coalesces pending un-sent slider commands of the same type."""
        cmd_int = int(cmd)
        eff_timeout = self._default_timeout_s if timeout_s is None else float(timeout_s)
        now = time.monotonic()

        with self._lock:
            if coalesce and cmd_int in COALESCE_CMDS:
                for req in self._queue:
                    if req.cmd == cmd_int:
                        req.payload = payload
                        req.created_at = now
                        req.timeout_s = eff_timeout
                        return req.seq

            seq = self._next_seq()
            self._queue.append(
                PendingRequest(
                    cmd=cmd_int,
                    seq=seq,
                    payload=payload,
                    created_at=now,
                    timeout_s=eff_timeout,
                )
            )
            return seq

    def pop_next(self) -> Optional[PendingRequest]:
        """Pop the next unsent request and register it as in-flight."""
        with self._lock:
            if not self._queue:
                return None
            req = self._queue.popleft()
            req.sent_at = time.monotonic()
            self._inflight[req.seq] = req
            return req

    def match_response(self, packet: Packet) -> Optional[PendingRequest]:
        """Match an incoming response packet against in-flight requests by 8-bit seq."""
        with self._lock:
            return self._inflight.pop(int(packet.seq) & 0xFF, None)

    def check_timeouts(self, now: Optional[float] = None) -> list[PendingRequest]:
        """Return and remove any in-flight requests that have exceeded their timeout."""
        cur = time.monotonic() if now is None else now
        expired: list[PendingRequest] = []
        with self._lock:
            expired_seqs = [
                seq
                for seq, req in self._inflight.items()
                if req.sent_at is not None and (cur - req.sent_at) >= req.timeout_s
            ]
            for seq in expired_seqs:
                expired.append(self._inflight.pop(seq))
        return expired

    def has_pending(self, cmd: Optional[int] = None) -> bool:
        with self._lock:
            if cmd is None:
                return bool(self._queue)
            cmd_int = int(cmd)
            return any(req.cmd == cmd_int for req in self._queue)

    def has_inflight(self, cmd: Optional[int] = None) -> bool:
        with self._lock:
            if cmd is None:
                return bool(self._inflight)
            cmd_int = int(cmd)
            return any(req.cmd == cmd_int for req in self._inflight.values())

    @property
    def pending_count(self) -> int:
        with self._lock:
            return len(self._queue)

    @property
    def inflight_count(self) -> int:
        with self._lock:
            return len(self._inflight)

    def clear(self) -> None:
        with self._lock:
            self._queue.clear()
            self._inflight.clear()
