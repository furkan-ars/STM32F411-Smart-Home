"""Event logging and CSV export utilities for telemetry and system logs."""

from __future__ import annotations

import csv
import os
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional

from communication.protocol import TelemetryFrame


@dataclass(slots=True)
class LogEntry:
    timestamp: float
    time_str: str
    level: str  # "INFO" | "WARNING" | "ERROR"
    source: str
    message: str


class DataLogger:
    """Maintains bounded event logs and exports telemetry/logs to CSV."""

    def __init__(self, max_logs: int = 2000) -> None:
        self._logs: deque[LogEntry] = deque(maxlen=max(50, int(max_logs)))

    def add_log(self, level: str, source: str, message: str, timestamp: Optional[float] = None) -> LogEntry:
        ts = datetime.now().timestamp() if timestamp is None else float(timestamp)
        lvl = str(level).upper()
        if lvl not in ("INFO", "WARNING", "ERROR"):
            lvl = "INFO"
        entry = LogEntry(
            timestamp=ts,
            time_str=datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            level=lvl,
            source=str(source),
            message=str(message),
        )
        self._logs.append(entry)
        return entry

    def get_logs(self, level_filter: str = "ALL", search: str = "") -> list[LogEntry]:
        lvl = str(level_filter).upper()
        q = str(search).strip().lower()
        out: list[LogEntry] = []
        for entry in self._logs:
            if lvl != "ALL" and entry.level != lvl:
                continue
            if q and q not in entry.message.lower() and q not in entry.source.lower():
                continue
            out.append(entry)
        return out

    def clear_logs(self) -> None:
        self._logs.clear()

    def export_telemetry_csv(self, path: str, frames: Iterable[TelemetryFrame]) -> int:
        """Export TelemetryFrame collection to CSV; returns number of rows written."""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

        headers = [
            "timestamp",
            "iso_time",
            "source_mode",
            "temp_c",
            "pressure_hpa",
            "ldr_raw",
            "light_pct",
            "target_temp_c",
            "hvac_mode",
            "hvac_state",
            "pwm_duty",
            "curtain_mode",
            "curtain_pos",
            "servo_angle_deg",
            "curtain_motion_state",
            "estop_active",
            "bme_valid",
            "adc_valid",
            "heat_led",
            "cool_led",
            "comm_timeout",
            "sensor_fault",
            "expected_v",
            "light_close_limit",
            "light_open_limit",
        ]

        count = 0
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for fr in frames:
                iso = datetime.fromtimestamp(fr.timestamp).isoformat(timespec="milliseconds")
                writer.writerow(
                    [
                        f"{fr.timestamp:.3f}",
                        iso,
                        fr.source_mode,
                        "" if fr.temp_c is None else f"{fr.temp_c:.2f}",
                        "" if fr.pressure_hpa is None else f"{fr.pressure_hpa:.2f}",
                        "" if fr.ldr_raw is None else fr.ldr_raw,
                        "" if fr.light_pct is None else f"{fr.light_pct:.1f}",
                        f"{fr.target_temp_c:.2f}",
                        fr.hvac_mode.name,
                        fr.hvac_state.name,
                        fr.pwm_duty,
                        fr.curtain_mode.name,
                        fr.curtain_pos,
                        f"{fr.servo_angle_deg:.1f}",
                        fr.curtain_motion_state,
                        fr.estop_active,
                        fr.bme_valid,
                        fr.adc_valid,
                        fr.heat_led,
                        fr.cool_led,
                        fr.comm_timeout,
                        fr.sensor_fault,
                        f"{fr.expected_v:.4f}",
                        fr.light_close_limit,
                        fr.light_open_limit,
                    ]
                )
                count += 1
        return count

    def export_logs_csv(self, path: str, logs: Optional[Iterable[LogEntry]] = None) -> int:
        """Export event logs to CSV; returns number of rows written."""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

        rows = list(self._logs if logs is None else logs)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "time_str", "level", "source", "message"])
            for entry in rows:
                writer.writerow([f"{entry.timestamp:.3f}", entry.time_str, entry.level, entry.source, entry.message])
        return len(rows)
