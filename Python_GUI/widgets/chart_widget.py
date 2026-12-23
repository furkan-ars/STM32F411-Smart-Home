"""Live PyQtGraph chart widget with smooth scrolling, anti-aliasing, crosshair, and PWM/RC verification."""

from __future__ import annotations

from collections import deque
import time
from typing import Sequence

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from resources.themes.theme_manager import (
    apply_pyqtgraph_theme,
    get_palette,
    normalize_theme_name,
)
from widgets.status_indicator import StatusPill

# Enable global crisp anti-aliased curves across all PyQtGraph plots
pg.setConfigOptions(antialias=True, useOpenGL=False)


def _optimize_plot_widget(plot: pg.PlotWidget) -> None:
    """Configure Qt GraphicsView viewport flags for low-overhead live updates."""
    plot.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate)
    plot.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState, True)


class LiveChartWidget(QFrame):
    """High-performance PyQtGraph live time-series chart with smooth rolling & crosshair."""

    def __init__(
        self,
        title: str,
        y_label: str = "",
        unit: str = "",
        series_configs: list[tuple[str, str, bool]] | None = None,
        show_legend: bool = True,
        fixed_negative_window: bool = False,
        bottom_label: str = "Time (s)",
        reference_lines: list[tuple[float, str, str]] | None = None,
        fixed_y_range: tuple[float, float] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._title = title
        self._y_label = y_label
        self._unit = unit
        self._series_configs: list[tuple[str, str, bool]] = list(series_configs or [])
        self._display_names: dict[str, str] = {name: name for name, _, _ in self._series_configs}
        self._show_legend = show_legend
        self._fixed_negative_window = bool(fixed_negative_window)
        self._bottom_label = bottom_label
        self._reference_specs: list[tuple[float, str, str]] = list(reference_lines or [])
        self._fixed_y_range = fixed_y_range
        self._theme = "dark"
        self._window_seconds = 60
        self._paused = False
        self._auto_follow = True

        # Cached axis ranges to avoid unnecessary ViewBox / AxisItem repaints
        self._last_x_range: tuple[float, float] | None = None
        self._last_y_range: tuple[float, float] | None = None
        self._curve_downsample_active: dict[str, bool] = {}

        # Real-time 30 FPS smooth scrolling state (when fixed_negative_window=True)
        self._raw_ts: np.ndarray = np.empty(0, dtype=float)
        self._raw_series_y: dict[str, np.ndarray] = {}
        self._rt_anchor_ts: float = 0.0
        self._rt_anchor_mono: float = 0.0

        # Stored latest arrays for crosshair lookup and pause/resume
        self._latest_data: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self._frozen_data: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self._internal_t: deque[float] = deque(maxlen=2000)
        self._internal_y: dict[str, deque[float]] = {
            name: deque(maxlen=2000) for name, _, _ in self._series_configs
        }
        self._t0: float | None = None

        self.setMinimumWidth(0)
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        # Compact header: Title + hover readout
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        header.setSpacing(8)

        self._title_label = QLabel(title, self)
        self._title_label.setMinimumWidth(0)
        t_font = QFont("Inter", 12)
        t_font.setWeight(QFont.Weight.DemiBold)
        self._title_label.setFont(t_font)
        header.addWidget(self._title_label, 1)

        self._readout_label = QLabel("", self)
        self._readout_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        r_font = QFont("Inter", 10)
        r_font.setWeight(QFont.Weight.Medium)
        self._readout_label.setFont(r_font)
        header.addWidget(self._readout_label, 0)

        self._live_val_label = QLabel("", self)
        self._live_val_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lv_font = QFont("Inter", 12)
        lv_font.setWeight(QFont.Weight.Bold)
        self._live_val_label.setFont(lv_font)
        self._live_val_label.setVisible(False)
        header.addWidget(self._live_val_label, 0)
        root.addLayout(header)

        # PlotWidget
        self._plot = pg.PlotWidget(self)
        _optimize_plot_widget(self._plot)
        self._plot.setMinimumHeight(105)
        self._plot.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._plot.setMenuEnabled(False)
        self._plot.hideButtons()
        self._plot.setClipToView(True)
        self._plot.disableAutoRange(axis="y")

        plot_item = self._plot.getPlotItem()
        if y_label:
            y_text = f"{y_label} ({unit})" if unit else y_label
            plot_item.setLabel("left", y_text)
        plot_item.setLabel("bottom", self._bottom_label)

        if show_legend and len(self._series_configs) > 1:
            plot_item.addLegend(offset=(8, 8))

        # Pre-create PlotDataItems ONCE (never recreated on updates)
        self._curves: dict[str, pg.PlotDataItem] = {}
        self._tip_dots: dict[str, pg.PlotDataItem] = {}
        for name, color_spec, dashed in self._series_configs:
            pen = self._make_pen(color_spec, dashed)
            curve = self._plot.plot([], [], name=name, pen=pen, clipToView=True, autoDownsample=False)
            self._curves[name] = curve
            self._curve_downsample_active[name] = False
            if not dashed:
                dot = self._plot.plot(
                    [],
                    [],
                    pen=None,
                    symbol="o",
                    symbolSize=10,
                    symbolPen=pg.mkPen(None),
                    clipToView=True,
                )
                self._tip_dots[name] = dot

        # Optional static horizontal reference / threshold lines (e.g., LDR 1400/3800, 30.0°C)
        self._ref_lines: list[tuple[pg.InfiniteLine, str]] = []
        for y_val, color_spec, lbl in self._reference_specs:
            if lbl:
                ref_line = pg.InfiniteLine(
                    pos=float(y_val),
                    angle=0,
                    movable=False,
                    label=lbl,
                    labelOpts={"position": 0.96, "anchors": [(1.0, 1.0), (1.0, 1.0)]},
                )
            else:
                ref_line = pg.InfiniteLine(pos=float(y_val), angle=0, movable=False)
            self._plot.addItem(ref_line, ignoreBounds=True)
            self._ref_lines.append((ref_line, color_spec))

        # Crosshair lines
        self._vline = pg.InfiniteLine(angle=90, movable=False)
        self._hline = pg.InfiniteLine(angle=0, movable=False)
        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self._plot.addItem(self._vline, ignoreBounds=True)
        self._plot.addItem(self._hline, ignoreBounds=True)

        self._proxy = pg.SignalProxy(
            self._plot.scene().sigMouseMoved,
            rateLimit=60,
            slot=self._on_mouse_moved,
        )

        # 60 FPS smooth horizontal scroll timer for fixed_negative_window charts
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(16)
        self._scroll_timer.timeout.connect(self._on_scroll_tick)

        root.addWidget(self._plot, 1)
        self._apply_theme()
        if self._fixed_negative_window:
            self._apply_x_window()
        if self._fixed_y_range is not None:
            self._plot.setYRange(float(self._fixed_y_range[0]), float(self._fixed_y_range[1]), padding=0.0)
            self._last_y_range = (float(self._fixed_y_range[0]), float(self._fixed_y_range[1]))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._fixed_negative_window and not self._paused and self._raw_ts.size > 0:
            if not self._scroll_timer.isActive():
                self._scroll_timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        if self._scroll_timer.isActive():
            self._scroll_timer.stop()
        super().hideEvent(event)

    def _resolve_color(self, color_spec: str, palette: dict[str, str]) -> str:
        if color_spec in palette:
            return palette[color_spec]
        return color_spec

    def _make_pen(self, color_spec: str, dashed: bool):
        palette = get_palette(self._theme)
        c = QColor(self._resolve_color(color_spec, palette))
        style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine
        return pg.mkPen(
            color=c,
            width=5.0 if not dashed else 2.2,
            cosmetic=True,
            style=style,
            cap=Qt.PenCapStyle.RoundCap,
            join=Qt.PenJoinStyle.RoundJoin,
        )

    def _apply_theme(self) -> None:
        palette = get_palette(self._theme)
        apply_pyqtgraph_theme(self._plot, self._theme)

        self._title_label.setStyleSheet(f"color: {palette['text_primary']};")
        self._readout_label.setStyleSheet(f"color: {palette['text_secondary']};")
        primary_col = (
            self._resolve_color(self._series_configs[0][1], palette)
            if self._series_configs
            else palette["accent"]
        )
        self._live_val_label.setStyleSheet(f"color: {primary_col};")

        for name, color_spec, dashed in self._series_configs:
            curve = self._curves.get(name)
            if curve is not None:
                curve.setPen(self._make_pen(color_spec, dashed))
            dot = self._tip_dots.get(name)
            if dot is not None:
                dc = QColor(self._resolve_color(color_spec, palette))
                dot.setSymbolBrush(pg.mkBrush(dc))
                dot.setSymbolPen(pg.mkPen(palette["bg_card"], width=1.5))

        for ref_line, color_spec in self._ref_lines:
            rc = QColor(self._resolve_color(color_spec, palette))
            rc.setAlpha(205)
            ref_line.setPen(pg.mkPen(color=rc, width=1.8, cosmetic=True, style=Qt.PenStyle.DashLine))
            if getattr(ref_line, "label", None) is not None:
                ref_line.label.setColor(rc)

        cross_c = QColor(palette["text_secondary"])
        cross_c.setAlpha(150)
        cross_pen = pg.mkPen(color=cross_c, width=1.0, style=Qt.PenStyle.DotLine)
        self._vline.setPen(cross_pen)
        self._hline.setPen(cross_pen)

    def get_plot_widget(self) -> pg.PlotWidget:
        return self._plot

    def set_live_value(self, text: str) -> None:
        val_txt = str(text or "").strip()
        if val_txt != self._live_val_label.text():
            self._live_val_label.setText(val_txt)
        want_vis = bool(val_txt) and (not self._readout_label.text())
        if self._live_val_label.isVisible() != want_vis:
            self._live_val_label.setVisible(want_vis)

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm == self._theme:
            return
        self._theme = norm
        self._apply_theme()

    def set_title(self, title: str, y_label: str | None = None, unit: str | None = None) -> None:
        if title != self._title:
            self._title = title
            self._title_label.setText(title)
        changed_y = False
        if y_label is not None and y_label != self._y_label:
            self._y_label = y_label
            changed_y = True
        if unit is not None and unit != self._unit:
            self._unit = unit
            changed_y = True
        if changed_y and self._y_label:
            y_text = f"{self._y_label} ({self._unit})" if self._unit else self._y_label
            self._plot.getPlotItem().setLabel("left", y_text)

    def set_bottom_label(self, label: str) -> None:
        if label != self._bottom_label:
            self._bottom_label = label
            self._plot.getPlotItem().setLabel("bottom", label)

    def set_series_display_names(self, names: dict[str, str]) -> None:
        self._display_names.update(names)

    def set_window_seconds(self, sec: int) -> None:
        new_sec = max(5, int(sec))
        if new_sec != self._window_seconds:
            self._window_seconds = new_sec
            self._last_x_range = None
            self._last_y_range = None
            self._apply_x_window()
            if self._raw_ts.size > 0 and not self._paused:
                self._render_realtime_frame(update_y=True)

    def set_paused(self, paused: bool) -> None:
        self._paused = bool(paused)
        if self._paused:
            if self._scroll_timer.isActive():
                self._scroll_timer.stop()
            self._frozen_data = {
                k: (x.copy(), y.copy()) for k, (x, y) in self._latest_data.items()
            }
        else:
            self._frozen_data.clear()
            if self._fixed_negative_window and self._raw_ts.size > 0:
                self._rt_anchor_ts = float(self._raw_ts[-1])
                self._rt_anchor_mono = time.monotonic()
                self._render_realtime_frame(update_y=True)
                if self.isVisible() and not self._scroll_timer.isActive():
                    self._scroll_timer.start()
            else:
                self._render_data(self._latest_data)

    def auto_scale(self) -> None:
        self._auto_follow = True
        self._last_x_range = None
        self._last_y_range = None
        self._apply_x_window()
        self._apply_y_range(self._latest_data, self._last_x_range)

    def clear(self) -> None:
        if self._scroll_timer.isActive():
            self._scroll_timer.stop()
        self._latest_data.clear()
        self._frozen_data.clear()
        self._internal_t.clear()
        for q in self._internal_y.values():
            q.clear()
        self._t0 = None
        self._raw_ts = np.empty(0, dtype=float)
        self._raw_series_y.clear()
        self._rt_anchor_ts = 0.0
        self._rt_anchor_mono = 0.0
        self._last_y_range = None
        if not self._fixed_negative_window:
            self._last_x_range = None
        for name, curve in self._curves.items():
            curve.setData([], [])
            if self._curve_downsample_active.get(name):
                curve.setDownsampling(auto=False)
                self._curve_downsample_active[name] = False
        for dot in self._tip_dots.values():
            dot.setData([], [])
        self._readout_label.setText("")

    def _set_curve_data(
        self,
        name: str,
        curve: pg.PlotDataItem,
        x_arr: np.ndarray,
        y_arr: np.ndarray,
    ) -> None:
        need_ds = x_arr.size > 600
        if need_ds != self._curve_downsample_active.get(name, False):
            curve.setDownsampling(auto=need_ds, method="peak")
            self._curve_downsample_active[name] = need_ds
        curve.setData(x_arr, y_arr)
        dot = self._tip_dots.get(name)
        if dot is not None:
            if x_arr.size > 0 and y_arr.size == x_arr.size:
                finite = np.isfinite(y_arr)
                if np.any(finite):
                    idx = int(np.where(finite)[0][-1])
                    dot.setData([float(x_arr[idx])], [float(y_arr[idx])])
                    return
            dot.setData([], [])

    def set_series(self, name: str, x: Sequence[float], y: Sequence[float]) -> None:
        """Update a single named series in place."""
        curve = self._curves.get(name)
        if curve is None:
            return
        x_arr = np.asarray(x, dtype=float)
        y_arr = np.asarray(y, dtype=float)
        self._latest_data[name] = (x_arr, y_arr)
        if not self._paused:
            self._set_curve_data(name, curve, x_arr, y_arr)
            self._apply_x_window()
            self._apply_y_range(self._latest_data, self._last_x_range)

    def set_data(
        self,
        series_map: dict[str, tuple[Sequence[float], Sequence[float]]],
    ) -> None:
        """Update multiple named series in place without recreating PlotDataItems."""
        for name, (x, y) in series_map.items():
            if name in self._curves:
                x_arr = np.asarray(x, dtype=float)
                y_arr = np.asarray(y, dtype=float)
                self._latest_data[name] = (x_arr, y_arr)

        if not self._paused:
            self._render_data(self._latest_data)

    def set_realtime_data(
        self,
        raw_timestamps: Sequence[float],
        series_y_map: dict[str, Sequence[float]],
    ) -> None:
        """Feed epoch timestamps & Y arrays for smooth 30 FPS rolling window plotting."""
        ts_arr = np.asarray(raw_timestamps, dtype=float)
        if ts_arr.size == 0:
            return

        self._raw_ts = ts_arr
        for name, y_seq in series_y_map.items():
            if name in self._curves:
                self._raw_series_y[name] = np.asarray(y_seq, dtype=float)

        new_last_ts = float(ts_arr[-1])
        if self._rt_anchor_mono == 0.0 or abs(new_last_ts - self._rt_anchor_ts) > 1e-6:
            self._rt_anchor_ts = new_last_ts
            self._rt_anchor_mono = time.monotonic()

        if not self._paused:
            self._render_realtime_frame(update_y=True)
            if self._fixed_negative_window and self.isVisible() and not self._scroll_timer.isActive():
                self._scroll_timer.start()

    def _on_scroll_tick(self) -> None:
        if (
            not self._fixed_negative_window
            or self._paused
            or not self.isVisible()
            or self._raw_ts.size == 0
        ):
            self._scroll_timer.stop()
            return
        self._render_realtime_frame(update_y=False)

    def _render_realtime_frame(self, update_y: bool) -> None:
        if self._raw_ts.size == 0:
            return
        elapsed = min(2.0, max(0.0, time.monotonic() - self._rt_anchor_mono))
        virtual_now = self._rt_anchor_ts + elapsed
        x_full = self._raw_ts - virtual_now

        if self._fixed_negative_window:
            cutoff = -float(self._window_seconds) - 5.0
            start_idx = int(np.searchsorted(x_full, cutoff, side="left"))
            if start_idx > 0:
                start_idx = max(0, start_idx - 1)
            x_view = x_full[start_idx:]
        else:
            start_idx = 0
            x_view = x_full

        for name, curve in self._curves.items():
            y_full = self._raw_series_y.get(name)
            if y_full is None:
                continue
            y_view = y_full[start_idx:] if y_full.size == self._raw_ts.size else y_full[-x_view.size :]
            self._latest_data[name] = (x_view, y_view)
            self._set_curve_data(name, curve, x_view, y_view)

        self._apply_x_window()
        if update_y:
            self._apply_y_range(self._latest_data, self._last_x_range)

    def append_points(self, timestamp_s: float, values: dict[str, float | None]) -> None:
        """Append a single timestamped sample for one or more series."""
        if self._t0 is None:
            self._t0 = float(timestamp_s)
        rel_t = float(timestamp_s) - self._t0
        self._internal_t.append(rel_t)
        x_arr = np.asarray(self._internal_t, dtype=float)

        for name, _, _ in self._series_configs:
            val = values.get(name)
            q = self._internal_y[name]
            q.append(float(val) if val is not None else float("nan"))
            y_arr = np.asarray(q, dtype=float)
            self._latest_data[name] = (x_arr, y_arr)

        if not self._paused:
            self._render_data(self._latest_data)

    def _render_data(self, data_map: dict[str, tuple[np.ndarray, np.ndarray]]) -> None:
        for name, curve in self._curves.items():
            pair = data_map.get(name)
            if pair is not None:
                self._set_curve_data(name, curve, pair[0], pair[1])
        self._apply_x_window()
        self._apply_y_range(data_map, self._last_x_range)

    def _apply_x_window(self) -> None:
        if not self._auto_follow or self._paused:
            return
        if self._fixed_negative_window:
            x_min = -float(self._window_seconds)
            x_max = 0.0
        else:
            max_x: float | None = None
            min_data_x: float | None = None
            for x_arr, _ in self._latest_data.values():
                if x_arr.size > 0:
                    v_max = float(x_arr[-1])
                    v_min = float(x_arr[0])
                    if max_x is None or v_max > max_x:
                        max_x = v_max
                    if min_data_x is None or v_min < min_data_x:
                        min_data_x = v_min
            if max_x is None:
                return
            if min_data_x is not None and min_data_x < 0.0 and max_x <= 0.0:
                x_min = -float(self._window_seconds)
                x_max = 0.0
            else:
                x_min = max(0.0, max_x - float(self._window_seconds)) if max_x >= 0.0 else (max_x - float(self._window_seconds))
                x_max = (
                    max(x_min + float(self._window_seconds), max_x)
                    if max_x < float(self._window_seconds) and x_min == 0.0
                    else max_x
                )

        if (
            self._last_x_range is None
            or abs(x_min - self._last_x_range[0]) > 1e-3
            or abs(x_max - self._last_x_range[1]) > 1e-3
        ):
            self._last_x_range = (x_min, x_max)
            self._plot.setXRange(x_min, x_max, padding=0.015)

    def _min_y_span(self) -> float:
        tok = f"{self._unit} {self._y_label}".lower()
        if "°c" in tok or "temp" in tok:
            return 1.5
        if "hpa" in tok or "press" in tok or "basınç" in tok:
            return 2.0
        if "%" in tok or "light" in tok or "ışık" in tok or "duty" in tok or "pos" in tok:
            return 10.0
        if "v" in tok.split() or "volt" in tok:
            return 0.5
        return 1.0

    def _apply_y_range(
        self,
        data_map: dict[str, tuple[np.ndarray, np.ndarray]],
        x_window: tuple[float, float] | None,
    ) -> None:
        if not self._auto_follow or self._paused:
            return
        if self._fixed_y_range is not None:
            f_lo, f_hi = float(self._fixed_y_range[0]), float(self._fixed_y_range[1])
            if self._last_y_range != (f_lo, f_hi):
                self._last_y_range = (f_lo, f_hi)
                self._plot.setYRange(f_lo, f_hi, padding=0.0)
            return
        y_mins: list[float] = []
        y_maxs: list[float] = []
        for x_arr, y_arr in data_map.values():
            if y_arr.size == 0:
                continue
            mask = np.isfinite(y_arr)
            if x_window is not None and x_arr.size == y_arr.size:
                mask = mask & (x_arr >= x_window[0] - 1.0) & (x_arr <= x_window[1] + 0.5)
            vis = y_arr[mask]
            if vis.size == 0:
                vis = y_arr[np.isfinite(y_arr)]
            if vis.size > 0:
                y_mins.append(float(np.min(vis)))
                y_maxs.append(float(np.max(vis)))

        if not y_mins:
            return

        data_min = min(y_mins)
        data_max = max(y_maxs)
        min_span = self._min_y_span()
        raw_span = data_max - data_min
        if raw_span < min_span:
            mid = 0.5 * (data_min + data_max)
            lo = mid - 0.5 * min_span
            hi = mid + 0.5 * min_span
        else:
            pad = raw_span * 0.12
            lo = data_min - pad
            hi = data_max + pad

        if self._last_y_range is not None:
            cur_lo, cur_hi = self._last_y_range
            cur_span = max(1e-6, cur_hi - cur_lo)
            inside = (data_min >= cur_lo + 0.04 * cur_span) and (data_max <= cur_hi - 0.04 * cur_span)
            not_bloated = (hi - lo) >= cur_span * 0.55
            if inside and not_bloated:
                return

        self._last_y_range = (lo, hi)
        self._plot.setYRange(lo, hi, padding=0.0)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._vline.setVisible(False)
        self._hline.setVisible(False)
        self._readout_label.setText("")
        if self._live_val_label.text():
            self._live_val_label.setVisible(True)
        super().leaveEvent(event)

    def _on_mouse_moved(self, evt) -> None:
        pos = evt[0]
        vb = self._plot.getPlotItem().vb
        if not self._plot.sceneBoundingRect().contains(pos):
            self._vline.setVisible(False)
            self._hline.setVisible(False)
            self._readout_label.setText("")
            return

        mouse_pt = vb.mapSceneToView(pos)
        mx = float(mouse_pt.x())
        my = float(mouse_pt.y())

        self._vline.setPos(mx)
        self._hline.setPos(my)
        self._vline.setVisible(True)
        self._hline.setVisible(True)

        source = self._frozen_data if self._paused and self._frozen_data else self._latest_data
        parts: list[str] = [f"t={mx:.1f}s"]
        for name, _, _ in self._series_configs:
            pair = source.get(name)
            if pair is None:
                continue
            x_arr, y_arr = pair
            if x_arr.size == 0:
                continue
            idx = int(np.argmin(np.abs(x_arr - mx)))
            yv = float(y_arr[idx])
            if np.isfinite(yv):
                unit_s = f" {self._unit}" if self._unit else ""
                disp = self._display_names.get(name, name)
                parts.append(f"{disp}: {yv:.2f}{unit_s}")

        if parts:
            self._live_val_label.setVisible(False)
        self._readout_label.setText("  |  ".join(parts))


class PwmRcVerificationWidget(QFrame):
    """Synchronized dual PyQtGraph plots for 1 kHz PWM and theoretical RC filter."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._theme = "dark"
        self._t0: float | None = None
        self._t_hist: deque[float] = deque(maxlen=240)
        self._exp_hist: deque[float] = deque(maxlen=240)
        self._meas_hist: deque[float] = deque(maxlen=240)
        self._last_duty = -1
        self._last_rc_x_range: tuple[float, float] | None = None
        self._last_metrics_text: str | None = None

        self.setMinimumWidth(0)
        self.setMinimumHeight(230)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # Header row with title, metrics summary, and status pill
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)

        self._header_label = QLabel("PA8 PWM & Theoretical Analog Output (TIM1_CH1)", self)
        h_font = QFont("Inter", 13)
        h_font.setWeight(QFont.Weight.Bold)
        self._header_label.setFont(h_font)
        header.addWidget(self._header_label, 1)

        self._metrics_label = QLabel("Duty: 0%  |  Exp: 0.000 V  |  Meas: N/A  |  Err: N/A", self)
        m_font = QFont("Inter", 11)
        m_font.setWeight(QFont.Weight.Medium)
        self._metrics_label.setFont(m_font)
        header.addWidget(self._metrics_label, 0)

        self._status_pill = StatusPill("ADC N/A", tone="neutral", parent=self)
        header.addWidget(self._status_pill, 0)

        root.addLayout(header)

        # Two side-by-side synchronized plots
        plots_row = QHBoxLayout()
        plots_row.setContentsMargins(0, 0, 0, 0)
        plots_row.setSpacing(12)

        # Plot 1: Theoretical PWM Waveform (1 kHz)
        self._pwm_plot = pg.PlotWidget(self)
        _optimize_plot_widget(self._pwm_plot)
        self._pwm_plot.setMinimumHeight(150)
        self._pwm_plot.setMenuEnabled(False)
        self._pwm_plot.hideButtons()
        pwm_item = self._pwm_plot.getPlotItem()
        pwm_item.setTitle("Theoretical PWM Waveform (PA8 · 1 kHz)")
        pwm_item.setLabel("left", "Voltage (V)")
        pwm_item.setLabel("bottom", "Time (µs)")
        self._pwm_plot.setYRange(-0.25, 3.65, padding=0.0)
        self._pwm_plot.setXRange(0.0, 400.0, padding=0.02)
        self._pwm_curve = self._pwm_plot.plot([], [], name="PWM")

        # Plot 2: Theoretical Analog Output (0–3.3 V)
        self._rc_plot = pg.PlotWidget(self)
        _optimize_plot_widget(self._rc_plot)
        self._rc_plot.setMinimumHeight(150)
        self._rc_plot.setMenuEnabled(False)
        self._rc_plot.hideButtons()
        rc_item = self._rc_plot.getPlotItem()
        rc_item.setTitle("Theoretical Analog Output (0–3.3 V)")
        rc_item.setLabel("left", "Voltage (V)")
        rc_item.setLabel("bottom", "Time (s)")
        rc_item.addLegend(offset=(-8, -8))
        self._rc_plot.setYRange(-0.15, 3.55, padding=0.0)
        self._exp_curve = self._rc_plot.plot([], [], name="Expected V")
        self._meas_curve = self._rc_plot.plot([], [], name="Measured V")

        plots_row.addWidget(self._pwm_plot, 1)
        plots_row.addWidget(self._rc_plot, 1)
        root.addLayout(plots_row, 1)

        self._apply_theme()
        self._update_pwm_waveform(0, 3.3)

    def _apply_theme(self) -> None:
        palette = get_palette(self._theme)
        apply_pyqtgraph_theme(self._pwm_plot, self._theme)
        apply_pyqtgraph_theme(self._rc_plot, self._theme)

        self._header_label.setStyleSheet(f"color: {palette['text_primary']};")
        self._metrics_label.setStyleSheet(f"color: {palette['text_secondary']};")
        self._status_pill.set_theme(self._theme)

        self._pwm_curve.setPen(pg.mkPen(color=palette["cooling"], width=2.0))
        self._exp_curve.setPen(
            pg.mkPen(color=palette["accent"], width=2.0, style=Qt.PenStyle.DashLine)
        )
        self._meas_curve.setPen(pg.mkPen(color=palette["purple"], width=2.2))

    def set_live_value(self, text: str) -> None:
        val_txt = str(text or "").strip()
        if val_txt != self._live_val_label.text():
            self._live_val_label.setText(val_txt)
        want_vis = bool(val_txt) and (not self._readout_label.text())
        if self._live_val_label.isVisible() != want_vis:
            self._live_val_label.setVisible(want_vis)

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm == self._theme:
            return
        self._theme = norm
        self._apply_theme()

    def clear(self) -> None:
        self._t0 = time.monotonic()
        self._t_hist.clear()
        self._exp_hist.clear()
        self._meas_hist.clear()
        self._exp_curve.setData([], [])
        self._meas_curve.setData([], [])
        self._last_duty = -1
        self._last_rc_x_range = None
        self._update_pwm_waveform(0, 3.3)

    def _update_pwm_waveform(self, duty_pct: int, vdda: float = 3.3) -> None:
        duty = max(0, min(100, int(duty_pct)))
        if duty == self._last_duty and self._pwm_curve.xData is not None and len(self._pwm_curve.xData) > 0:
            return
        self._last_duty = duty

        period_us = 100.0
        cycles = 4
        xs: list[float] = []
        ys: list[float] = []

        if duty <= 0:
            xs = [0.0, cycles * period_us]
            ys = [0.0, 0.0]
        elif duty >= 100:
            xs = [0.0, cycles * period_us]
            ys = [vdda, vdda]
        else:
            on_us = period_us * (duty / 100.0)
            for c in range(cycles):
                t_start = c * period_us
                t_fall = t_start + on_us
                t_end = t_start + period_us
                xs.extend([t_start, t_start, t_fall, t_fall, t_end])
                ys.extend([0.0, vdda, vdda, 0.0, 0.0])

        self._pwm_curve.setData(np.asarray(xs, dtype=float), np.asarray(ys, dtype=float))

    def _set_metrics_text(self, txt: str) -> None:
        if txt != self._last_metrics_text:
            self._last_metrics_text = txt
            self._metrics_label.setText(txt)

    def update_verification(
        self,
        pwm_duty: int,
        expected_v: float,
        measured_v: float | None,
        rc_settling: bool = False,
        verification_status: str = "",
        vdda: float = 3.3,
        tolerance_v: float = 0.15,
        timestamp: float | None = None,
    ) -> None:
        """Update PWM waveform immediately and append RC filter expected vs measured sample."""
        duty = max(0, min(100, int(pwm_duty)))
        self._update_pwm_waveform(duty, vdda=vdda)

        now = float(timestamp) if timestamp is not None else time.monotonic()
        if self._t0 is None or now < self._t0:
            self._t0 = now
            self._t_hist.clear()
            self._exp_hist.clear()
            self._meas_hist.clear()
            self._last_rc_x_range = None
        rel_t = now - self._t0
        if self._t_hist and rel_t < self._t_hist[-1]:
            self._t0 = now
            self._t_hist.clear()
            self._exp_hist.clear()
            self._meas_hist.clear()
            self._last_rc_x_range = None
            rel_t = 0.0

        self._t_hist.append(rel_t)
        self._exp_hist.append(float(expected_v))
        self._meas_hist.append(float(measured_v) if measured_v is not None else float("nan"))

        t_arr = np.asarray(self._t_hist, dtype=float)
        exp_arr = np.asarray(self._exp_hist, dtype=float)
        meas_arr = np.asarray(self._meas_hist, dtype=float)

        self._exp_curve.setData(t_arr, exp_arr)
        self._meas_curve.setData(t_arr, meas_arr)

        if t_arr.size > 1:
            t_max = float(t_arr[-1])
            t_min = max(0.0, t_max - 30.0)
            xr = (t_min, max(t_min + 10.0, t_max))
            if (
                self._last_rc_x_range is None
                or abs(xr[0] - self._last_rc_x_range[0]) > 1e-3
                or abs(xr[1] - self._last_rc_x_range[1]) > 1e-3
            ):
                self._last_rc_x_range = xr
                self._rc_plot.setXRange(xr[0], xr[1], padding=0.02)

        if measured_v is None:
            self._set_metrics_text(
                f"PA8 Duty: {duty}%  |  Theoretical V: {expected_v:.3f} V  |  TIM1: 1 kHz"
            )
            if duty > 0:
                self._status_pill.set_status(f"PA8 Active ({duty}%)", tone="success")
            else:
                self._status_pill.set_status("Standby", tone="neutral")
            return

        err_mv = (float(measured_v) - float(expected_v)) * 1000.0
        meas_str = f"{measured_v:.3f} V"
        err_str = f"{err_mv:+.0f} mV"
        self._set_metrics_text(
            f"Duty: {duty}%  |  Exp: {expected_v:.3f} V  |  Meas: {meas_str}  |  Err: {err_str}"
        )

        if rc_settling:
            self._status_pill.set_status("Settling (600ms)", tone="warning")
        else:
            status_l = (verification_status or "").strip().lower()
            if "out" in status_l or "fail" in status_l or abs(float(measured_v) - float(expected_v)) > tolerance_v:
                self._status_pill.set_status("Out of Tolerance", tone="error")
            else:
                self._status_pill.set_status("Verified", tone="success")

    update_data = update_verification
