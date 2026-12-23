"""Curtain control logic (AUTO light hysteresis, MANUAL positioning, servo pulse/angle mapping)."""

from __future__ import annotations

from communication.protocol import CurtainMode


class CurtainController:
    """Implements STM32-equivalent curtain AUTO/MANUAL control and servo mapping."""

    def __init__(
        self,
        close_limit: int = 25,
        open_limit: int = 35,
        servo_min_us: int = 500,
        servo_max_us: int = 2500,
        step_pct_per_tick: int = 10,
    ) -> None:
        self.set_light_limits(close_limit, open_limit)
        self.set_servo_calibration(servo_min_us, servo_max_us)
        self.step_pct_per_tick = max(1, int(step_pct_per_tick))

    def set_light_limits(self, close_limit: int, open_limit: int) -> None:
        close_v = max(0, min(99, int(close_limit)))
        open_v = max(1, min(100, int(open_limit)))
        if close_v >= open_v:
            raise ValueError(f"close_limit ({close_v}) must be strictly less than open_limit ({open_v})")
        self.close_limit = close_v
        self.open_limit = open_v

    def set_servo_calibration(self, min_us: int, max_us: int) -> None:
        if min_us >= max_us or min_us < 300 or max_us > 3000:
            raise ValueError(f"Invalid servo pulse range: {min_us}..{max_us} us")
        self.servo_min_us = int(min_us)
        self.servo_max_us = int(max_us)

    def pos_to_angle_deg(self, pos_pct: int) -> float:
        clamped = max(0, min(100, int(pos_pct)))
        return round(clamped * 1.8, 1)

    def pos_to_pulse_us(self, pos_pct: int) -> int:
        clamped = max(0, min(100, int(pos_pct)))
        span = self.servo_max_us - self.servo_min_us
        return int(round(self.servo_min_us + (clamped / 100.0) * span))

    def compute_target(
        self,
        mode: CurtainMode,
        light_pct: float | None,
        current_target_pos: int,
        manual_target_pos: int,
        adc_valid: bool,
        estop_active: bool,
        eco_override_pos: int | None = None,
    ) -> int:
        """Compute target curtain position (0..100%)."""
        if estop_active:
            return max(0, min(100, int(current_target_pos)))

        if mode == CurtainMode.MANUAL:
            return max(0, min(100, int(manual_target_pos)))

        if eco_override_pos is not None:
            return max(0, min(100, int(eco_override_pos)))

        if not adc_valid or light_pct is None:
            return max(0, min(100, int(current_target_pos)))

        if light_pct < self.close_limit:
            return 0
        if light_pct > self.open_limit:
            return 100
        return max(0, min(100, int(current_target_pos)))

    def step_position(
        self,
        current_pos: int,
        target_pos: int,
        estop_active: bool = False,
        step_pct: int | None = None,
    ) -> tuple[int, str]:
        """Advance curtain smoothly toward target_pos and return (new_pos, motion_state)."""
        cur = max(0, min(100, int(current_pos)))
        tgt = max(0, min(100, int(target_pos)))
        if estop_active:
            return cur, "Stopped (E-Stop)"

        step = self.step_pct_per_tick if step_pct is None else max(1, int(step_pct))
        if cur < tgt:
            nxt = min(tgt, cur + step)
            state = "Opening" if nxt < tgt else "Target reached"
            return nxt, state
        if cur > tgt:
            nxt = max(tgt, cur - step)
            state = "Closing" if nxt > tgt else "Target reached"
            return nxt, state
        return cur, "Target reached"
