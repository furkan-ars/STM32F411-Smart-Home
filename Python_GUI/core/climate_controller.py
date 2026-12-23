"""Climate control logic (AUTO hysteresis + Kp proportional PWM, MANUAL passthrough)."""

from __future__ import annotations

from communication.protocol import HvacMode, HvacState


class ClimateController:
    """Implements STM32-equivalent HVAC AUTO/MANUAL control logic for simulation and validation."""

    def __init__(
        self,
        kp: float = 20.0,
        start_hyst_c: float = 1.0,
        stop_hyst_c: float = 0.5,
        min_target_c: float = 16.0,
        max_target_c: float = 35.0,
    ) -> None:
        self.kp = float(kp)
        self.start_hyst_c = float(start_hyst_c)
        self.stop_hyst_c = float(stop_hyst_c)
        self.min_target_c = float(min_target_c)
        self.max_target_c = float(max_target_c)

    def clamp_target(self, target_temp_c: float) -> float:
        return max(self.min_target_c, min(self.max_target_c, float(target_temp_c)))

    def compute(
        self,
        mode: HvacMode,
        current_temp_c: float | None,
        target_temp_c: float,
        current_state: HvacState,
        manual_state: HvacState,
        manual_duty: int,
        bme_valid: bool,
        estop_active: bool,
    ) -> tuple[HvacState, int]:
        """Compute next (HvacState, pwm_duty) honoring E-Stop, mode, hysteresis, and Kp."""
        if estop_active:
            return HvacState.OFF, 0

        if mode == HvacMode.MANUAL:
            state = HvacState(manual_state)
            if state == HvacState.OFF:
                return HvacState.OFF, 0
            duty = max(0, min(100, int(manual_duty)))
            return state, duty

        # AUTO mode requires valid BME280 temperature
        if not bme_valid or current_temp_c is None:
            return HvacState.OFF, 0

        target = self.clamp_target(target_temp_c)
        next_state = HvacState(current_state)

        # Check stop hysteresis first to prevent chatter and guarantee mutual exclusivity
        if next_state == HvacState.HEATING:
            if current_temp_c >= target - self.stop_hyst_c:
                next_state = HvacState.OFF
        elif next_state == HvacState.COOLING:
            if current_temp_c <= target + self.stop_hyst_c:
                next_state = HvacState.OFF

        # Check start hysteresis when OFF
        if next_state == HvacState.OFF:
            if current_temp_c <= target - self.start_hyst_c:
                next_state = HvacState.HEATING
            elif current_temp_c >= target + self.start_hyst_c:
                next_state = HvacState.COOLING

        if next_state == HvacState.OFF:
            return HvacState.OFF, 0

        error = abs(target - current_temp_c)
        duty = max(0, min(100, int(round(self.kp * error))))
        return next_state, duty
