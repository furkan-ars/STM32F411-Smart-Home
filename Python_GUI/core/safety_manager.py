"""Safety manager enforcing Emergency Stop latch and explicit RESUME semantics."""

from __future__ import annotations

import time
from typing import Optional


class SafetyManager:
    """Tracks E-Stop latch state; never auto-clears STOP on reconnect."""

    def __init__(self) -> None:
        self.estop_active: bool = False
        self.estop_confirmed: bool = False
        self.last_trigger_time: Optional[float] = None

    def trigger_stop(self) -> None:
        self.estop_active = True
        self.estop_confirmed = False
        self.last_trigger_time = time.time()

    def request_resume(self) -> None:
        self.estop_active = False
        self.estop_confirmed = False

    def sync_from_device(self, device_estop: bool) -> None:
        """Update safety state strictly from device telemetry flags."""
        self.estop_active = bool(device_estop)
        self.estop_confirmed = True

    def can_drive_actuators(self) -> bool:
        return not self.estop_active

    @staticmethod
    def should_auto_clear_on_reconnect() -> bool:
        return False
