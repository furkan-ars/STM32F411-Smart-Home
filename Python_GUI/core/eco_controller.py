"""ECO coordination controller affecting ONLY AUTO curtain with hold timer & hysteresis."""

from __future__ import annotations

import time
from typing import Optional

from communication.protocol import CurtainMode, HvacState


class EcoController:
    """Coordinated ECO strategy using BME280 + LDR sensors without fake kWh claims."""

    def __init__(self, min_hold_s: float = 3.0, temp_hyst_c: float = 0.5) -> None:
        self.min_hold_s = float(min_hold_s)
        self.temp_hyst_c = float(temp_hyst_c)
        self._last_pos: Optional[int] = None
        self._last_switch_time: float = -1e9
        self._last_reason: str = "ECO mode disabled."

    def reset(self) -> None:
        self._last_pos = None
        self._last_switch_time = -1e9
        self._last_reason = "ECO mode disabled."

    def evaluate(
        self,
        eco_enabled: bool,
        curtain_mode: CurtainMode,
        hvac_state: HvacState,
        temp_c: Optional[float],
        target_temp_c: float,
        light_pct: Optional[float],
        bme_valid: bool,
        adc_valid: bool,
        estop_active: bool,
        current_curtain_pos: int,
        close_limit: int = 25,
        open_limit: int = 35,
        now: Optional[float] = None,
    ) -> tuple[Optional[int], str]:
        """Return (recommended_auto_curtain_pos_or_None, clear_reason_text)."""
        if not eco_enabled:
            self._last_pos = None
            self._last_reason = "ECO mode disabled."
            return None, self._last_reason

        if estop_active:
            return None, "ECO paused due to Emergency Stop."

        if not (bme_valid and adc_valid) or temp_c is None or light_pct is None:
            return None, "ECO waiting for valid BME280 and LDR sensors."

        # Rule: ECO NEVER overrides MANUAL curtain control
        if curtain_mode != CurtainMode.AUTO:
            return None, "ECO inactive while curtain is in MANUAL mode."

        cur_now = time.monotonic() if now is None else now
        desired_pos: Optional[int] = None
        desired_reason: str = self._last_reason

        # Bright exterior light + warm room or active cooling -> close curtain to block solar heat
        if light_pct >= open_limit and (
            temp_c >= target_temp_c + self.temp_hyst_c or hvac_state == HvacState.COOLING
        ):
            desired_pos = 0
            desired_reason = "Curtain closed to reduce solar heat gain."
        # Bright exterior light + cool room or active heating -> open curtain for passive solar/daylight
        elif light_pct >= open_limit:
            desired_pos = 100
            desired_reason = "Curtain opened to benefit from daylight."
        # Low ambient light -> close curtain to retain indoor heat / insulation
        elif light_pct <= close_limit:
            desired_pos = 0
            desired_reason = "Curtain closed for thermal insulation in low light."
        else:
            # Deadband between close_limit and open_limit: maintain previous ECO position to avoid chatter
            hold_pos = self._last_pos if self._last_pos is not None else current_curtain_pos
            self._last_pos = hold_pos
            if not self._last_reason or self._last_reason == "ECO mode disabled.":
                self._last_reason = "ECO holding curtain position within light deadband."
            return hold_pos, self._last_reason

        # Enforce minimum hold timer between state reversals to prevent rapid cycling
        if (
            self._last_pos is not None
            and desired_pos != self._last_pos
            and (cur_now - self._last_switch_time) < self.min_hold_s
        ):
            return self._last_pos, self._last_reason

        if self._last_pos != desired_pos:
            self._last_pos = desired_pos
            self._last_switch_time = cur_now
        self._last_reason = desired_reason
        return desired_pos, desired_reason
