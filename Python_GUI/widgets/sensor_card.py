"""Compact premium sensor KPI card with anti-aliased QPainter sparkline."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from resources.icons.icon_factory import get_pixmap
from resources.themes.theme_manager import get_palette, normalize_theme_name


class _SparklineWidget(QWidget):
    """Crisp anti-aliased QPainter sparkline for recent sensor values."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._values: list[float] = []
        self._line_color = QColor("#14B8A6")
        self._muted_color = QColor("#64748B")
        self._valid = False
        self._last_sig: tuple[tuple[float, ...], str, str, bool] | None = None
        self.setMinimumHeight(28)
        self.setMaximumHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_data(self, values: list[float] | None, line_color: str, muted_color: str, valid: bool) -> None:
        vals = [float(v) for v in values] if values else []
        v_bool = bool(valid)
        sig = (tuple(vals), str(line_color), str(muted_color), v_bool)
        if sig == self._last_sig:
            return
        self._last_sig = sig
        self._values = vals
        self._line_color = QColor(line_color)
        self._muted_color = QColor(muted_color)
        self._valid = v_bool
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        if w <= 8.0 or h <= 8.0:
            return

        pad_x = 3.0
        pad_y = 4.0
        draw_w = w - 2.0 * pad_x
        draw_h = h - 2.0 * pad_y

        pts_data = [v for v in self._values if v == v]  # drop NaNs
        if len(pts_data) < 2:
            # Subtle baseline when history is empty
            pen = QPen(self._muted_color, 1.2, Qt.PenStyle.DashLine)
            pen.setColor(QColor(self._muted_color.red(), self._muted_color.green(), self._muted_color.blue(), 80))
            painter.setPen(pen)
            y_mid = h / 2.0
            painter.drawLine(QPointF(pad_x, y_mid), QPointF(w - pad_x, y_mid))
            return

        vmin = min(pts_data)
        vmax = max(pts_data)
        span = vmax - vmin
        if span < 1e-6:
            span = 1.0
            vmin -= 0.5

        n = len(pts_data)
        points: list[QPointF] = []
        for idx, val in enumerate(pts_data):
            x = pad_x + (idx / (n - 1)) * draw_w
            norm = (val - vmin) / span
            y = pad_y + (1.0 - norm) * draw_h
            points.append(QPointF(x, y))

        stroke_color = QColor(self._line_color if self._valid else self._muted_color)

        # Build smooth cubic Bezier spline path
        line_path = QPainterPath(points[0])
        for i in range(1, len(points)):
            p0 = points[i - 1]
            p1 = points[i]
            mid_x = (p0.x() + p1.x()) * 0.5
            line_path.cubicTo(QPointF(mid_x, p0.y()), QPointF(mid_x, p1.y()), p1)

        # Subtle area wash below line
        area_path = QPainterPath(line_path)
        area_path.lineTo(QPointF(points[-1].x(), h - 1.0))
        area_path.lineTo(QPointF(points[0].x(), h - 1.0))
        area_path.closeSubpath()

        grad = QLinearGradient(0.0, pad_y, 0.0, h)
        top_c = QColor(stroke_color)
        top_c.setAlpha(48 if self._valid else 20)
        bot_c = QColor(stroke_color)
        bot_c.setAlpha(0)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawPath(area_path)

        pen = QPen(stroke_color, 1.9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line_path)

        # Latest point dot + subtle halo ring
        last_pt = points[-1]
        halo = QColor(stroke_color)
        halo.setAlpha(55 if self._valid else 25)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(last_pt, 5.2, 5.2)
        painter.setBrush(stroke_color)
        painter.drawEllipse(last_pt, 2.7, 2.7)


class _IconBadge(QWidget):
    """Subtle rounded square container for a crisp vector icon."""

    def __init__(self, icon_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._color = QColor("#14B8A6")
        self.setFixedSize(32, 32)

    def set_appearance(self, icon_name: str, color: str) -> None:
        self._icon_name = icon_name
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QColor(self._color)
        bg.setAlpha(30)
        border = QColor(self._color)
        border.setAlpha(65)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        pm = get_pixmap(self._icon_name, color=self._color.name(), size=17)
        x = (self.width() - 17) // 2
        y = (self.height() - 17) // 2
        painter.drawPixmap(x, y, pm)


class SensorCard(QFrame):
    """Compact telemetry card with icon, tabular reading, validity status, and sparkline."""

    def __init__(
        self,
        title: str,
        unit: str = "",
        subtitle: str = "",
        icon_name: str = "thermometer",
        accent_key: str = "accent",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._title = title
        self._unit = unit
        self._subtitle = subtitle
        self._icon_name = icon_name
        self._accent_key = accent_key
        self._theme = "dark"

        self._value_str = "--"
        self._valid = False
        self._validity_override: str | None = None
        self._history: list[float] = []
        self._last_value_text: str | None = None
        self._last_valid_state: tuple[int, str] | None = None

        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(134)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 10)
        root.setSpacing(6)

        # Header row: icon + title/subtitle + validity badge
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)

        self._icon_badge = _IconBadge(icon_name, self)
        header.addWidget(self._icon_badge)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)

        self._title_label = QLabel(title, self)
        self._title_label.setMinimumWidth(0)
        t_font = QFont("Inter", 12)
        t_font.setWeight(QFont.Weight.DemiBold)
        self._title_label.setFont(t_font)
        title_col.addWidget(self._title_label)

        self._subtitle_label = QLabel(subtitle, self)
        self._subtitle_label.setMinimumWidth(0)
        s_font = QFont("Inter", 10)
        self._subtitle_label.setFont(s_font)
        title_col.addWidget(self._subtitle_label)

        header.addLayout(title_col, 1)

        # Compact validity indicator (dot + text)
        validity_box = QHBoxLayout()
        validity_box.setContentsMargins(0, 0, 0, 0)
        validity_box.setSpacing(5)

        self._valid_dot = QLabel(self)
        self._valid_dot.setFixedSize(8, 8)
        validity_box.addWidget(self._valid_dot)

        self._valid_label = QLabel("N/A", self)
        v_font = QFont("Inter", 10)
        v_font.setWeight(QFont.Weight.Bold)
        self._valid_label.setFont(v_font)
        validity_box.addWidget(self._valid_label)

        header.addLayout(validity_box, 0)
        root.addLayout(header)

        # Value row: big tabular readout + unit
        val_row = QHBoxLayout()
        val_row.setContentsMargins(0, 2, 0, 0)
        val_row.setSpacing(5)

        self._value_label = QLabel("--", self)
        self._value_label.setMinimumWidth(0)
        val_font = QFont("Inter", 22)
        val_font.setWeight(QFont.Weight.Bold)
        self._value_label.setFont(val_font)
        val_row.addWidget(self._value_label, 0, Qt.AlignmentFlag.AlignBaseline)

        self._unit_label = QLabel(unit, self)
        unit_font = QFont("Inter", 12)
        unit_font.setWeight(QFont.Weight.Medium)
        self._unit_label.setFont(unit_font)
        val_row.addWidget(self._unit_label, 0, Qt.AlignmentFlag.AlignBaseline)
        val_row.addStretch(1)

        root.addLayout(val_row)

        # Sparkline
        self._sparkline = _SparklineWidget(self)
        root.addWidget(self._sparkline)

        self._apply_theme()

    def _accent_color(self, palette: dict[str, str]) -> str:
        if self._accent_key in palette:
            return palette[self._accent_key]
        if self._accent_key.startswith("#"):
            return self._accent_key
        return palette["accent"]

    def _update_validity_style(self) -> tuple[int, str]:
        p = get_palette(self._theme)
        val_upper = self._value_str.strip().upper()
        if self._valid:
            dot_color = p["success"]
            status_text = self._validity_override or "VALID"
            txt_color = p["success"]
            st_kind = 1
        elif val_upper in ("N/A", "--", ""):
            dot_color = p["text_secondary"]
            status_text = self._validity_override or "N/A"
            txt_color = p["text_secondary"]
            st_kind = 0
        else:
            dot_color = p["error"]
            status_text = self._validity_override or "INVALID"
            txt_color = p["error"]
            st_kind = -1

        self._value_label.setStyleSheet(
            f"color: {p['text_primary'] if self._valid else p['text_secondary']};"
        )
        self._valid_dot.setStyleSheet(
            f"background-color: {dot_color}; border-radius: 4px;"
        )
        self._valid_label.setText(status_text)
        self._valid_label.setStyleSheet(f"color: {txt_color};")
        return (st_kind, status_text)

    def _apply_theme(self) -> None:
        p = get_palette(self._theme)
        accent = self._accent_color(p)

        self._icon_badge.set_appearance(self._icon_name, accent)
        self._title_label.setStyleSheet(f"color: {p['text_primary']};")
        self._subtitle_label.setStyleSheet(f"color: {p['text_secondary']};")
        self._unit_label.setStyleSheet(f"color: {p['text_secondary']};")

        self._last_valid_state = self._update_validity_style()
        self._sparkline.set_data(self._history, accent, p["text_secondary"], self._valid)

    def set_value(
        self,
        value_str: str,
        valid: bool,
        history: list[float] | None = None,
        validity_text: str | None = None,
    ) -> None:
        """Update displayed value, validity indicator, and optional sparkline history."""
        new_text = value_str if value_str else "--"
        self._value_str = new_text
        self._valid = bool(valid)
        self._validity_override = validity_text

        if new_text != self._last_value_text:
            self._last_value_text = new_text
            self._value_label.setText(new_text)

        val_upper = new_text.strip().upper()
        if self._valid:
            st_key = (1, validity_text or "VALID")
        elif val_upper in ("N/A", "--", ""):
            st_key = (0, validity_text or "N/A")
        else:
            st_key = (-1, validity_text or "INVALID")

        if st_key != self._last_valid_state:
            self._last_valid_state = st_key
            self._update_validity_style()

        if history is not None:
            self._history = list(history)
        p = get_palette(self._theme)
        accent = self._accent_color(p)
        self._sparkline.set_data(self._history, accent, p["text_secondary"], self._valid)

    def set_labels(self, title: str, subtitle: str, unit: str | None = None) -> None:
        """Update card title, subtitle, and optionally unit (useful for i18n)."""
        if title != self._title:
            self._title = title
            self._title_label.setText(title)
        if subtitle != self._subtitle:
            self._subtitle = subtitle
            self._subtitle_label.setText(subtitle)
        if unit is not None and unit != self._unit:
            self._unit = unit
            self._unit_label.setText(unit)

    def set_theme(self, theme_name: str) -> None:
        """Switch theme palette and redraw."""
        self._theme = normalize_theme_name(theme_name)
        self._apply_theme()
