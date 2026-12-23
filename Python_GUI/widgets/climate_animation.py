"""60 FPS QPainter indoor split AC unit & sinusoidal airflow visualization."""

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


class ClimateAnimationWidget(QWidget):
    """Smooth 60 FPS indoor split AC unit with animated louver and sinusoidal airflow."""

    STATE_OFF = 0
    STATE_HEATING = 1
    STATE_COOLING = 2

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "dark"
        self._hvac_state = self.STATE_OFF
        self._target_temp_c = 24.0
        self._pwm_duty = 0
        self._estop = False
        self._disclaimer = ""

        # Smooth animation state
        self._louver_open = 0.0        # 0.0 closed .. 1.0 open
        self._flow_intensity = 0.0     # 0.0 hidden .. 1.0 full duty
        self._heat_cool_blend = 1.0    # 0.0 heating (orange) .. 1.0 cooling (blue)
        self._flow_phase = 0.0
        self._dash_offset = 0.0
        self._last_tick = time.monotonic()

        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # Pre-cached fonts for zero-allocation 60 FPS paintEvent
        self._brand_font = QFont("Inter", 8)
        self._brand_font.setWeight(QFont.Weight.Bold)
        self._brand_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.9)
        self._sub_font = QFont("Inter", 8)
        self._sub_font.setWeight(QFont.Weight.DemiBold)
        self._temp_font = QFont("Inter", 15)
        self._temp_font.setWeight(QFont.Weight.Bold)
        self._disc_font = QFont("Inter", 8)

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS when visible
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
        return QSize(340, 185)

    def set_state(
        self,
        hvac_state: int,
        target_temp_c: float,
        pwm_duty: int,
        estop: bool = False,
    ) -> None:
        """Update HVAC operating state, target temperature, PWM duty (0..100), and E-Stop."""
        next_state = int(hvac_state)
        next_temp = float(target_temp_c)
        next_duty = max(0, min(100, int(pwm_duty)))
        next_estop = bool(estop)
        if (
            next_state == self._hvac_state
            and abs(next_temp - self._target_temp_c) < 1e-4
            and next_duty == self._pwm_duty
            and next_estop == self._estop
        ):
            return
        self._hvac_state = next_state
        self._target_temp_c = next_temp
        self._pwm_duty = next_duty
        self._estop = next_estop
        if self.isVisible() and not self._timer.isActive():
            self._last_tick = time.monotonic()
            self._timer.start()
        self.update()

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm == self._theme:
            return
        self._theme = norm
        self.update()

    def set_disclaimer(self, text: str) -> None:
        next_disc = text or ""
        if next_disc == self._disclaimer:
            return
        self._disclaimer = next_disc
        self.update()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self._last_tick))
        self._last_tick = now

        active = (not self._estop) and (self._hvac_state in (self.STATE_HEATING, self.STATE_COOLING)) and self._pwm_duty > 0
        target_louver = 1.0 if active else 0.0
        target_intensity = (0.25 + 0.75 * (self._pwm_duty / 100.0)) if active else 0.0

        # Smooth exponential damping
        k = 1.0 - math.exp(-dt * 8.5)
        self._louver_open += (target_louver - self._louver_open) * k
        self._flow_intensity += (target_intensity - self._flow_intensity) * k

        if self._hvac_state == self.STATE_HEATING:
            self._heat_cool_blend += (0.0 - self._heat_cool_blend) * k
        elif self._hvac_state == self.STATE_COOLING:
            self._heat_cool_blend += (1.0 - self._heat_cool_blend) * k

        if not active and self._louver_open <= 0.003 and self._flow_intensity <= 0.003:
            if self._louver_open != 0.0 or self._flow_intensity != 0.0:
                self._louver_open = 0.0
                self._flow_intensity = 0.0
                self.update()
            self._timer.stop()
            return

        if self._flow_intensity > 0.004:
            duty_factor = 0.45 + 1.35 * (self._pwm_duty / 100.0)
            self._flow_phase += dt * 4.2 * duty_factor
            self._dash_offset += dt * 36.0 * duty_factor

        self.update()

    def _stream_color(self, palette: dict[str, str]) -> QColor:
        heat = QColor(palette["heating"])
        cool = QColor(palette["cooling"])
        t = max(0.0, min(1.0, self._heat_cool_blend))
        return QColor(
            int(round(heat.red() + (cool.red() - heat.red()) * t)),
            int(round(heat.green() + (cool.green() - heat.green()) * t)),
            int(round(heat.blue() + (cool.blue() - heat.blue()) * t)),
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        palette = get_palette(self._theme)
        is_dark = self._theme == "dark"

        w = float(self.width())
        h = float(self.height())
        if w < 40 or h < 40:
            return

        # Proportional geometry inside widget
        unit_w = min(w - 28.0, max(210.0, w * 0.78))
        unit_h = max(56.0, min(80.0, h * 0.39))
        unit_x = (w - unit_w) / 2.0
        unit_y = 10.0

        # Subtle ground shadow below AC unit
        shadow_rect = QRectF(unit_x + 8.0, unit_y + unit_h - 6.0, unit_w - 16.0, 14.0)
        shadow_color = QColor(0, 0, 0, 75 if is_dark else 26)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow_color)
        painter.drawRoundedRect(shadow_rect, 7.0, 7.0)

        # AC indoor unit body
        body_rect = QRectF(unit_x, unit_y, unit_w, unit_h)
        body_grad = QLinearGradient(unit_x, unit_y, unit_x, unit_y + unit_h)
        if is_dark:
            body_grad.setColorAt(0.0, QColor("#F1F5F9"))
            body_grad.setColorAt(1.0, QColor("#E2E8F0"))
            body_border = QColor("#CBD5E1")
        else:
            body_grad.setColorAt(0.0, QColor("#FFFFFF"))
            body_grad.setColorAt(1.0, QColor("#F1F5F9"))
            body_border = QColor("#CBD5E1")

        painter.setBrush(body_grad)
        painter.setPen(QPen(body_border, 1.2))
        painter.drawRoundedRect(body_rect, 13.0, 13.0)

        # Subtle top intake seam line
        seam_y = unit_y + 11.0
        painter.setPen(QPen(QColor("#CBD5E1"), 1.0))
        painter.drawLine(QPointF(unit_x + 16.0, seam_y), QPointF(unit_x + unit_w - 16.0, seam_y))

        # Left branding label: SMART CLIMATE
        painter.setFont(self._brand_font)
        painter.setPen(QColor("#64748B"))
        painter.drawText(
            QRectF(unit_x + 18.0, unit_y + 16.0, unit_w * 0.52, 16.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "SMART CLIMATE",
        )

        # Mode subtitle under brand
        if self._estop:
            mode_str = "E-STOP"
            led_color = QColor(palette["error"])
        elif self._hvac_state == self.STATE_COOLING:
            mode_str = f"COOLING · {self._pwm_duty}%"
            led_color = QColor(palette["cooling"])
        elif self._hvac_state == self.STATE_HEATING:
            mode_str = f"HEATING · {self._pwm_duty}%"
            led_color = QColor(palette["heating"])
        else:
            mode_str = "STANDBY"
            led_color = QColor("#94A3B8")

        painter.setFont(self._sub_font)
        painter.setPen(QColor("#475569") if self._hvac_state == self.STATE_OFF and not self._estop else led_color)
        painter.drawText(
            QRectF(unit_x + 18.0, unit_y + 30.0, unit_w * 0.55, 16.0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            mode_str,
        )

        # Right side: status LED dot + target temperature readout
        led_cx = unit_x + unit_w - 72.0
        led_cy = unit_y + 28.0
        if self._estop or self._hvac_state != self.STATE_OFF:
            halo = QColor(led_color)
            halo.setAlpha(65)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(QPointF(led_cx, led_cy), 6.2, 6.2)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(led_color)
        painter.drawEllipse(QPointF(led_cx, led_cy), 3.6, 3.6)

        painter.setFont(self._temp_font)
        painter.setPen(QColor("#0F172A"))
        painter.drawText(
            QRectF(unit_x + unit_w - 64.0, unit_y + 15.0, 48.0, 26.0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{self._target_temp_c:.0f}°",
        )

        # Vent recess slot near bottom of unit
        vent_x = unit_x + 20.0
        vent_w = unit_w - 40.0
        vent_h = 10.0
        vent_y = unit_y + unit_h - 15.0
        vent_rect = QRectF(vent_x, vent_y, vent_w, vent_h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#334155"))
        painter.drawRoundedRect(vent_rect, 4.0, 4.0)

        # Motorized louver flap animating open downward
        flap_offset_y = 2.0 + 7.5 * self._louver_open
        flap_h = 4.5
        flap_rect = QRectF(vent_x + 2.0, vent_y + flap_offset_y, vent_w - 4.0, flap_h)
        painter.setBrush(QColor("#CBD5E1") if is_dark else QColor("#E2E8F0"))
        painter.setPen(QPen(QColor("#94A3B8"), 0.8))
        painter.drawRoundedRect(flap_rect, 2.2, 2.2)

        # 5 smooth sinusoidal dashed airflow streams underneath
        bottom_margin = 18.0 if self._disclaimer else 8.0
        stream_top = vent_y + vent_h + 7.0
        stream_bottom = max(stream_top + 12.0, h - bottom_margin)
        stream_len = stream_bottom - stream_top

        if self._flow_intensity > 0.01 and stream_len > 14.0:
            base_color = self._stream_color(palette)
            num_streams = 5
            spread_top = vent_w * 0.72
            spread_bottom = min(w - 32.0, vent_w * 0.96)

            amp = (2.8 + 4.2 * (self._pwm_duty / 100.0)) * self._flow_intensity
            alpha_base = int(round(215 * self._flow_intensity))

            for i in range(num_streams):
                frac = (i / (num_streams - 1)) - 0.5  # -0.5 .. +0.5
                x_start = w / 2.0 + frac * spread_top
                x_end = w / 2.0 + frac * spread_bottom

                path = QPainterPath()
                steps = 28
                phase_i = self._flow_phase + i * 0.72

                for s in range(steps + 1):
                    t = s / float(steps)
                    y = stream_top + t * stream_len
                    cx = x_start + (x_end - x_start) * t
                    wave = math.sin(t * 2.4 * math.pi - phase_i) * amp * (0.35 + 0.65 * t)
                    pt = QPointF(cx + wave, y)
                    if s == 0:
                        path.moveTo(pt)
                    else:
                        path.lineTo(pt)

                stream_c = QColor(base_color)
                # Slightly stronger center streams
                center_weight = 1.0 - abs(frac) * 0.35
                stream_c.setAlpha(max(25, min(240, int(alpha_base * center_weight))))

                pen = QPen(stream_c, 2.1)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setStyle(Qt.PenStyle.CustomDashLine)
                pen.setDashPattern([6.5, 5.5])
                pen.setDashOffset(-self._dash_offset)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)

                # Soft thermal particles drifting along the airflow stream
                for p_idx in range(2):
                    pt_t = ((self._flow_phase * 0.24 + i * 0.19 + p_idx * 0.5) % 1.0)
                    py = stream_top + pt_t * stream_len
                    px = x_start + (x_end - x_start) * pt_t + math.sin(pt_t * 2.4 * math.pi - phase_i) * amp * (0.35 + 0.65 * pt_t)
                    p_fade = math.sin(pt_t * math.pi)
                    dot_c = QColor(base_color)
                    dot_c.setAlpha(max(0, min(220, int(190 * self._flow_intensity * p_fade))))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(dot_c)
                    painter.drawEllipse(QPointF(px, py), 2.3, 2.3)

        # Optional subtle command-only disclaimer at bottom
        if self._disclaimer:
            painter.setFont(self._disc_font)
            painter.setPen(QColor(palette["text_secondary"]))
            painter.drawText(
                QRectF(8.0, h - 16.0, w - 16.0, 14.0),
                Qt.AlignmentFlag.AlignCenter,
                self._disclaimer,
            )
