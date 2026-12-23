"""Custom 60 FPS QPainter widgets, sliders, status pills, and PyQtGraph charts."""

from widgets.chart_widget import LiveChartWidget, PwmRcVerificationWidget
from widgets.climate_animation import ClimateAnimationWidget
from widgets.curtain_animation import CurtainAnimationWidget
from widgets.modern_slider import ModernSlider, SegmentedControl, ToggleSwitch
from widgets.sensor_card import SensorCard
from widgets.status_indicator import EcoBadge, LedIndicator, StatusPill

__all__ = [
    "ClimateAnimationWidget",
    "CurtainAnimationWidget",
    "EcoBadge",
    "LedIndicator",
    "LiveChartWidget",
    "ModernSlider",
    "PwmRcVerificationWidget",
    "SegmentedControl",
    "SensorCard",
    "StatusPill",
    "ToggleSwitch",
]
