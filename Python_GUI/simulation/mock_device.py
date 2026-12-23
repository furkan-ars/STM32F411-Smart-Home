"""Full binary-protocol STM32F411 mock slave device for Demo Mode and testing."""

from __future__ import annotations

import time
from typing import Optional

from communication.packet_parser import PacketParser
from communication.protocol import (
    CmdId,
    CurtainMode,
    FLAG_ADC_VALID,
    FLAG_BME_VALID,
    FLAG_COOL_LED,
    FLAG_ECO_ACTIVE,
    FLAG_ESTOP,
    FLAG_HEAT_LED,
    FLAG_SENSOR_FAULT,
    HvacMode,
    HvacState,
    NackCode,
    Packet,
    build_packet,
    pack_ack,
    pack_data_payload,
    pack_diag_payload,
    pack_nack,
    pack_status_payload,
    unpack_light_limits,
    unpack_set_temp,
    unpack_u8,
)
from core.climate_controller import ClimateController
from core.curtain_controller import CurtainController
from core.eco_controller import EcoController
from simulation.rc_filter_model import RCFilterModel


class MockSTM32Device:
    """Binary protocol slave simulating STM32F411 peripherals, control loops, and faults."""

    def __init__(self, vdda: float = 3.3, servo_min_us: int = 500, servo_max_us: int = 2500) -> None:
        self._parser = PacketParser()
        self.rc_model = RCFilterModel(vdda=vdda)
        self.climate_ctrl = ClimateController()
        self.curtain_ctrl = CurtainController(servo_min_us=servo_min_us, servo_max_us=servo_max_us)
        self.eco_ctrl = EcoController(min_hold_s=3.0)

        # Simulated environment values
        self.temp_c: float = 23.5
        self.humidity_pct: float = 48.0
        self.pressure_hpa: float = 1013.25
        self.light_pct: float = 55.0

        # Control states
        self.target_temp_c: float = 24.0
        self.hvac_mode: HvacMode = HvacMode.AUTO
        self.hvac_state: HvacState = HvacState.OFF
        self.manual_hvac_state: HvacState = HvacState.OFF
        self.pwm_duty: int = 0
        self.manual_pwm_duty: int = 0

        self.curtain_mode: CurtainMode = CurtainMode.AUTO
        self.curtain_pos: int = 100
        self.curtain_target_pos: int = 100
        self.manual_curtain_target: int = 100
        self.curtain_motion_state: str = "Target reached"

        self.eco_enabled: bool = False
        self.eco_reason: str = "ECO mode disabled."
        self.estop_active: bool = False

        # Fault injection flags
        self.sim_disconnect: bool = False
        self.sim_crc_error: bool = False
        self.sim_sensor_fault: bool = False
        self.sim_ring_overflow: bool = False

        # Firmware diagnostics counters
        self.rx_packets: int = 0
        self.tx_packets: int = 0
        self.crc_errors: int = 0
        self.invalid_packets: int = 0
        self.ring_overflows: int = 0
        self.bme280_chip_id: int = 0x60
        self.fw_major: int = 2
        self.fw_minor: int = 0
        self._boot_mono: float = time.monotonic()
        self._last_step_mono: float = self._boot_mono
        self._last_sensor_mono: float = self._boot_mono

        # Run initial step so RC & states are initialized
        self.step(0.0, now=self._boot_mono)

    @property
    def bme_valid(self) -> bool:
        return not self.sim_sensor_fault

    @property
    def adc_valid(self) -> bool:
        return not self.sim_sensor_fault

    @property
    def ldr_raw(self) -> int:
        return max(0, min(4095, int(round((self.light_pct / 100.0) * 4095.0))))

    @property
    def rc_raw(self) -> int:
        return self.rc_model.to_adc_raw()

    @property
    def servo_angle_deg(self) -> float:
        return self.curtain_ctrl.pos_to_angle_deg(self.curtain_pos)

    @property
    def servo_pulse_us(self) -> int:
        return self.curtain_ctrl.pos_to_pulse_us(self.curtain_pos)

    @property
    def flags(self) -> int:
        f = 0
        if self.estop_active:
            f |= FLAG_ESTOP
        if self.eco_enabled and not self.estop_active and self.bme_valid and self.adc_valid:
            f |= FLAG_ECO_ACTIVE
        if self.bme_valid:
            f |= FLAG_BME_VALID
        if self.adc_valid:
            f |= FLAG_ADC_VALID
        if not self.estop_active and self.hvac_state == HvacState.HEATING and self.pwm_duty > 0:
            f |= FLAG_HEAT_LED
        if not self.estop_active and self.hvac_state == HvacState.COOLING and self.pwm_duty > 0:
            f |= FLAG_COOL_LED
        if self.sim_sensor_fault:
            f |= FLAG_SENSOR_FAULT
        return f

    def set_environment(
        self,
        temp_c: Optional[float] = None,
        humidity_pct: Optional[float] = None,
        pressure_hpa: Optional[float] = None,
        light_pct: Optional[float] = None,
    ) -> None:
        if temp_c is not None:
            self.temp_c = max(-40.0, min(85.0, float(temp_c)))
        if humidity_pct is not None:
            self.humidity_pct = max(0.0, min(100.0, float(humidity_pct)))
        if pressure_hpa is not None:
            self.pressure_hpa = max(300.0, min(1100.0, float(pressure_hpa)))
        if light_pct is not None:
            self.light_pct = max(0.0, min(100.0, float(light_pct)))
        self._last_sensor_mono = time.monotonic()

    def set_faults(
        self,
        disconnect: Optional[bool] = None,
        crc_error: Optional[bool] = None,
        sensor_fault: Optional[bool] = None,
        ring_overflow: Optional[bool] = None,
    ) -> None:
        if disconnect is not None:
            self.sim_disconnect = bool(disconnect)
        if crc_error is not None:
            self.sim_crc_error = bool(crc_error)
        if sensor_fault is not None:
            self.sim_sensor_fault = bool(sensor_fault)
        if ring_overflow is not None:
            self.sim_ring_overflow = bool(ring_overflow)
            if self.sim_ring_overflow:
                self.ring_overflows += 1

    def step(self, dt: Optional[float] = None, now: Optional[float] = None) -> None:
        """Advance control loops, curtain motion, and RC filter transient state."""
        cur_now = time.monotonic() if now is None else now
        if dt is None:
            dt = max(0.0, cur_now - self._last_step_mono)
        self._last_step_mono = cur_now

        if not self.sim_sensor_fault:
            self._last_sensor_mono = cur_now

        # 1. Climate control loop
        next_hvac, next_duty = self.climate_ctrl.compute(
            mode=self.hvac_mode,
            current_temp_c=self.temp_c if self.bme_valid else None,
            target_temp_c=self.target_temp_c,
            current_state=self.hvac_state,
            manual_state=self.manual_hvac_state,
            manual_duty=self.manual_pwm_duty,
            bme_valid=self.bme_valid,
            estop_active=self.estop_active,
        )
        self.hvac_state = next_hvac
        self.pwm_duty = next_duty

        # 2. ECO coordination (only affects AUTO curtain)
        eco_pos, eco_reason = self.eco_ctrl.evaluate(
            eco_enabled=self.eco_enabled,
            curtain_mode=self.curtain_mode,
            hvac_state=self.hvac_state,
            temp_c=self.temp_c if self.bme_valid else None,
            target_temp_c=self.target_temp_c,
            light_pct=self.light_pct if self.adc_valid else None,
            bme_valid=self.bme_valid,
            adc_valid=self.adc_valid,
            estop_active=self.estop_active,
            current_curtain_pos=self.curtain_pos,
            close_limit=self.curtain_ctrl.close_limit,
            open_limit=self.curtain_ctrl.open_limit,
            now=cur_now,
        )
        self.eco_reason = eco_reason

        # 3. Curtain target and smooth motion
        self.curtain_target_pos = self.curtain_ctrl.compute_target(
            mode=self.curtain_mode,
            light_pct=self.light_pct if self.adc_valid else None,
            current_target_pos=self.curtain_target_pos,
            manual_target_pos=self.manual_curtain_target,
            adc_valid=self.adc_valid,
            estop_active=self.estop_active,
            eco_override_pos=eco_pos,
        )
        self.curtain_pos, self.curtain_motion_state = self.curtain_ctrl.step_position(
            self.curtain_pos,
            self.curtain_target_pos,
            estop_active=self.estop_active,
        )

        # 4. RC low-pass filter analog response
        self.rc_model.step(self.pwm_duty, dt, now=cur_now)

    def _build_response(self, cmd: int, seq: int, payload: bytes) -> bytes:
        frame = build_packet(cmd, seq, payload)
        self.tx_packets += 1
        if self.sim_crc_error:
            # Flip last CRC byte so host PacketParser detects real CRC error
            corrupted = bytearray(frame)
            corrupted[-1] ^= 0xFF
            return bytes(corrupted)
        return frame

    def handle_packet(self, pkt: Packet) -> bytes:
        """Process a single decoded command packet and return serialized response frame."""
        self.rx_packets += 1
        cmd = pkt.cmd
        seq = pkt.seq
        payload = pkt.payload

        try:
            cmd_enum = CmdId(cmd)
        except ValueError:
            return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.UNKNOWN_CMD))

        if cmd_enum == CmdId.PING:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.GET_DATA:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            data_payload = pack_data_payload(
                temp_c=self.temp_c if self.bme_valid else 0.0,
                humidity_pct=self.humidity_pct if self.bme_valid else 0.0,
                pressure_hpa=self.pressure_hpa if self.bme_valid else 0.0,
                ldr_raw=self.ldr_raw if self.adc_valid else 0,
                rc_raw=self.rc_raw if self.adc_valid else 0,
                target_temp_c=self.target_temp_c,
                hvac_mode=self.hvac_mode,
                hvac_state=self.hvac_state,
                pwm_duty=self.pwm_duty,
                curtain_mode=self.curtain_mode,
                curtain_pos=self.curtain_pos,
                flags=self.flags,
            )
            return self._build_response(CmdId.DATA_RESP, seq, data_payload)

        if cmd_enum == CmdId.GET_STATUS:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            status_payload = pack_status_payload(
                hvac_mode=self.hvac_mode,
                hvac_state=self.hvac_state,
                pwm_duty=self.pwm_duty,
                curtain_mode=self.curtain_mode,
                curtain_pos=self.curtain_pos,
                light_close_limit=self.curtain_ctrl.close_limit,
                light_open_limit=self.curtain_ctrl.open_limit,
                flags=self.flags,
            )
            return self._build_response(CmdId.STATUS_RESP, seq, status_payload)

        if cmd_enum == CmdId.GET_DIAG:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            now = time.monotonic()
            uptime_s = int(max(0.0, now - self._boot_mono))
            age_ms = int(max(0.0, (now - self._last_sensor_mono) * 1000.0))
            diag_payload = pack_diag_payload(
                rx_packets=self.rx_packets,
                tx_packets=self.tx_packets,
                crc_errors=self.crc_errors,
                invalid_packets=self.invalid_packets,
                ring_overflows=self.ring_overflows,
                firmware_uptime_s=uptime_s,
                sensor_data_age_ms=age_ms,
                bme280_chip_id=self.bme280_chip_id if self.bme_valid else 0,
                fw_major=self.fw_major,
                fw_minor=self.fw_minor,
                flags=self.flags,
            )
            return self._build_response(CmdId.DIAG_RESP, seq, diag_payload)

        if cmd_enum == CmdId.SET_TEMP:
            if len(payload) != 2:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            val = unpack_set_temp(payload)
            if not (self.climate_ctrl.min_target_c <= val <= self.climate_ctrl.max_target_c):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.target_temp_c = round(val, 2)
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_HVAC_MODE:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            val = unpack_u8(payload)
            if val not in (0, 1):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.hvac_mode = HvacMode(val)
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_HVAC_STATE:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            if self.estop_active:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.STOPPED))
            val = unpack_u8(payload)
            if val not in (0, 1, 2):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.manual_hvac_state = HvacState(val)
            if self.manual_hvac_state == HvacState.OFF:
                self.manual_pwm_duty = 0
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_HVAC_POWER:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            if self.estop_active:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.STOPPED))
            val = unpack_u8(payload)
            if not (0 <= val <= 100):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.manual_pwm_duty = val
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_CURTAIN_MODE:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            val = unpack_u8(payload)
            if val not in (0, 1):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.curtain_mode = CurtainMode(val)
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_CURTAIN_POS:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            if self.estop_active:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.STOPPED))
            val = unpack_u8(payload)
            if not (0 <= val <= 100):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.manual_curtain_target = val
            if self.curtain_mode == CurtainMode.MANUAL:
                self.curtain_target_pos = val
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_LIGHT_LIMIT:
            if len(payload) != 2:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            close_lim, open_lim = unpack_light_limits(payload)
            if close_lim >= open_lim or open_lim > 100:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.curtain_ctrl.set_light_limits(close_lim, open_lim)
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.SET_ECO_MODE:
            if len(payload) != 1:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            val = unpack_u8(payload)
            if val not in (0, 1):
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.OUT_OF_RANGE))
            self.eco_enabled = bool(val)
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.STOP:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            self.estop_active = True
            self.hvac_state = HvacState.OFF
            self.pwm_duty = 0
            self.curtain_target_pos = self.curtain_pos
            self.curtain_motion_state = "Stopped (E-Stop)"
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        if cmd_enum == CmdId.RESUME:
            if len(payload) != 0:
                return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.INVALID_LEN))
            self.estop_active = False
            self.step(0.0)
            return self._build_response(CmdId.ACK, seq, pack_ack(cmd))

        return self._build_response(CmdId.NACK, seq, pack_nack(cmd, NackCode.UNKNOWN_CMD))

    def process_bytes(self, data: bytes) -> bytes:
        """Feed raw serial bytes from host and return raw serial response bytes."""
        if self.sim_disconnect:
            return b""

        prev_crc_errs = self._parser.crc_errors
        prev_inv = self._parser.invalid_packets
        packets = self._parser.feed(data)
        self.crc_errors += self._parser.crc_errors - prev_crc_errs
        self.invalid_packets += self._parser.invalid_packets - prev_inv

        out = bytearray()
        for pkt in packets:
            out.extend(self.handle_packet(pkt))
        return bytes(out)
