"""Shared layout, formatting, and styling helpers for UI pages."""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QWidget,
)


def make_scroll_page(content: QWidget) -> QScrollArea:
    """Wrap a page content widget in a responsive vertical-only QScrollArea."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    content.setMinimumWidth(0)
    content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    scroll.setWidget(content)
    return scroll


def make_card(object_name: str = "card") -> QFrame:
    """Create a styled card container."""
    frame = QFrame()
    frame.setObjectName(object_name)
    frame.setFrameShape(QFrame.NoFrame)
    frame.setMinimumWidth(0)
    frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return frame


def make_divider() -> QFrame:
    """Create a 1px horizontal divider line."""
    line = QFrame()
    line.setObjectName("divider")
    line.setFrameShape(QFrame.NoFrame)
    line.setFixedHeight(1)
    return line


def repolish(widget: QWidget) -> None:
    """Force QSS re-evaluation after dynamic property changes."""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


def set_active_prop(widget: QWidget, active: bool) -> None:
    """Toggle dynamic 'active' QSS property and repolish."""
    val = "true" if active else "false"
    if widget.property("active") != val:
        widget.setProperty("active", val)
        repolish(widget)


def make_muted_label(text: str = "", point_size: int = 12) -> QLabel:
    """Create a secondary muted label safe against narrow squeezing."""
    lbl = QLabel(text)
    lbl.setProperty("muted", "true")
    lbl.setMinimumWidth(0)
    lbl.setStyleSheet(f"font-size: {point_size}px;")
    return lbl


def make_kv_row(
    key_text: str,
    value_text: str = "N/A",
    key_size: int = 12,
    val_size: int = 12,
) -> tuple[QWidget, QLabel, QLabel]:
    """Create a clean two-column key/value row with stretch and zero squeeze clipping."""
    row = QWidget()
    row.setMinimumWidth(0)
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 2, 0, 2)
    layout.setSpacing(8)

    key_lbl = QLabel(key_text)
    key_lbl.setProperty("muted", "true")
    key_lbl.setMinimumWidth(0)
    key_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    key_lbl.setStyleSheet(f"font-size: {key_size}px; font-weight: 500;")

    val_lbl = QLabel(value_text)
    val_lbl.setMinimumWidth(0)
    val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    val_lbl.setStyleSheet(
        f"font-size: {val_size}px; font-weight: 600;"
    )

    layout.addWidget(key_lbl, 1)
    layout.addWidget(val_lbl, 0)
    return row, key_lbl, val_lbl


def fmt_num(
    val: Optional[float | int],
    precision: int = 1,
    unit: str = "",
    fallback: str = "N/A",
) -> str:
    """Format numeric value safely with fallback when None."""
    if val is None:
        return fallback
    try:
        num = float(val)
    except (TypeError, ValueError):
        return fallback
    formatted = f"{num:.{precision}f}" if precision > 0 else f"{int(round(num))}"
    return f"{formatted} {unit}".strip() if unit else formatted


def safe_t(app_state: Any, key: str, default: str) -> str:
    """Translate key via ApplicationState.t() with graceful fallback."""
    t_fn = getattr(app_state, "t", None)
    if callable(t_fn):
        res = t_fn(key)
        if res and res != key:
            return res
    return default


def get_theme(app_state: Any) -> str:
    """Read normalized theme name from ApplicationState."""
    settings = getattr(app_state, "settings", None)
    if isinstance(settings, dict):
        raw = settings.get("theme", "dark")
    else:
        raw = getattr(app_state, "theme", "dark")
    return "light" if str(raw).strip().lower() == "light" else "dark"


def format_uptime(seconds: Optional[int]) -> str:
    """Format firmware uptime seconds as HH:MM:SS or N/A."""
    if seconds is None:
        return "N/A"
    s = max(0, int(seconds))
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:02d}"

