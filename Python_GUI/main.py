"""Entry point for the Single-Page Animated BlackPill İzleme Paneli."""

from __future__ import annotations

import os
import signal
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.application_state import ApplicationState
from ui.single_window import SinglePageWindow


def main() -> int:
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("BlackPill İzleme Paneli")
    app.setApplicationVersion("2.0.0")
    app.setOrganizationName("BlackPill")

    testing = "--smoke-test" in sys.argv
    demo = testing or "--demo" in sys.argv
    session = TemporaryDirectory() if demo else None
    if session:
        state = ApplicationState(str(Path(session.name) / "demo.json"))
        state.set_demo_mode(True)
    elif getattr(sys, "frozen", False):
        root = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        state = ApplicationState(str(root / "config.json"))
    else:
        state = ApplicationState()
    window = SinglePageWindow(state)
    if demo:
        from math import sin
        from time import monotonic

        start = monotonic()

        def vary_environment():
            t = monotonic() - start
            state.set_sim_environment(25 + 3 * sin(t), 52, 1012 + 2 * sin(t * 2), 50 + 40 * sin(t * 1.5))

        environment = QTimer(window)
        environment.timeout.connect(vary_environment)
        environment.start(250)

    signal.signal(signal.SIGINT, lambda *_: app.quit())

    window.show()
    if testing:
        QTimer.singleShot(4000, lambda: window.grab().save("dashboard.png"))
        QTimer.singleShot(4300, window._theme_btn.click)
        QTimer.singleShot(5700, lambda: window.grab().save("light.png"))
        QTimer.singleShot(6000, window.close)
    exit_code = app.exec()
    state.shutdown()
    if session:
        session.cleanup()
    if testing:
        samples = len(state.get_history()["timestamp"])
        frame = state.current_telemetry
        if samples < 5 or not frame or frame.source_mode != "SIMULATION":
            return 1
        Path("result.txt").write_text(f"Demo telemetry samples={samples}", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
