"""Control Panel — sade, akıcı, modern sistem izleme arayüzü."""
from __future__ import annotations

import queue
import threading
import time
from collections import deque

import customtkinter as ctk

from sensors import SensorHub, Snapshot
from db import HistoryDB


SENSOR_MS = 500            # sensör örnekleme aralığı (ms)
UI_FPS = 60                # arayüz yenileme hızı
UI_MS = int(1000 / UI_FPS) # ~16 ms
HISTORY_LEN = 120          # sparkline örnek sayısı
SMOOTH = 0.18              # değer interpolasyon faktörü (0..1)

ACCENT = "#4f8cff"
WARN = "#ffb454"
DANGER = "#ff5d6c"
MUTED = "#8a93a6"
SURFACE = "#1b1f27"
SURFACE_2 = "#232833"


def color_for(value, warn: float, danger: float) -> str:
    if value is None:
        return MUTED
    if value >= danger:
        return DANGER
    if value >= warn:
        return WARN
    return ACCENT


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def lerp_color(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    r = int(a[0] + (b[0] - a[0]) * t)
    g = int(a[1] + (b[1] - a[1]) * t)
    bl = int(a[2] + (b[2] - a[2]) * t)
    return f"#{r:02x}{g:02x}{bl:02x}"


class Sparkline(ctk.CTkCanvas):
    def __init__(self, master, **kw):
        super().__init__(master, bg=SURFACE_2, highlightthickness=0,
                         height=90, **kw)
        self.data: deque[float] = deque(maxlen=HISTORY_LEN)
        self._color = ACCENT
        self.bind("<Configure>", lambda e: self._redraw())

    def push(self, v, color: str):
        self.data.append(float(v) if v is not None else 0.0)
        self._color = color
        self._redraw()

    def _redraw(self):
        self.delete("all")
        n = len(self.data)
        if n < 2:
            return
        w = self.winfo_width() or 220
        h = self.winfo_height() or 90
        vmax = max(self.data)
        vmin = min(self.data)
        rng = max(vmax - vmin, 1.0)
        pad = 6
        step = (w - 2 * pad) / (n - 1)
        line_pts = []
        fill_pts = [pad, h - pad]
        for i, val in enumerate(self.data):
            x = pad + i * step
            y = h - pad - ((val - vmin) / rng) * (h - 2 * pad)
            line_pts.extend([x, y])
            fill_pts.extend([x, y])
        fill_pts.extend([pad + (n - 1) * step, h - pad])
        self.create_polygon(*fill_pts, fill=self._color,
                            outline="", stipple="gray25")
        self.create_line(*line_pts, fill=self._color, width=2, smooth=True)


class MetricCard(ctk.CTkFrame):
    def __init__(self, master, title: str, unit: str = "", warn=70, danger=90):
        super().__init__(master, fg_color=SURFACE_2, corner_radius=14)
        self.unit = unit
        self.warn = warn
        self.danger = danger

        # interpolasyon state
        self.target = None
        self.display = 0.0
        self.has_value = False
        self.cur_color = ACCENT
        self.target_color = ACCENT

        self.title = ctk.CTkLabel(self, text=title, text_color=MUTED,
                                  font=("Segoe UI", 12, "bold"), anchor="w")
        self.title.pack(fill="x", padx=16, pady=(14, 0))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(2, 4))
        self.value = ctk.CTkLabel(row, text="—", text_color="white",
                                  font=("Segoe UI", 28, "bold"), anchor="w")
        self.value.pack(side="left")
        self.unit_lbl = ctk.CTkLabel(row, text=unit, text_color=MUTED,
                                     font=("Segoe UI", 13), anchor="w")
        self.unit_lbl.pack(side="left", padx=(6, 0), pady=(10, 0))

        self.sub = ctk.CTkLabel(self, text="", text_color=MUTED,
                                font=("Segoe UI", 11), anchor="w")
        self.sub.pack(fill="x", padx=16)

        self.spark = Sparkline(self)
        self.spark.pack(fill="both", expand=True, padx=12, pady=(8, 12))

    def set_target(self, value, sub: str = ""):
        self.sub.configure(text=sub if value is not None else (sub or "veri yok"))
        if value is None:
            self.target = None
            self.has_value = False
            self.value.configure(text="—", text_color=MUTED)
            return
        self.target = float(value)
        if not self.has_value:
            self.display = self.target
            self.has_value = True
        self.target_color = color_for(self.target, self.warn, self.danger)

    def tick(self):
        """UI tick: değeri ve rengi yumuşakça hedefe çek, sparkline'a bas."""
        if not self.has_value or self.target is None:
            return
        # değer lerp
        self.display += (self.target - self.display) * SMOOTH
        if abs(self.display - self.target) < 0.01:
            self.display = self.target
        # renk lerp
        self.cur_color = lerp_color(self.cur_color, self.target_color, SMOOTH)
        # gösterim
        v = self.display
        text = f"{v:.0f}" if v >= 10 else f"{v:.1f}"
        self.value.configure(text=text, text_color=self.cur_color)
        self.spark.push(v, self.cur_color)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Control Panel — Sistem İzleme")
        self.geometry("980x620")
        self.minsize(880, 560)
        self.configure(fg_color=SURFACE)

        self.hub = SensorHub()
        self.db = HistoryDB()
        self.q: queue.Queue[Snapshot] = queue.Queue(maxsize=4)
        self._stop = threading.Event()
        self._last_snap: Snapshot | None = None

        self._build_ui()
        threading.Thread(target=self._sampler, daemon=True).start()
        self.after(UI_MS, self._ui_tick)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(header, text="Sistem Durumu",
                     font=("Segoe UI", 22, "bold"), text_color="white"
                     ).pack(side="left")
        self.status = ctk.CTkLabel(header, text="bağlanıyor…",
                                   font=("Segoe UI", 11), text_color=MUTED)
        self.status.pack(side="right")

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=18, pady=10)
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="col")
        for r in range(2):
            grid.grid_rowconfigure(r, weight=1, uniform="row")

        self.cards = {
            "cpu":      MetricCard(grid, "CPU Kullanımı", "%", 75, 92),
            "cpu_temp": MetricCard(grid, "CPU Sıcaklığı", "°C", 75, 90),
            "gpu":      MetricCard(grid, "GPU Kullanımı", "%", 80, 95),
            "gpu_temp": MetricCard(grid, "GPU Sıcaklığı", "°C", 75, 88),
            "ram":      MetricCard(grid, "Bellek (RAM)", "%", 75, 90),
            "disk":     MetricCard(grid, "Disk (C:)",    "%", 80, 92),
        }
        layout = [
            ("cpu", 0, 0), ("cpu_temp", 0, 1), ("gpu", 0, 2),
            ("ram", 1, 0), ("disk", 1, 1), ("gpu_temp", 1, 2),
        ]
        for key, r, c in layout:
            self.cards[key].grid(row=r, column=c, padx=8, pady=8, sticky="nsew")

        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=24, pady=(4, 16))
        self.net_lbl = ctk.CTkLabel(foot, text="Ağ: —", text_color=MUTED,
                                    font=("Segoe UI", 11))
        self.net_lbl.pack(side="left")
        self.fan_lbl = ctk.CTkLabel(foot, text="Fan: —", text_color=MUTED,
                                    font=("Segoe UI", 11))
        self.fan_lbl.pack(side="left", padx=18)
        self.db_lbl = ctk.CTkLabel(foot, text="", text_color=MUTED,
                                   font=("Segoe UI", 11))
        self.db_lbl.pack(side="right")

    def _sampler(self):
        while not self._stop.is_set():
            try:
                snap = self.hub.read()
                self.db.insert(snap.as_row())
                if self.q.full():
                    try: self.q.get_nowait()
                    except queue.Empty: pass
                self.q.put_nowait(snap)
            except Exception as e:
                print("sampler error:", e)
            self._stop.wait(SENSOR_MS / 1000)

    def _ui_tick(self):
        # yeni snapshot varsa hedefleri güncelle
        snap = None
        try:
            while True:
                snap = self.q.get_nowait()
        except queue.Empty:
            pass
        if snap:
            self._apply_targets(snap)
            self._last_snap = snap
        # tüm kartları yumuşakça hedefe çek (her tickte)
        for card in self.cards.values():
            card.tick()
        self.after(UI_MS, self._ui_tick)

    def _apply_targets(self, s: Snapshot):
        self.cards["cpu"].set_target(
            s.cpu_percent, f"{s.cpu_freq_mhz/1000:.2f} GHz" if s.cpu_freq_mhz else "")
        self.cards["cpu_temp"].set_target(
            s.cpu_temp_c, "" if s.cpu_temp_c is not None else "LibreHardwareMonitor gerekli")
        self.cards["ram"].set_target(
            s.ram_percent, f"{s.ram_used_gb:.1f} / {s.ram_total_gb:.1f} GB")
        self.cards["disk"].set_target(
            s.disk_percent, f"{s.disk_used_gb:.0f} / {s.disk_total_gb:.0f} GB")
        self.cards["gpu"].set_target(
            s.gpu_util, s.gpu_name or "GPU bulunamadı")
        gpu_sub = ""
        if s.gpu_mem_used_gb is not None:
            gpu_sub = f"{s.gpu_mem_used_gb:.1f} / {s.gpu_mem_total_gb:.1f} GB"
        self.cards["gpu_temp"].set_target(s.gpu_temp_c, gpu_sub)

        self.net_lbl.configure(
            text=f"Ağ: ↓ {s.net_down_kbps:7.1f} KB/s   ↑ {s.net_up_kbps:7.1f} KB/s")
        fans = []
        if s.cpu_fan_rpm: fans.append(f"CPU {s.cpu_fan_rpm:.0f} RPM")
        if s.gpu_fan_percent is not None: fans.append(f"GPU {s.gpu_fan_percent:.0f}%")
        self.fan_lbl.configure(text="Fan: " + (" · ".join(fans) if fans else "—"))
        self.status.configure(text=time.strftime("güncellendi %H:%M:%S"))
        self.db_lbl.configure(text=f"history.db · {SENSOR_MS} ms örnekleme · {UI_FPS} FPS")

    def _on_close(self):
        self._stop.set()
        try: self.db.close()
        except Exception: pass
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
