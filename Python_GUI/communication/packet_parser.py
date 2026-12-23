"""Streaming binary packet parser with resync, CRC checking, and error counters."""

from __future__ import annotations

import struct

from communication.crc import crc16_ccitt_false
from communication.protocol import HEADER, MAX_PAYLOAD_LEN, Packet


class PacketParser:
    """Stateful stream parser for AA 55 | CMD | SEQ | LEN | PAYLOAD | CRC16_LE frames."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self.crc_errors: int = 0
        self.invalid_packets: int = 0
        self.rx_packets: int = 0

    @property
    def buffer_size(self) -> int:
        return len(self._buf)

    def reset(self, clear_stats: bool = False) -> None:
        """Clear internal stream buffer (and optionally diagnostic counters)."""
        self._buf.clear()
        if clear_stats:
            self.crc_errors = 0
            self.invalid_packets = 0
            self.rx_packets = 0

    def feed(self, data: bytes) -> list[Packet]:
        """Feed incoming bytes and return all valid decoded Packet instances."""
        if data:
            self._buf.extend(data)

        packets: list[Packet] = []

        while len(self._buf) >= 2:
            if self._buf[:2] != HEADER:
                idx = self._buf.find(HEADER)
                if idx == -1:
                    # Preserve a trailing 0xAA in case 0x55 arrives in the next chunk.
                    keep_last = self._buf[-1:] == HEADER[:1]
                    if keep_last:
                        self._buf[:] = HEADER[:1]
                    else:
                        self._buf.clear()
                    break
                del self._buf[:idx]

            # Need HEADER(2) + CMD(1) + SEQ(1) + LEN(1) = 5 bytes before checking length.
            if len(self._buf) < 5:
                break

            payload_len = self._buf[4]
            if payload_len > MAX_PAYLOAD_LEN:
                self.invalid_packets += 1
                # 1-byte slide so an embedded valid header isn't skipped.
                del self._buf[0]
                continue

            total_len = 7 + payload_len
            if len(self._buf) < total_len:
                break

            frame_body = bytes(self._buf[2 : 5 + payload_len])
            (rx_crc,) = struct.unpack_from("<H", self._buf, 5 + payload_len)
            calc_crc = crc16_ccitt_false(frame_body)

            if rx_crc != calc_crc:
                self.crc_errors += 1
                del self._buf[0]
                continue

            cmd = self._buf[2]
            seq = self._buf[3]
            payload = bytes(self._buf[5 : 5 + payload_len])
            del self._buf[:total_len]
            self.rx_packets += 1
            packets.append(Packet(cmd=cmd, seq=seq, payload=payload))

        return packets
