"""Binary protocol definitions, dataclasses, packet builder, and payload codecs."""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Optional

from communication.crc import crc16_ccitt_false

HEADER = b"\xAA\x55"
MAX_PAYLOAD_LEN = 64
MIN_FRAME_LEN = 7  # HEADER(2) + CMD(1) + SEQ(1) + LEN(1) + CRC(2)

DATA_PAYLOAD_FMT = "<hHIHHHBBBBBB"
DATA_PAYLOAD_SIZE = struct.calcsize(DATA_PAYLOAD_FMT)  # 20 bytes

STATUS_PAYLOAD_FMT = "<BBBBBBBB"
STATUS_PAYLOAD_SIZE = struct.calcsize(STATUS_PAYLOAD_FMT)  # 8 bytes

DIAG_PAYLOAD_FMT = "<IIIIIIHBBBB"
DIAG_PAYLOAD_SIZE = struct.calcsize(DIAG_PAYLOAD_FMT)  # 30 bytes


class CmdId(IntEnum):
    PING = 0x01
    GET_DATA = 0x02
    GET_STATUS = 0x03
    GET_DIAG = 0x04

    SET_TEMP = 0x10
    SET_HVAC_MODE = 0x11
    SET_HVAC_STATE = 0x12
    SET_HVAC_POWER = 0x13

    SET_CURTAIN_MODE = 0x20
    SET_CURTAIN_POS = 0x21
    SET_LIGHT_LIMIT = 0x22
    SET_ECO_MODE = 0x23

    STOP = 0x30
    RESUME = 0x31

    ACK = 0x80
    NACK = 0x81
    DATA_RESP = 0x82
    STATUS_RESP = 0x83
    DIAG_RESP = 0x84


class NackCode(IntEnum):
    OK = 0
    CRC_ERROR = 1
    INVALID_LEN = 2
    UNKNOWN_CMD = 3
    OUT_OF_RANGE = 4
    STOPPED = 5
    SENSOR_FAULT = 6


class HvacMode(IntEnum):
    AUTO = 0
    MANUAL = 1


class HvacState(IntEnum):
    OFF = 0
    HEATING = 1
    COOLING = 2


class CurtainMode(IntEnum):
    AUTO = 0
    MANUAL = 1


FLAG_ESTOP = 1 << 0
FLAG_ECO_ACTIVE = 1 << 1
FLAG_BME_VALID = 1 << 2
FLAG_ADC_VALID = 1 << 3
FLAG_HEAT_LED = 1 << 4
FLAG_COOL_LED = 1 << 5
FLAG_COMM_TIMEOUT = 1 << 6
FLAG_SENSOR_FAULT = 1 << 7


@dataclass(slots=True)
class Packet:
    cmd: int
    seq: int
    payload: bytes = b""


@dataclass(slots=True)
class TelemetryFrame:
    timestamp: float
    source_mode: str
    temp_c: Optional[float]
    humidity_pct: Optional[float]
    pressure_hpa: Optional[float]
    ldr_raw: Optional[int]
    light_pct: Optional[float]
    rc_raw: Optional[int]
    target_temp_c: float
    hvac_mode: HvacMode
    hvac_state: HvacState
    pwm_duty: int
    curtain_mode: CurtainMode
    curtain_pos: int
    servo_angle_deg: float
    curtain_motion_state: str
    estop_active: bool
    eco_active: bool
    eco_reason: str
    bme_valid: bool
    adc_valid: bool
    heat_led: bool
    cool_led: bool
    comm_timeout: bool
    sensor_fault: bool
    expected_v: float
    measured_v: Optional[float]
    voltage_err: Optional[float]
    rc_settling: bool
    verification_status: str
    light_close_limit: int
    light_open_limit: int


@dataclass(slots=True)
class DiagnosticsData:
    source_mode: str
    usb_cdc_status: str
    i2c_status: str
    bme280_chip_id: Optional[str]
    adc_dma_status: str
    ldr_raw_adc: Optional[int]
    rc_raw_adc: Optional[int]
    tim1_pwm_status: str
    tim2_sched_status: str
    tim3_pwm_status: str
    rx_packets: int
    tx_packets: int
    crc_errors: int
    invalid_packets: int
    ring_overflows: int
    timeout_count: int
    last_response_time_str: str
    round_trip_ms: Optional[float]
    sensor_data_age_ms: Optional[float]
    firmware_uptime_s: Optional[int]
    firmware_version: Optional[str]
    estop_status: str


def build_packet(cmd: int, seq: int, payload: bytes = b"") -> bytes:
    """Serialize a binary protocol frame: AA 55 | CMD | SEQ | LEN | PAYLOAD | CRC16_LE."""
    if not (0 <= cmd <= 0xFF):
        raise ValueError(f"cmd out of uint8 range: {cmd}")
    if not (0 <= seq <= 0xFF):
        raise ValueError(f"seq out of uint8 range: {seq}")
    if len(payload) > MAX_PAYLOAD_LEN:
        raise ValueError(f"payload length {len(payload)} exceeds MAX_PAYLOAD_LEN ({MAX_PAYLOAD_LEN})")

    body = bytes((int(cmd) & 0xFF, int(seq) & 0xFF, len(payload))) + payload
    crc = crc16_ccitt_false(body)
    return HEADER + body + struct.pack("<H", crc)


def pack_set_temp(temp_c: float) -> bytes:
    """Pack SET_TEMP payload as signed int16 (temp_c * 100)."""
    return struct.pack("<h", int(round(temp_c * 100.0)))


def unpack_set_temp(payload: bytes) -> float:
    if len(payload) != 2:
        raise ValueError(f"SET_TEMP requires 2 bytes, got {len(payload)}")
    (val,) = struct.unpack("<h", payload)
    return val / 100.0


def pack_u8(value: int) -> bytes:
    if not (0 <= value <= 0xFF):
        raise ValueError(f"uint8 out of range: {value}")
    return struct.pack("<B", int(value))


def unpack_u8(payload: bytes) -> int:
    if len(payload) != 1:
        raise ValueError(f"uint8 payload requires 1 byte, got {len(payload)}")
    (val,) = struct.unpack("<B", payload)
    return val


def pack_light_limits(close_pct: int, open_pct: int) -> bytes:
    if not (0 <= close_pct <= 100 and 0 <= open_pct <= 100):
        raise ValueError("Light limits must be within 0..100")
    return struct.pack("<BB", int(close_pct), int(open_pct))


def unpack_light_limits(payload: bytes) -> tuple[int, int]:
    if len(payload) != 2:
        raise ValueError(f"SET_LIGHT_LIMIT requires 2 bytes, got {len(payload)}")
    close_pct, open_pct = struct.unpack("<BB", payload)
    return close_pct, open_pct


def pack_ack(orig_cmd: int) -> bytes:
    return struct.pack("<B", int(orig_cmd) & 0xFF)


def pack_nack(orig_cmd: int, code: NackCode | int) -> bytes:
    return struct.pack("<BB", int(orig_cmd) & 0xFF, int(code) & 0xFF)


def unpack_nack(payload: bytes) -> tuple[int, NackCode]:
    if len(payload) < 2:
        raise ValueError(f"NACK requires at least 2 bytes, got {len(payload)}")
    orig_cmd, code = struct.unpack("<BB", payload[:2])
    try:
        nack_code = NackCode(code)
    except ValueError:
        nack_code = NackCode.UNKNOWN_CMD
    return orig_cmd, nack_code


def pack_data_payload(
    temp_c: float,
    humidity_pct: float,
    pressure_hpa: float,
    ldr_raw: int,
    rc_raw: int,
    target_temp_c: float,
    hvac_mode: HvacMode | int,
    hvac_state: HvacState | int,
    pwm_duty: int,
    curtain_mode: CurtainMode | int,
    curtain_pos: int,
    flags: int,
) -> bytes:
    """Pack the 20-byte DATA_RESP payload matching DATA_PAYLOAD_FMT."""
    temp_x100 = max(-32768, min(32767, int(round(temp_c * 100.0))))
    hum_x100 = max(0, min(65535, int(round(humidity_pct * 100.0))))
    press_pa = max(0, min(0xFFFFFFFF, int(round(pressure_hpa * 100.0))))
    ldr_clamped = max(0, min(4095, int(ldr_raw)))
    rc_clamped = max(0, min(4095, int(rc_raw)))
    target_x100 = max(0, min(65535, int(round(target_temp_c * 100.0))))
    duty_clamped = max(0, min(100, int(pwm_duty)))
    pos_clamped = max(0, min(100, int(curtain_pos)))

    return struct.pack(
        DATA_PAYLOAD_FMT,
        temp_x100,
        hum_x100,
        press_pa,
        ldr_clamped,
        rc_clamped,
        target_x100,
        int(hvac_mode) & 0xFF,
        int(hvac_state) & 0xFF,
        duty_clamped,
        int(curtain_mode) & 0xFF,
        pos_clamped,
        int(flags) & 0xFF,
    )


def decode_data_payload(payload: bytes) -> dict[str, Any]:
    """Unpack a 20-byte DATA_RESP payload into raw decoded fields."""
    if len(payload) != DATA_PAYLOAD_SIZE:
        raise ValueError(
            f"DATA_RESP payload must be {DATA_PAYLOAD_SIZE} bytes, got {len(payload)}"
        )
    (
        temp_x100,
        hum_x100,
        press_pa,
        ldr_raw,
        rc_raw,
        target_x100,
        hvac_mode_raw,
        hvac_state_raw,
        pwm_duty,
        curtain_mode_raw,
        curtain_pos,
        flags,
    ) = struct.unpack(DATA_PAYLOAD_FMT, payload)

    bme_valid = bool(flags & FLAG_BME_VALID)
    adc_valid = bool(flags & FLAG_ADC_VALID)

    return {
        "temp_c": round(temp_x100 / 100.0, 2) if bme_valid else None,
        "humidity_pct": round(hum_x100 / 100.0, 2) if bme_valid else None,
        "pressure_hpa": round(press_pa / 100.0, 2) if bme_valid else None,
        "ldr_raw": ldr_raw if adc_valid else None,
        "light_pct": round((ldr_raw / 4095.0) * 100.0, 1) if adc_valid else None,
        "rc_raw": rc_raw if adc_valid else None,
        "target_temp_c": round(target_x100 / 100.0, 2),
        "hvac_mode": HvacMode(hvac_mode_raw) if hvac_mode_raw in (0, 1) else HvacMode.AUTO,
        "hvac_state": HvacState(hvac_state_raw) if hvac_state_raw in (0, 1, 2) else HvacState.OFF,
        "pwm_duty": int(pwm_duty),
        "curtain_mode": CurtainMode(curtain_mode_raw) if curtain_mode_raw in (0, 1) else CurtainMode.AUTO,
        "curtain_pos": int(curtain_pos),
        "flags": int(flags),
        "estop_active": bool(flags & FLAG_ESTOP),
        "eco_active": bool(flags & FLAG_ECO_ACTIVE),
        "bme_valid": bme_valid,
        "adc_valid": adc_valid,
        "heat_led": bool(flags & FLAG_HEAT_LED),
        "cool_led": bool(flags & FLAG_COOL_LED),
        "comm_timeout": bool(flags & FLAG_COMM_TIMEOUT),
        "sensor_fault": bool(flags & FLAG_SENSOR_FAULT),
    }


def decode_telemetry_frame(
    payload: bytes,
    source_mode: str = "REAL",
    vdda: float = 3.3,
    light_close_limit: int = 25,
    light_open_limit: int = 35,
    eco_reason: str = "",
    curtain_motion_state: str = "Target reached",
    rc_settling: bool = False,
    verification_status: str = "N/A",
    timestamp: Optional[float] = None,
) -> TelemetryFrame:
    """Decode DATA_RESP payload into a complete TelemetryFrame."""
    d = decode_data_payload(payload)
    duty = d["pwm_duty"]
    expected_v = round(vdda * (duty / 100.0), 4)
    rc_raw = d["rc_raw"]
    measured_v = round((rc_raw / 4095.0) * vdda, 4) if rc_raw is not None else None
    voltage_err = round(measured_v - expected_v, 4) if measured_v is not None else None
    servo_angle = round(d["curtain_pos"] * 1.8, 1)

    return TelemetryFrame(
        timestamp=time.time() if timestamp is None else timestamp,
        source_mode=source_mode,
        temp_c=d["temp_c"],
        humidity_pct=d["humidity_pct"],
        pressure_hpa=d["pressure_hpa"],
        ldr_raw=d["ldr_raw"],
        light_pct=d["light_pct"],
        rc_raw=rc_raw,
        target_temp_c=d["target_temp_c"],
        hvac_mode=d["hvac_mode"],
        hvac_state=d["hvac_state"],
        pwm_duty=duty,
        curtain_mode=d["curtain_mode"],
        curtain_pos=d["curtain_pos"],
        servo_angle_deg=servo_angle,
        curtain_motion_state=curtain_motion_state,
        estop_active=d["estop_active"],
        eco_active=d["eco_active"],
        eco_reason=eco_reason,
        bme_valid=d["bme_valid"],
        adc_valid=d["adc_valid"],
        heat_led=d["heat_led"],
        cool_led=d["cool_led"],
        comm_timeout=d["comm_timeout"],
        sensor_fault=d["sensor_fault"],
        expected_v=expected_v,
        measured_v=measured_v,
        voltage_err=voltage_err,
        rc_settling=rc_settling,
        verification_status=verification_status,
        light_close_limit=light_close_limit,
        light_open_limit=light_open_limit,
    )


def pack_status_payload(
    hvac_mode: int,
    hvac_state: int,
    pwm_duty: int,
    curtain_mode: int,
    curtain_pos: int,
    light_close_limit: int,
    light_open_limit: int,
    flags: int,
) -> bytes:
    return struct.pack(
        STATUS_PAYLOAD_FMT,
        int(hvac_mode) & 0xFF,
        int(hvac_state) & 0xFF,
        max(0, min(100, int(pwm_duty))),
        int(curtain_mode) & 0xFF,
        max(0, min(100, int(curtain_pos))),
        max(0, min(100, int(light_close_limit))),
        max(0, min(100, int(light_open_limit))),
        int(flags) & 0xFF,
    )


def decode_status_payload(payload: bytes) -> dict[str, Any]:
    if len(payload) != STATUS_PAYLOAD_SIZE:
        raise ValueError(
            f"STATUS_RESP payload must be {STATUS_PAYLOAD_SIZE} bytes, got {len(payload)}"
        )
    (
        hvac_mode,
        hvac_state,
        pwm_duty,
        curtain_mode,
        curtain_pos,
        light_close_limit,
        light_open_limit,
        flags,
    ) = struct.unpack(STATUS_PAYLOAD_FMT, payload)
    return {
        "hvac_mode": HvacMode(hvac_mode) if hvac_mode in (0, 1) else HvacMode.AUTO,
        "hvac_state": HvacState(hvac_state) if hvac_state in (0, 1, 2) else HvacState.OFF,
        "pwm_duty": pwm_duty,
        "curtain_mode": CurtainMode(curtain_mode) if curtain_mode in (0, 1) else CurtainMode.AUTO,
        "curtain_pos": curtain_pos,
        "light_close_limit": light_close_limit,
        "light_open_limit": light_open_limit,
        "flags": flags,
    }


def pack_diag_payload(
    rx_packets: int,
    tx_packets: int,
    crc_errors: int,
    invalid_packets: int,
    ring_overflows: int,
    firmware_uptime_s: int,
    sensor_data_age_ms: int,
    bme280_chip_id: int,
    fw_major: int,
    fw_minor: int,
    flags: int,
) -> bytes:
    return struct.pack(
        DIAG_PAYLOAD_FMT,
        max(0, int(rx_packets)),
        max(0, int(tx_packets)),
        max(0, int(crc_errors)),
        max(0, int(invalid_packets)),
        max(0, int(ring_overflows)),
        max(0, int(firmware_uptime_s)),
        max(0, min(65535, int(sensor_data_age_ms))),
        int(bme280_chip_id) & 0xFF,
        int(fw_major) & 0xFF,
        int(fw_minor) & 0xFF,
        int(flags) & 0xFF,
    )


def decode_diag_payload(payload: bytes) -> dict[str, Any]:
    if len(payload) != DIAG_PAYLOAD_SIZE:
        raise ValueError(
            f"DIAG_RESP payload must be {DIAG_PAYLOAD_SIZE} bytes, got {len(payload)}"
        )
    (
        rx_packets,
        tx_packets,
        crc_errors,
        invalid_packets,
        ring_overflows,
        firmware_uptime_s,
        sensor_data_age_ms,
        bme280_chip_id,
        fw_major,
        fw_minor,
        flags,
    ) = struct.unpack(DIAG_PAYLOAD_FMT, payload)
    return {
        "rx_packets": rx_packets,
        "tx_packets": tx_packets,
        "crc_errors": crc_errors,
        "invalid_packets": invalid_packets,
        "ring_overflows": ring_overflows,
        "firmware_uptime_s": firmware_uptime_s,
        "sensor_data_age_ms": float(sensor_data_age_ms),
        "bme280_chip_id": f"0x{bme280_chip_id:02X}" if bme280_chip_id else None,
        "firmware_version": f"v{fw_major}.{fw_minor}.0",
        "flags": flags,
    }
