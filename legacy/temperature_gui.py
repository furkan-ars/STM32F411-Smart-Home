import math
import time
import tkinter as tk
from collections import deque
from tkinter import ttk

import serial
from serial.tools import list_ports
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter


BG = "#0C1820"
PANEL = "#142832"
BORDER = "#2C4652"
TEXT = "#EBF5F5"
MUTED = "#A8BEC5"
TEAL = "#54D7C0"
CORAL = "#FFAE81"
BLUE = "#7CBFFF"
AMBER = "#FFD172"
VIOLET = "#C6AEFF"
GREEN = "#59E690"
RED = "#FF6B75"

HISTORY_SECONDS = 60
ADC_MAX = 4095
LIGHT_LOW = 1400
LIGHT_HIGH = 3800


class Dashboard:
    def __init__(self, root):
        self.root = root
        self.port = None
        self.rx = bytearray()
        self.sequence = 0
        self.pending = None
        self.command = None
        self.next_poll = 0.0
        self.feedback_until = 0.0
        self.samples = deque(maxlen=240)

        self.gauge_angle = None
        self.gauge_color = MUTED
        self.pwm_active = False
        self.model_angle = None
        self.model_job = None

        self.status = tk.StringVar(value="Bağlantı kapalı")
        self.temperature = tk.StringVar(value="—")
        self.pressure = tk.StringVar(value="—")
        self.light = tk.StringVar(value="—")
        self.target = tk.StringVar(value="—")
        self.mode = tk.StringVar(value="Kart bekleniyor")
        self.angle = tk.StringVar(value="90")

        root.title("BlackPill | Sıcaklık, basınç, ışık ve servo")
        root.geometry("1180x810")
        root.minsize(900, 740)
        root.configure(bg=BG)

        self.configure_style()
        self.build_ui()
        self.refresh_ports()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(30, self.service)

    def configure_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        for name, background, foreground in (
            ("Panel.TButton", BORDER, TEXT),
            ("Accent.TButton", TEAL, BG),
        ):
            style.configure(
                name, background=background, foreground=foreground,
                font=("Segoe UI", 10), padding=(10, 7), borderwidth=0,
            )
            style.map(
                name,
                background=[("disabled", "#263C47"), ("active", "#34647A")],
                foreground=[("disabled", MUTED), ("active", "#FFFFFF")],
            )

        for name in ("Panel.TCombobox", "Panel.TSpinbox"):
            style.configure(
                name, fieldbackground=BG, background=BORDER,
                foreground=TEXT, arrowcolor=TEXT, padding=5,
            )

        style.map("Panel.TCombobox", fieldbackground=[("readonly", BG)],
                  foreground=[("readonly", TEXT)])
        style.configure(
            "Light.Horizontal.TProgressbar",
            background=TEAL, troughcolor=BG, bordercolor=PANEL,
            lightcolor=TEAL, darkcolor=TEAL, thickness=14,
        )

    def label(self, parent, value, size=10, color=TEXT, bg=PANEL, bold=False):
        content = (
            {"text": value} if isinstance(value, str)
            else {"textvariable": value}
        )
        return tk.Label(
            parent, **content, fg=color, bg=bg,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        )

    def panel(self, parent):
        return tk.Frame(
            parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER
        )

    def build_ui(self):
        page = tk.Frame(self.root, bg=BG)
        page.pack(fill="both", expand=True, padx=20, pady=16)

        self.label(page, "BlackPill İzleme Paneli", 22, bg=BG, bold=True).pack(
            anchor="w", pady=(0, 12)
        )

        connection = self.panel(page)
        connection.pack(fill="x", pady=(0, 12))
        self.label(connection, "COM portu", color=MUTED).pack(
            side="left", padx=(12, 8), pady=10
        )
        self.ports = ttk.Combobox(
            connection, width=10, state="readonly", style="Panel.TCombobox"
        )
        self.ports.pack(side="left", padx=(0, 7))

        ttk.Button(
            connection, text="Yenile", command=self.refresh_ports,
            style="Panel.TButton",
        ).pack(side="left")

        self.connect_button = ttk.Button(
            connection, text="Bağlan", command=self.toggle_connection,
            style="Accent.TButton",
        )
        self.connect_button.pack(side="left", padx=8)

        self.status_label = self.label(connection, self.status, color=MUTED)
        self.status_label.pack(side="left", padx=8)

        metrics = tk.Frame(page, bg=BG)
        metrics.pack(fill="x", pady=(0, 12))

        cards = (
            ("SICAKLIK", self.temperature, CORAL),
            ("BASINÇ", self.pressure, VIOLET),
            ("IŞIK · ADC", self.light, TEAL),
            ("SERVO HEDEFİ", self.target, BLUE),
        )
        for column, (title, value, color) in enumerate(cards):
            metrics.columnconfigure(column, weight=1, uniform="metrics")
            card = self.panel(metrics)
            card.grid(
                row=0, column=column, sticky="nsew",
                padx=(0, 10 if column < len(cards) - 1 else 0),
            )
            tk.Frame(card, bg=color, height=3).pack(fill="x")
            self.label(card, title, color=MUTED).pack(
                anchor="w", padx=14, pady=(8, 0)
            )
            self.label(card, value, 25, color=color, bold=True).pack(
                anchor="w", padx=14, pady=(0, 8)
            )

        self.build_led_indicators(page)

        body = tk.Frame(page, bg=BG)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1, minsize=380)
        body.rowconfigure(0, weight=1)

        chart = self.panel(body)
        chart.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.label(chart, "Canlı ölçümler · Son 60 saniye", 13, bold=True).pack(
            anchor="w", padx=14, pady=(10, 0)
        )
        self.build_ldr_meter(chart)
        self.build_graph(chart)

        servo = self.panel(body)
        servo.grid(row=0, column=1, sticky="nsew")
        self.label(servo, "Servo kontrolü", 13, bold=True).pack(
            anchor="w", padx=14, pady=(10, 2)
        )
        self.mode_label = self.label(servo, self.mode, color=MUTED)
        self.mode_label.pack(anchor="w", padx=14)

        visuals = tk.Frame(servo, bg=PANEL)
        visuals.pack(fill="x", padx=10, pady=(8, 6))

        for column, title in enumerate(("Açı kadranı", "3D servo modeli")):
            visuals.columnconfigure(column, weight=1, uniform="servo_views")
            self.label(visuals, title, color=MUTED).grid(row=0, column=column)

        self.gauge = tk.Canvas(
            visuals, width=172, height=153, bg=PANEL, highlightthickness=0
        )
        self.gauge.grid(row=1, column=0, sticky="ew")
        self.gauge.bind("<Configure>", self.draw_gauge)

        self.model = tk.Canvas(
            visuals, width=172, height=153, bg=PANEL, highlightthickness=0
        )
        self.model.grid(row=1, column=1, sticky="ew")
        self.model.bind("<Configure>", self.draw_model)

        self.label(servo, "Hedef açı (0–180°)", color=MUTED).pack(
            anchor="w", padx=14
        )
        ttk.Spinbox(
            servo, from_=0, to=180, width=14, textvariable=self.angle,
            style="Panel.TSpinbox",
        ).pack(fill="x", padx=14, pady=(4, 6))

        presets = tk.Frame(servo, bg=PANEL)
        presets.pack(fill="x", padx=12, pady=(0, 7))

        for degrees in (30, 90, 150):
            ttk.Button(
                presets, text=f"{degrees}°", width=4, style="Panel.TButton",
                command=lambda value=degrees: self.angle.set(str(value)),
            ).pack(side="left", expand=True, fill="x", padx=2)

        self.send_button = ttk.Button(
            servo, text="Açıyı gönder · Manuel", command=self.send_angle,
            style="Accent.TButton", state="disabled",
        )
        self.send_button.pack(fill="x", padx=14, pady=(0, 6))

        self.auto_button = ttk.Button(
            servo, text="Otomatik · LDR ile kontrol",
            command=lambda: self.queue("AUTO"),
            style="Panel.TButton", state="disabled",
        )
        self.auto_button.pack(fill="x", padx=14, pady=(0, 10))

    def build_ldr_meter(self, parent):
        meter = tk.Frame(parent, bg=PANEL)
        meter.pack(side="bottom", fill="x", padx=14, pady=(2, 12))

        header = tk.Frame(meter, bg=PANEL)
        header.pack(fill="x")
        self.label(header, "Işık seviyesi · LDR", 10, bold=True).pack(side="left")
        self.light_meter_text = tk.StringVar(value="—")
        self.label(header, self.light_meter_text, 10, color=TEAL, bold=True).pack(
            side="right"
        )

        self.ldr_bar = ttk.Progressbar(
            meter, maximum=ADC_MAX, mode="determinate",
            style="Light.Horizontal.TProgressbar",
        )
        self.ldr_bar.pack(fill="x", pady=(5, 3))

        scale = tk.Frame(meter, bg=PANEL)
        scale.pack(fill="x")
        self.label(scale, "0 · Düşük", 9, color=MUTED).pack(side="left")
        self.label(scale, "4095 · Yüksek", 9, color=MUTED).pack(side="right")

    def update_light_meter(self, adc):
        if adc is None:
            self.ldr_bar["value"] = 0
            self.light_meter_text.set("—")
            return
        self.ldr_bar["value"] = adc
        self.light_meter_text.set(f"%{adc * 100 / ADC_MAX:.0f}  ·  {adc} ADC")

    def build_led_indicators(self, parent):
        strip = self.panel(parent)
        strip.pack(fill="x", pady=(0, 12))
        self.led_indicators = {}

        for column, (key, title) in enumerate((
            ("ready", "PB14 · Çalışıyor"),
            ("red", "PB15 · Hata"),
            ("blue", "PA8 · RC PWM"),
        )):
            strip.columnconfigure(column, weight=1, uniform="leds")
            item = tk.Frame(strip, bg=PANEL)
            item.grid(row=0, column=column, sticky="ew", padx=12, pady=4)

            lens = tk.Canvas(
                item, width=66, height=62, bg=PANEL, highlightthickness=0
            )
            lens.pack(side="left", padx=(0, 8))

            text = tk.Frame(item, bg=PANEL)
            text.pack(side="left")
            self.label(text, title, 10, bold=True).pack(anchor="w")
            value = self.label(text, "—", 9, color=MUTED)
            value.pack(anchor="w")
            self.led_indicators[key] = (lens, value)

        self.led_state = None
        self.update_led_indicators()

    @staticmethod
    def led_color(dark, bright, level):
        channels = []
        for offset in (1, 3, 5):
            a = int(dark[offset:offset + 2], 16)
            b = int(bright[offset:offset + 2], 16)
            channels.append(round(a + (b - a) * level))
        return "#{:02x}{:02x}{:02x}".format(*channels)

    def draw_led(self, canvas, color, level):
        canvas.delete("all")
        mix = self.led_color

        if level:
            for radius, brightness in ((28, 0.08), (24, 0.14), (20, 0.23)):
                canvas.create_oval(
                    33 - radius, 29 - radius, 33 + radius, 29 + radius,
                    fill=mix(PANEL, color, brightness * level), outline="",
                )

        canvas.create_line(27, 43, 27, 56, fill="#77909C", width=3)
        canvas.create_line(39, 43, 39, 52, fill="#77909C", width=3)
        canvas.create_oval(16, 35, 50, 48, fill="#0A171E", outline="")
        canvas.create_rectangle(
            19, 25, 47, 39, fill=mix("#223642", color, level), outline=""
        )
        canvas.create_oval(
            19, 10, 47, 39, fill=mix("#304752", color, level),
            outline=mix("#4B6571", color, level), width=1,
        )
        canvas.create_oval(
            19, 33, 47, 44, fill=mix("#1B2E38", color, level * 0.65), outline=""
        )
        canvas.create_oval(
            24, 15, 32, 21, fill=mix("#526773", "#F5FFFF", level * 0.9), outline=""
        )
        canvas.create_arc(
            21, 12, 45, 36, start=25, extent=80, style="arc",
            outline=mix("#49616D", "#DAFEFF", level * 0.85), width=2,
        )

    def update_led_indicators(self, ready=None, red=None, rc=None):
        state = (ready, red, rc)
        if self.led_state == state:
            return
        self.led_state = state

        values = (
            ("ready", GREEN, float(bool(ready)),
             "—" if ready is None else ("Açık" if ready else "Kapalı")),
            ("red", RED, float(bool(red)),
             "—" if red is None else ("Hata" if red else "Kapalı")),
            ("blue", BLUE, 0.0 if rc is None else rc / 100,
             "PWM bilgisi yok" if rc is None else f"PWM %{rc}"),
        )

        for key, color, level, status in values:
            lens, label = self.led_indicators[key]
            self.draw_led(lens, color, level)
            label.configure(text=status, fg=color if level else MUTED)

    def build_graph(self, parent):
        figure = Figure(figsize=(5.5, 3.4), facecolor=PANEL)
        figure.subplots_adjust(
            left=0.14, right=0.96, top=0.96, bottom=0.13, hspace=0.36
        )
        self.axes, self.pressure_axes, self.light_axes = figure.subplots(
            3, 1, sharex=True, gridspec_kw={"height_ratios": (3, 3, 2)}
        )

        self.axes.set_title("Sıcaklık · °C", loc="left", fontsize=9, color=CORAL, pad=3)
        self.axes.set_ylim(20, 30)
        self.axes.yaxis.set_major_formatter(
            FuncFormatter(lambda value, _: f"{value:.2f}".replace(".", ","))
        )

        self.pressure_axes.set_title("Basınç · hPa", loc="left", fontsize=9, color=VIOLET, pad=3)
        self.pressure_axes.set_ylim(850, 1100)
        self.pressure_axes.yaxis.set_major_formatter(
            FuncFormatter(lambda value, _: f"{value:.2f}".replace(".", ","))
        )

        self.light_axes.set_title("Işık · ADC", loc="left", fontsize=9, color=TEAL, pad=3)
        self.light_axes.set_xlabel("Şimdiki zamana göre (s)", color=MUTED)
        self.light_axes.set_xlim(-HISTORY_SECONDS, 0)
        self.light_axes.set_ylim(0, ADC_MAX)
        self.light_axes.set_yticks([0, 1000, 2000, 3000, ADC_MAX])

        for threshold in (LIGHT_LOW, LIGHT_HIGH):
            self.light_axes.axhline(
                threshold, color=TEAL, alpha=0.30, linewidth=0.8, linestyle="--"
            )

        for axes in (self.axes, self.pressure_axes, self.light_axes):
            axes.set_facecolor(PANEL)
            axes.grid(color=BORDER, linewidth=0.7)
            axes.tick_params(colors=MUTED, labelsize=8, length=0)
            for spine in axes.spines.values():
                spine.set_color(BORDER)

        self.line, = self.axes.plot([], [], color=CORAL, linewidth=2.1)
        self.pressure_line, = self.pressure_axes.plot([], [], color=VIOLET, linewidth=2.0)
        self.light_line, = self.light_axes.plot([], [], color=TEAL, linewidth=1.8)
        self.latest, = self.axes.plot(
            [], [], "o", color=CORAL, markersize=5, clip_on=False
        )

        self.latest_pressure, = self.pressure_axes.plot(
            [], [], "o", color=VIOLET, markersize=5, clip_on=False
        )
        self.latest_light, = self.light_axes.plot(
            [], [], "o", color=TEAL, markersize=5, clip_on=False
        )

        self.canvas = FigureCanvasTkAgg(figure, master=parent)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def draw_gauge(self, event=None):
        canvas = self.gauge
        canvas.delete("all")
        center = max(canvas.winfo_width(), 172) / 2
        middle_y = 81
        radius = 57
        bounds = (
            center - radius, middle_y - radius,
            center + radius, middle_y + radius,
        )

        def point(degrees, distance):
            radians = math.radians(degrees)
            return (
                center + distance * math.cos(radians),
                middle_y - distance * math.sin(radians),
            )

        canvas.create_arc(
            *bounds, start=-45, extent=270, style="arc", outline=BORDER, width=7
        )

        angle = self.gauge_angle
        if angle is not None and self.pwm_active and angle > 0:
            sweep = 1.5 * angle
            canvas.create_arc(
                *bounds, start=225 - sweep, extent=sweep, style="arc",
                outline=self.gauge_color, width=7,
            )

        for value in range(0, 181, 15):
            degrees = 225 - 1.5 * value
            major = value % 45 == 0
            canvas.create_line(
                *point(degrees, 44 if major else 48), *point(degrees, 51),
                fill=TEXT if major else MUTED, width=2 if major else 1,
            )
            if major:
                canvas.create_text(
                    *point(degrees, 71), text=str(value),
                    fill=MUTED, font=("Segoe UI", 8),
                )

        if angle is not None:
            needle_color = self.gauge_color if self.pwm_active else MUTED
            canvas.create_line(
                center, middle_y, *point(225 - 1.5 * angle, 43),
                fill=needle_color, width=3,
            )
            canvas.create_oval(
                center - 4, middle_y - 4, center + 4, middle_y + 4,
                fill=needle_color, outline="",
            )

        canvas.create_text(
            center, 134, text="—" if angle is None else f"{angle}°",
            fill=TEXT, font=("Segoe UI", 20, "bold"),
        )

    def draw_model(self, event=None):
        canvas = self.model
        canvas.delete("all")
        center = max(canvas.winfo_width(), 172) / 2

        def project(x, y, z):
            return center + 0.85 * (x - 0.58 * y), 110 + 0.23 * x + 0.36 * y - z

        def face(points, color, outline=""):
            coordinates = [coord for point in points for coord in project(*point)]
            canvas.create_polygon(*coordinates, fill=color, outline=outline)

        def disk(x, y, z, radius, color, outline=""):
            points = []
            for step in range(24):
                radians = step * math.tau / 24
                points.append((
                    x + radius * math.cos(radians),
                    y + radius * math.sin(radians), z,
                ))
            face(points, color, outline)

        canvas.create_oval(
            center - 70, 101, center + 70, 139, fill="#101E26", outline=""
        )
        face([(-69, -16, 4), (69, -16, 4), (69, 16, 4), (-69, 16, 4)], BORDER)

        for screw_x in (-61, 61):
            disk(screw_x, 0, 4.2, 4, BG)

        face(
            [(-50, 28, 6), (50, 28, 6), (50, 28, 42), (-50, 28, 42)],
            "#29424F", BORDER,
        )
        face(
            [(50, -28, 6), (50, 28, 6), (50, 28, 42), (50, -28, 42)],
            "#1A303E", BORDER,
        )
        face(
            [(-50, -28, 42), (50, -28, 42), (50, 28, 42), (-50, 28, 42)],
            "#52717B", "#6C929A",
        )
        disk(0, 0, 46, 17, "#273F4B", BORDER)
        disk(0, 0, 51, 14, "#668591", "#93ADB5")

        if self.model_angle is not None:
            theta = math.radians(180 - self.model_angle)
            forward_x, forward_y = math.cos(theta), -math.sin(theta)

            def arm_point(length, width, z):
                return (
                    length * forward_x - width * forward_y,
                    length * forward_y + width * forward_x,
                    z,
                )

            shape = ((-6, -8), (47, -5), (54, 0), (47, 5), (-6, 8))
            face(
                [arm_point(length, width, 53) for length, width in shape],
                "#172B35",
            )
            arm_color = self.gauge_color if self.pwm_active else MUTED
            face(
                [arm_point(length, width, 56) for length, width in shape],
                arm_color,
            )

            for distance in (0, 34, 45):
                hole_x, hole_y, _ = arm_point(distance, 0, 56)
                disk(hole_x, hole_y, 56.2, 2.6 if distance else 4, BG)

    def animate_model(self):
        self.model_job = None
        if not self.pwm_active or self.gauge_angle is None:
            return

        difference = self.gauge_angle - self.model_angle
        if abs(difference) <= 0.6:
            self.model_angle = float(self.gauge_angle)
        else:
            self.model_angle += difference * 0.22
            self.model_job = self.root.after(16, self.animate_model)
        self.draw_model()

    def set_mode(self, text, color, angle=None, *, active=False):
        self.mode.set(text)
        self.mode_label.configure(fg=color)
        self.gauge_angle = angle
        self.gauge_color = color
        self.pwm_active = active
        self.draw_gauge()

        if not active:
            if self.model_job is not None:
                self.root.after_cancel(self.model_job)
                self.model_job = None
            if angle is None or self.model_angle is None:
                self.model_angle = angle
            self.draw_model()
        elif self.model_angle is None:
            self.model_angle = float(angle)
            self.draw_model()
        elif self.model_job is None:
            self.animate_model()

    def refresh_ports(self):
        ports = [item.device for item in list_ports.comports()]
        previous = self.ports.get()
        self.ports["values"] = ports
        self.ports.set(previous if previous in ports else (ports[0] if ports else ""))

    def show_status(self, message, color=MUTED):
        self.status.set(message)
        self.status_label.configure(fg=color)

    def toggle_connection(self):
        if self.port is not None:
            self.disconnect("Bağlantı kapalı")
            return

        selected = self.ports.get()
        if not selected:
            self.show_status("Önce bir COM portu seç.", AMBER)
            return

        try:
            self.port = serial.Serial(selected, 115200, timeout=0, write_timeout=0.1)
            self.port.reset_input_buffer()
        except (serial.SerialException, OSError) as error:
            self.disconnect(f"Port açılamadı: {error}")
            return

        self.samples.clear()
        for line in (self.line, self.latest, self.light_line, self.pressure_line,
                     self.latest_pressure, self.latest_light):
            line.set_data([], [])

        self.axes.set_ylim(20, 30)
        self.pressure_axes.set_ylim(850, 1100)
        self.canvas.draw_idle()
        self.feedback_until = 0.0
        self.next_poll = 0.0
        self.connect_button.configure(text="Bağlantıyı kes")
        self.show_status("Karttan yanıt bekleniyor")

    def disconnect(self, message):
        port, self.port = self.port, None
        if port is not None:
            port.close()

        self.rx.clear()
        self.pending = None
        self.command = None
        self.connect_button.configure(text="Bağlan")
        self.send_button.configure(state="disabled")
        self.auto_button.configure(state="disabled")
        self.temperature.set("—")
        self.pressure.set("—")
        self.light.set("—")
        self.update_light_meter(None)
        self.target.set("—")
        self.set_mode("Kart bekleniyor", MUTED)
        self.update_led_indicators()
        self.show_status(message)

    def close(self):
        self.disconnect("Bağlantı kapalı")
        self.root.destroy()

    def queue(self, command):
        if self.port is not None:
            self.command = command

    def send_angle(self):
        try:
            angle = int(self.angle.get())
        except ValueError:
            angle = -1

        if not 0 <= angle <= 180:
            self.show_status("0 ile 180 arasında bir açı gir.", AMBER)
            self.feedback_until = time.monotonic() + 2
            return

        self.queue(f"SET {angle}")

    def receive_line(self, raw, now):
        try:
            fields = raw.decode("ascii").split()
            if len(fields) not in (7, 10, 11):
                return

            ident, result, temp, light, angle, auto, stop = fields[:7]
            if self.pending is None or int(ident) != self.pending[0]:
                return

            ready, red, rc = None, None, None
            if len(fields) >= 10:
                green_flag, red_flag, rc_value = map(int, fields[7:10])
                if green_flag not in (0, 1) or red_flag not in (0, 1):
                    return
                if not -1 <= rc_value <= 100:
                    return
                ready, red = bool(green_flag), bool(red_flag)
                rc = None if rc_value == -1 else rc_value

            celsius = None if temp == "NA" else int(temp) / 100
            adc = None if light == "NA" else int(light)
            pressure_hpa = None
            if len(fields) == 11 and fields[10] != "NA":
                pascal = int(fields[10])
                if pascal > 0:
                    pressure_hpa = pascal / 100
            target_angle = int(angle)

            if adc is not None and not 0 <= adc <= ADC_MAX:
                return
            if not 0 <= target_angle <= 180:
                return
            if auto not in ("0", "1") or stop not in ("0", "1"):
                return
        except ValueError:
            return

        request = self.pending[2]
        self.pending = None
        if result == "OK":
            if request == "GET":
                if now >= self.feedback_until:
                    self.show_status(f"{self.port.port} · Çevrimiçi", TEAL)
            else:
                self.show_status("Servo komutu uygulandı", TEAL)
                self.feedback_until = now + 2
        else:
            message = {
                "STOP": "Servo durdu. Yeniden başlatmak için kartta PB13’e bas.",
                "RANGE": "Açı 0–180° arasında olmalı.",
                "BAD_CMD": "Kart komutu tanımadı.",
            }.get(result, result)
            self.show_status(message, AMBER)
            self.feedback_until = now + 2

        self.temperature.set(
            "—" if celsius is None else f"{celsius:.2f} °C".replace(".", ",")
        )
        self.pressure.set(
            "—" if pressure_hpa is None else f"{pressure_hpa:.2f} hPa".replace(".", ",")
        )
        self.light.set("—" if adc is None else str(adc))
        self.update_light_meter(adc)
        self.target.set(f"{target_angle}°")

        if stop == "1":
            self.set_mode("Mod seç · PWM kapalı", AMBER, target_angle)
        elif auto == "1":
            self.set_mode("Otomatik · LDR", TEAL, target_angle, active=True)
        else:
            self.set_mode("Manuel · PC", BLUE, target_angle, active=True)

        self.send_button.configure(state="disabled" if stop == "1" else "normal")
        self.auto_button.configure(state="normal")
        self.update_led_indicators(ready, red, rc)
        self.update_plot(now, celsius, adc, pressure_hpa)

    def update_plot(self, now, temperature, adc, pressure_hpa):
        self.samples.append((now, temperature, adc, pressure_hpa))
        while now - self.samples[0][0] > HISTORY_SECONDS:
            self.samples.popleft()

        xs = [timestamp - now for timestamp, _, _, _ in self.samples]
        temperatures = [
            float("nan") if value is None else value for _, value, _, _ in self.samples
        ]
        lights = [
            float("nan") if value is None else value for _, _, value, _ in self.samples
        ]
        self.line.set_data(xs, temperatures)
        self.light_line.set_data(xs, lights)
        pressures = [float("nan") if value is None else value for _, _, _, value in self.samples]
        self.pressure_line.set_data(xs, pressures)
        valid_pressures = [value for _, _, _, value in self.samples if value is not None]
        if valid_pressures:
            low_p, high_p = min(valid_pressures), max(valid_pressures)
            center_p = (low_p + high_p) / 2
            radius_p = max(0.5, (high_p - low_p) * 0.65)
            self.pressure_axes.set_ylim(center_p - radius_p, center_p + radius_p)

        for marker, value in ((self.latest, temperature),
                              (self.latest_pressure, pressure_hpa),
                              (self.latest_light, adc)):
            if value is None:
                marker.set_data([], [])
            else:
                marker.set_data([0], [value])

        valid = [value for _, value, _, _ in self.samples if value is not None]
        if valid:
            low, high = min(valid), max(valid)
            center = (low + high) / 2
            radius = max(0.25, (high - low) * 0.65)
            self.axes.set_ylim(center - radius, center + radius)

        self.canvas.draw_idle()

    def exchange(self, now):
        self.rx.extend(self.port.read(1024))

        while b"\n" in self.rx:
            line, _, rest = self.rx.partition(b"\n")
            self.rx = rest
            self.receive_line(line, now)

        if len(self.rx) > 512:
            self.rx.clear()

        if self.pending is not None:
            if now < self.pending[1]:
                return
            self.pending = None
            self.send_button.configure(state="disabled")
            self.auto_button.configure(state="disabled")
            self.set_mode("Kart yanıtı bekleniyor", AMBER)
            self.update_led_indicators()
            self.show_status("Yanıt zaman aşımı · Yeniden sorgulanıyor", AMBER)

        if self.command is None and now < self.next_poll:
            return

        command = self.command or "GET"
        self.command = None
        self.sequence = self.sequence % 999_999_999 + 1
        packet = f"{self.sequence} {command}\n".encode("ascii")

        if self.port.write(packet) != len(packet):
            raise serial.SerialException("Paketin tamamı gönderilemedi.")

        self.pending = (self.sequence, now + 0.8, command)
        self.next_poll = now + 0.4

    def service(self):
        if self.port is not None:
            try:
                self.exchange(time.monotonic())
            except (serial.SerialException, OSError) as error:
                self.disconnect(f"USB hatası: {error}")

        self.root.after(30, self.service)


if __name__ == "__main__":
    root = tk.Tk()
    Dashboard(root)
    root.mainloop()