"""Commercial-grade theme palettes, QSS stylesheet builder, and PyQtGraph styling."""

from __future__ import annotations

from typing import Any

from PySide6.QtGui import QColor, QFont
import pyqtgraph as pg


DARK_THEME: dict[str, str] = {
    "bg_main": "#101214",
    "bg_card": "#191C20",
    "bg_surface": "#22262C",
    "bg_hover": "#2A3038",
    "border": "#2D333B",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "accent": "#14B8A6",
    "cooling": "#38BDF8",
    "heating": "#F97316",
    "warning": "#F59E0B",
    "error": "#EF4444",
    "success": "#22C55E",
    "purple": "#818CF8",
}

LIGHT_THEME: dict[str, str] = {
    "bg_main": "#F4F6F8",
    "bg_card": "#FFFFFF",
    "bg_surface": "#E9EEF3",
    "bg_hover": "#DCE3EA",
    "border": "#CBD5E1",
    "text_primary": "#17212B",
    "text_secondary": "#64748B",
    "accent": "#0D9488",
    "cooling": "#0284C7",
    "heating": "#EA580C",
    "warning": "#D97706",
    "error": "#DC2626",
    "success": "#16A34A",
    "purple": "#6366F1",
}


def normalize_theme_name(theme_name: str | None) -> str:
    """Normalize theme identifier to 'dark' or 'light'."""
    if isinstance(theme_name, str) and theme_name.strip().lower() == "light":
        return "light"
    return "dark"


def get_palette(theme_name: str = "dark") -> dict[str, str]:
    """Return a copy of the color palette dictionary for the requested theme."""
    if normalize_theme_name(theme_name) == "light":
        return dict(LIGHT_THEME)
    return dict(DARK_THEME)


def _rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.3f})"


def build_stylesheet(theme_name: str = "dark") -> str:
    """Build a modern, crisp Qt stylesheet for the given theme."""
    mode = normalize_theme_name(theme_name)
    p = get_palette(mode)
    is_dark = mode == "dark"

    accent_hover = "#0EA595" if is_dark else "#0F766E"
    accent_pressed = "#0D9488" if is_dark else "#115E59"
    accent_tint = _rgba(p["accent"], 0.14 if is_dark else 0.11)
    danger_hover = "#DC2626" if is_dark else "#B91C1C"
    danger_pressed = "#B91C1C" if is_dark else "#991B1B"
    success_hover = "#16A34A" if is_dark else "#15803D"
    success_pressed = "#15803D" if is_dark else "#166534"
    input_bg = "#14171B" if is_dark else "#FFFFFF"
    disabled_bg = "#1C2026" if is_dark else "#E2E8F0"
    disabled_fg = "#475569" if is_dark else "#94A3B8"
    scroll_handle = "#374151" if is_dark else "#CBD5E1"
    scroll_hover = "#4B5563" if is_dark else "#94A3B8"
    btn_text_on_solid = "#FFFFFF"

    return f"""
    * {{
        font-family: "Inter", "SF Pro Text", "Segoe UI", "Helvetica Neue", Arial, sans-serif;
        outline: none;
    }}

    QMainWindow, QDialog {{
        background-color: {p["bg_main"]};
        color: {p["text_primary"]};
    }}

    QWidget {{
        color: {p["text_primary"]};
        background-color: transparent;
    }}

    QLabel {{
        background-color: transparent;
        color: {p["text_primary"]};
    }}

    QLabel[muted="true"] {{
        color: {p["text_secondary"]};
    }}

    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollArea > QWidget > QWidget {{
        background-color: transparent;
    }}

    /* Cards and Containers */
    QFrame#card {{
        background-color: {p["bg_card"]};
        border: 1px solid {p["border"]};
        border-radius: 12px;
    }}

    QFrame#subcard {{
        background-color: {p["bg_surface"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
    }}

    QFrame#sidebar {{
        background-color: {p["bg_card"]};
        border-right: 1px solid {p["border"]};
    }}

    QFrame#topbar {{
        background-color: {p["bg_card"]};
        border-bottom: 1px solid {p["border"]};
    }}

    QFrame#divider {{
        background-color: {p["border"]};
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}

    /* Default Buttons */
    QPushButton {{
        background-color: {p["bg_surface"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 7px 14px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background-color: {p["bg_hover"]};
        border-color: {p["text_secondary"]};
    }}

    QPushButton:pressed {{
        background-color: {p["bg_surface"]};
    }}

    QPushButton:disabled {{
        background-color: {disabled_bg};
        color: {disabled_fg};
        border-color: {p["border"]};
    }}

    /* Primary Button */
    QPushButton#primaryBtn {{
        background-color: {p["accent"]};
        color: {btn_text_on_solid};
        border: 1px solid {p["accent"]};
        border-radius: 10px;
        padding: 8px 16px;
        font-weight: 600;
    }}

    QPushButton#primaryBtn:hover {{
        background-color: {accent_hover};
        border-color: {accent_hover};
    }}

    QPushButton#primaryBtn:pressed {{
        background-color: {accent_pressed};
        border-color: {accent_pressed};
    }}

    QPushButton#primaryBtn:disabled {{
        background-color: {disabled_bg};
        color: {disabled_fg};
        border-color: {p["border"]};
    }}

    /* Danger Button */
    QPushButton#dangerBtn {{
        background-color: {p["error"]};
        color: {btn_text_on_solid};
        border: 1px solid {p["error"]};
        border-radius: 10px;
        padding: 8px 16px;
        font-weight: 700;
    }}

    QPushButton#dangerBtn:hover {{
        background-color: {danger_hover};
        border-color: {danger_hover};
    }}

    QPushButton#dangerBtn:pressed {{
        background-color: {danger_pressed};
        border-color: {danger_pressed};
    }}

    QPushButton#dangerBtn:disabled {{
        background-color: {disabled_bg};
        color: {disabled_fg};
        border-color: {p["border"]};
    }}

    /* Success Button */
    QPushButton#successBtn {{
        background-color: {p["success"]};
        color: {btn_text_on_solid};
        border: 1px solid {p["success"]};
        border-radius: 10px;
        padding: 8px 16px;
        font-weight: 700;
    }}

    QPushButton#successBtn:hover {{
        background-color: {success_hover};
        border-color: {success_hover};
    }}

    QPushButton#successBtn:pressed {{
        background-color: {success_pressed};
        border-color: {success_pressed};
    }}

    /* Ghost Button */
    QPushButton#ghostBtn {{
        background-color: transparent;
        color: {p["text_secondary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 6px 12px;
        font-weight: 600;
    }}

    QPushButton#ghostBtn:hover {{
        background-color: {p["bg_hover"]};
        color: {p["text_primary"]};
        border-color: {p["border"]};
    }}

    QPushButton#ghostBtn:pressed {{
        background-color: {p["bg_surface"]};
    }}

    /* Navigation Button */
    QPushButton#navBtn {{
        background-color: transparent;
        color: {p["text_secondary"]};
        border: none;
        border-left: 3px solid transparent;
        border-radius: 10px;
        padding: 9px 12px;
        text-align: left;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton#navBtn:hover {{
        background-color: {p["bg_hover"]};
        color: {p["text_primary"]};
    }}

    QPushButton#navBtn[active="true"],
    QPushButton#navBtn:checked {{
        background-color: {accent_tint};
        color: {p["accent"]};
        border-left: 3px solid {p["accent"]};
        font-weight: 700;
    }}

    /* Quick Action Pill Buttons */
    QPushButton#quickBtn {{
        background-color: {p["bg_surface"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton#quickBtn:hover {{
        background-color: {p["bg_hover"]};
        border-color: {p["accent"]};
    }}

    QPushButton#quickBtn[active="true"] {{
        background-color: {accent_tint};
        color: {p["accent"]};
        border-color: {p["accent"]};
    }}

    /* Inputs */
    QLineEdit, QPlainTextEdit, QTextEdit {{
        background-color: {input_bg};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 6px 10px;
        selection-background-color: {p["accent"]};
        selection-color: #FFFFFF;
    }}

    QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border: 1px solid {p["accent"]};
    }}

    QComboBox {{
        background-color: {input_bg};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 6px 28px 6px 12px;
        min-height: 20px;
        font-size: 13px;
        font-weight: 500;
    }}

    QComboBox:hover {{
        border-color: {p["text_secondary"]};
    }}

    QComboBox:focus {{
        border-color: {p["accent"]};
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: center right;
        width: 24px;
        border: none;
        background: transparent;
    }}

    QComboBox::down-arrow {{
        width: 8px;
        height: 8px;
        border-right: 2px solid {p["text_secondary"]};
        border-bottom: 2px solid {p["text_secondary"]};
        margin-right: 6px;
        margin-bottom: 2px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p["bg_card"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 4px;
        selection-background-color: {accent_tint};
        selection-color: {p["accent"]};
        outline: none;
    }}

    QSpinBox, QDoubleSpinBox {{
        background-color: {input_bg};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        padding: 5px 10px;
        min-height: 20px;
        font-size: 13px;
    }}

    QSpinBox:hover, QDoubleSpinBox:hover {{
        border-color: {p["text_secondary"]};
    }}

    QSpinBox:focus, QDoubleSpinBox:focus {{
        border-color: {p["accent"]};
    }}

    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        width: 20px;
        border: none;
        background: transparent;
    }}

    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-position: top right;
        margin-top: 2px;
        margin-right: 2px;
    }}

    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-position: bottom right;
        margin-bottom: 2px;
        margin-right: 2px;
    }}

    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        width: 6px;
        height: 6px;
        border-left: 2px solid {p["text_secondary"]};
        border-top: 2px solid {p["text_secondary"]};
    }}

    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        width: 6px;
        height: 6px;
        border-right: 2px solid {p["text_secondary"]};
        border-bottom: 2px solid {p["text_secondary"]};
    }}

    /* CheckBox */
    QCheckBox {{
        spacing: 8px;
        color: {p["text_primary"]};
        font-size: 13px;
    }}

    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 5px;
        border: 1px solid {p["border"]};
        background-color: {input_bg};
    }}

    QCheckBox::indicator:hover {{
        border-color: {p["accent"]};
    }}

    QCheckBox::indicator:checked {{
        background-color: {p["accent"]};
        border-color: {p["accent"]};
    }}

    /* GroupBox */
    QGroupBox {{
        background-color: {p["bg_card"]};
        border: 1px solid {p["border"]};
        border-radius: 12px;
        margin-top: 16px;
        padding: 14px 12px 12px 12px;
        font-weight: 700;
        color: {p["text_primary"]};
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 14px;
        padding: 0 6px;
        color: {p["text_secondary"]};
        font-size: 12px;
        font-weight: 700;
    }}

    /* Tables / Lists */
    QTableWidget, QListWidget, QTreeWidget {{
        background-color: {p["bg_card"]};
        alternate-background-color: {p["bg_surface"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 10px;
        gridline-color: {p["border"]};
    }}

    QHeaderView::section {{
        background-color: {p["bg_surface"]};
        color: {p["text_secondary"]};
        border: none;
        border-bottom: 1px solid {p["border"]};
        padding: 6px 10px;
        font-size: 12px;
        font-weight: 700;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background: {scroll_handle};
        min-height: 28px;
        border-radius: 4px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {scroll_hover};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        height: 0px;
        background: transparent;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: {scroll_handle};
        min-width: 28px;
        border-radius: 4px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background: {scroll_hover};
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        width: 0px;
        background: transparent;
    }}

    /* Tooltips */
    QToolTip {{
        background-color: {p["bg_surface"]};
        color: {p["text_primary"]};
        border: 1px solid {p["border"]};
        border-radius: 8px;
        padding: 5px 9px;
        font-size: 12px;
    }}

    /* Splitter */
    QSplitter::handle {{
        background-color: {p["border"]};
        border-radius: 2px;
    }}
    """


def apply_pyqtgraph_theme(plot_widget: Any, theme_name: str = "dark") -> None:
    """Update PyQtGraph PlotWidget colors, axes, grid, and legend in place."""
    mode = normalize_theme_name(theme_name)
    p = get_palette(mode)
    is_dark = mode == "dark"

    plot_widget.setBackground(p["bg_card"])

    plot_item = plot_widget.getPlotItem()
    if plot_item is None:
        return

    tick_col = "#CBD5E1" if is_dark else "#334155"
    axis_pen = pg.mkPen(color=p["border"], width=1.2)
    text_pen = pg.mkPen(color=tick_col)
    tick_font = QFont("Inter", 10)
    tick_font.setWeight(QFont.Weight.Medium)

    for axis_name in ("bottom", "left", "top", "right"):
        axis = plot_item.getAxis(axis_name)
        if axis is not None:
            axis.setPen(axis_pen)
            axis.setTextPen(text_pen)
            axis.setStyle(tickFont=tick_font, tickTextOffset=6)
            if axis.label is not None:
                axis.setLabel(color=tick_col)

    grid_alpha = 0.24 if is_dark else 0.30
    plot_item.showGrid(x=True, y=True, alpha=grid_alpha)

    if plot_item.titleLabel is not None and plot_item.titleLabel.text:
        plot_item.titleLabel.setText(
            plot_item.titleLabel.text,
            color=p["text_primary"],
        )

    legend = getattr(plot_item, "legend", None)
    if legend is not None:
        bg = QColor(p["bg_surface"])
        bg.setAlpha(210)
        legend.setBrush(pg.mkBrush(bg))
        legend.setPen(pg.mkPen(color=p["border"], width=1))
        legend.setLabelTextColor(QColor(p["text_primary"]))
