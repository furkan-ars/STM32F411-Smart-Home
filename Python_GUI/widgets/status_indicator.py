"""Status pills, LED indicators, and ECO badge widgets."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from resources.icons.icon_factory import get_pixmap
from resources.themes.theme_manager import get_palette, normalize_theme_name


class _DotWidget(QWidget):
    """Crisp anti-aliased circular status dot."""

    def __init__(self, diameter: int = 8, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._diameter = diameter
        self._fill = QColor("#94A3B8")
        self._ring = QColor("#94A3B8")
        self._active = False
        self._last_dot_sig: tuple[str, str, bool] | None = None
        self.setFixedSize(diameter + 4, diameter + 4)

    def set_colors(self, fill: str | QColor, ring: str | QColor | None = None, active: bool = False) -> None:
        f_col = QColor(fill)
        r_col = QColor(ring) if ring is not None else QColor(fill)
        a_bool = bool(active)
        sig = (f_col.name(), r_col.name(), a_bool)
        if sig == self._last_dot_sig:
            return
        self._last_dot_sig = sig
        self._fill = f_col
        self._ring = r_col
        self._active = a_bool
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        r = self._diameter / 2.0

        if self._active:
            ring_color = QColor(self._ring)
            ring_color.setAlpha(75)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ring_color)
            painter.drawEllipse(QRectF(cx - r - 1.8, cy - r - 1.8, (r + 1.8) * 2, (r + 1.8) * 2))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._fill)
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))


class StatusPill(QWidget):
    """Compact semantic status pill with subtle tinted fill and border."""

    def __init__(
        self,
        text: str = "",
        tone: str = "neutral",
        show_dot: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._tone = tone
        self._show_dot = show_dot
        self._theme = "dark"

        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(26)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 2, 10, 2)
        layout.setSpacing(6)

        self._dot = _DotWidget(diameter=7, parent=self)
        self._dot.setVisible(show_dot)
        layout.addWidget(self._dot)

        self._label = QLabel(text, self)
        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.DemiBold)
        self._label.setFont(font)
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._label)

        self._apply_colors()

    def _tone_color(self, palette: dict[str, str]) -> QColor:
        tone = (self._tone or "neutral").strip().lower()
        mapping = {
            "success": palette["success"],
            "info": palette["accent"],
            "accent": palette["accent"],
            "warning": palette["warning"],
            "error": palette["error"],
            "heating": palette["heating"],
            "cooling": palette["cooling"],
            "purple": palette["purple"],
            "neutral": palette["text_secondary"],
        }
        return QColor(mapping.get(tone, palette["text_secondary"]))

    def _apply_colors(self) -> None:
        palette = get_palette(self._theme)
        c = self._tone_color(palette)
        is_neutral = (self._tone or "neutral").strip().lower() == "neutral"

        self._dot.set_colors(c, c, active=not is_neutral)
        text_color = palette["text_secondary"] if is_neutral else c.name()
        self._label.setStyleSheet(f"color: {text_color}; background: transparent; border: none;")
        self.update()

    def set_status(self, text: str, tone: str | None = None) -> None:
        """Update pill text and optional semantic tone."""
        next_tone = self._tone if tone is None else tone
        if text == self._text and next_tone == self._tone:
            return
        self._text = text
        self._label.setText(text)
        self._tone = next_tone
        self._apply_colors()
        self.updateGeometry()

    def set_text(self, text: str) -> None:
        self.set_status(text, None)

    def set_tone(self, tone: str) -> None:
        self.set_status(self._text, tone)

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self._apply_colors()

    def paintEvent(self, event) -> None:  # noqa: N802
        palette = get_palette(self._theme)
        c = self._tone_color(palette)
        is_neutral = (self._tone or "neutral").strip().lower() == "neutral"

        bg = QColor(palette["bg_surface"]) if is_neutral else QColor(c)
        if not is_neutral:
            bg.setAlpha(34 if self._theme == "dark" else 28)

        border = QColor(palette["border"]) if is_neutral else QColor(c)
        if not is_neutral:
            border.setAlpha(105 if self._theme == "dark" else 120)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2.0
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, radius, radius)


class _DomeLedCanvas(QWidget):
    """Anti-aliased 3D domed LED with metallic leads and intensity-scaled radial glow."""

    def __init__(self, on_color: str = "#22C55E", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_color = QColor(on_color)
        self._level: float = 0.0
        self._theme = "dark"
        self.setFixedSize(46, 46)

    def set_visual(self, level: float, theme: str, on_color: str | None = None) -> bool:
        clamped = max(0.0, min(1.0, float(level)))
        next_col = QColor(on_color) if on_color else self._on_color
        if (
            abs(clamped - self._level) < 0.005
            and theme == self._theme
            and next_col == self._on_color
        ):
            return False
        self._level = clamped
        self._theme = theme
        self._on_color = next_col
        self.update()
        return True

    @staticmethod
    def _blend(off_c: QColor, on_c: QColor, t: float) -> QColor:
        t = max(0.0, min(1.0, t))
        return QColor(
            int(round(off_c.red() + (on_c.red() - off_c.red()) * t)),
            int(round(off_c.green() + (on_c.green() - off_c.green()) * t)),
            int(round(off_c.blue() + (on_c.blue() - off_c.blue()) * t)),
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx = self.width() * 0.5
        cy = self.height() * 0.45
        r = 10.5
        lvl = self._level

        off_dome = QColor("#36414F" if self._theme == "dark" else "#94A3B8")
        lead_col = QColor("#7B8898" if self._theme == "dark" else "#64748B")
        base_col = QColor("#1F2937" if self._theme == "dark" else "#334155")

        # Concentric glow rings when illuminated
        if lvl > 0.02:
            glow_r = r * (1.85 + 0.35 * lvl)
            grad = QRadialGradient(cx, cy, glow_r)
            c0 = QColor(self._on_color)
            c0.setAlpha(int(125 * lvl))
            c1 = QColor(self._on_color)
            c1.setAlpha(int(36 * lvl))
            c2 = QColor(self._on_color)
            c2.setAlpha(0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawEllipse(QRectF(cx - glow_r, cy - glow_r, glow_r * 2.0, glow_r * 2.0))

        # Two metallic pins beneath LED collar
        painter.setPen(QPen(lead_col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(cx - 4), int(cy + r + 2), int(cx - 4), int(self.height() - 3))
        painter.drawLine(int(cx + 4), int(cy + r + 2), int(cx + 4), int(self.height() - 3))

        # LED base collar
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base_col)
        painter.drawRoundedRect(QRectF(cx - r - 1.5, cy + r - 3.0, (r + 1.5) * 2.0, 5.2), 2.2, 2.2)

        # 3D glossy dome
        dome_color = self._blend(off_dome, self._on_color, lvl)
        border_color = self._blend(QColor("#111827"), self._on_color.lighter(125), lvl)
        dome_path = QPainterPath()
        dome_path.moveTo(cx - r, cy + r - 2.0)
        dome_path.lineTo(cx - r, cy - 1.0)
        dome_path.arcTo(QRectF(cx - r, cy - r - 1.0, r * 2.0, r * 2.0), 180, -180)
        dome_path.lineTo(cx + r, cy + r - 2.0)
        dome_path.closeSubpath()

        dome_grad = QRadialGradient(cx - r * 0.3, cy - r * 0.35, r * 1.45)
        dome_grad.setColorAt(0.0, dome_color.lighter(135 if lvl > 0.1 else 118))
        dome_grad.setColorAt(0.65, dome_color)
        dome_grad.setColorAt(1.0, dome_color.darker(135))
        painter.setBrush(dome_grad)
        painter.setPen(QPen(border_color, 1.0))
        painter.drawPath(dome_path)

        # Specular highlight curve on upper-left of dome
        hi = QColor(255, 255, 255, int(115 + 95 * lvl))
        painter.setPen(QPen(hi, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(cx - r * 0.65, cy - r * 0.85, r * 1.2, r * 1.2), 115 * 16, 48 * 16)


class HardwareLedWidget(QWidget):
    """3D Glowing hardware LED with pin title and dynamic status label (PB14, PB15, PA8)."""

    def __init__(
        self,
        title: str,
        on_color: str = "#22C55E",
        initial_status: str = "—",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._on_color = on_color
        self._status_text = initial_status
        self._level: float = 0.0
        self._active: bool = False
        self._theme = "dark"
        self._last_sig: tuple[float, str, bool, str] | None = None

        self.setMinimumHeight(50)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(10)

        self._canvas = _DomeLedCanvas(on_color=on_color, parent=self)
        layout.addWidget(self._canvas, 0)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self._title_lbl = QLabel(title, self)
        t_font = QFont("Inter", 12)
        t_font.setWeight(QFont.Weight.Bold)
        self._title_lbl.setFont(t_font)

        self._status_lbl = QLabel(initial_status, self)
        s_font = QFont("Inter", 11)
        s_font.setWeight(QFont.Weight.DemiBold)
        self._status_lbl.setFont(s_font)

        text_col.addWidget(self._title_lbl)
        text_col.addWidget(self._status_lbl)
        layout.addLayout(text_col, 1)

        self._apply_colors()

    def _apply_colors(self) -> None:
        p = get_palette(self._theme)
        self._title_lbl.setStyleSheet(f"color: {p['text_primary']}; background: transparent; border: none;")
        status_col = self._on_color if self._active else p["text_secondary"]
        self._status_lbl.setStyleSheet(f"color: {status_col}; background: transparent; border: none;")

    def set_title(self, title: str) -> None:
        if title != self._title:
            self._title = title
            self._title_lbl.setText(title)

    def set_state(self, level: float, status_text: str, active: bool | None = None) -> None:
        lvl = max(0.0, min(1.0, float(level)))
        is_act = (lvl > 0.02) if active is None else bool(active)
        sig = (round(lvl, 3), status_text, is_act, self._theme)
        if sig == self._last_sig:
            return
        self._last_sig = sig
        self._level = lvl
        self._active = is_act
        if status_text != self._status_text:
            self._status_text = status_text
            self._status_lbl.setText(status_text)
        self._canvas.set_visual(lvl, self._theme, self._on_color)
        self._apply_colors()

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm != self._theme:
            self._theme = norm
            self._last_sig = None
            self._canvas.set_visual(self._level, self._theme, self._on_color)
            self._apply_colors()


class LedIndicator(QWidget):
    """Hardware-style indicator dot with clean active ring and descriptive label."""

    def __init__(
        self,
        label: str = "",
        on_color: str = "#22C55E",
        active: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_color = on_color
        self._active = active
        self._theme = "dark"

        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(22)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 1, 4, 1)
        layout.setSpacing(6)

        self._dot = _DotWidget(diameter=9, parent=self)
        layout.addWidget(self._dot)

        self._label = QLabel(label, self)
        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.Medium)
        self._label.setFont(font)
        layout.addWidget(self._label)

        self._refresh()

    def _refresh(self) -> None:
        palette = get_palette(self._theme)
        off_color = "#3B434F" if self._theme == "dark" else "#CBD5E1"
        if self._active:
            self._dot.set_colors(self._on_color, self._on_color, active=True)
            fg = palette["text_primary"]
        else:
            self._dot.set_colors(off_color, off_color, active=False)
            fg = palette["text_secondary"]
        self._label.setStyleSheet(f"color: {fg}; background: transparent; border: none;")

    def set_active(self, active: bool) -> None:
        next_active = bool(active)
        if next_active == self._active:
            return
        self._active = next_active
        self._refresh()

    def is_active(self) -> bool:
        return self._active

    def set_label(self, label: str) -> None:
        if self._label.text() == label:
            return
        self._label.setText(label)
        self.updateGeometry()

    def set_on_color(self, color: str) -> None:
        if color == self._on_color:
            return
        self._on_color = color
        self._refresh()

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self._refresh()


class EcoBadge(QWidget):
    """ECO badge with custom vector leaf icon and active/standby styling."""

    def __init__(self, active: bool = True, text: str = "ECO", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active = active
        self._text = text
        self._theme = "dark"

        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(26)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 2, 10, 2)
        layout.setSpacing(5)

        self._icon_label = QLabel(self)
        self._icon_label.setFixedSize(14, 14)
        layout.addWidget(self._icon_label)

        self._text_label = QLabel(text, self)
        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.Bold)
        self._text_label.setFont(font)
        layout.addWidget(self._text_label)

        self._refresh()

    def _refresh(self) -> None:
        palette = get_palette(self._theme)
        color = palette["success"] if self._active else palette["text_secondary"]
        self._icon_label.setPixmap(get_pixmap("leaf", color=color, size=14))
        self._text_label.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        self.update()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self._refresh()

    def set_text(self, text: str) -> None:
        self._text = text
        self._text_label.setText(text)
        self.updateGeometry()

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self._refresh()

    def sizeHint(self) -> QSize:  # noqa: N802
        return super().sizeHint()

    def paintEvent(self, event) -> None:  # noqa: N802
        palette = get_palette(self._theme)
        if self._active:
            c = QColor(palette["success"])
            bg = QColor(c)
            bg.setAlpha(36 if self._theme == "dark" else 30)
            border = QColor(c)
            border.setAlpha(120)
        else:
            bg = QColor(palette["bg_surface"])
            border = QColor(palette["border"])

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2.0
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, radius, radius)


class _DomeLedCanvas(QWidget):
    """Anti-aliased 3D domed LED with metallic leads and intensity-scaled radial glow."""

    def __init__(self, on_color: str = "#22C55E", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_color = QColor(on_color)
        self._level: float = 0.0
        self._theme = "dark"
        self.setFixedSize(46, 46)

    def set_visual(self, level: float, theme: str, on_color: str | None = None) -> bool:
        clamped = max(0.0, min(1.0, float(level)))
        next_col = QColor(on_color) if on_color else self._on_color
        if (
            abs(clamped - self._level) < 0.005
            and theme == self._theme
            and next_col == self._on_color
        ):
            return False
        self._level = clamped
        self._theme = theme
        self._on_color = next_col
        self.update()
        return True

    @staticmethod
    def _blend(off_c: QColor, on_c: QColor, t: float) -> QColor:
        t = max(0.0, min(1.0, t))
        return QColor(
            int(round(off_c.red() + (on_c.red() - off_c.red()) * t)),
            int(round(off_c.green() + (on_c.green() - off_c.green()) * t)),
            int(round(off_c.blue() + (on_c.blue() - off_c.blue()) * t)),
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx = self.width() * 0.5
        cy = self.height() * 0.45
        r = 10.5
        lvl = self._level

        off_dome = QColor("#36414F" if self._theme == "dark" else "#94A3B8")
        lead_col = QColor("#7B8898" if self._theme == "dark" else "#64748B")
        base_col = QColor("#1F2937" if self._theme == "dark" else "#334155")

        # Concentric glow rings when illuminated
        if lvl > 0.02:
            glow_r = r * (1.85 + 0.35 * lvl)
            grad = QRadialGradient(cx, cy, glow_r)
            c0 = QColor(self._on_color)
            c0.setAlpha(int(125 * lvl))
            c1 = QColor(self._on_color)
            c1.setAlpha(int(36 * lvl))
            c2 = QColor(self._on_color)
            c2.setAlpha(0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.55, c1)
            grad.setColorAt(1.0, c2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawEllipse(QRectF(cx - glow_r, cy - glow_r, glow_r * 2.0, glow_r * 2.0))

        # Two metallic pins beneath LED collar
        painter.setPen(QPen(lead_col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(int(cx - 4), int(cy + r + 2), int(cx - 4), int(self.height() - 3))
        painter.drawLine(int(cx + 4), int(cy + r + 2), int(cx + 4), int(self.height() - 3))

        # LED base collar
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base_col)
        painter.drawRoundedRect(QRectF(cx - r - 1.5, cy + r - 3.0, (r + 1.5) * 2.0, 5.2), 2.2, 2.2)

        # 3D glossy dome
        dome_color = self._blend(off_dome, self._on_color, lvl)
        border_color = self._blend(QColor("#111827"), self._on_color.lighter(125), lvl)
        dome_path = QPainterPath()
        dome_path.moveTo(cx - r, cy + r - 2.0)
        dome_path.lineTo(cx - r, cy - 1.0)
        dome_path.arcTo(QRectF(cx - r, cy - r - 1.0, r * 2.0, r * 2.0), 180, -180)
        dome_path.lineTo(cx + r, cy + r - 2.0)
        dome_path.closeSubpath()

        dome_grad = QRadialGradient(cx - r * 0.3, cy - r * 0.35, r * 1.45)
        dome_grad.setColorAt(0.0, dome_color.lighter(135 if lvl > 0.1 else 118))
        dome_grad.setColorAt(0.65, dome_color)
        dome_grad.setColorAt(1.0, dome_color.darker(135))
        painter.setBrush(dome_grad)
        painter.setPen(QPen(border_color, 1.0))
        painter.drawPath(dome_path)

        # Specular highlight curve on upper-left of dome
        hi = QColor(255, 255, 255, int(115 + 95 * lvl))
        painter.setPen(QPen(hi, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(cx - r * 0.65, cy - r * 0.85, r * 1.2, r * 1.2), 115 * 16, 48 * 16)


class HardwareLedWidget(QWidget):
    """3D Glowing hardware LED with pin title and dynamic status label (PB14, PB15, PA8)."""

    def __init__(
        self,
        title: str,
        on_color: str = "#22C55E",
        initial_status: str = "—",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._on_color = on_color
        self._status_text = initial_status
        self._level: float = 0.0
        self._active: bool = False
        self._theme = "dark"
        self._last_sig: tuple[float, str, bool, str] | None = None

        self.setMinimumHeight(50)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(10)

        self._canvas = _DomeLedCanvas(on_color=on_color, parent=self)
        layout.addWidget(self._canvas, 0)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self._title_lbl = QLabel(title, self)
        t_font = QFont("Inter", 12)
        t_font.setWeight(QFont.Weight.Bold)
        self._title_lbl.setFont(t_font)

        self._status_lbl = QLabel(initial_status, self)
        s_font = QFont("Inter", 11)
        s_font.setWeight(QFont.Weight.DemiBold)
        self._status_lbl.setFont(s_font)

        text_col.addWidget(self._title_lbl)
        text_col.addWidget(self._status_lbl)
        layout.addLayout(text_col, 1)

        self._apply_colors()

    def _apply_colors(self) -> None:
        p = get_palette(self._theme)
        self._title_lbl.setStyleSheet(f"color: {p['text_primary']}; background: transparent; border: none;")
        status_col = self._on_color if self._active else p["text_secondary"]
        self._status_lbl.setStyleSheet(f"color: {status_col}; background: transparent; border: none;")

    def set_title(self, title: str) -> None:
        if title != self._title:
            self._title = title
            self._title_lbl.setText(title)

    def set_state(self, level: float, status_text: str, active: bool | None = None) -> None:
        lvl = max(0.0, min(1.0, float(level)))
        is_act = (lvl > 0.02) if active is None else bool(active)
        sig = (round(lvl, 3), status_text, is_act, self._theme)
        if sig == self._last_sig:
            return
        self._last_sig = sig
        self._level = lvl
        self._active = is_act
        if status_text != self._status_text:
            self._status_text = status_text
            self._status_lbl.setText(status_text)
        self._canvas.set_visual(lvl, self._theme, self._on_color)
        self._apply_colors()

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm != self._theme:
            self._theme = norm
            self._last_sig = None
            self._canvas.set_visual(self._level, self._theme, self._on_color)
            self._apply_colors()
