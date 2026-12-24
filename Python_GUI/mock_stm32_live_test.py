#!/usr/bin/env python3
"""Standalone Virtual STM32F411 USB-CDC Slave & Live Dummy-Data Runner for Single-Page Panel."""

from __future__ import annotations

import math
import os
import select
import signal
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

try:
    import pty
    import termios
    import tty

    _HAS_PTY = True
except ImportError:
    _HAS_PTY = False

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from communication.protocol import CurtainMode


class _BytePipe:
    """Thread-safe byte stream pipe with timeout read for Windows loopback."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._cond = threading.Condition()
        self._closed = False

    def push(self, data: bytes) -> None:
        if not data:
            return
        with self._cond:
            self._buf.extend(data)
            self._cond.notify_all()

    @property
    def waiting(self) -> int:
        with self._cond:
            return len(self._buf)

    def pop_some(self, size: int, timeout: float = 0.01) -> bytes:
        deadline = time.monotonic() + max(0.0, timeout)
        with self._cond:
            while not self._buf and not self._closed:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    break
                self._cond.wait(rem)
            if not self._buf:
                return b""
            n = min(len(self._buf), max(1, size))
            out = bytes(self._buf[:n])
            del self._buf[:n]
            return out

    def pop_all(self) -> bytes:
        with self._cond:
            if not self._buf:
                return b""
            out = bytes(self._buf)
            self._buf.clear()
            return out

    def close(self) -> None:
        with self._cond:
            self._closed = True
            self._cond.notify_all()


class LoopbackSerialPort:
    """pyserial.Serial-compatible host endpoint backed by full-duplex pipes."""

    def __init__(
        self,
        rx_pipe: _BytePipe,
        tx_pipe: _BytePipe,
        port: str = "COM5-VIRTUAL",
        baudrate: int = 115200,
        timeout: float = 0.008,
        **_kwargs,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = float(timeout or 0.0)
        self._rx = rx_pipe
        self._tx = tx_pipe
        self.is_open = True

    @property
    def in_waiting(self) -> int:
        return self._rx.waiting if self.is_open else 0

    def read(self, size: int = 1) -> bytes:
        if not self.is_open:
            return b""
        return self._rx.pop_some(size, timeout=self.timeout)

    def write(self, data: bytes) -> int:
        if not self.is_open:
            raise OSError("Serial port closed")
        raw = bytes(data)
        self._tx.push(raw)
        return len(raw)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        self.is_open = False


class AsciiSTM32Emulator:
    """1-to-1 software emulator of embedded_final3/Core/Src/app.c (11-token ASCII)."""

    LIGHT_LOW = 1400
    LIGHT_HIGH = 3800
    CLIMATE_LIMIT_CENTI_C = 3000
    MANUAL_TIMEOUT_S = 2.0

    def __init__(self, initial_stopped: bool = False) -> None:
        self.stopped: bool = bool(initial_stopped)
        self.automatic: bool = True
        self.sensor_fault: bool = False

        self.temp_cc: int = 2640
        self.pressure_pa: int = 101325
        self.ldr_raw: int = 3200
        self.target_angle: int = 90
        self.pa8_pwm: int = 50  # TIM1_CH1: 50% when temp <= 30.00 C, 0% otherwise
        self.last_master_mono: float = time.monotonic()
        self.bad_cmd_count: int = 0
        self.stop_reject_count: int = 0
        self.last_status: str = "OK"
        self._rx_buf = bytearray()

    def press_pb12_stop(self) -> None:
        """Simulate physical PB12 EXTI falling edge / button press."""
        self.stopped = True

    def press_pb13_arm(self) -> None:
        """Simulate physical PB13 MOD/ARM button hold: enables AUTO and clears STOP."""
        self.automatic = True
        self.stopped = False

    def set_environment(
        self,
        temp_c: Optional[float] = None,
        pressure_hpa: Optional[float] = None,
        light_pct: Optional[float] = None,
        ldr_raw: Optional[int] = None,
    ) -> None:
        if temp_c is not None:
            self.temp_cc = int(round(max(-40.0, min(85.0, float(temp_c))) * 100.0))
        if pressure_hpa is not None:
            self.pressure_pa = int(round(max(300.0, min(1100.0, float(pressure_hpa))) * 100.0))
        if ldr_raw is not None:
            self.ldr_raw = max(0, min(4095, int(ldr_raw)))
        elif light_pct is not None:
            pct = max(0.0, min(100.0, float(light_pct)))
            self.ldr_raw = max(0, min(4095, int(round((pct / 100.0) * 4095.0))))
        self.step()

    def step(self) -> None:
        now = time.monotonic()
        if not self.automatic and (now - self.last_master_mono) >= self.MANUAL_TIMEOUT_S:
            self.automatic = True
        if not self.stopped and self.automatic and not self.sensor_fault:
            reading = self.ldr_raw
            if reading <= self.LIGHT_LOW:
                self.target_angle = 30
            elif reading >= self.LIGHT_HIGH:
                self.target_angle = 150
            else:
                span = self.LIGHT_HIGH - self.LIGHT_LOW
                offset = reading - self.LIGHT_LOW
                self.target_angle = 30 + (120 * offset + span // 2) // span
        # PA8 rule matching embedded_final3/Core/Src/app.c lines 188-193
        self.pa8_pwm = 50 if (not self.sensor_fault and self.temp_cc <= self.CLIMATE_LIMIT_CENTI_C) else 0

    def _process_line(self, line: str) -> Optional[bytes]:
        tokens = line.strip().split()
        if not tokens:
            return None
        req_id_str = tokens[0]
        if not (req_id_str.isdigit() and len(req_id_str) <= 9):
            return None

        cmd = tokens[1] if len(tokens) >= 2 else None
        arg = tokens[2] if len(tokens) >= 3 else None
        extra = tokens[3] if len(tokens) >= 4 else None
        now = time.monotonic()

        status = "BAD_CMD"
        if cmd is not None and extra is None:
            if cmd == "GET" and arg is None:
                self.last_master_mono = now
                status = "OK"
            elif cmd == "AUTO" and arg is None:
                self.automatic = True
                status = "OK"
            elif cmd == "SET" and arg is not None and arg.isdigit() and len(arg) <= 3:
                val = int(arg)
                if val > 180:
                    status = "RANGE"
                elif self.stopped:
                    status = "STOP"
                else:
                    self.target_angle = val
                    self.automatic = False
                    self.last_master_mono = now
                    status = "OK"

        if status == "BAD_CMD":
            self.bad_cmd_count += 1
        elif status == "STOP":
            self.stop_reject_count += 1
        self.last_status = status

        self.step()
        temp_s = "NA" if self.sensor_fault else str(self.temp_cc)
        light_s = "NA" if self.sensor_fault else str(self.ldr_raw)
        press_s = "NA" if self.sensor_fault else str(self.pressure_pa)
        green = 0 if self.sensor_fault else 1
        red = 1 if self.sensor_fault else 0

        reply = (
            f"{req_id_str} {status} {temp_s} {light_s} {self.target_angle} "
            f"{int(self.automatic)} {int(self.stopped)} {green} {red} {self.pa8_pwm} {press_s}\n"
        )
        return reply.encode("ascii")

    def process_bytes(self, data: bytes) -> bytes:
        if data:
            self._rx_buf.extend(data)
        out = bytearray()
        while b"\n" in self._rx_buf:
            idx = self._rx_buf.index(b"\n")
            raw = bytes(self._rx_buf[:idx])
            del self._rx_buf[: idx + 1]
            line = raw.decode("ascii", errors="replace").strip()
            resp = self._process_line(line)
            if resp:
                out.extend(resp)
        return bytes(out)


class VirtualSTM32Slave:
    """Virtual STM32F411 slave speaking embedded_final2 11-token ASCII over PTY or loopback."""

    def __init__(
        self,
        auto_cycle: bool = True,
        fast_motion: bool = False,
        use_loopback: bool = False,
        initial_stopped: bool = False,
    ) -> None:
        self.auto_cycle = bool(auto_cycle)
        self.fast_motion = bool(fast_motion)
        self.device = AsciiSTM32Emulator(initial_stopped=initial_stopped)
        self._lock = threading.RLock()
        self._running = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._t0 = time.monotonic()

        self._master_fd: Optional[int] = None
        self._slave_fd: Optional[int] = None
        self._host_rx: Optional[_BytePipe] = None
        self._host_tx: Optional[_BytePipe] = None

        if _HAS_PTY and not use_loopback:
            self._master_fd, self._slave_fd = pty.openpty()
            tty.setraw(self._slave_fd, termios.TCSANOW)
            tty.setraw(self._master_fd, termios.TCSANOW)
            os.set_blocking(self._master_fd, False)
            self.port_name: str = os.ttyname(self._slave_fd)
            self.serial_factory = None
        else:
            self._host_rx = _BytePipe()
            self._host_tx = _BytePipe()
            self.port_name = "COM5-VIRTUAL"
            self.serial_factory = self._make_host_serial

        self.device.set_environment(temp_c=26.4, pressure_hpa=1013.2, light_pct=78.0)

    def _make_host_serial(self, **kwargs) -> LoopbackSerialPort:
        assert self._host_rx is not None and self._host_tx is not None
        return LoopbackSerialPort(self._host_rx, self._host_tx, **kwargs)

    def set_environment(
        self,
        temp_c: Optional[float] = None,
        pressure_hpa: Optional[float] = None,
        light_pct: Optional[float] = None,
        ldr_raw: Optional[int] = None,
    ) -> None:
        with self._lock:
            self.device.set_environment(
                temp_c=temp_c,
                pressure_hpa=pressure_hpa,
                light_pct=light_pct,
                ldr_raw=ldr_raw,
            )

    def press_pb12_stop(self) -> None:
        with self._lock:
            self.device.press_pb12_stop()

    def press_pb13_arm(self) -> None:
        with self._lock:
            self.device.press_pb13_arm()

    def start(self) -> None:
        if self._running:
            return
        self._stop_event.clear()
        self._running = True
        self._t0 = time.monotonic()
        self._thread = threading.Thread(target=self._run_loop, name="VirtualSTM32Single", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._host_rx is not None:
            self._host_rx.close()
        if self._host_tx is not None:
            self._host_tx.close()
        for fd in (self._slave_fd, self._master_fd):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        self._slave_fd = None
        self._master_fd = None

    def _step_physics(self, elapsed: float) -> None:
        with self._lock:
            if self.auto_cycle:
                speed = 1.6 if self.fast_motion else 0.40
                temp_c = 24.0 + 4.8 * math.sin(elapsed * speed * 0.45 + 0.7)
                press_hpa = 1013.2 + 1.3 * math.sin(elapsed * speed * 0.16)
                ldr_raw = int(round(2400.0 + 1550.0 * math.sin(elapsed * speed * 0.32 + 0.6)))
                self.device.set_environment(temp_c=temp_c, pressure_hpa=press_hpa, ldr_raw=ldr_raw)
            else:
                self.device.step()

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            now = time.monotonic()
            self._step_physics(now - self._t0)

            rx_bytes = b""
            if self._master_fd is not None:
                try:
                    rlist, _, _ = select.select([self._master_fd], [], [], 0.014)
                    if rlist:
                        try:
                            rx_bytes = os.read(self._master_fd, 1024)
                        except BlockingIOError:
                            rx_bytes = b""
                except (OSError, ValueError):
                    break
            else:
                assert self._host_tx is not None
                rx_bytes = self._host_tx.pop_all()
                self._stop_event.wait(0.014)

            if rx_bytes:
                with self._lock:
                    tx_bytes = self.device.process_bytes(rx_bytes)
                if tx_bytes:
                    if self._master_fd is not None:
                        try:
                            os.write(self._master_fd, tx_bytes)
                        except OSError:
                            pass
                    elif self._host_rx is not None:
                        self._host_rx.push(tx_bytes)


def _wait_until(app, pred, timeout_s: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        app.processEvents()
        if pred():
            return
        time.sleep(0.02)
    raise AssertionError("Timed out waiting for virtual STM32 state")


def run_interactive() -> int:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication

    from core.application_state import ApplicationState
    from ui.single_window import SinglePageWindow

    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("BlackPill İzleme Paneli (Dummy Data Test)")
    app.setApplicationVersion("2.0.0")
    app.setOrganizationName("Smart Home")

    slave = VirtualSTM32Slave(auto_cycle=True, fast_motion=False, initial_stopped=False)
    slave.start()

    state = ApplicationState(start_timers=False)
    window = SinglePageWindow(state)
    window.setWindowTitle("BlackPill İzleme Paneli — Final2 Canlı Dummy Data Testi")

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    window.show()
    QTimer.singleShot(
        120,
        lambda: window.inject_virtual_port_and_connect(
            slave.port_name,
            "STM32F411 Virtual USB-CDC (ASCII)",
            serial_factory=slave.serial_factory,
        ),
    )

    exit_code = app.exec()
    state.shutdown()
    slave.stop()
    return exit_code


def run_automated() -> int:
    from PySide6.QtWidgets import QApplication

    from core.application_state import ApplicationState
    from ui.single_window import SinglePageWindow

    app = QApplication.instance() or QApplication(sys.argv)
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = os.path.join(tmpdir, "auto_final2_cfg.json")
        # Boot with initial_stopped=True matching embedded_final2/app.c line 30
        slave = VirtualSTM32Slave(auto_cycle=False, fast_motion=True, initial_stopped=True)
        slave.start()
        state = ApplicationState(config_path=cfg_path, start_timers=False)
        state.update_settings({"poll_interval_ms": 120})
        window = SinglePageWindow(state)
        window.show()

        try:
            window.inject_virtual_port_and_connect(
                slave.port_name,
                "STM32F411 Virtual USB-CDC (Final2 11-token ASCII)",
                serial_factory=slave.serial_factory,
            )
            _wait_until(
                app,
                lambda: state.connection_status == "CONNECTED" and state.current_telemetry is not None,
                timeout_s=5.0,
            )
            assert state.current_telemetry.estop_active is True
            assert window._stop_lock_pill.isVisible()
            print(f"[PASS] Phase 1 Connected over {slave.port_name} (Boot STOP latched)")

            # While stopped, SET is rejected cleanly with STOP (never BAD_CMD)
            window._on_servo_angle_requested(90)
            _wait_until(app, lambda: slave.device.stop_reject_count >= 1, timeout_s=5.0)
            assert slave.device.bad_cmd_count == 0
            print("[PASS] Phase 1B Boot STOP rejects SET with STOP, zero BAD_CMD")

            # Physical PB13 ARM -> unlocks AUTO mode
            slave.press_pb13_arm()
            _wait_until(
                app,
                lambda: not state.current_telemetry.estop_active
                and state.current_telemetry.curtain_mode == CurtainMode.AUTO,
                timeout_s=5.0,
            )
            assert not window._stop_lock_pill.isVisible()
            print("[PASS] Phase 2 Physical PB13 ARM cleared STOP -> AUTO")

            # Temp <= 30.00 C -> PA8 PWM 50%, LDR 3800 -> Servo 150°
            slave.set_environment(temp_c=28.0, pressure_hpa=1013.2, ldr_raw=3800)
            _wait_until(
                app,
                lambda: state.hw_pa8_pwm == 50
                and state.current_telemetry.pwm_duty == 50
                and state.current_telemetry.servo_angle_deg == 150.0,
                timeout_s=5.0,
            )
            print("[PASS] Phase 2A Temp <= 30.0°C -> PA8 PWM 50% + Auto LDR High (150°) verified")

            # Temp > 30.00 C -> PA8 PWM 0%, LDR 1400 -> Servo 30°
            slave.set_environment(temp_c=31.5, pressure_hpa=1013.2, ldr_raw=1400)
            _wait_until(
                app,
                lambda: state.hw_pa8_pwm == 0
                and state.current_telemetry.pwm_duty == 0
                and state.current_telemetry.servo_angle_deg == 30.0,
                timeout_s=5.0,
            )
            print("[PASS] Phase 2B Temp > 30.0°C -> PA8 PWM 0% + Auto LDR Low (30°) verified")

            # Manual Servo 90 deg -> Auto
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
            print("[PASS] Phase 3 Servo SET 90° -> AUTO verified")

            # Physical PB12 STOP re-latches STOP
            slave.press_pb12_stop()
            _wait_until(app, lambda: state.current_telemetry.estop_active, timeout_s=5.0)
            assert window._stop_lock_pill.isVisible()
            assert slave.device.bad_cmd_count == 0
            print("[PASS] Phase 4 Physical PB12 STOP re-latch verified (0 BAD_CMD total)")

            window.close()
        finally:
            state.shutdown()
            slave.stop()

    print("\nALL FINAL2 ANIMATED SIMULATOR CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    if "--automated" in sys.argv:
        raise SystemExit(run_automated())
    raise SystemExit(run_interactive())
