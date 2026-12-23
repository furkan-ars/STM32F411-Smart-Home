"""60 FPS QPainter architectural 4-pane window, dynamic sky, and pleated curtain widget."""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from resources.themes.theme_manager import get_palette, normalize_theme_name


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp_color(c1: QColor, c2: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        int(round(_lerp(c1.red(), c2.red(), t))),
        int(round(_lerp(c1.green(), c2.green(), t))),
        int(round(_lerp(c1.blue(), c2.blue(), t))),
        int(round(_lerp(c1.alpha(), c2.alpha(), t))),
    )


class CurtainAnimationWidget(QWidget):
    """Smooth 60 FPS architectural window + pleated curtains + light-reactive sky."""

    _STARS = (
        (0.14, 0.18, 1.3, 0.2),
        (0.26, 0.12, 1.0, 1.4),
        (0.38, 0.26, 1.4, 2.5),
        (0.54, 0.15, 1.1, 0.9),
        (0.68, 0.23, 1.5, 3.1),
        (0.81, 0.14, 1.1, 1.9),
        (0.88, 0.30, 1.2, 4.0),
        (0.20, 0.34, 1.0, 2.1),
        (0.61, 0.36, 1.2, 0.5),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "dark"
        self._preview_target_pct = 50
        self._confirmed_target_pct = 50
        self._ambient_light_pct = 55.0
        self._motion_state = "Target reached"

        # Smooth spring / damped animation states
        self._current_pos = 50.0
        self._pos_vel = 0.0
        self._smooth_light = 55.0
        self._cloud_phase = 0.2
        self._twinkle_phase = 0.0
        self._idle_accum = 0.0
        self._last_tick = time.monotonic()

        self.setMinimumSize(210, 155)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._pill_font = QFont("Inter", 9)
        self._pill_font.setWeight(QFont.Weight.DemiBold)

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS continuous smooth rendering
        self._timer.timeout.connect(self._on_tick)

    def showEvent(self, event) -> None:  # noqa: N802
        self._last_tick = time.monotonic()
        if not self._timer.isActive():
            self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(340, 195)

    def set_target_position(self, pos_pct: int) -> None:
        """Set immediate animation preview target (0=closed, 100=open)."""
        next_val = max(0, min(100, int(pos_pct)))
        if next_val == self._preview_target_pct:
            return
        self._preview_target_pct = next_val
        self.update()

    def set_confirmed_position(self, pos_pct: int) -> None:
        """Set device-confirmed curtain position (0..100)."""
        next_val = max(0, min(100, int(pos_pct)))
        if next_val == self._confirmed_target_pct:
            return
        self._confirmed_target_pct = next_val
        self.update()

    def set_ambient_light(self, light_pct: float) -> None:
        """Update ambient light percentage (0..100) driving sky, sun/moon, and hills."""
        next_val = max(0.0, min(100.0, float(light_pct)))
        if abs(next_val - self._ambient_light_pct) < 0.05:
            return
        self._ambient_light_pct = next_val
        self.update()

    def set_motion_state(self, state: str) -> None:
        next_state = state or ""
        if next_state == self._motion_state:
            return
        self._motion_state = next_state
        self.update()

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm == self._theme:
            return
        self._theme = norm
        self.update()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now

        # Critically damped spring toward preview_target_pct
        target = float(self._preview_target_pct)
        omega = 12.0
        diff = target - self._current_pos
        if abs(diff) > 0.03 or abs(self._pos_vel) > 0.05:
            accel = (omega * omega) * diff - 2.0 * omega * self._pos_vel
            self._pos_vel += accel * dt
            self._current_pos = max(0.0, min(100.0, self._current_pos + self._pos_vel * dt))
            curtain_moving = True
        else:
            self._current_pos = target
            self._pos_vel = 0.0
            curtain_moving = False

        # Smooth ambient light transition
        light_diff = self._ambient_light_pct - self._smooth_light
        if abs(light_diff) > 0.05:
            self._smooth_light += light_diff * (1.0 - math.exp(-dt * 6.5))
            light_moving = True
        else:
            self._smooth_light = self._ambient_light_pct
            light_moving = False

        # Gentle cloud drift during day or star twinkle at night at steady 60 FPS
        self._cloud_phase = (self._cloud_phase + dt * 0.032) % 1.0
        self._twinkle_phase += dt * 2.4

        if curtain_moving or light_moving or self._smooth_light >= 30.0 or self._smooth_light <= 28.0:
            self.update()

    def _sky_colors(self, light: float) -> tuple[QColor, QColor]:
        # Night (<25) -> Dusk/Dawn (25..35) -> Bright Day (>35)
        night_top = QColor("#0B132B")
        night_bot = QColor("#1E293B")
        dusk_top = QColor("#3B2F63")
        dusk_bot = QColor("#E78A68")
        day_top = QColor("#2EA3E8")
        day_bot = QColor("#CBEBFA")

        if light <= 20.0:
            return night_top, night_bot
        if light <= 35.0:
            t = (light - 20.0) / 15.0
            return _lerp_color(night_top, dusk_top, t), _lerp_color(night_bot, dusk_bot, t)
        if light <= 55.0:
            t = (light - 35.0) / 20.0
            return _lerp_color(dusk_top, day_top, t), _lerp_color(dusk_bot, day_bot, t)
        return day_top, day_bot

    def _draw_sky_and_hills(self, painter: QPainter, glass_rect: QRectF) -> None:
        light = self._smooth_light
        painter.save()
        clip_path = QPainterPath()
        clip_path.addRoundedRect(glass_rect, 4.0, 4.0)
        painter.setClipPath(clip_path)

        # Sky gradient
        top_c, bot_c = self._sky_colors(light)
        sky_grad = QLinearGradient(glass_rect.left(), glass_rect.top(), glass_rect.left(), glass_rect.bottom())
        sky_grad.setColorAt(0.0, top_c)
        sky_grad.setColorAt(1.0, bot_c)
        painter.fillRect(glass_rect, sky_grad)

        gx = glass_rect.left()
        gy = glass_rect.top()
        gw = glass_rect.width()
        gh = glass_rect.height()

        # Stars & Crescent Moon when dark (< 30%)
        if light < 30.0:
            night_alpha = max(0.0, min(1.0, (30.0 - light) / 15.0))
            for sx, sy, sr, phase_off in self._STARS:
                twinkle = 0.55 + 0.45 * math.sin(self._twinkle_phase + phase_off)
                star_c = QColor(248, 250, 252, int(230 * night_alpha * twinkle))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(star_c)
                painter.drawEllipse(QPointF(gx + sx * gw, gy + sy * gh), sr, sr)

            # Crescent moon
            moon_x = gx + gw * 0.74
            moon_y = gy + gh * 0.24
            moon_r = max(7.0, min(13.0, gh * 0.095))
            moon_path = QPainterPath()
            moon_path.addEllipse(QPointF(moon_x, moon_y), moon_r, moon_r)
            cutout = QPainterPath()
            cutout.addEllipse(QPointF(moon_x + moon_r * 0.44, moon_y - moon_r * 0.22), moon_r * 0.88, moon_r * 0.88)
            crescent = moon_path.subtracted(cutout)
            moon_c = QColor(254, 249, 195, int(245 * night_alpha))
            painter.setBrush(moon_c)
            painter.drawPath(crescent)

        # Warm Sun & Drifting Cloud when bright (> 25%)
        if light > 25.0:
            day_alpha = max(0.0, min(1.0, (light - 25.0) / 22.0))
            sun_x = gx + gw * 0.75
            sun_y = gy + gh * _lerp(0.55, 0.22, min(1.0, (light - 25.0) / 55.0))
            sun_r = max(8.0, min(15.0, gh * 0.11))

            # Soft corona
            corona = QColor(253, 224, 71, int(55 * day_alpha))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(corona)
            painter.drawEllipse(QPointF(sun_x, sun_y), sun_r * 1.55, sun_r * 1.55)

            sun_c = QColor(250, 204, 21, int(245 * day_alpha))
            painter.setBrush(sun_c)
            painter.drawEllipse(QPointF(sun_x, sun_y), sun_r, sun_r)

            # Drifting cloud
            cloud_span = gw + 90.0
            cloud_cx = gx - 45.0 + self._cloud_phase * cloud_span
            cloud_cy = gy + gh * 0.30
            cloud_c = QColor(255, 255, 255, int(205 * day_alpha))
            painter.setBrush(cloud_c)
            painter.drawRoundedRect(QRectF(cloud_cx - 22.0, cloud_cy - 5.0, 44.0, 14.0), 7.0, 7.0)
            painter.drawEllipse(QPointF(cloud_cx - 7.0, cloud_cy - 5.0), 10.0, 9.0)
            painter.drawEllipse(QPointF(cloud_cx + 7.0, cloud_cy - 3.0), 8.5, 8.0)

        # Layered distant hills
        day_blend = max(0.0, min(1.0, (light - 15.0) / 45.0))
        far_hill_c = _lerp_color(QColor("#1E293B"), QColor("#64958F"), day_blend)
        near_hill_c = _lerp_color(QColor("#14212B"), QColor("#3E7B67"), day_blend)

        far_hill = QPainterPath()
        far_hill.moveTo(gx, gy + gh)
        far_hill.lineTo(gx, gy + gh * 0.70)
        far_hill.quadTo(gx + gw * 0.28, gy + gh * 0.56, gx + gw * 0.56, gy + gh * 0.68)
        far_hill.quadTo(gx + gw * 0.82, gy + gh * 0.78, gx + gw, gy + gh * 0.62)
        far_hill.lineTo(gx + gw, gy + gh)
        far_hill.closeSubpath()
        painter.setBrush(far_hill_c)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(far_hill)

        near_hill = QPainterPath()
        near_hill.moveTo(gx, gy + gh)
        near_hill.lineTo(gx, gy + gh * 0.80)
        near_hill.quadTo(gx + gw * 0.25, gy + gh * 0.71, gx + gw * 0.50, gy + gh * 0.81)
        near_hill.quadTo(gx + gw * 0.78, gy + gh * 0.90, gx + gw, gy + gh * 0.75)
        near_hill.lineTo(gx + gw, gy + gh)
        near_hill.closeSubpath()
        painter.setBrush(near_hill_c)
        painter.drawPath(near_hill)

        painter.restore()

    def _draw_pleated_curtain(
        self,
        painter: QPainter,
        rect: QRectF,
        is_left: bool,
        is_dark: bool,
    ) -> None:
        if rect.width() < 2.0 or rect.height() < 6.0:
            return

        base_c = QColor("#64748B") if is_dark else QColor("#CBD5E1")
        shade_c = QColor("#475569") if is_dark else QColor("#94A3B8")
        high_c = QColor("#94A3B8") if is_dark else QColor("#E2E8F0")
        edge_c = QColor("#334155") if is_dark else QColor("#64748B")

        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 3.0, 3.0)
        painter.setClipPath(clip)

        painter.fillRect(rect, base_c)

        # Draw vertical fabric pleats
        pleat_count = 4
        pw = rect.width() / float(pleat_count)
        for i in range(pleat_count):
            px = rect.left() + i * pw
            p_rect = QRectF(px, rect.top(), pw, rect.height())
            grad = QLinearGradient(px, rect.top(), px + pw, rect.top())
            if is_left:
                grad.setColorAt(0.0, shade_c)
                grad.setColorAt(0.45, high_c)
                grad.setColorAt(1.0, shade_c)
            else:
                grad.setColorAt(0.0, shade_c)
                grad.setColorAt(0.55, high_c)
                grad.setColorAt(1.0, shade_c)
            painter.fillRect(p_rect, grad)

        # Soft bottom hem line
        painter.setPen(QPen(edge_c, 1.0))
        painter.drawLine(QPointF(rect.left(), rect.bottom() - 4.0), QPointF(rect.right(), rect.bottom() - 4.0))
        painter.restore()

        painter.setPen(QPen(edge_c, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 3.0, 3.0)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        palette = get_palette(self._theme)
        is_dark = self._theme == "dark"

        w = float(self.width())
        h = float(self.height())
        if w < 60 or h < 60:
            return

        # Outer layout bounds
        pending = abs(self._preview_target_pct - self._confirmed_target_pct) >= 1
        top_pad = 14.0
        bottom_pad = 28.0 if (pending or self._motion_state) else 16.0

        win_w = min(w - 34.0, max(165.0, w * 0.80))
        win_h = max(92.0, h - top_pad - bottom_pad - 14.0)
        win_x = (w - win_w) / 2.0
        win_y = top_pad + 10.0

        frame_color = QColor("#334155") if is_dark else QColor("#475569")
        frame_inner = QColor("#1E293B") if is_dark else QColor("#64748B")
        sill_color = QColor("#475569") if is_dark else QColor("#94A3B8")

        # Window frame & 4 glass panes
        frame_rect = QRectF(win_x, win_y, win_w, win_h)
        glass_pad = 7.0
        glass_rect = frame_rect.adjusted(glass_pad, glass_pad, -glass_pad, -glass_pad)

        # Frame background
        painter.setPen(QPen(frame_inner, 1.2))
        painter.setBrush(frame_color)
        painter.drawRoundedRect(frame_rect, 6.0, 6.0)

        # Sky + hills inside glass
        self._draw_sky_and_hills(painter, glass_rect)

        # 4-pane window mullions (crossbar)
        mid_x = glass_rect.center().x()
        mid_y = glass_rect.center().y()
        mullion_pen = QPen(frame_color, 4.0)
        painter.setPen(mullion_pen)
        painter.drawLine(QPointF(mid_x, glass_rect.top()), QPointF(mid_x, glass_rect.bottom()))
        painter.drawLine(QPointF(glass_rect.left(), mid_y), QPointF(glass_rect.right(), mid_y))

        # Subtle diagonal sunlight shafts when daylight is bright & curtain is open
        open_ratio = max(0.0, min(1.0, self._current_pos / 100.0))
        if self._smooth_light > 42.0 and open_ratio > 0.15:
            beam_alpha = int(min(32, (self._smooth_light - 42.0) * 0.55 * open_ratio))
            painter.save()
            beam_clip = QPainterPath()
            beam_clip.addRoundedRect(glass_rect, 4.0, 4.0)
            painter.setClipPath(beam_clip)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(254, 240, 138, beam_alpha))
            beam1 = QPainterPath()
            beam1.moveTo(glass_rect.left() + glass_rect.width() * 0.45, glass_rect.top())
            beam1.lineTo(glass_rect.left() + glass_rect.width() * 0.72, glass_rect.top())
            beam1.lineTo(glass_rect.left() + glass_rect.width() * 0.36, glass_rect.bottom())
            beam1.lineTo(glass_rect.left() + glass_rect.width() * 0.12, glass_rect.bottom())
            beam1.closeSubpath()
            painter.drawPath(beam1)
            painter.restore()

        # Subtle glass highlight
        glass_pen = QPen(QColor(255, 255, 255, 36), 1.0)
        painter.setPen(glass_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(glass_rect, 4.0, 4.0)

        # Pleated left and right curtains
        # 0% open => each half covers 50% of opening; 100% open => bunched at 13% on each side
        half_w = (glass_rect.width() + 8.0) / 2.0
        min_bunched_w = max(14.0, half_w * 0.14)
        panel_w = _lerp(half_w, min_bunched_w, open_ratio)
        curtain_top = win_y - 2.0
        curtain_h = win_h + 4.0

        left_rect = QRectF(glass_rect.left() - 4.0, curtain_top, panel_w, curtain_h)
        right_rect = QRectF(glass_rect.right() + 4.0 - panel_w, curtain_top, panel_w, curtain_h)

        # Subtle drop shadow cast onto glass by curtain edges
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 32 if is_dark else 20))
        painter.drawRect(QRectF(left_rect.right(), glass_rect.top(), 4.0, glass_rect.height()))
        painter.drawRect(QRectF(right_rect.left() - 4.0, glass_rect.top(), 4.0, glass_rect.height()))

        self._draw_pleated_curtain(painter, left_rect, is_left=True, is_dark=is_dark)
        self._draw_pleated_curtain(painter, right_rect, is_left=False, is_dark=is_dark)

        # Top curtain rod & finials
        rod_y = win_y - 6.0
        rod_left = win_x - 10.0
        rod_right = win_x + win_w + 10.0
        rod_c = QColor("#94A3B8") if is_dark else QColor("#475569")
        painter.setPen(QPen(rod_c, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(rod_left, rod_y), QPointF(rod_right, rod_y))

        # Rod end caps
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#CBD5E1") if is_dark else QColor("#334155"))
        painter.drawEllipse(QPointF(rod_left, rod_y), 4.2, 4.2)
        painter.drawEllipse(QPointF(rod_right, rod_y), 4.2, 4.2)

        # Curtain rings along rod
        ring_c = QColor("#CBD5E1") if is_dark else QColor("#64748B")
        painter.setPen(QPen(ring_c, 1.3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for panel in (left_rect, right_rect):
            for idx in range(3):
                rx = panel.left() + 5.0 + (panel.width() - 10.0) * (idx / 2.0)
                painter.drawEllipse(QPointF(rx, rod_y + 2.0), 2.1, 2.8)

        # Bottom window sill
        sill_rect = QRectF(win_x - 8.0, win_y + win_h, win_w + 16.0, 8.0)
        painter.setPen(QPen(frame_inner, 1.0))
        painter.setBrush(sill_color)
        painter.drawRoundedRect(sill_rect, 3.0, 3.0)

        # Clean bottom status / pending pill
        pill_y = sill_rect.bottom() + 6.0
        if pending:
            pill_text = f"Target {self._preview_target_pct}% · Syncing ({self._confirmed_target_pct}%)"
            pill_color = QColor(palette["warning"])
        elif self._motion_state:
            pill_text = f"{int(round(self._current_pos))}% · {self._motion_state}"
            pill_color = QColor(palette["accent"])
        else:
            pill_text = f"{int(round(self._current_pos))}%"
            pill_color = QColor(palette["text_secondary"])

        painter.setFont(self._pill_font)
        fm = painter.fontMetrics()
        pill_w = min(w - 16.0, float(fm.horizontalAdvance(pill_text) + 20))
        pill_rect = QRectF((w - pill_w) / 2.0, pill_y, pill_w, 18.0)

        bg = QColor(pill_color)
        bg.setAlpha(30 if pending else 20)
        border = QColor(pill_color)
        border.setAlpha(115 if pending else 75)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(pill_rect, 9.0, 9.0)

        painter.setPen(pill_color if pending else QColor(palette["text_secondary"]))
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, pill_text)
