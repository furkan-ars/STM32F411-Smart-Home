"""Custom jitter-free slider, animated toggle switch, and segmented pill control."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QSlider, QWidget

from resources.themes.theme_manager import get_palette, normalize_theme_name


class ModernSlider(QSlider):
    """Anti-aliased custom-painted horizontal slider with zero layout jitter."""

    def __init__(
        self,
        minimum: int = 0,
        maximum: int = 100,
        value: int = 0,
        accent_color: str = "#14B8A6",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._accent_color = QColor(accent_color)
        self._theme = "dark"
        self._hovered = False
        self._dragging = False

        self.setRange(minimum, maximum)
        self.setValue(value)
        self.setFixedHeight(28)
        self.setMinimumWidth(80)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_accent_color(self, color: str) -> None:
        self._accent_color = QColor(color)
        self.update()

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self.update()

    def _margin(self) -> float:
        return 12.0

    def _pos_to_value(self, x: float) -> int:
        m = self._margin()
        usable = max(1.0, float(self.width()) - 2.0 * m)
        ratio = max(0.0, min(1.0, (x - m) / usable))
        span = self.maximum() - self.minimum()
        return int(round(self.minimum() + ratio * span))

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self.isEnabled():
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setSliderDown(True)
            self.sliderPressed.emit()
            new_val = self._pos_to_value(event.position().x())
            if new_val != self.value():
                self.setValue(new_val)
            self.sliderMoved.emit(new_val)
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging and self.isEnabled():
            new_val = self._pos_to_value(event.position().x())
            if new_val != self.value():
                self.setValue(new_val)
            self.sliderMoved.emit(new_val)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setSliderDown(False)
            self.sliderReleased.emit()
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        palette = get_palette(self._theme)
        m = self._margin()
        w = float(self.width())
        cy = float(self.height()) / 2.0
        usable = max(1.0, w - 2.0 * m)

        span = max(1, self.maximum() - self.minimum())
        ratio = max(0.0, min(1.0, (self.value() - self.minimum()) / float(span)))
        knob_x = m + ratio * usable

        track_h = 6.0
        track_rect = QRectF(m, cy - track_h / 2.0, usable, track_h)

        # Unfilled track
        track_bg = QColor(palette["bg_surface"] if self._theme == "dark" else "#DCE3EA")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_bg)
        painter.drawRoundedRect(track_rect, track_h / 2.0, track_h / 2.0)

        # Active track
        active_color = QColor(self._accent_color)
        if not self.isEnabled():
            active_color = QColor(palette["text_secondary"])
            active_color.setAlpha(120)

        fill_w = max(0.0, knob_x - m)
        if fill_w > 0.5:
            fill_rect = QRectF(m, cy - track_h / 2.0, fill_w, track_h)
            painter.setBrush(active_color)
            painter.drawRoundedRect(fill_rect, track_h / 2.0, track_h / 2.0)

        # Hover / drag subtle halo (drawn inside fixed widget bounds -> zero jitter)
        if (self._hovered or self._dragging) and self.isEnabled():
            halo = QColor(active_color)
            halo.setAlpha(46 if self._dragging else 30)
            painter.setBrush(halo)
            painter.drawEllipse(QPointF(knob_x, cy), 11.5, 11.5)

        # Handle knob
        knob_r = 7.5
        knob_center = QPointF(knob_x, cy)
        knob_fill = QColor("#FFFFFF") if self.isEnabled() else QColor(palette["bg_hover"])
        painter.setBrush(knob_fill)
        painter.setPen(QPen(active_color, 2.3))
        painter.drawEllipse(knob_center, knob_r, knob_r)


class ToggleSwitch(QAbstractButton):
    """Animated QPropertyAnimation pill toggle switch."""

    def __init__(
        self,
        checked: bool = False,
        accent_color: str = "#14B8A6",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self._accent_color = QColor(accent_color)
        self._theme = "dark"
        self._knob_pos = 1.0 if checked else 0.0

        self.setFixedSize(46, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QPropertyAnimation(self, b"knob_pos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        super().setChecked(bool(checked))
        self.toggled.connect(self._start_anim)

    def get_knob_pos(self) -> float:
        return self._knob_pos

    def set_knob_pos(self, pos: float) -> None:
        self._knob_pos = float(pos)
        self.update()

    knob_pos = Property(float, get_knob_pos, set_knob_pos)

    def _start_anim(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool) -> None:  # noqa: N802
        was_checked = self.isChecked()
        super().setChecked(bool(checked))
        if was_checked == bool(checked):
            self._knob_pos = 1.0 if checked else 0.0
            self.update()

    def set_accent_color(self, color: str) -> None:
        self._accent_color = QColor(color)
        self.update()

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(46, 24)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        palette = get_palette(self._theme)
        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = rect.height() / 2.0

        off_track = QColor("#30363F" if self._theme == "dark" else "#CBD5E1")
        on_track = QColor(self._accent_color)

        t = max(0.0, min(1.0, self._knob_pos))
        bg = QColor(
            int(round(off_track.red() + (on_track.red() - off_track.red()) * t)),
            int(round(off_track.green() + (on_track.green() - off_track.green()) * t)),
            int(round(off_track.blue() + (on_track.blue() - off_track.blue()) * t)),
        )
        if not self.isEnabled():
            bg.setAlpha(110)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

        pad = 3.0
        knob_d = h - 2.0 * pad
        x_min = pad
        x_max = w - pad - knob_d
        knob_x = x_min + (x_max - x_min) * t

        knob_color = QColor("#FFFFFF") if self.isEnabled() else QColor("#E2E8F0")
        painter.setBrush(knob_color)
        painter.drawEllipse(QRectF(knob_x, pad, knob_d, knob_d))


class SegmentedControl(QWidget):
    """Pill segmented toggle control emitting selection_changed(str)."""

    selection_changed = Signal(str)

    def __init__(
        self,
        options: list[tuple[str, str]],
        selected_key: str | None = None,
        accent_color: str = "#14B8A6",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._options: list[tuple[str, str]] = list(options)
        self._theme = "dark"
        self._accent_color = QColor(accent_color)
        self._hovered_idx = -1

        if selected_key is not None and any(k == selected_key for k, _ in self._options):
            self._selected_idx = next(i for i, (k, _) in enumerate(self._options) if k == selected_key)
        else:
            self._selected_idx = 0 if self._options else -1

        self._anim_idx = float(max(0, self._selected_idx))
        self._anim = QPropertyAnimation(self, b"anim_idx", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.setFixedHeight(32)
        self.setMinimumWidth(0)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def get_anim_idx(self) -> float:
        return self._anim_idx

    def set_anim_idx(self, idx: float) -> None:
        self._anim_idx = float(idx)
        self.update()

    anim_idx = Property(float, get_anim_idx, set_anim_idx)

    def sizeHint(self) -> QSize:  # noqa: N802
        if not self._options:
            return QSize(120, 32)
        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        max_w = max(fm.horizontalAdvance(label) for _, label in self._options) + 22
        return QSize(max(110, max_w * len(self._options) + 8), 32)

    def selected(self) -> str:
        if 0 <= self._selected_idx < len(self._options):
            return self._options[self._selected_idx][0]
        return ""

    def set_selected(self, key: str, emit: bool = False) -> None:
        for i, (k, _) in enumerate(self._options):
            if k == key:
                changed = i != self._selected_idx
                self._selected_idx = i
                self._anim.stop()
                self._anim.setStartValue(self._anim_idx)
                self._anim.setEndValue(float(i))
                self._anim.start()
                if emit and changed:
                    self.selection_changed.emit(key)
                self.update()
                return

    def set_options(self, options: list[tuple[str, str]]) -> None:
        current = self.selected()
        self._options = list(options)
        if not self._options:
            self._selected_idx = -1
        elif any(k == current for k, _ in self._options):
            self._selected_idx = next(i for i, (k, _) in enumerate(self._options) if k == current)
        else:
            self._selected_idx = 0
        self._anim_idx = float(max(0, self._selected_idx))
        self.updateGeometry()
        self.update()

    def set_labels(self, labels_by_key: dict[str, str]) -> None:
        changed = False
        new_opts: list[tuple[str, str]] = []
        for k, lbl in self._options:
            nl = labels_by_key.get(k, lbl)
            if nl != lbl:
                changed = True
            new_opts.append((k, nl))
        if changed:
            self._options = new_opts
            self.updateGeometry()
            self.update()

    def set_accent_color(self, color: str) -> None:
        self._accent_color = QColor(color)
        self.update()

    def set_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        self.update()

    def _index_at(self, x: float) -> int:
        n = len(self._options)
        if n <= 0 or self.width() <= 0:
            return -1
        seg_w = float(self.width()) / float(n)
        idx = int(x // seg_w)
        return max(0, min(n - 1, idx))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = self._index_at(event.position().x())
        if idx != self._hovered_idx:
            self._hovered_idx = idx
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered_idx = -1
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self.isEnabled() or not self._options:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self._index_at(event.position().x())
            if 0 <= idx < len(self._options):
                key = self._options[idx][0]
                if idx != self._selected_idx:
                    self.set_selected(key, emit=True)
                event.accept()
                return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        palette = get_palette(self._theme)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)

        painter.setBrush(QColor(palette["bg_surface"]))
        painter.setPen(QPen(QColor(palette["border"]), 1.0))
        painter.drawRoundedRect(rect, 10.0, 10.0)

        n = len(self._options)
        if n == 0:
            return

        pad = 3.0
        inner_w = max(1.0, float(self.width()) - 2.0 * pad)
        seg_w = inner_w / float(n)
        inner_h = max(1.0, float(self.height()) - 2.0 * pad)

        # Hover tint on unselected item
        if self._hovered_idx >= 0 and self._hovered_idx != self._selected_idx and self.isEnabled():
            hx = pad + self._hovered_idx * seg_w
            h_rect = QRectF(hx, pad, seg_w, inner_h)
            hover_c = QColor(palette["bg_hover"])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(hover_c)
            painter.drawRoundedRect(h_rect, 7.5, 7.5)

        # Animated active pill
        if self._selected_idx >= 0:
            px = pad + self._anim_idx * seg_w
            pill_rect = QRectF(px, pad, seg_w, inner_h)
            pill_color = QColor(self._accent_color)
            if not self.isEnabled():
                pill_color = QColor(palette["text_secondary"])
                pill_color.setAlpha(120)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(pill_color)
            painter.drawRoundedRect(pill_rect, 7.5, 7.5)

        # Labels
        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)

        for i, (_, label) in enumerate(self._options):
            sx = pad + i * seg_w
            text_rect = QRectF(sx, pad, seg_w, inner_h)
            if i == self._selected_idx:
                fg = QColor("#FFFFFF")
            elif not self.isEnabled():
                fg = QColor(palette["text_secondary"])
                fg.setAlpha(120)
            else:
                fg = QColor(palette["text_secondary"])
            painter.setPen(fg)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, label)
