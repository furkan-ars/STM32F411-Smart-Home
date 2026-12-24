"""E2E functional tests for smart_home_final2 aligned 1-to-1 with embedded_final3."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from communication.ascii_protocol import format_ascii_command, parse_ascii_reply
from communication.protocol import CurtainMode, HvacState
from core.application_state import ApplicationState
from mock_stm32_live_test import VirtualSTM32Slave
from ui.single_window import SinglePageWindow


def _pump(app: QApplication, duration_s: float = 0.08) -> None:
    deadline = time.monotonic() + duration_s
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.015)


def _wait_until(app: QApplication, pred, timeout_s: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        app.processEvents()
        if pred():
            return
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for condition")


def test_parse_ascii_7_10_11_tokens_final3_protocol() -> None:
    assert format_ascii_command(7, "GET") == b"7 GET\n"
    assert format_ascii_command(8, "SET", 135) == b"8 SET 135\n"

    # 11-token reply
    parsed = parse_ascii_reply("12 OK 2640 3200 120 1 0 1 0 50 101325\n")
    assert parsed is not None
    assert parsed.req_id == 12
    assert parsed.status == "OK"
    assert parsed.temp_c == 26.4
    assert parsed.ldr_raw == 3200
    assert parsed.target_angle == 120
    assert parsed.curtain_auto is True
    assert parsed.stopped is False
    assert parsed.green_led is True
    assert parsed.red_led is False
    assert parsed.pa8_pwm == 50
    assert parsed.pressure_hpa == 1013.25

    # 10-token reply (no pressure, -1 unknown PWM)
    ten = parse_ascii_reply("15 OK 2450 2000 90 0 0 1 0 -1\n")
    assert ten is not None
    assert ten.pa8_pwm is None
    assert ten.pressure_hpa is None
    assert ten.green_led is True

    # 7-token reply (no LEDs/PWM/pressure)
    seven = parse_ascii_reply("16 OK 2450 2000 90 1 0\n")
    assert seven is not None
    assert seven.green_led is None
    assert seven.red_led is None
    assert seven.pa8_pwm is None
    assert seven.pressure_hpa is None

    # NA sensor fault + STOP status
    fault = parse_ascii_reply("13 STOP NA NA 90 1 1 0 1 0 NA\n")
    assert fault is not None
    assert fault.status == "STOP"
    assert fault.temp_c is None
    assert fault.ldr_raw is None
    assert fault.pressure_hpa is None
    assert fault.stopped is True
    assert fault.green_led is False
    assert fault.red_led is True
    assert fault.pa8_pwm == 0

    # Invalid token counts & out-of-range fields must be rejected
    assert parse_ascii_reply("12 OK 2640 3200 120 1 0 1 0 50 101325 1 2400\n") is None
    assert parse_ascii_reply("12 OK 2640 4096 120 1 0\n") is None
    assert parse_ascii_reply("12 OK 2640 3200 181 1 0\n") is None
    assert parse_ascii_reply("bad line") is None


def test_final3_single_page_fan_leds_charts_and_pb12_pb13(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    cfg_path = str(tmp_path / "final3_cfg.json")

    # Boot with stopped=True matching embedded_final3/app.c
    slave = VirtualSTM32Slave(auto_cycle=False, fast_motion=True, initial_stopped=True)
    slave.start()
    state = ApplicationState(config_path=cfg_path, start_timers=False)
    state.update_settings({"theme": "dark", "language": "tr", "poll_interval_ms": 100})

    window = SinglePageWindow(state)
    window.show()
    try:
        # 4 KPI cards (Temp, Pressure, Light, Servo), 3 hardware LEDs, 60 FPS Fan, 3 Charts
        assert hasattr(window, "_card_pressure")
        assert hasattr(window, "_led_pb14")
        assert hasattr(window, "_led_pb15")
        assert hasattr(window, "_led_pa8")
        assert hasattr(window, "_fan_anim")
        assert hasattr(window, "_press_chart")
        assert hasattr(window, "_ldr_chart")

        window.inject_virtual_port_and_connect(
            slave.port_name,
            "STM32F411 Virtual USB-CDC (Final3)",
            serial_factory=slave.serial_factory,
        )
        _wait_until(
            app,
            lambda: state.connection_status == "CONNECTED" and state.current_telemetry is not None,
            timeout_s=5.0,
        )
        assert state.current_telemetry.estop_active is True
        assert window._stop_lock_pill.isVisible()
        assert not window._cu_mode_seg.isEnabled()
        assert not window._send_angle_btn.isEnabled()
        assert "STOP Kilitli" in window._hw_safety_pill._text

        # Even if called directly while stopped, SET is rejected cleanly with STOP (zero BAD_CMD)
        window._on_servo_angle_requested(90)
        _wait_until(
            app,
            lambda: slave.device.stop_reject_count >= 1 and "PB13" in window._cmd_feedback_lbl.text(),
            timeout_s=5.0,
        )
        assert slave.device.bad_cmd_count == 0

        # Physical PB13 ARM unlocks servo controls -> AUTO
        slave.press_pb13_arm()
        _wait_until(
            app,
            lambda: not state.current_telemetry.estop_active
            and state.current_telemetry.curtain_mode == CurtainMode.AUTO,
            timeout_s=5.0,
        )
        assert not window._stop_lock_pill.isVisible()
        assert window._cu_mode_seg.isEnabled()
        assert window._send_angle_btn.isEnabled()
        assert "Sistem Aktif" in window._hw_safety_pill._text

        # embedded_final3 thermal PA8 rule: temp <= 30.0 C -> PA8 PWM 50%, Fan spinning, LEDs OK
        for i in range(5):
            slave.set_environment(temp_c=27.5 + 0.1 * i, pressure_hpa=1013.25, ldr_raw=3800)
            _pump(app, 0.10)

        _wait_until(
            app,
            lambda: state.hw_pa8_pwm == 50
            and state.current_telemetry.pwm_duty == 50
            and state.current_telemetry.hvac_state == HvacState.COOLING
            and state.current_telemetry.servo_angle_deg == 150.0,
            timeout_s=5.0,
        )
        assert window._fan_anim._pwm_pct == 50
        assert window._fan_anim._timer.isActive()
        assert window._led_pb14._active is True
        assert window._led_pb15._active is False
        assert window._led_pa8._active is True
        assert "PWM %50" in window._led_pa8._status_text
        assert "%50" in window._fan_status_pill._text

        # embedded_final3 thermal rule: temp > 30.0 C -> PA8 PWM 0%, Fan coasts off, Blue LED off
        slave.set_environment(temp_c=31.5, pressure_hpa=1012.8, ldr_raw=1400)
        _wait_until(
            app,
            lambda: state.hw_pa8_pwm == 0
            and state.current_telemetry.pwm_duty == 0
            and state.current_telemetry.hvac_state == HvacState.OFF
            and state.current_telemetry.servo_angle_deg == 30.0,
            timeout_s=5.0,
        )
        assert window._fan_anim._pwm_pct == 0
        assert window._led_pa8._active is False
        assert "PWM %0" in window._led_pa8._status_text
        assert "%0" in window._fan_status_pill._text

        # Sensor fault -> PB14 off, PB15 Red Fault on, PA8 PWM 0%
        slave.device.sensor_fault = True
        _wait_until(
            app,
            lambda: state.hw_green_led is False and state.hw_red_led is True and state.hw_pa8_pwm == 0,
            timeout_s=5.0,
        )
        assert window._led_pb14._active is False
        assert window._led_pb15._active is True
        slave.device.sensor_fault = False
        _wait_until(app, lambda: state.hw_green_led is True and state.hw_red_led is False, timeout_s=5.0)

        # Verify all 3 charts have -60..0 rolling range, live value badges, & 60 FPS active timers
        for ch in (window._temp_chart, window._press_chart, window._ldr_chart):
            xr = ch.get_plot_widget().getViewBox().viewRange()[0]
            assert xr[0] < -55.0 and xr[1] <= 2.0
            assert ch._scroll_timer.isActive()
            assert ch._scroll_timer.interval() == 16
            assert ch._live_val_label.text() not in ("", "—")
        assert len(window._ldr_chart._ref_lines) == 2

        # Manual SET 90 -> AUTO
        window._on_servo_angle_requested(90)
        _wait_until(
            app,
            lambda: state.current_telemetry.curtain_mode == CurtainMode.MANUAL
            and state.current_telemetry.servo_angle_deg == 90.0,
            timeout_s=5.0,
        )
        window._on_return_auto_clicked()
        _wait_until(
            app,
            lambda: state.current_telemetry.curtain_mode == CurtainMode.AUTO,
            timeout_s=5.0,
        )

        # TR -> EN -> TR and Dark -> Light -> Dark toggles
        assert window._title_lbl.text() == "BlackPill İzleme Paneli"
        window._lang_btn.click()
        _pump(app, 0.06)
        assert state.settings["language"] == "en"
        assert window._title_lbl.text() == "BlackPill Monitor Panel"
        assert "Armed" in window._hw_safety_pill._text

        window._theme_btn.click()
        _pump(app, 0.06)
        assert state.settings["theme"] == "light"
        window._theme_btn.click()
        window._lang_btn.click()
        _pump(app, 0.06)
        assert state.settings["theme"] == "dark"
        assert state.settings["language"] == "tr"

        # Physical PB12 STOP re-latches STOP & disables manual send button
        slave.press_pb12_stop()
        _wait_until(app, lambda: state.current_telemetry.estop_active, timeout_s=5.0)
        assert window._stop_lock_pill.isVisible()
        assert not window._send_angle_btn.isEnabled()
        assert slave.device.bad_cmd_count == 0

        window.close()
    finally:
        state.shutdown()
        slave.stop()


def test_final3_loopback_windows_path(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    cfg_path = str(tmp_path / "win_cfg.json")

    slave = VirtualSTM32Slave(auto_cycle=False, fast_motion=True, use_loopback=True, initial_stopped=False)
    slave.start()
    state = ApplicationState(config_path=cfg_path, start_timers=False)
    state.update_settings({"poll_interval_ms": 100})
    window = SinglePageWindow(state)
    try:
        window.inject_virtual_port_and_connect(
            slave.port_name,
            "Windows Loopback COM",
            serial_factory=slave.serial_factory,
        )
        _wait_until(
            app,
            lambda: state.connection_status == "CONNECTED" and state.current_telemetry is not None,
            timeout_s=5.0,
        )
        assert slave.device.bad_cmd_count == 0
        window.close()
    finally:
        state.shutdown()
        slave.stop()
