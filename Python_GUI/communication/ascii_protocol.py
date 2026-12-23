"""Native ASCII Master-Slave USB CDC protocol codec matching embedded_final3/Core/Src/app.c."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(slots=True)
class AsciiTelemetry:
    """Parsed 7/10/11-token telemetry reply from embedded_final3 STM32F411 firmware.

    Format emitted by embedded_final3/Core/Src/app.c process_request():
      <id> <status> <temp> <light> <target_angle> <automatic> <stopped> [green red pa8_pwm] [pressure]
    """

    req_id: int
    status: str  # "OK" | "BAD_CMD" | "RANGE" | "STOP"
    temp_c: Optional[float]
    ldr_raw: Optional[int]
    light_pct: Optional[float]
    target_angle: int
    curtain_pos: int
    curtain_auto: bool
    stopped: bool
    green_led: Optional[bool]
    red_led: Optional[bool]
    pa8_pwm: Optional[int]
    pressure_hpa: Optional[float]
    cmd_name: Optional[str] = None


def format_ascii_command(seq_id: int, cmd: str, arg: Optional[int] = None) -> bytes:
    """Format an ASCII Master command line terminated with '\\n' for embedded_final3/app.c."""
    cmd_clean = str(cmd).strip().upper()
    sid = max(0, min(999_999_999, int(seq_id)))
    if arg is None:
        return f"{sid} {cmd_clean}\n".encode("ascii")
    return f"{sid} {cmd_clean} {int(arg)}\n".encode("ascii")


def parse_ascii_reply(line: str) -> Optional[AsciiTelemetry]:
    """Parse one 7-, 10-, or 11-token line emitted by embedded_final3/Core/Src/app.c."""
    parts = line.strip().split()
    if len(parts) not in (7, 10, 11):
        return None
    try:
        req_id = int(parts[0])
        status = str(parts[1])

        temp_c: Optional[float] = None
        if parts[2].upper() != "NA":
            temp_c = round(int(parts[2]) / 100.0, 2)

        ldr_raw: Optional[int] = None
        light_pct: Optional[float] = None
        if parts[3].upper() != "NA":
            raw_adc = int(parts[3])
            if not 0 <= raw_adc <= 4095:
                return None
            ldr_raw = raw_adc
            light_pct = round((ldr_raw / 4095.0) * 100.0, 1)

        raw_angle = int(parts[4])
        if not 0 <= raw_angle <= 180:
            return None
        target_angle = raw_angle
        curtain_pos = max(0, min(100, int(round(target_angle / 1.8))))

        if parts[5] not in ("0", "1") or parts[6] not in ("0", "1"):
            return None
        curtain_auto = parts[5] == "1"
        stopped = parts[6] == "1"

        green_led: Optional[bool] = None
        red_led: Optional[bool] = None
        pa8_pwm: Optional[int] = None
        if len(parts) >= 10:
            g_flag = int(parts[7])
            r_flag = int(parts[8])
            pwm_val = int(parts[9])
            if g_flag not in (0, 1) or r_flag not in (0, 1):
                return None
            if not -1 <= pwm_val <= 100:
                return None
            green_led = bool(g_flag)
            red_led = bool(r_flag)
            pa8_pwm = None if pwm_val == -1 else pwm_val

        pressure_hpa: Optional[float] = None
        if len(parts) == 11 and parts[10].upper() != "NA":
            pascal = int(parts[10])
            if pascal > 0:
                pressure_hpa = round(pascal / 100.0, 2)
    except (ValueError, IndexError):
        return None

    return AsciiTelemetry(
        req_id=req_id,
        status=status,
        temp_c=temp_c,
        ldr_raw=ldr_raw,
        light_pct=light_pct,
        target_angle=target_angle,
        curtain_pos=curtain_pos,
        curtain_auto=curtain_auto,
        stopped=stopped,
        green_led=green_led,
        red_led=red_led,
        pa8_pwm=pa8_pwm,
        pressure_hpa=pressure_hpa,
    )


class AsciiLineParser:
    """Streaming line buffer handling fragmented or concatenated USB CDC ASCII chunks."""

    def __init__(self, max_line_len: int = 256) -> None:
        self._buf = bytearray()
        self._max_line_len = max(64, int(max_line_len))
        self.rx_packets: int = 0
        self.invalid_lines: int = 0
        self.bad_status_count: int = 0

    def reset(self, clear_stats: bool = False) -> None:
        self._buf.clear()
        if clear_stats:
            self.rx_packets = 0
            self.invalid_lines = 0
            self.bad_status_count = 0

    def feed(self, data: bytes) -> list[AsciiTelemetry]:
        if data:
            self._buf.extend(data)
            if len(self._buf) > self._max_line_len * 8:
                del self._buf[:-self._max_line_len * 2]

        out: list[AsciiTelemetry] = []
        while b"\n" in self._buf:
            idx = self._buf.index(b"\n")
            raw_line = bytes(self._buf[:idx])
            del self._buf[: idx + 1]
            text = raw_line.decode("ascii", errors="replace").strip()
            if not text:
                continue
            parsed = parse_ascii_reply(text)
            if parsed is None:
                self.invalid_lines += 1
                continue
            self.rx_packets += 1
            if parsed.status != "OK":
                self.bad_status_count += 1
            out.append(parsed)
        return out
