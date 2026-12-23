"""Custom anti-aliased QPainter vector icon factory (zero emojis)."""

from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


_PIXMAP_CACHE: dict[tuple[str, str, int], QPixmap] = {}

_ALIASES: dict[str, str] = {
    "temperature": "thermometer",
    "temp": "thermometer",
    "humidity": "droplet",
    "pressure": "gauge",
    "light": "sun",
    "eco": "leaf",
    "warning": "alert",
    "error": "alert",
    "export": "download",
    "delete": "trash",
    "clear": "trash",
    "resume": "play",
}


def _make_pen(color: QColor, width: float = 1.9) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _draw_home(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    path = QPainterPath()
    path.moveTo(3.5, 10.5)
    path.lineTo(12.0, 3.5)
    path.lineTo(20.5, 10.5)
    p.drawPath(path)

    body = QPainterPath()
    body.moveTo(5.5, 9.2)
    body.lineTo(5.5, 19.5)
    body.quadTo(5.5, 20.5, 6.5, 20.5)
    body.lineTo(17.5, 20.5)
    body.quadTo(18.5, 20.5, 18.5, 19.5)
    body.lineTo(18.5, 9.2)
    p.drawPath(body)

    door = QPainterPath()
    door.moveTo(9.8, 20.5)
    door.lineTo(9.8, 14.0)
    door.lineTo(14.2, 14.0)
    door.lineTo(14.2, 20.5)
    p.drawPath(door)


def _draw_dashboard(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawRoundedRect(QRectF(3.5, 3.5, 7.2, 8.2), 1.6, 1.6)
    p.drawRoundedRect(QRectF(13.3, 3.5, 7.2, 5.4), 1.6, 1.6)
    p.drawRoundedRect(QRectF(13.3, 11.5, 7.2, 9.0), 1.6, 1.6)
    p.drawRoundedRect(QRectF(3.5, 14.3, 7.2, 6.2), 1.6, 1.6)


def _draw_climate(p: QPainter, c: QColor) -> None:
    # Sleek snowflake / airflow motif representing HVAC climate
    p.setPen(_make_pen(c, 1.85))
    cx, cy = 12.0, 12.0
    for angle_deg in (0, 60, 120):
        rad = math.radians(angle_deg)
        dx = math.cos(rad) * 7.8
        dy = math.sin(rad) * 7.8
        p.drawLine(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))

        # Small chevron tips on both ends
        for sign in (-1.0, 1.0):
            tip_x = cx + sign * math.cos(rad) * 5.2
            tip_y = cy + sign * math.sin(rad) * 5.2
            for side in (-1.0, 1.0):
                branch_rad = rad + side * math.radians(48)
                bx = tip_x + sign * math.cos(branch_rad) * 2.4
                by = tip_y + sign * math.sin(branch_rad) * 2.4
                p.drawLine(QPointF(tip_x, tip_y), QPointF(bx, by))


def _draw_curtain(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Top curtain rod
    p.drawLine(QPointF(3.0, 4.5), QPointF(21.0, 4.5))
    # Window frame
    p.drawRoundedRect(QRectF(4.5, 6.5, 15.0, 13.5), 1.4, 1.4)
    # Left & right draped curtain curves
    left = QPainterPath()
    left.moveTo(4.5, 6.5)
    left.quadTo(9.2, 11.5, 7.0, 20.0)
    p.drawPath(left)

    right = QPainterPath()
    right.moveTo(19.5, 6.5)
    right.quadTo(14.8, 11.5, 17.0, 20.0)
    p.drawPath(right)
    # Center mullion
    p.drawLine(QPointF(12.0, 6.5), QPointF(12.0, 20.0))


def _draw_charts(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Axes
    axes = QPainterPath()
    axes.moveTo(4.0, 4.0)
    axes.lineTo(4.0, 19.5)
    axes.lineTo(20.5, 19.5)
    p.drawPath(axes)
    # Line graph
    trend = QPainterPath()
    trend.moveTo(6.5, 15.0)
    trend.lineTo(10.5, 10.5)
    trend.lineTo(14.0, 13.0)
    trend.lineTo(19.5, 6.5)
    p.drawPath(trend)


def _draw_diagnostics(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Pulse / ECG waveform inside rounded frame
    p.drawRoundedRect(QRectF(3.5, 4.5, 17.0, 15.0), 2.5, 2.5)
    pulse = QPainterPath()
    pulse.moveTo(5.5, 12.2)
    pulse.lineTo(8.3, 12.2)
    pulse.lineTo(10.2, 8.2)
    pulse.lineTo(13.2, 16.2)
    pulse.lineTo(15.3, 12.2)
    pulse.lineTo(18.5, 12.2)
    p.drawPath(pulse)


def _draw_logs(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawRoundedRect(QRectF(4.5, 3.5, 15.0, 17.0), 2.0, 2.0)
    p.drawLine(QPointF(8.0, 8.0), QPointF(16.0, 8.0))
    p.drawLine(QPointF(8.0, 12.0), QPointF(16.0, 12.0))
    p.drawLine(QPointF(8.0, 16.0), QPointF(13.0, 16.0))


def _draw_settings(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Clean gear with 8 rounded teeth + center ring
    p.drawEllipse(QPointF(12.0, 12.0), 3.1, 3.1)
    p.drawEllipse(QPointF(12.0, 12.0), 6.5, 6.5)
    for i in range(8):
        rad = math.radians(i * 45)
        x1 = 12.0 + math.cos(rad) * 6.7
        y1 = 12.0 + math.sin(rad) * 6.7
        x2 = 12.0 + math.cos(rad) * 9.0
        y2 = 12.0 + math.sin(rad) * 9.0
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _draw_thermometer(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Tube + bulb silhouette
    path = QPainterPath()
    path.moveTo(10.0, 14.3)
    path.lineTo(10.0, 5.2)
    path.arcTo(QRectF(10.0, 3.2, 4.0, 4.0), 180, -180)
    path.lineTo(14.0, 14.3)
    path.arcTo(QRectF(8.2, 13.6, 7.6, 7.4), 52, -284)
    path.closeSubpath()
    p.drawPath(path)
    # Inner mercury column + dot
    p.drawLine(QPointF(12.0, 9.0), QPointF(12.0, 16.5))
    p.setBrush(c)
    p.drawEllipse(QPointF(12.0, 17.2), 1.4, 1.4)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_droplet(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    path = QPainterPath()
    path.moveTo(12.0, 3.5)
    path.cubicTo(12.0, 3.5, 18.0, 10.2, 18.0, 14.4)
    path.arcTo(QRectF(6.0, 8.4, 12.0, 12.0), 0, -180)
    path.cubicTo(6.0, 10.2, 12.0, 3.5, 12.0, 3.5)
    p.drawPath(path)


def _draw_gauge(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Speedometer / barometer dial arc + needle
    p.drawArc(QRectF(4.0, 5.0, 16.0, 16.0), 215 * 16, -250 * 16)
    p.drawLine(QPointF(12.0, 14.0), QPointF(16.2, 9.8))
    p.setBrush(c)
    p.drawEllipse(QPointF(12.0, 14.0), 1.3, 1.3)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_sun(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawEllipse(QPointF(12.0, 12.0), 4.0, 4.0)
    for i in range(8):
        rad = math.radians(i * 45)
        x1 = 12.0 + math.cos(rad) * 6.5
        y1 = 12.0 + math.sin(rad) * 6.5
        x2 = 12.0 + math.cos(rad) * 8.8
        y2 = 12.0 + math.sin(rad) * 8.8
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _draw_moon(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    path = QPainterPath()
    path.moveTo(15.5, 4.5)
    path.cubicTo(9.8, 5.0, 6.2, 10.5, 8.2, 15.8)
    path.cubicTo(10.0, 20.2, 15.8, 21.0, 19.5, 17.5)
    path.cubicTo(14.5, 18.2, 11.2, 14.2, 12.2, 9.2)
    path.cubicTo(12.7, 7.0, 14.0, 5.4, 15.5, 4.5)
    p.drawPath(path)


def _draw_leaf(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    leaf = QPainterPath()
    leaf.moveTo(5.5, 18.5)
    leaf.cubicTo(5.5, 10.0, 10.5, 4.5, 19.2, 4.8)
    leaf.cubicTo(19.5, 13.5, 14.0, 18.5, 5.5, 18.5)
    p.drawPath(leaf)
    vein = QPainterPath()
    vein.moveTo(4.5, 19.5)
    vein.quadTo(10.5, 13.5, 15.2, 8.8)
    p.drawPath(vein)


def _draw_usb(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # USB trident vector
    p.drawLine(QPointF(12.0, 4.0), QPointF(12.0, 18.5))
    # Top arrowhead
    arrow = QPainterPath()
    arrow.moveTo(10.0, 6.2)
    arrow.lineTo(12.0, 3.6)
    arrow.lineTo(14.0, 6.2)
    p.drawPath(arrow)
    # Left branch (circle)
    b1 = QPainterPath()
    b1.moveTo(12.0, 15.0)
    b1.lineTo(7.5, 11.5)
    b1.lineTo(7.5, 9.2)
    p.drawPath(b1)
    p.drawEllipse(QPointF(7.5, 8.0), 1.3, 1.3)
    # Right branch (square)
    b2 = QPainterPath()
    b2.moveTo(12.0, 13.0)
    b2.lineTo(16.5, 10.0)
    b2.lineTo(16.5, 8.2)
    p.drawPath(b2)
    p.drawRect(QRectF(15.3, 5.8, 2.4, 2.4))
    # Bottom circle
    p.setBrush(c)
    p.drawEllipse(QPointF(12.0, 19.5), 1.5, 1.5)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_stop(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    # Octagon emergency-stop outline + inner square
    oct_path = QPainterPath()
    pts = [
        (8.6, 3.8),
        (15.4, 3.8),
        (20.2, 8.6),
        (20.2, 15.4),
        (15.4, 20.2),
        (8.6, 20.2),
        (3.8, 15.4),
        (3.8, 8.6),
    ]
    oct_path.moveTo(*pts[0])
    for x, y in pts[1:]:
        oct_path.lineTo(x, y)
    oct_path.closeSubpath()
    p.drawPath(oct_path)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(9.2, 9.2, 5.6, 5.6), 1.0, 1.0)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_play(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    tri = QPainterPath()
    tri.moveTo(7.5, 5.2)
    tri.lineTo(18.5, 12.0)
    tri.lineTo(7.5, 18.8)
    tri.closeSubpath()
    p.drawPath(tri)


def _draw_pause(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawRoundedRect(QRectF(6.8, 5.2, 3.5, 13.6), 1.0, 1.0)
    p.drawRoundedRect(QRectF(13.7, 5.2, 3.5, 13.6), 1.0, 1.0)


def _draw_refresh(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawArc(QRectF(4.5, 4.5, 15.0, 15.0), 40 * 16, 285 * 16)
    head = QPainterPath()
    head.moveTo(15.5, 4.5)
    head.lineTo(19.2, 6.2)
    head.lineTo(16.8, 9.2)
    p.drawPath(head)


def _draw_sun_theme(p: QPainter, c: QColor) -> None:
    _draw_sun(p, c)


def _draw_moon_theme(p: QPainter, c: QColor) -> None:
    _draw_moon(p, c)


def _draw_menu(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c, 2.0))
    p.drawLine(QPointF(4.5, 7.0), QPointF(19.5, 7.0))
    p.drawLine(QPointF(4.5, 12.0), QPointF(19.5, 12.0))
    p.drawLine(QPointF(4.5, 17.0), QPointF(19.5, 17.0))


def _draw_check(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c, 2.1))
    path = QPainterPath()
    path.moveTo(5.0, 12.5)
    path.lineTo(9.8, 17.2)
    path.lineTo(19.2, 7.2)
    p.drawPath(path)


def _draw_alert(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    tri = QPainterPath()
    tri.moveTo(12.0, 4.0)
    tri.lineTo(20.2, 19.0)
    tri.lineTo(3.8, 19.0)
    tri.closeSubpath()
    p.drawPath(tri)
    p.drawLine(QPointF(12.0, 9.6), QPointF(12.0, 13.8))
    p.setBrush(c)
    p.drawEllipse(QPointF(12.0, 16.4), 0.9, 0.9)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _draw_download(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawLine(QPointF(12.0, 4.2), QPointF(12.0, 14.8))
    arrow = QPainterPath()
    arrow.moveTo(8.0, 11.2)
    arrow.lineTo(12.0, 15.2)
    arrow.lineTo(16.0, 11.2)
    p.drawPath(arrow)
    tray = QPainterPath()
    tray.moveTo(4.5, 16.2)
    tray.lineTo(4.5, 19.5)
    tray.lineTo(19.5, 19.5)
    tray.lineTo(19.5, 16.2)
    p.drawPath(tray)


def _draw_trash(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawLine(QPointF(4.5, 7.0), QPointF(19.5, 7.0))
    p.drawLine(QPointF(9.5, 4.5), QPointF(14.5, 4.5))
    body = QPainterPath()
    body.moveTo(6.5, 7.0)
    body.lineTo(7.4, 19.5)
    body.lineTo(16.6, 19.5)
    body.lineTo(17.5, 7.0)
    p.drawPath(body)
    p.drawLine(QPointF(10.0, 10.5), QPointF(10.2, 16.2))
    p.drawLine(QPointF(14.0, 10.5), QPointF(13.8, 16.2))


def _draw_power(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c))
    p.drawLine(QPointF(12.0, 3.8), QPointF(12.0, 11.5))
    p.drawArc(QRectF(5.0, 5.8, 14.0, 14.0), 130 * 16, 280 * 16)


def _draw_fan(p: QPainter, c: QColor) -> None:
    p.setPen(_make_pen(c, 1.75))
    p.drawEllipse(QPointF(12.0, 12.0), 8.6, 8.6)
    p.drawEllipse(QPointF(12.0, 12.0), 2.1, 2.1)
    for k in range(3):
        ang = math.radians(k * 120.0 - 90.0)
        bx = 12.0 + math.cos(ang) * 4.8
        by = 12.0 + math.sin(ang) * 4.8
        blade = QPainterPath()
        blade.moveTo(12.0 + math.cos(ang) * 2.1, 12.0 + math.sin(ang) * 2.1)
        a1 = ang - 0.55
        a2 = ang + 0.55
        blade.cubicTo(
            12.0 + math.cos(a1) * 7.8,
            12.0 + math.sin(a1) * 7.8,
            12.0 + math.cos(a2) * 7.8,
            12.0 + math.sin(a2) * 7.8,
            12.0 + math.cos(ang) * 2.1,
            12.0 + math.sin(ang) * 2.1,
        )
        _ = (bx, by)
        p.drawPath(blade)


_DRAWERS: dict[str, Callable[[QPainter, QColor], None]] = {
    "home": _draw_home,
    "dashboard": _draw_dashboard,
    "climate": _draw_climate,
    "curtain": _draw_curtain,
    "charts": _draw_charts,
    "diagnostics": _draw_diagnostics,
    "logs": _draw_logs,
    "settings": _draw_settings,
    "thermometer": _draw_thermometer,
    "droplet": _draw_droplet,
    "gauge": _draw_gauge,
    "sun": _draw_sun,
    "moon": _draw_moon,
    "leaf": _draw_leaf,
    "usb": _draw_usb,
    "stop": _draw_stop,
    "play": _draw_play,
    "pause": _draw_pause,
    "refresh": _draw_refresh,
    "sun_theme": _draw_sun_theme,
    "moon_theme": _draw_moon_theme,
    "menu": _draw_menu,
    "check": _draw_check,
    "alert": _draw_alert,
    "download": _draw_download,
    "trash": _draw_trash,
    "power": _draw_power,
    "fan": _draw_fan,
}


def available_icons() -> list[str]:
    """Return sorted list of built-in vector icon names."""
    return sorted(_DRAWERS.keys())


def get_pixmap(name: str, color: str = "#F1F5F9", size: int = 20) -> QPixmap:
    """Render a crisp anti-aliased HiDPI QPixmap for the requested icon name."""
    canonical = _ALIASES.get(name.strip().lower(), name.strip().lower())
    size = max(8, int(size))
    qcolor = QColor(color)
    key = (canonical, qcolor.name(QColor.NameFormat.HexArgb), size)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached

    dpr = 2.0
    px_size = int(round(size * dpr))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(dpr)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.scale(size / 24.0, size / 24.0)

    drawer = _DRAWERS.get(canonical)
    if drawer is not None:
        drawer(painter, qcolor)
    else:
        painter.setPen(_make_pen(qcolor))
        painter.drawEllipse(QPointF(12.0, 12.0), 6.0, 6.0)

    painter.end()
    _PIXMAP_CACHE[key] = pixmap
    return pixmap


def get_icon(name: str, color: str = "#F1F5F9", size: int = 20) -> QIcon:
    """Return a QIcon containing the rendered vector pixmap."""
    return QIcon(get_pixmap(name, color=color, size=size))
