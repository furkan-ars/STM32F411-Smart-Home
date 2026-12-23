"""RC low-pass filter model for TIM1 PWM -> ADC analog voltage verification."""

from __future__ import annotations

import math
import time
from typing import Optional

import numpy as np


class RCFilterModel:
    """First-order RC low-pass filter model (R=10kOhm, C=10uF, tau=0.1s, fc=1.5915Hz)."""

    def __init__(
        self,
        r_ohms: float = 10_000.0,
        c_farads: float = 10e-6,
        f_pwm_hz: float = 10_000.0,
        vdda: float = 3.3,
        settling_window_s: float = 0.6,
        tolerance_v: float = 0.15,
    ) -> None:
        self.R = float(r_ohms)
        self.C = float(c_farads)
        self.f_pwm = float(f_pwm_hz)
        self.vdda = float(vdda)
        self.settling_window_s = float(settling_window_s)
        self.tolerance_v = float(tolerance_v)

        self.voltage: float = 0.0
        self._last_target_v: float = 0.0
        self._last_step_time: Optional[float] = None

    @property
    def tau(self) -> float:
        return self.R * self.C

    @property
    def fc(self) -> float:
        return 1.0 / (2.0 * math.pi * self.R * self.C)

    def reset(self, voltage: float = 0.0) -> None:
        self.voltage = max(0.0, min(self.vdda, float(voltage)))
        self._last_target_v = self.voltage
        self._last_step_time = None

    def expected_voltage(self, duty_pct: float) -> float:
        clamped = max(0.0, min(100.0, float(duty_pct)))
        return round(self.vdda * (clamped / 100.0), 6)

    def mark_duty_change(self, duty_pct: float, now: Optional[float] = None) -> None:
        """Record a duty target change to start the 600 ms RC settling window."""
        target_v = self.expected_voltage(duty_pct)
        if abs(target_v - self._last_target_v) > 1e-4:
            self._last_target_v = target_v
            self._last_step_time = time.monotonic() if now is None else now

    def is_settling(self, now: Optional[float] = None) -> bool:
        if self._last_step_time is None:
            return False
        cur = time.monotonic() if now is None else now
        return (cur - self._last_step_time) < (self.settling_window_s - 1e-9)

    def step(self, duty_pct: float, dt: float, now: Optional[float] = None) -> float:
        """Advance RC capacitor voltage using exact exponential transient response."""
        cur_now = time.monotonic() if now is None else now
        target_v = self.expected_voltage(duty_pct)
        if abs(target_v - self._last_target_v) > 1e-4:
            self._last_target_v = target_v
            self._last_step_time = cur_now

        if dt > 0.0:
            self.voltage = target_v + (self.voltage - target_v) * math.exp(-dt / self.tau)
        return self.voltage

    def to_adc_raw(self, voltage: Optional[float] = None) -> int:
        v = self.voltage if voltage is None else voltage
        raw = int(round((max(0.0, min(self.vdda, v)) / self.vdda) * 4095.0))
        return max(0, min(4095, raw))

    def theoretical_pwm_waveform(
        self,
        duty_pct: float,
        cycles: int = 4,
        samples_per_cycle: int = 100,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return (t_ms, v_arr) for theoretical 10 kHz PWM square waveform."""
        duty = max(0.0, min(100.0, float(duty_pct)))
        cycles = max(1, int(cycles))
        samples_per_cycle = max(20, int(samples_per_cycle))

        period_ms = 1000.0 / self.f_pwm  # 0.1 ms at 10 kHz
        total_samples = cycles * samples_per_cycle
        t_ms = np.linspace(0.0, cycles * period_ms, total_samples, endpoint=False)
        phase = (t_ms % period_ms) / period_ms
        if duty <= 0.0:
            v_arr = np.zeros_like(t_ms)
        elif duty >= 100.0:
            v_arr = np.full_like(t_ms, self.vdda)
        else:
            v_arr = np.where(phase < (duty / 100.0), self.vdda, 0.0)
        return t_ms, v_arr

    def rc_step_preview(
        self,
        duty_pct: float,
        start_v: float = 0.0,
        duration_s: float = 0.6,
        num_points: int = 120,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return (t_ms, v_arr) of theoretical RC step response over duration_s."""
        target_v = self.expected_voltage(duty_pct)
        t_s = np.linspace(0.0, max(0.01, float(duration_s)), max(10, int(num_points)))
        v_arr = target_v + (start_v - target_v) * np.exp(-t_s / self.tau)
        return t_s * 1000.0, v_arr

    def verification_metrics(
        self,
        duty_pct: float,
        measured_v: Optional[float],
        adc_valid: bool = True,
        now: Optional[float] = None,
        tolerance_v: Optional[float] = None,
    ) -> dict[str, object]:
        """Compute expected V, error, settling state, and verification status string."""
        expected = round(self.expected_voltage(duty_pct), 4)
        self.mark_duty_change(duty_pct, now=now)
        settling = self.is_settling(now=now)
        tol = self.tolerance_v if tolerance_v is None else float(tolerance_v)

        if not adc_valid or measured_v is None:
            return {
                "expected_v": expected,
                "measured_v": None,
                "voltage_err": None,
                "rc_settling": settling,
                "verification_status": "N/A",
            }

        err = round(float(measured_v) - expected, 4)
        if settling:
            status = "Settling (600ms)"
        elif abs(err) <= tol:
            status = "Verified"
        else:
            status = "Out of Tolerance"

        return {
            "expected_v": expected,
            "measured_v": round(float(measured_v), 4),
            "voltage_err": err,
            "rc_settling": settling,
            "verification_status": status,
        }
