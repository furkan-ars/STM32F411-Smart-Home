"""Single-page animated BlackPill control station aligned 1-to-1 with embedded_final3."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QCloseEvent, QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from communication.protocol import CurtainMode
from resources.icons.icon_factory import get_icon
from resources.themes.theme_manager import build_stylesheet, get_palette, normalize_theme_name
from ui._common import fmt_num, get_theme, make_card, make_scroll_page, set_active_prop
from widgets.chart_widget import LiveChartWidget
from widgets.curtain_animation import CurtainAnimationWidget
from widgets.fan_animation import FanAnimationWidget
from widgets.modern_slider import ModernSlider, SegmentedControl
from widgets.sensor_card import SensorCard
from widgets.status_indicator import HardwareLedWidget, StatusPill


class _LdrBarWidget(QWidget):
    """Crisp anti-aliased horizontal progress bar for 12-bit LDR ADC (0..4095)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value = 0
        self._max_value = 4095
        self._theme = "dark"
        self.setFixedHeight(10)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, raw_adc: int | None) -> None:
        next_val = max(0, min(self._max_value, int(raw_adc))) if raw_adc is not None else 0
        if next_val == self._value:
            return
        self._value = next_val
        self.update()

    def set_theme(self, theme_name: str) -> None:
        norm = normalize_theme_name(theme_name)
        if norm == self._theme:
            return
        self._theme = norm
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = get_palette(self._theme)

        w = float(self.width())
        h = float(self.height())
        if w <= 4 or h <= 4:
            return

        rect = QRectF(0.0, 0.0, w, h)
        bg = QColor(p["bg_surface"] if self._theme == "dark" else "#E2E8F0")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, h / 2.0, h / 2.0)

        ratio = max(0.0, min(1.0, self._value / float(self._max_value)))
        if ratio > 0.005:
            fill_w = max(h, w * ratio)
            painter.setBrush(QColor(p["accent"]))
            painter.drawRoundedRect(QRectF(0.0, 0.0, min(w, fill_w), h), h / 2.0, h / 2.0)


class SinglePageWindow(QMainWindow):
    """Single-page animated dashboard matching embedded_final3 (Fan PA8 + 3 LEDs + 3 Charts + Servo)."""

    APP_VERSION = "v3.0.0"

    def __init__(self, app_state: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app_state = app_state
        self._theme = normalize_theme_name(get_theme(app_state))
        raw_lang = str((getattr(app_state, "settings", None) or {}).get("language", "tr")).strip().lower()
        self._lang = "en" if raw_lang == "en" else "tr"
        self._updating_ui = False

        self._curtain_mode = CurtainMode.AUTO
        self._commanded_pos = 100
        self._estop_active = False

        # Cached telemetry state to keep repaints minimal
        self._conn_status = getattr(app_state, "connection_status", "DISCONNECTED")
        self._conn_detail = ""
        self._last_conn_btn_obj: str | None = None
        self._last_safety_state: tuple[bool, str, str] | None = None
        self._last_bme_ok = False
        self._last_adc_ok = False
        self._last_temp_c: Optional[float] = None
        self._last_light_pct: Optional[float] = None
        self._last_servo_ang: float = 90.0
        self._last_curtain_pos: int = 50
        self._last_green_led: Optional[bool] = None
        self._last_red_led: Optional[bool] = None
        self._last_pa8_pwm: Optional[int] = None
        self._last_exp_v: float = 0.0
        self._last_rx_text: str = "—"

        self.setMinimumSize(1120, 720)
        self.resize(1420, 880)

        self._build_ui()
        self._connect_signals()
        self._populate_ports()
        self._apply_theme(self._theme)
        self._retranslate()
        self._on_connection_changed(self._conn_status, "")

        if getattr(app_state, "current_telemetry", None) is not None:
            self.update_telemetry(app_state.current_telemetry)
        if getattr(app_state, "current_diagnostics", None) is not None:
            self.update_diagnostics(app_state.current_diagnostics)

    def _tr(self, tr_text: str, en_text: str) -> str:
        return en_text if self._lang == "en" else tr_text

    @staticmethod
    def _make_kv_box(caption_text: str, value_text: str) -> tuple[QFrame, QLabel, QLabel]:
        box = make_card("subcard")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(6)
        cap = QLabel(caption_text)
        cap.setProperty("muted", "true")
        cap.setStyleSheet("font-size: 11px; font-weight: 600;")
        val = QLabel(value_text)
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setStyleSheet("font-size: 12px; font-weight: 700;")
        lay.addWidget(cap, 1)
        lay.addWidget(val, 0)
        return box, cap, val

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_outer = QVBoxLayout(central)
        root_outer.setContentsMargins(0, 0, 0, 0)
        root_outer.setSpacing(0)

        # --- Top Bar ---
        self._topbar = QFrame()
        self._topbar.setObjectName("topbar")
        self._topbar.setFixedHeight(54)
        tb_l = QHBoxLayout(self._topbar)
        tb_l.setContentsMargins(16, 6, 16, 6)
        tb_l.setSpacing(8)

        self._brand_icon = QLabel()
        self._brand_icon.setFixedSize(22, 22)
        tb_l.addWidget(self._brand_icon)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        self._title_lbl = QLabel("BlackPill İzleme Paneli")
        self._title_lbl.setStyleSheet("font-size: 16px; font-weight: 800;")
        self._sub_lbl = QLabel("STM32F411 · Fan, Perde & Sensörler")
        self._sub_lbl.setProperty("muted", "true")
        self._sub_lbl.setStyleSheet("font-size: 11px;")
        title_col.addWidget(self._title_lbl)
        title_col.addWidget(self._sub_lbl)
        tb_l.addLayout(title_col)

        self._conn_pill = StatusPill("Bağlı değil", "neutral")
        tb_l.addWidget(self._conn_pill)

        tb_l.addStretch(1)

        self._port_lbl = QLabel("COM portu")
        self._port_lbl.setProperty("muted", "true")
        self._port_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
        tb_l.addWidget(self._port_lbl)

        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(130)
        self._port_combo.setMaximumWidth(210)
        self._port_combo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        tb_l.addWidget(self._port_combo)

        self._refresh_btn = QPushButton("Yenile")
        self._refresh_btn.setObjectName("ghostBtn")
        self._refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        tb_l.addWidget(self._refresh_btn)

        self._connect_btn = QPushButton("Bağlan")
        self._connect_btn.setObjectName("primaryBtn")
        self._connect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        tb_l.addWidget(self._connect_btn)

        self._lang_btn = QPushButton("EN")
        self._lang_btn.setObjectName("ghostBtn")
        self._lang_btn.setFixedWidth(44)
        self._lang_btn.setToolTip("Switch language (TR / EN)")
        self._lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        tb_l.addWidget(self._lang_btn)

        self._theme_btn = QPushButton("Açık")
        self._theme_btn.setObjectName("ghostBtn")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        tb_l.addWidget(self._theme_btn)

        self._hw_safety_pill = StatusPill("PB12 STOP / PB13 ARM", "neutral")
        tb_l.addWidget(self._hw_safety_pill)

        root_outer.addWidget(self._topbar)

        # --- Main Content ---
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(10)

        # Row 1: 4 KPI Cards (Temperature, Pressure, LDR Light, Servo Target)
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        self._card_temp = SensorCard("SICAKLIK", "°C", "BME280 · I2C1", "thermometer", "accent")
        self._card_pressure = SensorCard("BASINÇ", "hPa", "BME280 · I2C1", "gauge", "purple")
        self._card_light = SensorCard("IŞIK · ADC", "", "LDR · ADC1 PA1", "sun", "warning")
        self._card_servo = SensorCard("SERVO HEDEFİ", "°", "Perde · PB8 TIM4", "curtain", "cooling")
        for c in (self._card_temp, self._card_pressure, self._card_light, self._card_servo):
            row1.addWidget(c, 1)
        root.addLayout(row1)

        # Row 2: 3 Realistic Glowing 3D Hardware LEDs (PB14, PB15, PA8)
        led_card = make_card("card")
        led_card.setFixedHeight(62)
        led_l = QHBoxLayout(led_card)
        led_l.setContentsMargins(18, 4, 18, 4)
        led_l.setSpacing(18)

        self._led_pb14 = HardwareLedWidget("PB14 · Çalışıyor", on_color="#22C55E", initial_status="—")
        self._led_pb15 = HardwareLedWidget("PB15 · Hata", on_color="#EF4444", initial_status="—")
        self._led_pa8 = HardwareLedWidget("PA8 · RC PWM", on_color="#38BDF8", initial_status="—")
        led_l.addWidget(self._led_pb14, 1)
        led_l.addWidget(self._led_pb15, 1)
        led_l.addWidget(self._led_pa8, 1)
        root.addWidget(led_card)

        # Row 3: Side-by-side 60 FPS Animated Fan (PA8 PWM) & Curtain/Servo Control Cards
        row3 = QHBoxLayout()
        row3.setSpacing(10)

        # Left Card: Akıllı Fan · PA8 PWM (100% real STM32 firmware output, zero fake controls)
        fan_card = make_card("card")
        fan_card.setMinimumHeight(252)
        fn_l = QVBoxLayout(fan_card)
        fn_l.setContentsMargins(14, 12, 14, 12)
        fn_l.setSpacing(8)

        fn_hdr = QHBoxLayout()
        fn_hdr.setSpacing(8)
        self._fan_icon = QLabel()
        self._fan_icon.setFixedSize(18, 18)
        self._fan_title = QLabel("Akıllı Fan · PA8 PWM")
        self._fan_title.setStyleSheet("font-size: 14px; font-weight: 700;")
        self._fan_title.setMinimumWidth(0)
        fn_hdr.addWidget(self._fan_icon)
        fn_hdr.addWidget(self._fan_title, 1)

        self._fan_status_pill = StatusPill("Bağlı değil", "neutral")
        fn_hdr.addWidget(self._fan_status_pill)
        fn_l.addLayout(fn_hdr)

        fn_body = QHBoxLayout()
        fn_body.setSpacing(0)

        self._fan_anim = FanAnimationWidget()
        self._fan_anim.setMinimumHeight(192)
        self._fan_anim.setMaximumHeight(232)
        fn_body.addWidget(self._fan_anim, 1)

        fn_l.addLayout(fn_body, 1)
        row3.addWidget(fan_card, 1)

        # Right Card: Curtain & Servo Control
        curtain_card = make_card("card")
        curtain_card.setMinimumHeight(252)
        cu_l = QVBoxLayout(curtain_card)
        cu_l.setContentsMargins(14, 12, 14, 12)
        cu_l.setSpacing(6)

        cu_hdr = QHBoxLayout()
        cu_hdr.setSpacing(8)
        self._cu_icon = QLabel()
        self._cu_icon.setFixedSize(18, 18)
        self._cu_title = QLabel("Perde & Servo Kontrolü")
        self._cu_title.setStyleSheet("font-size: 14px; font-weight: 700;")
        self._cu_title.setMinimumWidth(0)
        cu_hdr.addWidget(self._cu_icon)
        cu_hdr.addWidget(self._cu_title, 1)

        self._stop_lock_pill = StatusPill("Mod seç · PWM kapalı", "warning")
        self._stop_lock_pill.setVisible(False)
        cu_hdr.addWidget(self._stop_lock_pill)

        self._cu_mode_seg = SegmentedControl([("auto", "OTOMATİK"), ("manual", "MANUEL")], selected_key="auto")
        cu_hdr.addWidget(self._cu_mode_seg)
        cu_l.addLayout(cu_hdr)

        cu_body = QHBoxLayout()
        cu_body.setSpacing(12)

        self._curtain_anim = CurtainAnimationWidget()
        self._curtain_anim.setMinimumHeight(172)
        self._curtain_anim.setMaximumHeight(208)
        cu_body.addWidget(self._curtain_anim, 5)

        cu_ctrl = QVBoxLayout()
        cu_ctrl.setSpacing(6)

        pos_hdr = QHBoxLayout()
        self._cu_pos_lbl = QLabel("Açıklık: %50")
        self._cu_pos_lbl.setStyleSheet("font-size: 12px; font-weight: 700;")
        self._cu_angle_lbl = QLabel("Açı: 90°")
        self._cu_angle_lbl.setProperty("muted", "true")
        self._cu_angle_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        pos_hdr.addWidget(self._cu_pos_lbl, 1)
        pos_hdr.addWidget(self._cu_angle_lbl)
        cu_ctrl.addLayout(pos_hdr)

        self._cu_slider = ModernSlider(0, 100, 50)
        cu_ctrl.addWidget(self._cu_slider)

        ang_row = QHBoxLayout()
        ang_row.setSpacing(6)
        self._ang_spin_lbl = QLabel("Hedef açı (0–180°)")
        self._ang_spin_lbl.setProperty("muted", "true")
        self._ang_spin_lbl.setStyleSheet("font-size: 11px;")
        self._angle_spin = QSpinBox()
        self._angle_spin.setRange(0, 180)
        self._angle_spin.setSingleStep(5)
        self._angle_spin.setSuffix("°")
        self._angle_spin.setValue(90)
        self._send_angle_btn = QPushButton("Açıyı gönder")
        self._send_angle_btn.setObjectName("ghostBtn")
        self._send_angle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ang_row.addWidget(self._ang_spin_lbl)
        ang_row.addWidget(self._angle_spin)
        ang_row.addWidget(self._send_angle_btn, 1)
        cu_ctrl.addLayout(ang_row)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(5)
        self._servo_preset_btns: dict[int, QPushButton] = {}
        for deg in (30, 90, 150):
            b = QPushButton(f"{deg}°")
            b.setObjectName("quickBtn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumWidth(0)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _c=False, d=deg: self._on_servo_angle_requested(d))
            self._servo_preset_btns[deg] = b
            preset_row.addWidget(b)
        self._btn_auto_return = QPushButton("Otomatik · LDR")
        self._btn_auto_return.setObjectName("primaryBtn")
        self._btn_auto_return.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_auto_return.setMinimumWidth(0)
        self._btn_auto_return.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        preset_row.addWidget(self._btn_auto_return)
        cu_ctrl.addLayout(preset_row)

        ldr_hdr = QHBoxLayout()
        self._ldr_bar_lbl = QLabel("LDR ışık seviyesi")
        self._ldr_bar_lbl.setProperty("muted", "true")
        self._ldr_bar_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        self._ldr_bar_val = QLabel("0 / 4095")
        self._ldr_bar_val.setProperty("muted", "true")
        self._ldr_bar_val.setStyleSheet("font-size: 11px; font-weight: 600;")
        ldr_hdr.addWidget(self._ldr_bar_lbl, 1)
        ldr_hdr.addWidget(self._ldr_bar_val)
        cu_ctrl.addLayout(ldr_hdr)

        self._ldr_bar = _LdrBarWidget()
        cu_ctrl.addWidget(self._ldr_bar)

        self._cmd_feedback_lbl = QLabel("")
        self._cmd_feedback_lbl.setProperty("muted", "true")
        self._cmd_feedback_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        cu_ctrl.addWidget(self._cmd_feedback_lbl)
        cu_ctrl.addStretch(1)

        cu_body.addLayout(cu_ctrl, 4)
        cu_l.addLayout(cu_body, 1)
        row3.addWidget(curtain_card, 1)

        root.addLayout(row3, 5)

        # Row 4: 3 Synchronized Smooth 30 FPS Rolling -60..0 Charts
        row4 = QHBoxLayout()
        row4.setSpacing(10)

        self._temp_chart = LiveChartWidget(
            "Sıcaklık · Son 60s",
            "°C",
            "",
            [("temp", "accent", False)],
            show_legend=False,
            fixed_negative_window=True,
            bottom_label="Süre (s)",
            reference_lines=[(30.0, "heating", "30°C")],
        )
        self._press_chart = LiveChartWidget(
            "Basınç · Son 60s",
            "hPa",
            "",
            [("pressure", "purple", False)],
            show_legend=False,
            fixed_negative_window=True,
            bottom_label="Süre (s)",
        )
        self._ldr_chart = LiveChartWidget(
            "LDR Işık · Son 60s",
            "ADC",
            "",
            [("ldr", "warning", False)],
            show_legend=False,
            fixed_negative_window=True,
            bottom_label="Süre (s)",
            reference_lines=[(1400.0, "text_secondary", ""), (3800.0, "text_secondary", "")],
            fixed_y_range=(0.0, 4200.0),
        )
        self._ldr_chart.get_plot_widget().getPlotItem().getAxis("left").setTicks(
            [[(0, "0"), (1400, "1400"), (3800, "3800"), (4095, "4095")]]
        )

        x_ticks = [[(-50, "-50s"), (-40, "-40s"), (-30, "-30s"), (-20, "-20s"), (-10, "-10s")]]
        for chart in (self._temp_chart, self._press_chart, self._ldr_chart):
            chart.set_window_seconds(60)
            chart.get_plot_widget().getPlotItem().getAxis("bottom").setTicks(x_ticks)
            chart.setMinimumHeight(225)
            chart.setMaximumHeight(290)
            row4.addWidget(chart, 1)

        root.addLayout(row4, 4)

        # Compact Bottom Strip
        footer = make_card("subcard")
        footer.setFixedHeight(28)
        ft_l = QHBoxLayout(footer)
        ft_l.setContentsMargins(12, 2, 12, 2)
        ft_l.setSpacing(16)
        self._f_proto_lbl = QLabel("STM32F411 BlackPill · USB CDC ASCII · 11-Token Protokol")
        self._f_proto_lbl.setProperty("muted", "true")
        self._f_proto_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        self._f_rx_lbl = QLabel("Son RX: —")
        self._f_rx_lbl.setProperty("muted", "true")
        self._f_rx_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        self._f_ver_lbl = QLabel(self.APP_VERSION)
        self._f_ver_lbl.setProperty("muted", "true")
        self._f_ver_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")

        ft_l.addWidget(self._f_proto_lbl)
        ft_l.addStretch(1)
        ft_l.addWidget(self._f_rx_lbl)
        ft_l.addWidget(self._f_ver_lbl)
        root.addWidget(footer)

        root_outer.addWidget(make_scroll_page(content), 1)
        self._sync_curtain_controls()

    def _connect_signals(self) -> None:
        self._refresh_btn.clicked.connect(self._populate_ports)
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        self._lang_btn.clicked.connect(self._toggle_language)
        self._theme_btn.clicked.connect(self._toggle_theme)

        # Curtain / Servo
        self._cu_mode_seg.selection_changed.connect(self._on_curtain_mode_selected)
        self._cu_slider.sliderMoved.connect(self._on_curtain_slider_moved)
        self._cu_slider.sliderReleased.connect(self._on_curtain_slider_released)
        self._cu_slider.valueChanged.connect(self._on_curtain_value_changed)
        self._send_angle_btn.clicked.connect(lambda: self._on_servo_angle_requested(self._angle_spin.value()))
        self._btn_auto_return.clicked.connect(self._on_return_auto_clicked)

        # AppState
        if hasattr(self.app_state, "telemetry_updated"):
            self.app_state.telemetry_updated.connect(self.update_telemetry)
        if hasattr(self.app_state, "diagnostics_updated"):
            self.app_state.diagnostics_updated.connect(self.update_diagnostics)
        if hasattr(self.app_state, "connection_changed"):
            self.app_state.connection_changed.connect(self._on_connection_changed)
        if hasattr(self.app_state, "estop_changed"):
            self.app_state.estop_changed.connect(self._on_estop_changed)
        if hasattr(self.app_state, "command_feedback"):
            self.app_state.command_feedback.connect(self._on_command_feedback)
        if hasattr(self.app_state, "theme_changed"):
            self.app_state.theme_changed.connect(self._apply_theme)
        if hasattr(self.app_state, "language_changed"):
            self.app_state.language_changed.connect(self._on_language_changed)

    # --- Connection / Ports / Theme / Language ---

    def _populate_ports(self) -> None:
        current = self._port_combo.currentData()
        self._port_combo.clear()
        ports = self.app_state.refresh_ports() if hasattr(self.app_state, "refresh_ports") else []
        if not ports:
            self._port_combo.addItem(self._tr("USB Port Yok", "No USB Port"), "")
        else:
            for dev, desc in ports:
                label = f"{dev} ({desc})" if desc and desc != dev else dev
                self._port_combo.addItem(label, dev)
            if current:
                idx = self._port_combo.findData(current)
                if idx >= 0:
                    self._port_combo.setCurrentIndex(idx)

    def inject_virtual_port_and_connect(
        self,
        port: str,
        label: str = "STM32F411 Virtual USB-CDC (ASCII)",
        serial_factory: Any = None,
    ) -> None:
        if not port:
            return
        display = f"{port} ({label})" if label and label != port else port
        existing = self._port_combo.findData(port)
        if existing >= 0:
            self._port_combo.setCurrentIndex(existing)
        else:
            if self._port_combo.count() == 1 and not self._port_combo.currentData():
                self._port_combo.clear()
            self._port_combo.insertItem(0, display, port)
            self._port_combo.setCurrentIndex(0)
        if hasattr(self.app_state, "connect_device"):
            self.app_state.connect_device(str(port), serial_factory=serial_factory)

    def _on_connect_clicked(self) -> None:
        status = getattr(self.app_state, "connection_status", "DISCONNECTED")
        if status == "CONNECTED":
            if hasattr(self.app_state, "disconnect_device"):
                self.app_state.disconnect_device()
        else:
            port = self._port_combo.currentData()
            if port and hasattr(self.app_state, "connect_device"):
                self.app_state.connect_device(str(port))

    def _on_connection_changed(self, status: str, detail: str) -> None:
        self._conn_status = (status or "DISCONNECTED").upper()
        self._conn_detail = detail or ""
        port_short = str(self._conn_detail).split("/")[-1]
        if self._conn_status == "SIMULATION":
            self._conn_pill.set_status(self._tr("Simülasyon", "Simulation"), "warning")
            self._port_combo.clear()
            self._port_combo.addItem("DEMO", "")
            self._refresh_btn.setEnabled(False)
            self._port_combo.setEnabled(False)
            self._connect_btn.setEnabled(False)
            btn_text = self._tr("Demo modu", "Demo mode")
            btn_obj = "ghostBtn"
        elif self._conn_status == "CONNECTED":
            label = f"{port_short} · {self._tr('Çevrimiçi', 'Online')}" if port_short else self._tr("Çevrimiçi", "Online")
            self._conn_pill.set_status(label, "success")
            btn_text = self._tr("Bağlantıyı kes", "Disconnect")
            btn_obj = "dangerBtn"
        elif self._conn_status == "TIMEOUT":
            self._conn_pill.set_status(self._tr("Zaman Aşımı", "Timeout"), "warning")
            btn_text = self._tr("Bağlantıyı kes", "Disconnect")
            btn_obj = "dangerBtn"
        elif self._conn_status == "ERROR":
            self._conn_pill.set_status(self._tr("Bağlantı Hatası", "Error"), "error")
            btn_text = self._tr("Bağlan", "Connect")
            btn_obj = "primaryBtn"
        else:
            self._conn_pill.set_status(self._tr("Bağlı değil", "Disconnected"), "neutral")
            btn_text = self._tr("Bağlan", "Connect")
            btn_obj = "primaryBtn"

        if self._connect_btn.text() != btn_text:
            self._connect_btn.setText(btn_text)
        if btn_obj != self._last_conn_btn_obj:
            self._last_conn_btn_obj = btn_obj
            self._connect_btn.setObjectName(btn_obj)
            style = self._connect_btn.style()
            if style is not None:
                style.unpolish(self._connect_btn)
                style.polish(self._connect_btn)

        if self._conn_status != "CONNECTED":
            self._last_green_led = None
            self._last_red_led = None
            self._last_pa8_pwm = None
            self._fan_anim.set_fan_state(None, None, stopped=False)
            self._refresh_led_strip()
            self._refresh_fan_panel()

        self._sync_curtain_controls()
        self._update_safety_ui(force=True)

    def _toggle_theme(self) -> None:
        next_theme = "light" if self._theme == "dark" else "dark"
        if hasattr(self.app_state, "update_settings"):
            self.app_state.update_settings({"theme": next_theme})
        else:
            self._apply_theme(next_theme)

    def _toggle_language(self) -> None:
        next_lang = "en" if self._lang == "tr" else "tr"
        if hasattr(self.app_state, "update_settings"):
            self.app_state.update_settings({"language": next_lang})
        else:
            self._on_language_changed(next_lang)

    def _on_language_changed(self, lang: str) -> None:
        norm = "en" if str(lang).strip().lower() == "en" else "tr"
        if norm != self._lang:
            self._lang = norm
        self._retranslate()

    # --- Safety Status Indicator (Hardware PB12 STOP / PB13 ARM) ---

    def _on_estop_changed(self, active: bool, _confirmed: bool) -> None:
        self._estop_active = bool(active)
        self._sync_curtain_controls()
        self._update_safety_ui()

    def _on_command_feedback(self, status: str, cmd_name: str) -> None:
        st = (status or "").upper()
        cmd = (cmd_name or "").upper()
        p = get_palette(self._theme)
        if st == "STOP":
            txt = self._tr(
                "Servo durdu — açmak için kartta PB13'e bas.",
                "Servo stopped — press PB13 on board to arm.",
            )
            col = p["warning"]
        elif st == "RANGE":
            txt = self._tr("Açı 0–180° arasında olmalı.", "Angle must be between 0–180°.")
            col = p["warning"]
        elif st == "BAD_CMD":
            txt = self._tr("Kart komutu tanımadı.", "Board rejected command.")
            col = p["error"]
        elif st == "OK" and cmd in ("SET", "AUTO"):
            txt = self._tr(
                "Otomatik LDR moduna geçildi." if cmd == "AUTO" else "Servo komutu uygulandı.",
                "Switched to Auto LDR mode." if cmd == "AUTO" else "Servo command applied.",
            )
            col = p["success"]
        else:
            return
        self._cmd_feedback_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {col};")
        self._cmd_feedback_lbl.setText(txt)

    def _update_safety_ui(self, force: bool = False) -> None:
        is_connected = self._conn_status in ("CONNECTED", "SIMULATION")
        self._stop_lock_pill.setVisible(is_connected and self._estop_active)
        state_key = (is_connected, self._estop_active, self._theme, self._lang)
        if not force and state_key == self._last_safety_state:
            return
        self._last_safety_state = state_key
        if not is_connected:
            self._hw_safety_pill.set_status("PB12 STOP / PB13 ARM", "neutral")
        elif self._estop_active:
            self._hw_safety_pill.set_status(
                self._tr("STOP Kilitli · PB13'e Bas", "STOP Latched · Press PB13"),
                "error",
            )
        else:
            self._hw_safety_pill.set_status(
                self._tr("Sistem Aktif · PB12: STOP", "Armed · PB12: STOP"),
                "success",
            )

    # --- Curtain / Servo Actions ---

    def _on_curtain_mode_selected(self, key: str) -> None:
        if self._updating_ui:
            return
        is_auto = key == "auto"
        self._curtain_mode = CurtainMode.AUTO if is_auto else CurtainMode.MANUAL
        self._sync_curtain_controls()
        if hasattr(self.app_state, "set_curtain_mode"):
            self.app_state.set_curtain_mode(is_auto)

    def _on_return_auto_clicked(self) -> None:
        self._curtain_mode = CurtainMode.AUTO
        self._cu_mode_seg.set_selected("auto", emit=False)
        self._sync_curtain_controls()
        if hasattr(self.app_state, "set_curtain_mode"):
            self.app_state.set_curtain_mode(True)

    def _update_curtain_pos_labels(self, pos_pct: int, angle: float) -> None:
        pos_txt = self._tr(f"Açıklık: %{pos_pct}", f"Opening: {pos_pct}%")
        ang_txt = self._tr(f"Açı: {angle:.0f}°", f"Angle: {angle:.0f}°")
        if self._cu_pos_lbl.text() != pos_txt:
            self._cu_pos_lbl.setText(pos_txt)
        if self._cu_angle_lbl.text() != ang_txt:
            self._cu_angle_lbl.setText(ang_txt)

    def _on_servo_angle_requested(self, deg: int) -> None:
        angle = max(0, min(180, int(deg)))
        pos_pct = max(0, min(100, int(round(angle / 1.8))))
        if self._curtain_mode != CurtainMode.MANUAL:
            self._curtain_mode = CurtainMode.MANUAL
            self._cu_mode_seg.set_selected("manual", emit=False)
            self._sync_curtain_controls()

        self._updating_ui = True
        try:
            self._cu_slider.setValue(pos_pct)
            self._angle_spin.setValue(angle)
        finally:
            self._updating_ui = False

        self._commanded_pos = pos_pct
        self._last_curtain_pos = pos_pct
        self._last_servo_ang = float(angle)
        self._update_curtain_pos_labels(pos_pct, float(angle))
        self._curtain_anim.set_target_position(pos_pct)
        self._sync_servo_presets(angle)
        if hasattr(self.app_state, "set_servo_angle"):
            self.app_state.set_servo_angle(angle)
        elif hasattr(self.app_state, "set_curtain_position"):
            self.app_state.set_curtain_position(pos_pct)

    def _on_curtain_slider_moved(self, val: int) -> None:
        angle = int(round(val * 1.8))
        self._commanded_pos = int(val)
        self._last_curtain_pos = int(val)
        self._last_servo_ang = float(angle)
        self._update_curtain_pos_labels(int(val), float(angle))
        if not self._angle_spin.hasFocus():
            self._angle_spin.setValue(angle)
        self._curtain_anim.set_target_position(val)
        self._sync_servo_presets(angle)
        if hasattr(self.app_state, "preview_curtain_position") and not self._updating_ui:
            self.app_state.preview_curtain_position(int(val))

    def _on_curtain_slider_released(self) -> None:
        if hasattr(self.app_state, "set_curtain_position") and not self._updating_ui:
            self.app_state.set_curtain_position(int(self._cu_slider.value()))

    def _on_curtain_value_changed(self, val: int) -> None:
        if not self._updating_ui and not self._cu_slider.isSliderDown():
            angle = int(round(val * 1.8))
            self._commanded_pos = int(val)
            self._last_curtain_pos = int(val)
            self._last_servo_ang = float(angle)
            self._update_curtain_pos_labels(int(val), float(angle))
            if not self._angle_spin.hasFocus():
                self._angle_spin.setValue(angle)
            self._curtain_anim.set_target_position(val)
            self._sync_servo_presets(angle)
            if hasattr(self.app_state, "set_curtain_position"):
                self.app_state.set_curtain_position(int(val))

    def _sync_curtain_controls(self) -> None:
        connected = self._conn_status in ("CONNECTED", "SIMULATION")
        can_manual = connected and (not self._estop_active)
        self._cu_mode_seg.setEnabled(can_manual)
        self._cu_slider.setEnabled(can_manual and self._curtain_mode == CurtainMode.MANUAL)
        self._send_angle_btn.setEnabled(can_manual)
        for btn in self._servo_preset_btns.values():
            btn.setEnabled(can_manual)
        self._btn_auto_return.setEnabled(connected)

    def _sync_servo_presets(self, angle: int) -> None:
        for deg, btn in self._servo_preset_btns.items():
            set_active_prop(btn, abs(angle - deg) <= 2)

    # --- Localized Dynamic Refresh Helpers ---

    def _refresh_led_strip(self) -> None:
        # PB14 Green LED
        if self._last_green_led is None:
            self._led_pb14.set_state(0.0, "—", active=False)
        elif self._last_green_led:
            self._led_pb14.set_state(1.0, self._tr("Açık", "On"), active=True)
        else:
            self._led_pb14.set_state(0.0, self._tr("Kapalı", "Off"), active=False)

        # PB15 Red LED
        if self._last_red_led is None:
            self._led_pb15.set_state(0.0, "—", active=False)
        elif self._last_red_led:
            self._led_pb15.set_state(1.0, self._tr("Hata", "Fault"), active=True)
        else:
            self._led_pb15.set_state(0.0, self._tr("Kapalı", "Off"), active=False)

        # PA8 Blue RC PWM LED (glow intensity proportional to pa8_pwm / 100)
        if self._last_pa8_pwm is None:
            self._led_pa8.set_state(0.0, "—", active=False)
        else:
            pwm_lvl = max(0.0, min(1.0, self._last_pa8_pwm / 100.0))
            pwm_txt = f"PWM %{self._last_pa8_pwm}" if self._lang == "tr" else f"PWM {self._last_pa8_pwm}%"
            self._led_pa8.set_state(pwm_lvl, pwm_txt, active=(self._last_pa8_pwm > 0))

    def _refresh_fan_panel(self) -> None:
        if self._conn_status not in ("CONNECTED", "SIMULATION") or self._last_pa8_pwm is None:
            self._fan_status_pill.set_status(self._tr("Bağlı değil", "Disconnected"), "neutral")
            return

        if self._last_pa8_pwm > 0:
            self._fan_status_pill.set_status(
                self._tr(f"Aktif · PWM %{self._last_pa8_pwm}", f"Active · PWM {self._last_pa8_pwm}%"),
                "cooling",
            )
        else:
            self._fan_status_pill.set_status(self._tr("Kapalı · %0", "Off · 0%"), "neutral")

    def _refresh_dynamic_texts(self) -> None:
        if self._last_adc_ok and self._last_light_pct is not None:
            light_sub = (
                f"%{self._last_light_pct:.0f} · LDR PA1"
                if self._lang == "tr"
                else f"{self._last_light_pct:.0f}% · LDR PA1"
            )
            self._card_light.set_labels(self._tr("IŞIK · ADC", "LIGHT · ADC"), light_sub, "")
        else:
            self._card_light.set_labels(self._tr("IŞIK · ADC", "LIGHT · ADC"), "LDR · ADC1 PA1", "")

        mode_str = (
            self._tr("OTOMATİK", "AUTO")
            if self._curtain_mode == CurtainMode.AUTO
            else self._tr("MANUEL", "MANUAL")
        )
        curtain_sub = (
            f"Perde %{self._last_curtain_pos} · {mode_str}"
            if self._lang == "tr"
            else f"Curtain {self._last_curtain_pos}% · {mode_str}"
        )
        self._card_servo.set_labels(self._tr("SERVO HEDEFİ", "SERVO TARGET"), curtain_sub, "°")
        self._update_curtain_pos_labels(self._last_curtain_pos, self._last_servo_ang)
        self._refresh_led_strip()
        self._refresh_fan_panel()

        rx_txt = self._tr(f"Son RX: {self._last_rx_text}", f"Last RX: {self._last_rx_text}")
        if self._f_rx_lbl.text() != rx_txt:
            self._f_rx_lbl.setText(rx_txt)

    def _translate_motion(self, motion_st: str) -> str:
        low = (motion_st or "").strip().lower()
        if "stop" in low:
            return self._tr("Durdu (E-Stop)", "Stopped (E-Stop)")
        if "open" in low:
            return self._tr("Açılıyor", "Opening")
        if "clos" in low:
            return self._tr("Kapanıyor", "Closing")
        return self._tr("Hedefte", "Target reached")

    # --- Telemetry & Diagnostics Updates ---

    def update_telemetry(self, frame: Any) -> None:
        self._updating_ui = True
        try:
            bme_ok = bool(getattr(frame, "bme_valid", False))
            adc_ok = bool(getattr(frame, "adc_valid", False))
            temp_c = getattr(frame, "temp_c", None)
            press_val = getattr(frame, "pressure_hpa", None)
            ldr_raw = getattr(frame, "ldr_raw", None)
            light_pct = getattr(frame, "light_pct", None)
            servo_ang = float(getattr(frame, "servo_angle_deg", 0.0))
            curtain_pos = int(getattr(frame, "curtain_pos", 100))

            self._last_bme_ok = bme_ok
            self._last_adc_ok = adc_ok
            self._last_temp_c = float(temp_c) if temp_c is not None else None
            self._last_light_pct = float(light_pct) if light_pct is not None else None
            self._last_servo_ang = servo_ang
            self._last_curtain_pos = curtain_pos
            self._estop_active = bool(getattr(frame, "estop_active", False))

            temp_hist = self.app_state.get_sparkline("temp_c", 28) if hasattr(self.app_state, "get_sparkline") else None
            press_hist = self.app_state.get_sparkline("pressure_hpa", 28) if hasattr(self.app_state, "get_sparkline") else None
            light_hist = self.app_state.get_sparkline("light_pct", 28) if hasattr(self.app_state, "get_sparkline") else None
            curtain_hist = self.app_state.get_sparkline("curtain_pos", 28) if hasattr(self.app_state, "get_sparkline") else None

            ok_lbl = self._tr("GEÇERLİ", "VALID")
            self._card_temp.set_value(
                fmt_num(temp_c, 2) if bme_ok else "N/A",
                bme_ok,
                temp_hist,
                validity_text=ok_lbl if bme_ok else "N/A",
            )
            press_ok = bme_ok and press_val is not None
            self._card_pressure.set_value(
                fmt_num(press_val, 2) if press_ok else "N/A",
                press_ok,
                press_hist,
                validity_text=ok_lbl if press_ok else "N/A",
            )
            self._card_light.set_value(
                str(ldr_raw) if adc_ok and ldr_raw is not None else "N/A",
                adc_ok,
                light_hist,
                validity_text=ok_lbl if adc_ok else "N/A",
            )
            self._ldr_bar.set_value(ldr_raw if adc_ok else 0)
            ldr_txt = f"{ldr_raw} / 4095" if adc_ok and ldr_raw is not None else "N/A"
            if self._ldr_bar_val.text() != ldr_txt:
                self._ldr_bar_val.setText(ldr_txt)

            self._card_servo.set_value(f"{servo_ang:.0f}", True, curtain_hist, validity_text=ok_lbl)
            self._curtain_mode = CurtainMode(int(getattr(frame, "curtain_mode", CurtainMode.AUTO)))

            # Hardware LED states (PB14, PB15, PA8)
            hw_g = getattr(self.app_state, "hw_green_led", None)
            hw_r = getattr(self.app_state, "hw_red_led", None)
            hw_pwm = getattr(self.app_state, "hw_pa8_pwm", None)
            self._last_green_led = hw_g if hw_g is not None else (not bool(getattr(frame, "sensor_fault", False)))
            self._last_red_led = hw_r if hw_r is not None else bool(getattr(frame, "sensor_fault", False))
            if self._conn_status == "SIMULATION":
                hw_pwm = frame.pwm_duty
            self._last_pa8_pwm = hw_pwm
            self._last_exp_v = float(getattr(frame, "expected_v", 0.0))

            # Fan Animation driven directly by real PA8 PWM
            self._fan_anim.set_fan_state(hw_pwm, self._last_temp_c, stopped=self._estop_active)

            # Curtain & Servo
            motion_st = str(getattr(frame, "curtain_motion_state", "Target reached"))
            self._cu_mode_seg.set_selected("auto" if self._curtain_mode == CurtainMode.AUTO else "manual", emit=False)
            self._sync_curtain_controls()
            self._curtain_anim.set_confirmed_position(curtain_pos)
            if not self._cu_slider.isSliderDown():
                if self._curtain_mode == CurtainMode.AUTO or abs(self._commanded_pos - curtain_pos) <= 1:
                    self._commanded_pos = curtain_pos
                    self._cu_slider.setValue(curtain_pos)
                    if not self._angle_spin.hasFocus():
                        self._angle_spin.setValue(int(round(servo_ang)))
                    self._curtain_anim.set_target_position(curtain_pos)
                    self._sync_servo_presets(int(round(servo_ang)))
            if light_pct is not None:
                self._curtain_anim.set_ambient_light(float(light_pct))
            self._curtain_anim.set_motion_state(self._translate_motion(motion_st))

            self._update_safety_ui()

            ts = getattr(frame, "timestamp", None)
            if ts is not None:
                self._last_rx_text = datetime.fromtimestamp(float(ts)).strftime("%H:%M:%S")

            self._refresh_dynamic_texts()

            # Update chart live value badges
            self._temp_chart.set_live_value(f"{temp_c:.2f} °C" if (bme_ok and temp_c is not None) else "—")
            self._press_chart.set_live_value(f"{press_val:.2f} hPa" if press_ok else "—")
            self._ldr_chart.set_live_value(f"{ldr_raw} ADC" if (adc_ok and ldr_raw is not None) else "—")

            # Synchronized 60 FPS rolling charts (-60..0 s)
            if hasattr(self.app_state, "get_history"):
                hist = self.app_state.get_history(window_seconds=65)
                ts_list = hist.get("timestamp", [])
                if ts_list:
                    temp_arr = [float(v) if v is not None else float("nan") for v in hist.get("temp_c", [])]
                    press_arr = [float(v) if v is not None else float("nan") for v in hist.get("pressure_hpa", [])]
                    ldr_arr = [float(v) if v is not None else float("nan") for v in hist.get("ldr_raw", [])]
                    self._temp_chart.set_realtime_data(ts_list, {"temp": temp_arr})
                    self._press_chart.set_realtime_data(ts_list, {"pressure": press_arr})
                    self._ldr_chart.set_realtime_data(ts_list, {"ldr": ldr_arr})
        finally:
            self._updating_ui = False

    def update_diagnostics(self, diag: Any) -> None:
        rx_str = getattr(diag, "last_response_time_str", None)
        if rx_str and rx_str != "Never":
            self._last_rx_text = str(rx_str)
            rx_txt = self._tr(f"Son RX: {self._last_rx_text}", f"Last RX: {self._last_rx_text}")
            if self._f_rx_lbl.text() != rx_txt:
                self._f_rx_lbl.setText(rx_txt)

    def _retranslate(self) -> None:
        self.setWindowTitle(
            self._tr(
                "BlackPill İzleme Paneli — Akıllı Ev Kontrolü",
                "BlackPill Monitor Panel — Smart Home Control",
            )
        )
        self._title_lbl.setText(self._tr("BlackPill İzleme Paneli", "BlackPill Monitor Panel"))
        self._sub_lbl.setText(
            self._tr(
                "STM32F411 · Fan, Perde & Sensörler",
                "STM32F411 · Fan, Curtain & Sensors",
            )
        )
        self._port_lbl.setText(self._tr("COM portu", "COM Port"))
        self._refresh_btn.setText(self._tr("Yenile", "Refresh"))
        self._lang_btn.setText("EN" if self._lang == "tr" else "TR")
        if self._theme == "dark":
            self._theme_btn.setText(self._tr("Açık", "Light"))
        else:
            self._theme_btn.setText(self._tr("Koyu", "Dark"))

        if self._port_combo.count() == 1 and not self._port_combo.currentData():
            self._port_combo.setItemText(0, self._tr("USB Port Yok", "No USB Port"))

        self._on_connection_changed(self._conn_status, self._conn_detail)
        self._update_safety_ui(force=True)

        # KPI Cards
        self._card_temp.set_labels(self._tr("SICAKLIK", "TEMPERATURE"), "BME280 · I2C1", "°C")
        self._card_pressure.set_labels(self._tr("BASINÇ", "PRESSURE"), "BME280 · I2C1", "hPa")

        # 3D Hardware LEDs
        self._led_pb14.set_title(self._tr("PB14 · Çalışıyor", "PB14 · Ready"))
        self._led_pb15.set_title(self._tr("PB15 · Hata", "PB15 · Fault"))
        self._led_pa8.set_title("PA8 · RC PWM")

        # Fan Card
        self._fan_title.setText(self._tr("Akıllı Fan · PA8 PWM", "Smart Fan · PA8 PWM"))
        self._fan_anim.set_language(self._lang)

        # Curtain Card
        mode_labels = {
            "auto": self._tr("OTOMATİK", "AUTO"),
            "manual": self._tr("MANUEL", "MANUAL"),
        }
        self._cu_mode_seg.set_labels(mode_labels)
        self._cu_title.setText(self._tr("Perde & Servo Kontrolü", "Curtain & Servo Control"))
        self._stop_lock_pill.set_text(self._tr("Mod seç · PWM kapalı", "STOP latched · PWM off"))
        self._ang_spin_lbl.setText(self._tr("Hedef açı (0–180°)", "Target angle (0–180°)"))
        self._send_angle_btn.setText(self._tr("Açıyı gönder", "Send Angle"))
        self._btn_auto_return.setText(self._tr("Otomatik · LDR", "Auto · LDR"))
        self._ldr_bar_lbl.setText(self._tr("LDR ışık seviyesi", "LDR light level"))

        # 3 Synchronized Charts
        self._temp_chart.set_title(self._tr("Sıcaklık · Son 60s", "Temperature · Last 60s"), "°C", "")
        self._temp_chart.set_bottom_label(self._tr("Süre (s)", "Time (s)"))
        self._temp_chart.set_series_display_names({"temp": self._tr("Sıcaklık", "Temp")})

        self._press_chart.set_title(self._tr("Basınç · Son 60s", "Pressure · Last 60s"), "hPa", "")
        self._press_chart.set_bottom_label(self._tr("Süre (s)", "Time (s)"))
        self._press_chart.set_series_display_names({"pressure": self._tr("Basınç", "Pressure")})

        self._ldr_chart.set_title(self._tr("LDR Işık · Son 60s", "LDR Light · Last 60s"), "ADC", "")
        self._ldr_chart.set_bottom_label(self._tr("Süre (s)", "Time (s)"))
        self._ldr_chart.set_series_display_names({"ldr": "LDR"})

        self._f_proto_lbl.setText(
            self._tr(
                "STM32F411 BlackPill · USB CDC ASCII · PA8 Fan & PB8 Servo",
                "STM32F411 BlackPill · USB CDC ASCII · PA8 Fan & PB8 Servo",
            )
        )
        self._refresh_dynamic_texts()

    def _apply_theme(self, theme_name: str) -> None:
        self._theme = normalize_theme_name(theme_name)
        qss = build_stylesheet(self._theme)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss)
        else:
            self.setStyleSheet(qss)

        p = get_palette(self._theme)
        self._brand_icon.setPixmap(get_icon("home", color=p["accent"], size=20).pixmap(20, 20))
        self._fan_icon.setPixmap(get_icon("fan", color=p["cooling"], size=18).pixmap(18, 18))
        self._cu_icon.setPixmap(get_icon("curtain", color=p["accent"], size=18).pixmap(18, 18))
        self._refresh_btn.setIcon(get_icon("refresh", color=p["text_secondary"], size=14))
        self._connect_btn.setIcon(get_icon("usb", color="#FFFFFF", size=14))

        if self._theme == "dark":
            self._theme_btn.setIcon(get_icon("sun_theme", color=p["warning"], size=14))
            self._theme_btn.setText(self._tr("Açık", "Light"))
        else:
            self._theme_btn.setIcon(get_icon("moon_theme", color=p["purple"], size=14))
            self._theme_btn.setText(self._tr("Koyu", "Dark"))

        for card in (self._card_temp, self._card_pressure, self._card_light, self._card_servo):
            card.set_theme(self._theme)
        for led in (self._led_pb14, self._led_pb15, self._led_pa8):
            led.set_theme(self._theme)
        self._fan_anim.set_theme(self._theme)
        self._fan_status_pill.set_theme(self._theme)
        self._curtain_anim.set_theme(self._theme)
        self._cu_mode_seg.set_theme(self._theme)
        self._cu_slider.set_theme(self._theme)
        self._ldr_bar.set_theme(self._theme)
        self._conn_pill.set_theme(self._theme)
        self._hw_safety_pill.set_theme(self._theme)
        self._stop_lock_pill.set_theme(self._theme)
        for chart in (self._temp_chart, self._press_chart, self._ldr_chart):
            chart.set_theme(self._theme)
        self._update_safety_ui(force=True)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if hasattr(self.app_state, "shutdown"):
            self.app_state.shutdown()
        super().closeEvent(event)
