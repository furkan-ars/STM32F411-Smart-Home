"""60 FPS custom QPainter 3-blade blue fan animation driven by real STM32 PA8 PWM."""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from resources.themes.theme_manager import get_palette, normalize_theme_name


class FanAnimationWidget(QWidget):
    """Anti-aliased 3-blade circular fan animation reflecting PA8 PWM duty cycle."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "dark"
        self._lang = "tr"
        self._pwm_pct: int = 0
        self._pa8_known: bool = False
        self._temp_c: Optional[float] = None
        self._stopped: bool = False

        self._angle_deg: float = 0.0
        self._angular_vel: float = 0.0
        self._target_vel: float = 0.0
        self._flow_phase: float = 0.0

        self.setMinimumSize(185, 172)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm != self._theme:
            self._theme = norm
            self.update()

    def set_language(self, lang: str) -> None:
        norm = "en" if str(lang).strip().lower() == "en" else "tr"
        if norm != self._lang:
            self._lang = norm
            self.update()

    def set_fan_state(
        self,
        pwm_pct: Optional[int],
        temp_c: Optional[float] = None,
        stopped: bool = False,
    ) -> None:
        """Update fan target speed directly from hardware PA8 TIM1 PWM (0..100%)."""
        self._pa8_known = pwm_pct is not None
        next_pwm = max(0, min(100, int(pwm_pct))) if pwm_pct is not None else 0
        self._temp_c = temp_c
        self._stopped = bool(stopped)
        self._pwm_pct = next_pwm

        if next_pwm > 0:
            self._target_vel = 150.0 + (next_pwm / 100.0) * 320.0
        else:
            self._target_vel = 0.0

        if (self._target_vel > 0.0 or self._angular_vel > 0.5) and not self._timer.isActive():
            self._timer.start()
        self.update()

    def _tick(self) -> None:
        dt = 0.016
        self._angular_vel += (self._target_vel - self._angular_vel) * 0.12
        if self._target_vel <= 0.0 and abs(self._angular_vel) < 0.8:
            self._angular_vel = 0.0
            self._timer.stop()
        else:
            self._angle_deg = (self._angle_deg + self._angular_vel * dt) % 360.0
            speed_ratio = min(1.0, self._angular_vel / 360.0)
            self._flow_phase = (self._flow_phase + (0.04 + 0.06 * speed_ratio)) % 1.0
        self.update()

    @staticmethod
    def _build_blade_path(blade_radius: float, hub_radius: float) -> QPainterPath:
        """Build smooth organic teardrop/lobed blade silhouette matching reference graphic."""
        r_in = hub_radius * 1.12
        r_out = blade_radius
        path = QPainterPath()
        # Start near hub on left edge, sweep wide organic lobe toward rim, curve back on trailing edge
        path.moveTo(-r_in * 0.42, -r_in * 0.92)
        path.cubicTo(
            -r_out * 0.34,
            -r_out * 0.56,
            -r_out * 0.28,
            -r_out * 0.96,
            0.0,
            -r_out,
        )
        path.cubicTo(
            r_out * 0.42,
            -r_out * 1.02,
            r_out * 0.48,
            -r_out * 0.58,
            r_out * 0.24,
            -r_out * 0.36,
        )
        path.cubicTo(
            r_out * 0.14,
            -r_out * 0.24,
            r_in * 0.54,
            -r_in * 0.82,
            r_in * 0.42,
            -r_in * 0.90,
        )
        path.quadTo(0.0, -r_in * 1.02, -r_in * 0.42, -r_in * 0.92)
        path.closeSubpath()
        return path

    def paintEvent(self, event) -> None:  # noqa: N802
        p = get_palette(self._theme)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        if w < 40 or h < 40:
            return

        # Subtle rounded stage background
        stage_rect = QRectF(2.0, 2.0, w - 4.0, h - 4.0)
        stage_bg = QColor("#14181D" if self._theme == "dark" else "#F8FAFC")
        painter.setPen(QPen(QColor(p["border"]), 1.0))
        painter.setBrush(stage_bg)
        painter.drawRoundedRect(stage_rect, 12.0, 12.0)

        caption_h = 30.0
        cx = w * 0.5
        cy = (h - caption_h) * 0.5 + 4.0
        outer_r = max(36.0, min(w * 0.40, (h - caption_h) * 0.43))

        is_spinning = self._angular_vel > 5.0
        speed_norm = min(1.0, self._angular_vel / 320.0)

        # Subtle rotating motion ring outside frame when spinning
        if is_spinning:
            arc_r = outer_r + 7.0
            arc_alpha = int(50 + 95 * speed_norm)
            arc_pen = QPen(QColor(91, 184, 255, arc_alpha), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
            base_deg = int((self._flow_phase * 360.0) * 16)
            for idx in range(3):
                painter.drawArc(arc_rect, (base_deg + idx * 120 * 16), 34 * 16)

        # Dark navy circular housing & steel-blue outer ring matching user's fan artwork
        ring_w = max(4.5, outer_r * 0.085)
        housing_fill = QColor("#10233B")
        ring_color = QColor("#4D7DB3")
        painter.setPen(QPen(ring_color, ring_w))
        painter.setBrush(housing_fill)
        painter.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        # Soft inner radial vignette inside housing
        inner_r = outer_r - ring_w * 0.55
        grad = QRadialGradient(cx, cy, inner_r)
        grad.setColorAt(0.0, QColor("#163254"))
        grad.setColorAt(1.0, QColor("#0B1A2E"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # 3 Smooth Light-Blue Fan Blades rotated around (cx, cy)
        hub_r = max(10.0, outer_r * 0.165)
        blade_r = inner_r * 0.86
        blade_path = self._build_blade_path(blade_r, hub_r)

        blade_color = QColor("#5BB8FF" if self._pwm_pct > 0 or is_spinning else "#4A8FC4")
        blade_edge = QColor("#3898E8" if self._pwm_pct > 0 or is_spinning else "#386B94")

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._angle_deg)
        for idx in range(3):
            painter.save()
            painter.rotate(idx * 120.0)
            painter.setBrush(blade_color)
            painter.setPen(QPen(blade_edge, 1.0))
            painter.drawPath(blade_path)
            painter.restore()
        painter.restore()

        # Center hub (#C8EEFF with dark navy ring)
        painter.setPen(QPen(QColor("#0D1F35"), max(2.0, outer_r * 0.045)))
        painter.setBrush(QColor("#C8EEFF" if self._pwm_pct > 0 or is_spinning else "#9FC4D9"))
        painter.drawEllipse(QPointF(cx, cy), hub_r, hub_r)

        # Crisp status caption centered below housing
        if not self._pa8_known:
            caption = "PA8 PWM: —"
            cap_col = QColor(p["text_secondary"])
        elif self._pwm_pct > 0:
            caption = (
                f"FAN AKTİF · PA8 %{self._pwm_pct}"
                if self._lang == "tr"
                else f"FAN ACTIVE · PA8 {self._pwm_pct}%"
            )
            cap_col = QColor(p["cooling"])
        else:
            caption = (
                "FAN KAPALI · PA8 %0"
                if self._lang == "tr"
                else "FAN OFF · PA8 0%"
            )
            cap_col = QColor(p["text_secondary"])

        font = QFont("Inter", 11)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(cap_col)
        painter.drawText(
            QRectF(8.0, h - caption_h + 2.0, w - 16.0, caption_h - 4.0),
            Qt.AlignmentFlag.AlignCenter,
            caption,
        )
