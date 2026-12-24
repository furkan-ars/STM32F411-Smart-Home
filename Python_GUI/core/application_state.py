"""Central Qt ApplicationState coordinating SerialWorker, Demo Mode MockSTM32Device, history, logs, and settings."""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Optional

from PySide6.QtCore import QObject, QTimer, Signal

from communication.ascii_protocol import AsciiTelemetry
from communication.packet_parser import PacketParser
from communication.protocol import (
    CmdId,
    CurtainMode,
    DiagnosticsData,
    HvacMode,
    HvacState,
    NackCode,
    Packet,
    TelemetryFrame,
    build_packet,
    decode_diag_payload,
    decode_telemetry_frame,
    pack_light_limits,
    pack_set_temp,
    pack_u8,
    unpack_nack,
)
from communication.serial_worker import SerialWorker, list_available_ports
from core.climate_controller import ClimateController
from core.data_logger import DataLogger, LogEntry
from core.safety_manager import SafetyManager
from core.settings_manager import DEFAULT_CONFIG_PATH, SettingsManager
from simulation.mock_device import MockSTM32Device
from simulation.rc_filter_model import RCFilterModel


class ApplicationState(QObject):
    """Single source of truth connecting backend communication/simulation to the PySide6 UI."""

    telemetry_updated = Signal(object)  # TelemetryFrame
    diagnostics_updated = Signal(object)  # DiagnosticsData
    connection_changed = Signal(str, str)  # (status, detail)
    event_logged = Signal(object)  # LogEntry
    settings_changed = Signal(dict)
    theme_changed = Signal(str)
    language_changed = Signal(str)
    estop_changed = Signal(bool, bool)  # (active, confirmed)
    curtain_preview_changed = Signal(int)
    command_feedback = Signal(str, str)  # (status, command_name)

    def __init__(
        self,
        config_path: str = DEFAULT_CONFIG_PATH,
        start_timers: bool = True,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._lock = threading.RLock()
        self.settings_mgr = SettingsManager(config_path=config_path)
        self.logger = DataLogger()
        self.safety = SafetyManager()

        s = self.settings_mgr.settings
        self.climate_ctrl = ClimateController(
            kp=20.0,
            start_hyst_c=float(s["temp_start_hyst_c"]),
            stop_hyst_c=float(s["temp_stop_hyst_c"]),
        )
        self.rc_model = RCFilterModel(
            vdda=float(s["adc_vdda"]),
            tolerance_v=float(s["voltage_tolerance_v"]),
        )
        self.mock_device = MockSTM32Device(
            vdda=float(s["adc_vdda"]),
            servo_min_us=int(s["servo_min_us"]),
            servo_max_us=int(s["servo_max_us"]),
        )
        self.mock_device.target_temp_c = float(s["target_temp_c"])
        self.mock_device.curtain_ctrl.set_light_limits(
            int(s["light_close_limit"]), int(s["light_open_limit"])
        )
        self.mock_device.eco_enabled = False

        self._hvac_mode: HvacMode = HvacMode.AUTO
        self._hvac_state: HvacState = HvacState.OFF
        self._manual_hvac_state: HvacState = HvacState.OFF
        self._manual_pwm_duty: int = 0
        self._target_temp_c: float = float(s["target_temp_c"])
        self._curtain_mode: CurtainMode = CurtainMode.AUTO
        self._curtain_cmd_grace_until: float = 0.0
        self._last_pwm_tx_mono: float = 0.0
        self._last_ascii_stop_warn_mono: float = 0.0

        self._demo_parser = PacketParser()
        self._demo_seq: int = 0
        self._demo_tx_packets: int = 0
        self._demo_timeout_count: int = 0
        self._demo_last_rx_mono: float = time.monotonic()
        self._demo_last_rx_str: str = "Never"
        self._demo_last_tick_mono: float = time.monotonic()
        self._demo_status: str = "SIMULATION"

        self._serial_worker: Optional[SerialWorker] = None
        self._connected_port: str = ""
        self._connection_status: str = "SIMULATION" if s["demo_mode"] else "DISCONNECTED"
        self._connection_detail: str = "Demo simulation active" if s["demo_mode"] else "Not connected"

        self._latest_telemetry: Optional[TelemetryFrame] = None
        self._latest_diagnostics: Optional[DiagnosticsData] = None
        self._latest_diag_payload: dict[str, Any] = {}
        self._serial_stats: dict[str, Any] = {}
        self._last_curtain_pos: Optional[int] = None
        self._last_curtain_target_cmd: int = 100
        self._last_ascii_msg: Optional[AsciiTelemetry] = None
        self._hw_green_led: Optional[bool] = None
        self._hw_red_led: Optional[bool] = None
        self._hw_pa8_pwm: Optional[int] = None
        self._last_cmd_status: str = ""
        self._light_close_limit: int = int(s["light_close_limit"])
        self._light_open_limit: int = int(s["light_open_limit"])

        maxlen = int(s["history_length"])
        self._init_histories(maxlen)

        self._demo_timer = QTimer(self)
        self._demo_timer.setInterval(int(s["poll_interval_ms"]))
        self._demo_timer.timeout.connect(self._on_demo_tick)

        self._log("INFO", "System", "ApplicationState initialized")

        if start_timers and bool(s["demo_mode"]):
            self._demo_timer.start()
            self._on_demo_tick()

    def _init_histories(self, maxlen: int) -> None:
        self._frames_history: deque[TelemetryFrame] = deque(maxlen=maxlen)
        self._history: dict[str, deque[Any]] = {
            "timestamp": deque(maxlen=maxlen),
            "temp_c": deque(maxlen=maxlen),
            "target_temp_c": deque(maxlen=maxlen),
            "humidity_pct": deque(maxlen=maxlen),
            "pressure_hpa": deque(maxlen=maxlen),
            "ldr_raw": deque(maxlen=maxlen),
            "light_pct": deque(maxlen=maxlen),
            "pwm_duty": deque(maxlen=maxlen),
            "expected_v": deque(maxlen=maxlen),
            "measured_v": deque(maxlen=maxlen),
            "curtain_pos": deque(maxlen=maxlen),
        }

    def _resize_histories(self, new_maxlen: int) -> None:
        new_len = max(30, int(new_maxlen))
        if self._frames_history.maxlen == new_len:
            return
        self._frames_history = deque(self._frames_history, maxlen=new_len)
        for key, dq in self._history.items():
            self._history[key] = deque(dq, maxlen=new_len)

    def _log(self, level: str, source: str, message: str) -> LogEntry:
        entry = self.logger.add_log(level, source, message)
        self.event_logged.emit(entry)
        return entry

    # --- Public Getters ---

    @property
    def settings(self) -> dict[str, Any]:
        return dict(self.settings_mgr.settings)

    @property
    def demo_mode(self) -> bool:
        return bool(self.settings_mgr.settings.get("demo_mode", True))

    @property
    def connection_status(self) -> str:
        return self._connection_status

    @property
    def current_telemetry(self) -> Optional[TelemetryFrame]:
        return self._latest_telemetry

    @property
    def current_diagnostics(self) -> Optional[DiagnosticsData]:
        return self._latest_diagnostics

    @property
    def hw_green_led(self) -> Optional[bool]:
        return self._hw_green_led

    @property
    def hw_red_led(self) -> Optional[bool]:
        return self._hw_red_led

    @property
    def hw_pa8_pwm(self) -> Optional[int]:
        return self._hw_pa8_pwm

    @property
    def last_cmd_status(self) -> str:
        return self._last_cmd_status

    @property
    def logs(self) -> list[LogEntry]:
        return self.logger.get_logs()

    def t(self, key: str) -> str:
        return self.settings_mgr.t(key)

    def get_history(self, window_seconds: Optional[float] = None) -> dict[str, list[Any]]:
        """Return aligned history series optionally filtered to the last window_seconds."""
        with self._lock:
            ts_list = list(self._history["timestamp"])
            if not ts_list:
                return {k: [] for k in self._history}

            start_idx = 0
            if window_seconds is not None and window_seconds > 0:
                cutoff = ts_list[-1] - float(window_seconds)
                for idx, val in enumerate(ts_list):
                    if val >= cutoff:
                        start_idx = idx
                        break

            return {k: list(dq)[start_idx:] for k, dq in self._history.items()}

    def get_sparkline(self, field: str, count: int = 30) -> list[float]:
        """Return recent non-None numeric values for a SensorCard sparkline."""
        with self._lock:
            dq = self._history.get(field)
            if not dq:
                return []
            vals = [float(v) for v in list(dq)[-count:] if v is not None]
            return vals

    # --- Connection & Mode Switching ---

    def refresh_ports(self) -> list[tuple[str, str]]:
        return list_available_ports()

    def set_demo_mode(self, enabled: bool) -> None:
        enabled_b = bool(enabled)
        if enabled_b == self.demo_mode and (
            (enabled_b and self._connection_status in ("SIMULATION", "TIMEOUT"))
            or (not enabled_b and self._connection_status != "SIMULATION")
        ):
            return

        self.settings_mgr.update({"demo_mode": enabled_b}, persist=True)
        self.settings_changed.emit(self.settings)

        if enabled_b:
            self._stop_serial_worker()
            self._demo_parser.reset(clear_stats=False)
            self._demo_last_rx_mono = time.monotonic()
            self._demo_last_tick_mono = time.monotonic()
            self._demo_status = "SIMULATION"
            self._set_connection_state("SIMULATION", "Demo simulation active")
            self._log("INFO", "Mode", "Switched to Demo Simulation Mode")
            self._demo_timer.start()
            self._on_demo_tick()
        else:
            self._demo_timer.stop()
            self._latest_diag_payload = {}
            self._set_connection_state("DISCONNECTED", "Real USB mode ready (not connected)")
            self._log("INFO", "Mode", "Switched to Real USB CDC Mode")
            self._emit_real_disconnected_diag()

    def connect_device(self, port: str, serial_factory: Optional[Any] = None) -> None:
        if not port:
            self._log("WARNING", "Serial", "Cannot connect: no serial port selected")
            return

        if self.demo_mode:
            self.settings_mgr.update({"demo_mode": False}, persist=True)
            self.settings_changed.emit(self.settings)
            self._demo_timer.stop()

        self._stop_serial_worker()
        self._connected_port = port
        s = self.settings_mgr.settings
        worker = SerialWorker(
            port=port,
            baudrate=int(s["baudrate"]),
            poll_interval_ms=int(s["poll_interval_ms"]),
            timeout_ms=int(s["comm_timeout_ms"]),
            serial_factory=serial_factory,
            protocol_mode="ascii",
            parent=self,
        )
        worker.ascii_received.connect(self._on_ascii_telemetry)
        worker.packet_received.connect(self._on_serial_packet)
        worker.connection_state_changed.connect(self._on_serial_state_changed)
        worker.stats_updated.connect(self._on_serial_stats)
        self._serial_worker = worker
        worker.start()
        self._log("INFO", "Serial", f"Connecting to {port} @ {s['baudrate']} baud (ASCII)")

    def disconnect_device(self) -> None:
        self._stop_serial_worker()
        if not self.demo_mode:
            self._set_connection_state("DISCONNECTED", "Disconnected by user")
            self._emit_real_disconnected_diag()
        self._log("INFO", "Serial", "Disconnected serial port")

    def _stop_serial_worker(self) -> None:
        if self._serial_worker is not None:
            try:
                self._serial_worker.stop_worker()
            finally:
                self._serial_worker.deleteLater()
                self._serial_worker = None
        self._connected_port = ""

    def _set_connection_state(self, status: str, detail: str) -> None:
        self._connection_status = status
        self._connection_detail = detail
        self.connection_changed.emit(status, detail)

    def _on_serial_state_changed(self, status: str, detail: str) -> None:
        self._set_connection_state(status, detail)
        if status == "CONNECTED":
            self._log("INFO", "Serial", f"Connected to {detail}")
        elif status == "TIMEOUT":
            self._log("WARNING", "Serial", f"Communication timeout: {detail}")
        elif status == "ERROR":
            self._log("ERROR", "Serial", detail)
        elif status == "DISCONNECTED":
            self._log("INFO", "Serial", detail)
            if not self.demo_mode:
                self._emit_real_disconnected_diag()

    def _on_serial_stats(self, stats: dict[str, Any]) -> None:
        self._serial_stats = dict(stats)
        self._rebuild_real_diagnostics()

    def _on_serial_packet(self, pkt: Packet, rtt_ms: float) -> None:
        if pkt.cmd == CmdId.DATA_RESP:
            try:
                self._handle_data_resp(pkt.payload, source_mode="REAL")
            except Exception as exc:
                self._log("ERROR", "Protocol", f"Failed to decode DATA_RESP: {exc}")
        elif pkt.cmd == CmdId.DIAG_RESP:
            try:
                self._latest_diag_payload = decode_diag_payload(pkt.payload)
                self._rebuild_real_diagnostics()
            except Exception as exc:
                self._log("ERROR", "Protocol", f"Failed to decode DIAG_RESP: {exc}")
        elif pkt.cmd == CmdId.NACK:
            try:
                orig_cmd, code = unpack_nack(pkt.payload)
                self._log("WARNING", "Device", f"NACK for cmd 0x{orig_cmd:02X}: {NackCode(code).name}")
            except Exception:
                self._log("WARNING", "Device", "Received malformed NACK")
        elif pkt.cmd == CmdId.ACK:
            pass

    # --- Commands ---

    def _send_ascii_cmd(self, cmd: str, arg: Optional[int] = None, coalesce: bool = True) -> None:
        if self._serial_worker is not None and self._serial_worker.isRunning():
            self._serial_worker.send_ascii_command(cmd, arg=arg, coalesce=coalesce)

    def _compute_visual_hvac(self, current_temp: Optional[float], estop: bool) -> tuple[HvacState, int]:
        """Compute visual thermostat Heating/Cooling state & duty locally from live BME280 temp."""
        bme_valid = current_temp is not None
        next_state, desired_pwm = self.climate_ctrl.compute(
            mode=self._hvac_mode,
            current_temp_c=current_temp,
            target_temp_c=self._target_temp_c,
            current_state=self._hvac_state,
            manual_state=self._manual_hvac_state,
            manual_duty=self._manual_pwm_duty,
            bme_valid=bme_valid,
            estop_active=estop,
        )
        self._hvac_state = next_state
        return next_state, desired_pwm

    def _emit_visual_climate_refresh(self) -> None:
        """Immediately refresh local visual climate frame on UI interaction without sending invalid serial cmds."""
        if self._latest_telemetry is None or self._last_ascii_msg is None:
            return
        self._on_ascii_telemetry(self._last_ascii_msg, -1.0, append_history=False)

    def _on_ascii_telemetry(
        self,
        msg: AsciiTelemetry,
        _rtt_ms: float,
        append_history: bool = True,
    ) -> None:
        self._last_ascii_msg = msg
        self._hw_green_led = msg.green_led
        self._hw_red_led = msg.red_led
        self._hw_pa8_pwm = msg.pa8_pwm
        self._last_cmd_status = msg.status
        s = self.settings_mgr.settings
        vdda = float(s["adc_vdda"])
        bme_valid = msg.temp_c is not None
        adc_valid = msg.ldr_raw is not None
        now = time.monotonic()

        if msg.status != "OK" or (msg.cmd_name and msg.cmd_name != "GET"):
            self.command_feedback.emit(msg.status, msg.cmd_name or "")

        if msg.status == "STOP" and msg.stopped and (now - self._last_ascii_stop_warn_mono) > 3.0:
            self._last_ascii_stop_warn_mono = now
            self._log("WARNING", "Safety", "STM32 PB12 hardware STOP active (press PB13 on board to arm)")

        # Hardware PA8 PWM telemetry directly from embedded_final3 TIM1_CH1 (50% when temp <= 30.0 C, 0% otherwise)
        hw_pwm = int(msg.pa8_pwm) if msg.pa8_pwm is not None else 0
        next_state = HvacState.COOLING if hw_pwm > 0 else HvacState.OFF
        if next_state != self._hvac_state:
            if next_state == HvacState.COOLING:
                self._log("INFO", "Fan", f"PA8 Fan PWM active ({hw_pwm}%, temp <= 30.0 °C)")
            else:
                self._log("INFO", "Fan", "PA8 Fan PWM inactive (0%)")
        self._hvac_mode = HvacMode.AUTO
        self._hvac_state = next_state
        self._target_temp_c = 30.0

        if msg.stopped or msg.cmd_name in ("SET", "AUTO") or now >= self._curtain_cmd_grace_until:
            self._curtain_mode = CurtainMode.AUTO if msg.curtain_auto else CurtainMode.MANUAL

        if msg.stopped:
            motion_state = "Stopped (E-Stop)"
        elif self._last_curtain_pos is not None and msg.curtain_pos > self._last_curtain_pos:
            motion_state = "Opening"
        elif self._last_curtain_pos is not None and msg.curtain_pos < self._last_curtain_pos:
            motion_state = "Closing"
        else:
            motion_state = "Target reached"
        self._last_curtain_pos = msg.curtain_pos

        expected_v = round(vdda * (hw_pwm / 100.0), 4)
        ver_status = f"PA8 TIM1 ({hw_pwm}%)" if msg.pa8_pwm is not None and hw_pwm > 0 else "Standby"

        frame = TelemetryFrame(
            timestamp=datetime.now().timestamp(),
            source_mode="REAL",
            temp_c=msg.temp_c,
            humidity_pct=None,
            pressure_hpa=msg.pressure_hpa,
            ldr_raw=msg.ldr_raw,
            light_pct=msg.light_pct,
            rc_raw=msg.pa8_pwm,
            target_temp_c=30.0,
            hvac_mode=HvacMode.AUTO,
            hvac_state=next_state,
            pwm_duty=hw_pwm,
            curtain_mode=self._curtain_mode,
            curtain_pos=msg.curtain_pos,
            servo_angle_deg=float(msg.target_angle),
            curtain_motion_state=motion_state,
            estop_active=msg.stopped,
            eco_active=False,
            eco_reason="",
            bme_valid=bme_valid,
            adc_valid=adc_valid,
            heat_led=False,
            cool_led=(hw_pwm > 0),
            comm_timeout=(self._connection_status == "TIMEOUT"),
            sensor_fault=(not bme_valid or not adc_valid or bool(msg.red_led)),
            expected_v=expected_v,
            measured_v=None,
            voltage_err=None,
            rc_settling=False,
            verification_status=ver_status,
            light_close_limit=self._light_close_limit,
            light_open_limit=self._light_open_limit,
        )

        prev_estop = self.safety.estop_active
        self.safety.sync_from_device(frame.estop_active)
        if prev_estop != frame.estop_active or not self.safety.estop_confirmed:
            self.estop_changed.emit(frame.estop_active, True)

        self._latest_telemetry = frame
        if append_history:
            self._append_history(frame)
        self.telemetry_updated.emit(frame)
        self._rebuild_real_diagnostics()

    def _send_cmd(self, cmd: int, payload: bytes = b"", coalesce: bool = True) -> None:
        if self.demo_mode:
            seq = self._demo_seq
            self._demo_seq = (self._demo_seq + 1) & 0xFF
            frame = build_packet(cmd, seq, payload)
            self._demo_tx_packets += 1
            resp = self.mock_device.process_bytes(frame)
            if resp:
                self._process_demo_response(resp)
            if not self.mock_device.sim_disconnect:
                self._poll_demo_now()
            return

        if self._serial_worker is not None and self._serial_worker.isRunning():
            self._serial_worker.send_command(cmd, payload=payload, coalesce=coalesce)

    def set_target_temp(self, temp_c: float) -> None:
        clamped = round(max(16.0, min(35.0, float(temp_c))), 1)
        self._target_temp_c = clamped
        self.settings_mgr.update({"target_temp_c": clamped}, persist=True)
        if self.demo_mode:
            self._send_cmd(CmdId.SET_TEMP, pack_set_temp(clamped), coalesce=True)
        else:
            self._emit_visual_climate_refresh()
        self._log("INFO", "Climate", f"Target temperature set to {clamped:.1f} °C")

    def set_hvac_mode(self, auto: bool) -> None:
        mode = HvacMode.AUTO if auto else HvacMode.MANUAL
        self._hvac_mode = mode
        if self.demo_mode:
            self._send_cmd(CmdId.SET_HVAC_MODE, pack_u8(int(mode)), coalesce=False)
        else:
            self._emit_visual_climate_refresh()
        self._log("INFO", "Climate", f"HVAC mode set to {mode.name}")

    def set_hvac_state(self, state: int) -> None:
        st = HvacState(int(state))
        self._manual_hvac_state = st
        if self.demo_mode:
            self._send_cmd(CmdId.SET_HVAC_STATE, pack_u8(int(st)), coalesce=False)
        elif self._hvac_mode == HvacMode.MANUAL:
            self._emit_visual_climate_refresh()
        self._log("INFO", "Climate", f"Manual HVAC state requested: {st.name}")

    def set_hvac_power(self, duty: int) -> None:
        duty_c = max(0, min(100, int(duty)))
        self._manual_pwm_duty = duty_c
        if self.demo_mode:
            self._send_cmd(CmdId.SET_HVAC_POWER, pack_u8(duty_c), coalesce=True)
        elif self._hvac_mode == HvacMode.MANUAL:
            self._emit_visual_climate_refresh()

    def set_curtain_mode(self, auto: bool) -> None:
        mode = CurtainMode.AUTO if auto else CurtainMode.MANUAL
        self._curtain_mode = mode
        self._curtain_cmd_grace_until = time.monotonic() + 0.8
        if self.demo_mode:
            self._send_cmd(CmdId.SET_CURTAIN_MODE, pack_u8(int(mode)), coalesce=False)
        elif auto:
            self._send_ascii_cmd("AUTO", coalesce=False)
        else:
            angle = max(0, min(180, int(round(self._last_curtain_target_cmd * 1.8))))
            self._send_ascii_cmd("SET", angle, coalesce=True)
        self._log("INFO", "Curtain", f"Curtain mode set to {mode.name}")

    def preview_curtain_position(self, pos_pct: int) -> None:
        pos_c = max(0, min(100, int(pos_pct)))
        self.curtain_preview_changed.emit(pos_c)

    def set_servo_angle(self, angle_deg: int) -> None:
        angle = max(0, min(180, int(angle_deg)))
        pos_c = max(0, min(100, int(round(angle / 1.8))))
        self._last_curtain_target_cmd = pos_c
        self._curtain_mode = CurtainMode.MANUAL
        self._curtain_cmd_grace_until = time.monotonic() + 0.8
        self.curtain_preview_changed.emit(pos_c)
        if self.demo_mode:
            self._send_cmd(CmdId.SET_CURTAIN_POS, pack_u8(pos_c), coalesce=True)
        else:
            self._send_ascii_cmd("SET", angle, coalesce=True)

    def set_curtain_position(self, pos_pct: int) -> None:
        pos_c = max(0, min(100, int(pos_pct)))
        angle = max(0, min(180, int(round(pos_c * 1.8))))
        self._last_curtain_target_cmd = pos_c
        self._curtain_mode = CurtainMode.MANUAL
        self._curtain_cmd_grace_until = time.monotonic() + 0.8
        self.curtain_preview_changed.emit(pos_c)
        if self.demo_mode:
            self._send_cmd(CmdId.SET_CURTAIN_POS, pack_u8(pos_c), coalesce=True)
        else:
            self._send_ascii_cmd("SET", angle, coalesce=True)

    def set_light_limits(self, close_pct: int, open_pct: int) -> None:
        c_lim = max(0, min(98, int(close_pct)))
        o_lim = max(c_lim + 1, min(100, int(open_pct)))
        self._light_close_limit = c_lim
        self._light_open_limit = o_lim
        self.settings_mgr.update({"light_close_limit": c_lim, "light_open_limit": o_lim}, persist=True)
        if self.demo_mode:
            self._send_cmd(CmdId.SET_LIGHT_LIMIT, pack_light_limits(c_lim, o_lim), coalesce=False)
        self._log("INFO", "Curtain", f"Light limits set: close={c_lim}%, open={o_lim}%")

    def set_eco_mode(self, enabled: bool) -> None:
        self.settings_mgr.update({"eco_mode": False}, persist=True)

    def trigger_emergency_stop(self) -> None:
        if self.demo_mode:
            self.safety.trigger_stop()
            self.estop_changed.emit(True, False)
            self._send_cmd(CmdId.STOP, b"", coalesce=False)
            self._log("WARNING", "Safety", "EMERGENCY STOP triggered")
        else:
            self._log("INFO", "Safety", "Hardware STOP is controlled on STM32 via PB12 button (embedded_final2)")

    def trigger_resume(self) -> None:
        if self.demo_mode:
            self.safety.request_resume()
            self.estop_changed.emit(False, False)
            self._send_cmd(CmdId.RESUME, b"", coalesce=False)
            self._log("INFO", "Safety", "System RESUME requested")
        else:
            self._log("INFO", "Safety", "Hardware ARM is controlled on STM32 via PB13 button (embedded_final2)")

    # --- Simulation Environment & Fault Injection ---

    def set_sim_environment(
        self,
        temp_c: float,
        hum_pct: float,
        press_hpa: float,
        light_pct: float,
    ) -> None:
        self.mock_device.set_environment(
            temp_c=temp_c,
            humidity_pct=hum_pct,
            pressure_hpa=press_hpa,
            light_pct=light_pct,
        )
        if self.demo_mode:
            self._on_demo_tick()

    def set_sim_faults(
        self,
        disconnect: bool,
        crc_error: bool,
        sensor_fault: bool,
        ring_overflow: bool = False,
    ) -> None:
        self.mock_device.set_faults(
            disconnect=disconnect,
            crc_error=crc_error,
            sensor_fault=sensor_fault,
            ring_overflow=ring_overflow,
        )
        self._log(
            "WARNING" if (disconnect or crc_error or sensor_fault) else "INFO",
            "Simulation",
            f"Fault injection: disconnect={disconnect}, crc_error={crc_error}, sensor_fault={sensor_fault}",
        )
        if self.demo_mode and not disconnect:
            self._demo_last_rx_mono = time.monotonic()
            if self._demo_status != "SIMULATION":
                self._demo_status = "SIMULATION"
                self._set_connection_state("SIMULATION", "Demo simulation active")
            self._on_demo_tick()

    # --- Demo Mode Loop ---

    def _on_demo_tick(self) -> None:
        if not self.demo_mode:
            return
        now = time.monotonic()
        dt = max(0.0, now - self._demo_last_tick_mono)
        self._demo_last_tick_mono = now
        self.mock_device.step(dt=dt, now=now)
        self._poll_demo_now(now=now)

    def _poll_demo_now(self, now: Optional[float] = None) -> None:
        cur = time.monotonic() if now is None else now
        timeout_s = float(self.settings_mgr.settings["comm_timeout_ms"]) / 1000.0

        # Send GET_DATA and GET_DIAG over binary protocol
        for cmd in (CmdId.GET_DATA, CmdId.GET_DIAG):
            seq = self._demo_seq
            self._demo_seq = (self._demo_seq + 1) & 0xFF
            req_bytes = build_packet(cmd, seq)
            self._demo_tx_packets += 1
            resp_bytes = self.mock_device.process_bytes(req_bytes)
            if resp_bytes:
                self._process_demo_response(resp_bytes)

        if self.mock_device.sim_disconnect or (cur - self._demo_last_rx_mono) >= timeout_s:
            if (cur - self._demo_last_rx_mono) >= timeout_s and self._demo_status != "TIMEOUT":
                self._demo_timeout_count += 1
                self._demo_status = "TIMEOUT"
                self._set_connection_state("TIMEOUT", "Simulated USB disconnect timeout")
                self._log("WARNING", "Simulation", "Simulated communication timeout")
            self._emit_demo_diagnostics(round_trip_ms=None)

    def _process_demo_response(self, resp_bytes: bytes) -> None:
        prev_crc = self._demo_parser.crc_errors
        prev_inv = self._demo_parser.invalid_packets
        packets = self._demo_parser.feed(resp_bytes)
        if self._demo_parser.crc_errors > prev_crc:
            self._log("ERROR", "Simulation", "CRC mismatch detected on simulated response frame")
        if self._demo_parser.invalid_packets > prev_inv:
            self._log("ERROR", "Simulation", "Invalid packet length detected on simulated frame")

        for pkt in packets:
            self._demo_last_rx_mono = time.monotonic()
            self._demo_last_rx_str = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            if self._demo_status != "SIMULATION":
                self._demo_status = "SIMULATION"
                self._set_connection_state("SIMULATION", "Demo simulation active")

            if pkt.cmd == CmdId.DATA_RESP:
                self._handle_data_resp(pkt.payload, source_mode="SIMULATION")
            elif pkt.cmd == CmdId.DIAG_RESP:
                self._latest_diag_payload = decode_diag_payload(pkt.payload)
                self._emit_demo_diagnostics(round_trip_ms=0.4)
            elif pkt.cmd == CmdId.NACK:
                orig_cmd, code = unpack_nack(pkt.payload)
                self._log("WARNING", "MockSTM32", f"NACK cmd=0x{orig_cmd:02X} reason={code.name}")

    def _handle_data_resp(self, payload: bytes, source_mode: str) -> None:
        s = self.settings_mgr.settings
        vdda = float(s["adc_vdda"])
        tol = float(s["voltage_tolerance_v"])

        base = decode_telemetry_frame(
            payload=payload,
            source_mode=source_mode,
            vdda=vdda,
            light_close_limit=self._light_close_limit,
            light_open_limit=self._light_open_limit,
        )

        # Evaluate RC verification metrics using host RCFilterModel settling tracker
        self.rc_model.tolerance_v = tol
        metrics = self.rc_model.verification_metrics(
            duty_pct=base.pwm_duty,
            measured_v=base.measured_v,
            adc_valid=base.adc_valid,
            tolerance_v=tol,
        )

        # Determine curtain motion state & descriptive ECO reason
        if source_mode == "SIMULATION":
            eco_reason = self.mock_device.eco_reason
            motion_state = self.mock_device.curtain_motion_state
        else:
            if base.eco_active:
                if base.temp_c is not None and base.light_pct is not None:
                    if base.light_pct <= self._light_close_limit:
                        eco_reason = "Curtain closed due to low ambient light."
                    elif base.temp_c > base.target_temp_c + 0.5 and base.light_pct >= self._light_open_limit:
                        eco_reason = "Curtain closed to reduce solar heat gain."
                    elif base.temp_c < base.target_temp_c - 0.5 and base.light_pct >= self._light_open_limit:
                        eco_reason = "Curtain opened to benefit from daylight."
                    else:
                        eco_reason = "ECO active: balanced indoor climate."
                else:
                    eco_reason = "ECO active on STM32 AUTO curtain."
            elif base.curtain_mode == CurtainMode.MANUAL:
                eco_reason = "ECO standby: curtain in MANUAL mode."
            elif not base.bme_valid or not base.adc_valid:
                eco_reason = "ECO disabled: invalid sensor reading."
            else:
                eco_reason = "ECO mode disabled."

            if base.estop_active:
                motion_state = "Stopped (E-Stop)"
            elif self._last_curtain_pos is not None and base.curtain_pos > self._last_curtain_pos:
                motion_state = "Opening"
            elif self._last_curtain_pos is not None and base.curtain_pos < self._last_curtain_pos:
                motion_state = "Closing"
            else:
                motion_state = "Target reached"
        self._last_curtain_pos = base.curtain_pos

        frame = TelemetryFrame(
            timestamp=base.timestamp,
            source_mode=source_mode,
            temp_c=base.temp_c,
            humidity_pct=base.humidity_pct,
            pressure_hpa=base.pressure_hpa,
            ldr_raw=base.ldr_raw,
            light_pct=base.light_pct,
            rc_raw=base.rc_raw,
            target_temp_c=base.target_temp_c,
            hvac_mode=base.hvac_mode,
            hvac_state=base.hvac_state,
            pwm_duty=base.pwm_duty,
            curtain_mode=base.curtain_mode,
            curtain_pos=base.curtain_pos,
            servo_angle_deg=base.servo_angle_deg,
            curtain_motion_state=motion_state,
            estop_active=base.estop_active,
            eco_active=base.eco_active,
            eco_reason=eco_reason,
            bme_valid=base.bme_valid,
            adc_valid=base.adc_valid,
            heat_led=base.heat_led,
            cool_led=base.cool_led,
            comm_timeout=(self._connection_status == "TIMEOUT"),
            sensor_fault=base.sensor_fault,
            expected_v=float(metrics["expected_v"]),
            measured_v=metrics["measured_v"],
            voltage_err=metrics["voltage_err"],
            rc_settling=bool(metrics["rc_settling"]),
            verification_status=str(metrics["verification_status"]),
            light_close_limit=self._light_close_limit,
            light_open_limit=self._light_open_limit,
        )

        # Sync safety state from device flags
        prev_estop = self.safety.estop_active
        self.safety.sync_from_device(frame.estop_active)
        if prev_estop != frame.estop_active or not self.safety.estop_confirmed:
            self.estop_changed.emit(frame.estop_active, True)

        self._latest_telemetry = frame
        self._append_history(frame)
        self.telemetry_updated.emit(frame)

    def _append_history(self, frame: TelemetryFrame) -> None:
        with self._lock:
            self._frames_history.append(frame)
            self._history["timestamp"].append(frame.timestamp)
            self._history["temp_c"].append(frame.temp_c)
            self._history["target_temp_c"].append(frame.target_temp_c)
            self._history["humidity_pct"].append(frame.humidity_pct)
            self._history["pressure_hpa"].append(frame.pressure_hpa)
            self._history["ldr_raw"].append(frame.ldr_raw)
            self._history["light_pct"].append(frame.light_pct)
            self._history["pwm_duty"].append(frame.pwm_duty)
            self._history["expected_v"].append(frame.expected_v)
            self._history["measured_v"].append(frame.measured_v)
            self._history["curtain_pos"].append(frame.curtain_pos)

    def _emit_demo_diagnostics(self, round_trip_ms: Optional[float]) -> None:
        fr = self._latest_telemetry
        dp = self._latest_diag_payload
        bme_ok = fr.bme_valid if fr is not None else False
        adc_ok = fr.adc_valid if fr is not None else False
        estop = fr.estop_active if fr is not None else self.mock_device.estop_active

        diag = DiagnosticsData(
            source_mode="SIMULATION",
            usb_cdc_status=self._demo_status,
            i2c_status="OK (Simulated)" if bme_ok else "FAULT (Simulated)",
            bme280_chip_id=dp.get("bme280_chip_id") if bme_ok else None,
            adc_dma_status="OK (Simulated)" if adc_ok else "FAULT (Simulated)",
            ldr_raw_adc=fr.ldr_raw if fr is not None else None,
            rc_raw_adc=fr.rc_raw if fr is not None else None,
            tim1_pwm_status="E-STOP (0%)" if estop else f"ACTIVE ({self.mock_device.pwm_duty}%)",
            tim2_sched_status="RUNNING (Simulated)",
            tim3_pwm_status="E-STOP (HOLD)" if estop else f"ACTIVE ({self.mock_device.servo_pulse_us} us)",
            rx_packets=self._demo_parser.rx_packets,
            tx_packets=self._demo_tx_packets,
            crc_errors=self._demo_parser.crc_errors,
            invalid_packets=self._demo_parser.invalid_packets,
            ring_overflows=int(dp.get("ring_overflows", self.mock_device.ring_overflows)),
            timeout_count=self._demo_timeout_count,
            last_response_time_str=self._demo_last_rx_str,
            round_trip_ms=round_trip_ms,
            sensor_data_age_ms=dp.get("sensor_data_age_ms"),
            firmware_uptime_s=dp.get("firmware_uptime_s"),
            firmware_version=dp.get("firmware_version"),
            estop_status="ACTIVE" if estop else "CLEARED",
        )
        self._latest_diagnostics = diag
        self.diagnostics_updated.emit(diag)

    def _emit_real_disconnected_diag(self) -> None:
        self._rebuild_real_diagnostics()

    def _rebuild_real_diagnostics(self) -> None:
        if self.demo_mode:
            return
        fr = self._latest_telemetry
        dp = self._latest_diag_payload
        st = self._serial_stats
        connected = self._connection_status == "CONNECTED"

        if not connected or fr is None:
            i2c_st = "N/A"
            adc_st = "N/A"
            tim1_st = "N/A"
            tim2_st = "N/A"
            tim3_st = "N/A"
            estop_st = "ACTIVE" if self.safety.estop_active else "N/A"
            fw_ver = "N/A"
        else:
            i2c_st = "OK" if fr.bme_valid else "FAULT"
            adc_st = "OK (PA1 IT)" if fr.adc_valid else "FAULT"
            tim1_st = f"PA8 TIM1 ({self._hw_pa8_pwm}%)" if self._hw_pa8_pwm is not None else "N/A"
            tim2_st = "TIM5 10 ms OK"
            tim3_st = "E-STOP (HOLD)" if fr.estop_active else f"ACTIVE · PB8 ({fr.servo_angle_deg:.0f}°)"
            estop_st = "ACTIVE" if fr.estop_active else "CLEARED"
            fw_ver = dp.get("firmware_version") or "embedded_final3 (ASCII)"

        diag = DiagnosticsData(
            source_mode="REAL",
            usb_cdc_status=self._connection_status,
            i2c_status=i2c_st,
            bme280_chip_id=dp.get("bme280_chip_id") or ("0x60" if (connected and fr and fr.bme_valid) else None),
            adc_dma_status=adc_st,
            ldr_raw_adc=fr.ldr_raw if fr is not None else None,
            rc_raw_adc=None,
            tim1_pwm_status=tim1_st,
            tim2_sched_status=tim2_st,
            tim3_pwm_status=tim3_st,
            rx_packets=int(st.get("rx_packets", 0)),
            tx_packets=int(st.get("tx_packets", 0)),
            crc_errors=int(st.get("crc_errors", 0)),
            invalid_packets=int(st.get("invalid_packets", 0)),
            ring_overflows=int(dp.get("ring_overflows", 0)) if dp else 0,
            timeout_count=int(st.get("timeout_count", 0)),
            last_response_time_str=str(st.get("last_response_time_str", "Never")),
            round_trip_ms=st.get("round_trip_ms"),
            sensor_data_age_ms=dp.get("sensor_data_age_ms"),
            firmware_uptime_s=dp.get("firmware_uptime_s"),
            firmware_version=fw_ver,
            estop_status=estop_st,
        )
        self._latest_diagnostics = diag
        self.diagnostics_updated.emit(diag)

    # --- Data Export, Logs, Settings ---

    def export_csv(self, path: str) -> int:
        with self._lock:
            frames = list(self._frames_history)
        count = self.logger.export_telemetry_csv(path, frames)
        self._log("INFO", "Export", f"Exported {count} telemetry rows to {path}")
        return count

    def export_logs(self, path: str) -> int:
        count = self.logger.export_logs_csv(path)
        self._log("INFO", "Export", f"Exported {count} log entries to {path}")
        return count

    def clear_logs(self) -> None:
        self.logger.clear_logs()

    def clear_chart_history(self) -> None:
        with self._lock:
            self._frames_history.clear()
            for dq in self._history.values():
                dq.clear()
        self._log("INFO", "Charts", "Cleared telemetry chart history")

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        prev = self.settings
        new_cfg = self.settings_mgr.update(updates, persist=True)

        self._resize_histories(int(new_cfg["history_length"]))
        self._demo_timer.setInterval(int(new_cfg["poll_interval_ms"]))

        self.rc_model.vdda = float(new_cfg["adc_vdda"])
        self.rc_model.tolerance_v = float(new_cfg["voltage_tolerance_v"])
        self.climate_ctrl.start_hyst_c = float(new_cfg["temp_start_hyst_c"])
        self.climate_ctrl.stop_hyst_c = float(new_cfg["temp_stop_hyst_c"])
        self.mock_device.rc_model.vdda = float(new_cfg["adc_vdda"])
        self.mock_device.rc_model.tolerance_v = float(new_cfg["voltage_tolerance_v"])
        self.mock_device.climate_ctrl.start_hyst_c = float(new_cfg["temp_start_hyst_c"])
        self.mock_device.climate_ctrl.stop_hyst_c = float(new_cfg["temp_stop_hyst_c"])
        self.mock_device.curtain_ctrl.set_servo_calibration(
            int(new_cfg["servo_min_us"]), int(new_cfg["servo_max_us"])
        )
        self.mock_device.curtain_ctrl.set_light_limits(
            int(new_cfg["light_close_limit"]), int(new_cfg["light_open_limit"])
        )
        self._light_close_limit = int(new_cfg["light_close_limit"])
        self._light_open_limit = int(new_cfg["light_open_limit"])
        self._target_temp_c = float(new_cfg["target_temp_c"])

        if self._serial_worker is not None:
            self._serial_worker.configure(
                poll_interval_ms=int(new_cfg["poll_interval_ms"]),
                timeout_ms=int(new_cfg["comm_timeout_ms"]),
            )

        if new_cfg["theme"] != prev["theme"]:
            self.theme_changed.emit(new_cfg["theme"])
        if new_cfg["language"] != prev["language"]:
            self.language_changed.emit(new_cfg["language"])
        if new_cfg["demo_mode"] != prev["demo_mode"]:
            self.set_demo_mode(bool(new_cfg["demo_mode"]))
        if (
            new_cfg["light_close_limit"] != prev["light_close_limit"]
            or new_cfg["light_open_limit"] != prev["light_open_limit"]
        ):
            if self.demo_mode:
                self._send_cmd(
                    CmdId.SET_LIGHT_LIMIT,
                    pack_light_limits(int(new_cfg["light_close_limit"]), int(new_cfg["light_open_limit"])),
                    coalesce=False,
                )
        if new_cfg["target_temp_c"] != prev["target_temp_c"]:
            if self.demo_mode:
                self._send_cmd(CmdId.SET_TEMP, pack_set_temp(float(new_cfg["target_temp_c"])), coalesce=True)
            else:
                self._emit_visual_climate_refresh()

        self.settings_changed.emit(new_cfg)
        self._log("INFO", "Settings", "Updated configuration")
        return new_cfg

    def restore_default_settings(self) -> dict[str, Any]:
        prev = self.settings
        new_cfg = self.settings_mgr.restore_defaults(persist=True)
        self.update_settings(new_cfg)
        if new_cfg["theme"] == prev["theme"]:
            self.theme_changed.emit(new_cfg["theme"])
        if new_cfg["language"] == prev["language"]:
            self.language_changed.emit(new_cfg["language"])
        self._log("INFO", "Settings", "Restored default settings")
        return new_cfg

    def shutdown(self) -> None:
        self._demo_timer.stop()
        self._stop_serial_worker()
