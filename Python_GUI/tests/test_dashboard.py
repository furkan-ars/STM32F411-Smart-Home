import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from communication.ascii_protocol import AsciiLineParser, format_ascii_command, parse_ascii_reply
from communication.crc import crc16_ccitt_false
from communication.packet_parser import PacketParser
from communication.protocol import build_packet
from core.application_state import ApplicationState
from ui.single_window import SinglePageWindow


def test_command():
    assert format_ascii_command(18, "set", 90) == b"18 SET 90\n"


def test_usb_stream():
    parser = AsciiLineParser()
    assert not parser.feed(b"4 OK 23")
    a, b = parser.feed(b"50 4095 90 1 0 1 0 40 101325\r\nbad\n5 STOP NA NA 0 0 1\n")
    assert (a.temp_c, a.light_pct, a.curtain_pos, a.pressure_hpa) == (23.5, 100, 50, 1013.25)
    assert b.stopped and b.temp_c is None and parser.invalid_lines == 1


@pytest.mark.parametrize("reply", ["", "1 OK 0 4096 90 0 0", "2 OK 100 90 181 1 1",
                                    "3 OK NA NA 0 2 0", "4 OK 0 10 90 0 0 1 0 101"])
def test_bad_fields(reply):
    assert parse_ascii_reply(reply) is None


def test_binary_recovery():
    assert crc16_ccitt_false(b"123456789") == 0x29B1
    frame = build_packet(1, 255, b"demo")
    parser = PacketParser()
    assert not parser.feed(frame[:3])
    bad = frame[:-1] + bytes([frame[-1] ^ 1])
    assert [p.seq for p in parser.feed(frame[3:] + bad + frame)] == [255, 255]
    assert parser.crc_errors == 1


def test_demo_and_export(tmp_path):
    app = QApplication.instance() or QApplication([])
    state = ApplicationState(str(tmp_path / "settings.json"))
    window = SinglePageWindow(state)
    try:
        state.set_demo_mode(True)
        window.show()
        state.set_sim_environment(26, 51, 1012, 72)
        QTest.qWait(650)
        assert state.current_telemetry.source_mode == "SIMULATION"
        assert not window._connect_btn.isEnabled()
        assert state.export_csv(str(tmp_path / "data.csv")) >= 2
        window._theme_btn.click()
        app.processEvents()
        assert state.settings["theme"] == "light"
        assert not window.grab().isNull()
    finally:
        window.close()
        state.shutdown()
