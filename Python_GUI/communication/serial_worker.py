"""PySide6 QThread worker for non-blocking STM32F411 USB CDC serial communication (ASCII & legacy binary)."""

from __future__ import annotations

from collections import deque
import platform
import threading
import time
from datetime import datetime
from typing import Callable, Optional

import serial
import serial.tools.list_ports
from PySide6.QtCore import QThread, Signal

from communication.ascii_protocol import (
    AsciiLineParser,
    AsciiTelemetry,
    format_ascii_command,
)
from communication.packet_parser import PacketParser
from communication.protocol import CmdId, Packet, build_packet
from communication.request_manager import RequestManager


def list_available_ports() -> list[tuple[str, str]]:
    """Scan available serial ports, prioritizing macOS /dev/cu.* and Windows COM*."""
    system = platform.system().lower()
    ports = list(serial.tools.list_ports.comports())
    results: list[tuple[str, str]] = []

    for info in ports:
        dev = info.device or ""
        desc = info.description or dev
        if system == "darwin":
            # On macOS, /dev/tty.* blocks waiting for DCD; /dev/cu.* is the callout port.
            if not dev.startswith("/dev/cu."):
                continue
        elif system == "windows":
            if not dev.upper().startswith("COM"):
                continue
        results.append((dev, desc))

    def _sort_key(item: tuple[str, str]) -> tuple[int, str]:
        dev, desc = item
        low = f"{dev} {desc}".lower()
        is_usb = any(tok in low for tok in ("usb", "stm", "acm", "serial", "modem"))
        is_bt = "bluetooth" in low
        return (0 if (is_usb and not is_bt) else 1, dev)

    results.sort(key=_sort_key)
    return results


class SerialWorker(QThread):
    """Non-blocking background worker managing USB CDC serial polling and commands."""

    packet_received = Signal(object, float)  # Legacy binary: (Packet, rtt_ms or -1.0)
    ascii_received = Signal(object, float)   # embedded_final ASCII: (AsciiTelemetry, rtt_ms or -1.0)
    connection_state_changed = Signal(str, str)  # (status, detail)
    stats_updated = Signal(dict)

    def __init__(
        self,
        port: str = "",
        baudrate: int = 115200,
        poll_interval_ms: int = 500,
        timeout_ms: int = 2000,
        serial_factory: Optional[Callable[..., serial.Serial]] = None,
        protocol_mode: str = "binary",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._port = port
        self._baudrate = int(baudrate)
        self._poll_interval_s = max(0.05, poll_interval_ms / 1000.0)
        self._timeout_s = max(0.5, timeout_ms / 1000.0)
        self._serial_factory = serial_factory or serial.Serial
        self._protocol_mode = "ascii" if str(protocol_mode).lower() == "ascii" else "binary"

        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._config_lock = threading.Lock()

        # Legacy binary mode state
        self._parser = PacketParser()
        self._requests = RequestManager(default_timeout_s=self._timeout_s)

        # embedded_final ASCII mode state
        self._ascii_parser = AsciiLineParser()
        self._ascii_lock = threading.Lock()
        self._ascii_queue: deque[tuple[int, str, Optional[int]]] = deque()
        self._ascii_inflight: dict[int, tuple[str, float]] = {}
        self._ascii_next_id: int = 1

        self._serial: Optional[serial.Serial] = None
        self._tx_packets: int = 0
        self._timeout_count: int = 0
        self._last_rx_mono: float = 0.0
        self._last_rx_str: str = "Never"
        self._last_rtt_ms: Optional[float] = None
        self._state: str = "DISCONNECTED"

    @staticmethod
    def scan_ports() -> list[tuple[str, str]]:
        return list_available_ports()

    def configure(
        self,
        port: Optional[str] = None,
        poll_interval_ms: Optional[int] = None,
        timeout_ms: Optional[int] = None,
    ) -> None:
        with self._config_lock:
            if port is not None:
                self._port = port
            if poll_interval_ms is not None:
                self._poll_interval_s = max(0.05, poll_interval_ms / 1000.0)
            if timeout_ms is not None:
                self._timeout_s = max(0.5, timeout_ms / 1000.0)

    def send_ascii_command(
        self,
        cmd: str,
        arg: Optional[int] = None,
        coalesce: bool = True,
    ) -> int:
        """Thread-safe ASCII command enqueue for app.c with per-command coalescing."""
        cmd_clean = str(cmd).strip().upper()
        with self._ascii_lock:
            if cmd_clean in ("SET", "AUTO"):
                # Both replace the pending curtain target, never an in-flight request.
                self._ascii_queue = deque(
                    item for item in self._ascii_queue if item[1] not in ("SET", "AUTO")
                )
            elif coalesce:
                self._ascii_queue = deque(
                    item for item in self._ascii_queue if item[1] != cmd_clean
                )
            seq_id = self._ascii_next_id
            self._ascii_next_id = 1 if self._ascii_next_id >= 999_999 else self._ascii_next_id + 1
            self._ascii_queue.append((seq_id, cmd_clean, arg))
        self._wake_event.set()
        return seq_id

    def send_command(self, cmd: int, payload: bytes = b"", coalesce: bool = True) -> int:
        """Thread-safe legacy binary command enqueue."""
        with self._config_lock:
            timeout_s = self._timeout_s
        seq = self._requests.enqueue(cmd, payload=payload, timeout_s=timeout_s, coalesce=coalesce)
        self._wake_event.set()
        return seq

    def stop_worker(self, wait_ms: int = 2500) -> None:
        """Signal the worker thread to exit cleanly and wait briefly."""
        self._stop_event.set()
        self._wake_event.set()
        if self.isRunning():
            self.wait(wait_ms)

    def _set_state(self, state: str, detail: str) -> None:
        if state != self._state:
            self._state = state
            self.connection_state_changed.emit(state, detail)

    def _emit_stats(self) -> None:
        if self._protocol_mode == "ascii":
            rx_count = self._ascii_parser.rx_packets
            crc_err = 0
            inv_count = self._ascii_parser.invalid_lines
        else:
            rx_count = self._parser.rx_packets
            crc_err = self._parser.crc_errors
            inv_count = self._parser.invalid_packets

        self.stats_updated.emit(
            {
                "rx_packets": rx_count,
                "tx_packets": self._tx_packets,
                "crc_errors": crc_err,
                "invalid_packets": inv_count,
                "timeout_count": self._timeout_count,
                "last_response_time_str": self._last_rx_str,
                "round_trip_ms": self._last_rtt_ms,
                "state": self._state,
            }
        )

    def _has_pending_ascii(self, cmd_name: str) -> bool:
        with self._ascii_lock:
            if any(item[1] == cmd_name for item in self._ascii_queue):
                return True
            return any(val[0] == cmd_name for val in self._ascii_inflight.values())

    def _run_ascii(self, port: str) -> None:  # noqa: C901
        now = time.monotonic()
        self._last_rx_mono = now
        last_poll_mono = 0.0
        self._set_state("CONNECTED", port)

        # Initial GET poll only (NEVER auto-send START on connect/reconnect)
        self.send_ascii_command("GET", coalesce=False)

        while not self._stop_event.is_set():
            with self._config_lock:
                poll_interval = self._poll_interval_s
                timeout_s = self._timeout_s

            now = time.monotonic()

            if (now - last_poll_mono) >= poll_interval:
                if not self._has_pending_ascii("GET"):
                    self.send_ascii_command("GET", coalesce=False)
                last_poll_mono = now

            # The board accepts one request at a time. Wait for the matching reply or timeout.
            while not self._stop_event.is_set():
                with self._ascii_lock:
                    if self._ascii_inflight or not self._ascii_queue:
                        break
                    seq_id, cmd_name, arg = self._ascii_queue.popleft()
                    self._ascii_inflight[seq_id] = (cmd_name, time.monotonic())
                frame = format_ascii_command(seq_id, cmd_name, arg)
                try:
                    if self._serial.write(frame) != len(frame):
                        raise serial.SerialException("Incomplete ASCII write")
                    self._tx_packets += 1
                except Exception as exc:
                    self._set_state("ERROR", f"Serial write error: {exc}")
                    return

            # Non-blocking read
            try:
                in_waiting = getattr(self._serial, "in_waiting", 0) or 0
                chunk = self._serial.read(max(1, min(1024, in_waiting)) if in_waiting > 0 else 128)
            except Exception as exc:
                self._set_state("ERROR", f"Serial read error: {exc}")
                return

            if chunk:
                msgs: list[AsciiTelemetry] = self._ascii_parser.feed(chunk)
                rx_now = time.monotonic()
                for msg in msgs:
                    with self._ascii_lock:
                        sent = self._ascii_inflight.pop(msg.req_id, None)
                        if sent is None:
                            continue
                        if msg.stopped:
                            self._ascii_queue = deque(item for item in self._ascii_queue if item[1] == "GET")
                    self._last_rx_mono = rx_now
                    self._last_rx_str = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                    msg.cmd_name = sent[0]
                    rtt_ms = round((rx_now - sent[1]) * 1000.0, 2)
                    self._last_rtt_ms = rtt_ms
                    if self._state == "TIMEOUT":
                        self._set_state("CONNECTED", port)
                    self.ascii_received.emit(msg, rtt_ms)
                self._emit_stats()

            # Prune expired inflight requests & detect link timeout
            timed_out = False
            with self._ascii_lock:
                expired_ids = [
                    sid for sid, (_c, t0) in self._ascii_inflight.items() if (now - t0) >= timeout_s
                ]
                if expired_ids:
                    self._ascii_queue.clear()
                    last_poll_mono = 0.0
                for sid in expired_ids:
                    self._ascii_inflight.pop(sid, None)
                    timed_out = True
            if timed_out or ((now - self._last_rx_mono) >= timeout_s and self._tx_packets > 0):
                if timed_out:
                    self._timeout_count += len(expired_ids)
                elif self._state != "TIMEOUT":
                    self._timeout_count += 1
                self._last_rx_mono = now
                self._set_state("TIMEOUT", f"No response for >{int(timeout_s * 1000)} ms")
                self._emit_stats()

            if not chunk:
                self._wake_event.wait(0.008)
                self._wake_event.clear()

    def _run_binary(self, port: str) -> None:  # noqa: C901
        now = time.monotonic()
        self._last_rx_mono = now
        last_poll_mono = 0.0
        last_diag_mono = 0.0
        self._set_state("CONNECTED", port)

        self._requests.enqueue(CmdId.PING, coalesce=False)
        self._requests.enqueue(CmdId.GET_DATA, coalesce=False)
        self._requests.enqueue(CmdId.GET_DIAG, coalesce=False)

        while not self._stop_event.is_set():
            with self._config_lock:
                poll_interval = self._poll_interval_s
                timeout_s = self._timeout_s

            now = time.monotonic()

            if (now - last_poll_mono) >= poll_interval:
                if not self._requests.has_pending(CmdId.GET_DATA) and not self._requests.has_inflight(CmdId.GET_DATA):
                    self._requests.enqueue(CmdId.GET_DATA, coalesce=False)
                last_poll_mono = now

            if (now - last_diag_mono) >= max(2.0, poll_interval * 4):
                if not self._requests.has_pending(CmdId.GET_DIAG) and not self._requests.has_inflight(CmdId.GET_DIAG):
                    self._requests.enqueue(CmdId.GET_DIAG, coalesce=False)
                last_diag_mono = now

            while not self._stop_event.is_set():
                req = self._requests.pop_next()
                if req is None:
                    break
                frame = build_packet(req.cmd, req.seq, req.payload)
                try:
                    self._serial.write(frame)
                    self._tx_packets += 1
                except Exception as exc:
                    self._set_state("ERROR", f"Serial write error: {exc}")
                    return

            try:
                in_waiting = getattr(self._serial, "in_waiting", 0) or 0
                chunk = self._serial.read(max(1, min(1024, in_waiting)) if in_waiting > 0 else 64)
            except Exception as exc:
                self._set_state("ERROR", f"Serial read error: {exc}")
                return

            if chunk:
                packets = self._parser.feed(chunk)
                rx_now = time.monotonic()
                for pkt in packets:
                    self._last_rx_mono = rx_now
                    self._last_rx_str = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                    matched = self._requests.match_response(pkt)
                    rtt_ms = -1.0
                    if matched is not None and matched.sent_at is not None:
                        rtt_ms = round((rx_now - matched.sent_at) * 1000.0, 2)
                        self._last_rtt_ms = rtt_ms
                    if self._state == "TIMEOUT":
                        self._set_state("CONNECTED", port)
                    self.packet_received.emit(pkt, rtt_ms)
                self._emit_stats()

            expired = self._requests.check_timeouts(now)
            if expired or ((now - self._last_rx_mono) >= timeout_s and self._tx_packets > 0):
                if expired:
                    self._timeout_count += len(expired)
                elif self._state != "TIMEOUT":
                    self._timeout_count += 1
                self._last_rx_mono = now
                self._set_state("TIMEOUT", f"No response for >{int(timeout_s * 1000)} ms")
                self._emit_stats()

            if not chunk:
                self._wake_event.wait(0.008)
                self._wake_event.clear()

    def run(self) -> None:
        self._stop_event.clear()
        self._wake_event.clear()
        self._parser.reset(clear_stats=True)
        self._requests.clear()
        self._ascii_parser.reset(clear_stats=True)
        with self._ascii_lock:
            self._ascii_queue.clear()
            self._ascii_inflight.clear()
            self._ascii_next_id = 1
        self._tx_packets = 0
        self._timeout_count = 0
        self._last_rtt_ms = None

        with self._config_lock:
            port = self._port
            baudrate = self._baudrate

        if not port:
            self._set_state("ERROR", "No serial port specified")
            return

        try:
            self._serial = self._serial_factory(
                port=port,
                baudrate=baudrate,
                timeout=0.008,
                write_timeout=0.2,
            )
            if hasattr(self._serial, "reset_input_buffer"):
                try:
                    self._serial.reset_input_buffer()
                except Exception:
                    pass
        except Exception as exc:
            self._set_state("ERROR", f"Failed to open {port}: {exc}")
            return

        try:
            if self._protocol_mode == "ascii":
                self._run_ascii(port)
            else:
                self._run_binary(port)
        finally:
            try:
                if self._serial is not None and getattr(self._serial, "is_open", False):
                    self._serial.close()
            except Exception:
                pass
            self._serial = None
            if self._state not in ("ERROR",):
                self._set_state("DISCONNECTED", "Port closed")
            self._emit_stats()
