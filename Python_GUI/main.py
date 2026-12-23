"""Entry point for the Single-Page Animated BlackPill İzleme Paneli."""

from __future__ import annotations

import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import Qt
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

    state = ApplicationState()
    window = SinglePageWindow(state)

    signal.signal(signal.SIGINT, lambda *_: app.quit())

    window.show()
    exit_code = app.exec()
    state.shutdown()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
