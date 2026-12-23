"""Persistent JSON settings manager and EN/TR i18n dictionary."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any, Optional

_BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = str(_BASE_DIR / "config.json")

DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "dark",
    "language": "tr",
    "poll_interval_ms": 250,
    "history_length": 300,
    "comm_timeout_ms": 2000,
    "target_temp_c": 24.0,
    "temp_start_hyst_c": 1.0,
    "temp_stop_hyst_c": 0.5,
    "light_close_limit": 25,
    "light_open_limit": 35,
    "servo_min_us": 500,
    "servo_max_us": 2500,
    "adc_vdda": 3.3,
    "voltage_tolerance_v": 0.15,
    "eco_mode": False,
    "demo_mode": False,
    "csv_export_dir": str(_BASE_DIR),
    "baudrate": 115200,
}

I18N: dict[str, dict[str, str]] = {
    "en": {
        "app.title": "Smart Home Automation System",
        "nav.dashboard": "Dashboard",
        "nav.climate": "Climate Control",
        "nav.curtain": "Curtain Control",
        "nav.charts": "Live Charts",
        "nav.diagnostics": "Diagnostics",
        "nav.logs": "Event Logs",
        "nav.settings": "Settings",
        "status.connected": "CONNECTED",
        "status.simulation": "SIMULATION",
        "status.timeout": "TIMEOUT",
        "status.disconnected": "DISCONNECTED",
        "status.error": "ERROR",
        "status.valid": "VALID",
        "status.invalid": "INVALID",
        "status.na": "N/A",
        "action.connect": "Connect",
        "action.disconnect": "Disconnect",
        "action.refresh_ports": "Refresh Ports",
        "action.demo_mode": "Demo Mode",
        "action.emergency_stop": "EMERGENCY STOP",
        "action.resume": "RESUME SYSTEM",
        "action.save": "Save Settings",
        "action.restore_defaults": "Restore Defaults",
        "action.clear": "Clear",
        "action.export_csv": "Export CSV",
        "action.export_logs": "Export Logs",
        "action.pause": "Pause",
        "action.resume_charts": "Resume",
        "action.auto_scale": "Auto Scale",
        "sensor.temperature": "Temperature",
        "sensor.humidity": "Humidity",
        "sensor.pressure": "Atmospheric Pressure",
        "sensor.light": "Ambient Light",
        "climate.title": "Climate Control",
        "climate.auto": "AUTO",
        "climate.manual": "MANUAL",
        "climate.off": "OFF",
        "climate.heating": "HEATING",
        "climate.cooling": "COOLING",
        "climate.target_temp": "Target Temperature",
        "climate.pwm_duty": "PWM Duty Cycle",
        "climate.disclaimer": "Command-only telemetry: STM32F411 hardware executes closed-loop control.",
        "curtain.title": "Curtain Control",
        "curtain.open": "Open",
        "curtain.close": "Close",
        "curtain.eco": "ECO Mode",
        "curtain.close_limit": "Light Close Limit (%)",
        "curtain.open_limit": "Light Open Limit (%)",
        "curtain.commanded_angle": "Commanded Servo Angle",
        "curtain.angle_note": "Calculated from commanded pulse (no physical angle sensor)",
        "verify.title": "Analog Output Verification",
        "verify.expected_v": "Expected Voltage",
        "verify.measured_v": "Measured Voltage",
        "verify.error_mv": "Voltage Error",
        "verify.settling": "Settling (600ms)",
        "verify.verified": "Verified",
        "verify.out_of_tol": "Out of Tolerance",
        "health.title": "System Health",
        "sim.controls": "Simulation Controls",
        "sim.faults": "Fault Injection",
        "sim.disconnect": "Simulate Disconnect",
        "sim.crc_error": "Inject CRC Error",
        "sim.sensor_fault": "Inject Sensor Fault",
        "logs.all": "ALL",
        "logs.info": "INFO",
        "logs.warning": "WARNING",
        "logs.error": "ERROR",
        "logs.search": "Search logs...",
        "settings.theme": "Theme",
        "settings.language": "Language",
        "settings.poll_interval": "Polling Interval (ms)",
        "settings.history_length": "Chart History Length",
        "settings.timeout": "Comm Timeout (ms)",
        "settings.servo_min": "Servo Min Pulse (µs)",
        "settings.servo_max": "Servo Max Pulse (µs)",
        "settings.vdda": "ADC VDDA (V)",
        "settings.voltage_tol": "Voltage Tolerance (V)",
        "settings.csv_dir": "CSV Export Directory",
    },
    "tr": {
        "app.title": "Akıllı Ev Otomasyon Sistemi",
        "nav.dashboard": "Kontrol Paneli",
        "nav.climate": "İklim Kontrol",
        "nav.curtain": "Perde Kontrol",
        "nav.charts": "Canlı Grafikler",
        "nav.diagnostics": "Tanılama",
        "nav.logs": "Olay Günlükleri",
        "nav.settings": "Ayarlar",
        "status.connected": "BAĞLI",
        "status.simulation": "SİMÜLASYON",
        "status.timeout": "ZAMAN AŞIMI",
        "status.disconnected": "BAĞLI DEĞİL",
        "status.error": "HATA",
        "status.valid": "GEÇERLİ",
        "status.invalid": "GEÇERSİZ",
        "status.na": "YOK",
        "action.connect": "Bağlan",
        "action.disconnect": "Bağlantıyı Kes",
        "action.refresh_ports": "Portları Yenile",
        "action.demo_mode": "Demo Modu",
        "action.emergency_stop": "ACİL DURDUR",
        "action.resume": "SİSTEMİ SÜRDÜR",
        "action.save": "Ayarları Kaydet",
        "action.restore_defaults": "Varsayılanlara Dön",
        "action.clear": "Temizle",
        "action.export_csv": "CSV Dışa Aktar",
        "action.export_logs": "Günlükleri Aktar",
        "action.pause": "Duraklat",
        "action.resume_charts": "Devam Et",
        "action.auto_scale": "Otomatik Ölçek",
        "sensor.temperature": "Sıcaklık",
        "sensor.humidity": "Nem",
        "sensor.pressure": "Atmosfer Basıncı",
        "sensor.light": "Ortam Işığı",
        "climate.title": "İklim Kontrol",
        "climate.auto": "OTOMATİK",
        "climate.manual": "MANUEL",
        "climate.off": "KAPALI",
        "climate.heating": "ISITMA",
        "climate.cooling": "SOĞUTMA",
        "climate.target_temp": "Hedef Sıcaklık",
        "climate.pwm_duty": "PWM Doluluk Oranı",
        "climate.disclaimer": "Salt komut telemetrisi: Kapalı döngü kontrol STM32F411 üzerinde çalışır.",
        "curtain.title": "Perde Kontrol",
        "curtain.open": "Aç",
        "curtain.close": "Kapat",
        "curtain.eco": "ECO Modu",
        "curtain.close_limit": "Işık Kapatma Eşiği (%)",
        "curtain.open_limit": "Işık Açma Eşiği (%)",
        "curtain.commanded_angle": "Komut Servo Açısı",
        "curtain.angle_note": "Komut darbesinden hesaplanır (fiziksel açı sensörü yok)",
        "verify.title": "Analog Çıkış Doğrulama",
        "verify.expected_v": "Beklenen Voltaj",
        "verify.measured_v": "Ölçülen Voltaj",
        "verify.error_mv": "Voltaj Hatası",
        "verify.settling": "Yerleşiyor (600ms)",
        "verify.verified": "Doğrulandı",
        "verify.out_of_tol": "Tolerans Dışı",
        "health.title": "Sistem Sağlığı",
        "sim.controls": "Simülasyon Kontrolleri",
        "sim.faults": "Hata Enjeksiyonu",
        "sim.disconnect": "Bağlantı Kopması Simüle Et",
        "sim.crc_error": "CRC Hatası Enjekte Et",
        "sim.sensor_fault": "Sensör Hatası Enjekte Et",
        "logs.all": "TÜMÜ",
        "logs.info": "BİLGİ",
        "logs.warning": "UYARI",
        "logs.error": "HATA",
        "logs.search": "Günlüklerde ara...",
        "settings.theme": "Tema",
        "settings.language": "Dil",
        "settings.poll_interval": "Yoklama Aralığı (ms)",
        "settings.history_length": "Grafik Geçmiş Uzunluğu",
        "settings.timeout": "İletişim Zaman Aşımı (ms)",
        "settings.servo_min": "Servo Min Darbe (µs)",
        "settings.servo_max": "Servo Maks Darbe (µs)",
        "settings.vdda": "ADC VDDA (V)",
        "settings.voltage_tol": "Voltaj Toleransı (V)",
        "settings.csv_dir": "CSV Dışa Aktarma Klasörü",
    },
}


class SettingsManager:
    """Loads, validates, persists, and translates application settings."""

    def __init__(self, config_path: str = DEFAULT_CONFIG_PATH) -> None:
        self.config_path = config_path
        self.settings: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> dict[str, Any]:
        self.settings = copy.deepcopy(DEFAULT_SETTINGS)
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    merged = copy.deepcopy(DEFAULT_SETTINGS)
                    merged.update({k: v for k, v in raw.items() if k in DEFAULT_SETTINGS})
                    self.settings = self._validate(merged)
            except Exception:
                self.settings = copy.deepcopy(DEFAULT_SETTINGS)
        return copy.deepcopy(self.settings)

    def save(self) -> None:
        parent = os.path.dirname(os.path.abspath(self.config_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=2, ensure_ascii=False)

    def update(self, updates: dict[str, Any], persist: bool = True) -> dict[str, Any]:
        merged = copy.deepcopy(self.settings)
        for key, value in updates.items():
            if key in DEFAULT_SETTINGS:
                merged[key] = value
        self.settings = self._validate(merged)
        if persist:
            self.save()
        return copy.deepcopy(self.settings)

    def restore_defaults(self, persist: bool = True) -> dict[str, Any]:
        self.settings = copy.deepcopy(DEFAULT_SETTINGS)
        if persist:
            self.save()
        return copy.deepcopy(self.settings)

    def _validate(self, cfg: dict[str, Any]) -> dict[str, Any]:
        theme = str(cfg.get("theme", "dark")).lower()
        cfg["theme"] = theme if theme in ("dark", "light") else "dark"

        lang = str(cfg.get("language", "en")).lower()
        cfg["language"] = lang if lang in ("en", "tr") else "en"

        cfg["poll_interval_ms"] = max(100, min(5000, int(cfg.get("poll_interval_ms", 500))))
        cfg["history_length"] = max(30, min(5000, int(cfg.get("history_length", 300))))
        cfg["comm_timeout_ms"] = max(500, min(15000, int(cfg.get("comm_timeout_ms", 2000))))
        cfg["target_temp_c"] = round(max(16.0, min(35.0, float(cfg.get("target_temp_c", 24.0)))), 1)
        cfg["temp_start_hyst_c"] = round(max(0.2, min(5.0, float(cfg.get("temp_start_hyst_c", 1.0)))), 2)
        cfg["temp_stop_hyst_c"] = round(max(0.1, min(cfg["temp_start_hyst_c"], float(cfg.get("temp_stop_hyst_c", 0.5)))), 2)

        close_lim = max(0, min(98, int(cfg.get("light_close_limit", 25))))
        open_lim = max(close_lim + 1, min(100, int(cfg.get("light_open_limit", 35))))
        cfg["light_close_limit"] = close_lim
        cfg["light_open_limit"] = open_lim

        s_min = max(300, min(2000, int(cfg.get("servo_min_us", 500))))
        s_max = max(s_min + 200, min(3000, int(cfg.get("servo_max_us", 2500))))
        cfg["servo_min_us"] = s_min
        cfg["servo_max_us"] = s_max

        cfg["adc_vdda"] = round(max(1.8, min(5.5, float(cfg.get("adc_vdda", 3.3)))), 3)
        cfg["voltage_tolerance_v"] = round(max(0.01, min(1.0, float(cfg.get("voltage_tolerance_v", 0.15)))), 3)
        cfg["eco_mode"] = bool(cfg.get("eco_mode", False))
        cfg["demo_mode"] = bool(cfg.get("demo_mode", False))
        cfg["csv_export_dir"] = str(cfg.get("csv_export_dir") or _BASE_DIR)
        cfg["baudrate"] = max(9600, int(cfg.get("baudrate", 115200)))
        return cfg

    def t(self, key: str, lang: Optional[str] = None) -> str:
        active_lang = self.settings.get("language", "en") if lang is None else lang
        table = I18N.get(active_lang, I18N["en"])
        if key in table:
            return table[key]
        if key in I18N["en"]:
            return I18N["en"][key]
        return key
