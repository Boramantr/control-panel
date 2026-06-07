"""Sensör katmanı: CPU/RAM/Disk/Ağ + NVIDIA GPU + (opsiyonel) LibreHardwareMonitor."""
from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import Optional

import psutil


@dataclass
class Snapshot:
    ts: float = field(default_factory=time.time)
    cpu_percent: float = 0.0
    cpu_freq_mhz: float = 0.0
    cpu_temp_c: Optional[float] = None
    cpu_fan_rpm: Optional[float] = None
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    disk_percent: float = 0.0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    net_up_kbps: float = 0.0
    net_down_kbps: float = 0.0
    gpu_name: Optional[str] = None
    gpu_util: Optional[float] = None
    gpu_temp_c: Optional[float] = None
    gpu_fan_percent: Optional[float] = None
    gpu_mem_used_gb: Optional[float] = None
    gpu_mem_total_gb: Optional[float] = None

    def as_row(self) -> dict:
        return asdict(self)


class _NvidiaGPU:
    def __init__(self):
        self.ok = False
        self.handle = None
        self.name = None
        try:
            import pynvml
            pynvml.nvmlInit()
            self.pynvml = pynvml
            if pynvml.nvmlDeviceGetCount() > 0:
                self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                raw = pynvml.nvmlDeviceGetName(self.handle)
                self.name = raw.decode() if isinstance(raw, bytes) else raw
                self.ok = True
        except Exception:
            self.ok = False

    def read(self, snap: Snapshot):
        if not self.ok:
            return
        try:
            p = self.pynvml
            util = p.nvmlDeviceGetUtilizationRates(self.handle)
            mem = p.nvmlDeviceGetMemoryInfo(self.handle)
            snap.gpu_name = self.name
            snap.gpu_util = float(util.gpu)
            snap.gpu_temp_c = float(p.nvmlDeviceGetTemperature(self.handle, p.NVML_TEMPERATURE_GPU))
            try:
                snap.gpu_fan_percent = float(p.nvmlDeviceGetFanSpeed(self.handle))
            except Exception:
                snap.gpu_fan_percent = None
            snap.gpu_mem_used_gb = mem.used / (1024**3)
            snap.gpu_mem_total_gb = mem.total / (1024**3)
        except Exception:
            pass


class _LHM:
    """LibreHardwareMonitor opsiyonel: CPU sıcaklığı ve fan RPM için.

    Kullanım: LibreHardwareMonitorLib.dll dosyasını proje klasörüne (./lib/) koy.
    Yoksa sessizce devre dışı kalır.
    """
    def __init__(self):
        self.ok = False
        self.computer = None
        # PyInstaller exe ise sys.executable yanında; değilse script yanında ara
        base_dirs = []
        if getattr(sys, "frozen", False):
            base_dirs.append(os.path.dirname(sys.executable))
        base_dirs.append(os.path.dirname(os.path.abspath(__file__)))
        dll_path = None
        for base in base_dirs:
            cand = os.path.join(base, "lib", "LibreHardwareMonitorLib.dll")
            if os.path.isfile(cand):
                dll_path = cand
                break
        if dll_path is None:
            return
        try:
            import clr  # pythonnet
            clr.AddReference(dll_path)
            from LibreHardwareMonitor.Hardware import Computer  # type: ignore
            self.computer = Computer()
            self.computer.IsCpuEnabled = True
            self.computer.IsMotherboardEnabled = True
            self.computer.IsControllerEnabled = True
            self.computer.Open()
            self.ok = True
        except Exception:
            self.ok = False

    def read(self, snap: Snapshot):
        if not self.ok:
            return
        try:
            temps = []
            fans = []
            for hw in self.computer.Hardware:
                hw.Update()
                for sub in hw.SubHardware:
                    sub.Update()
                    for s in sub.Sensors:
                        self._collect(s, temps, fans)
                for s in hw.Sensors:
                    self._collect(s, temps, fans)
            if temps and snap.cpu_temp_c is None:
                snap.cpu_temp_c = max(temps)
            if fans and snap.cpu_fan_rpm is None:
                snap.cpu_fan_rpm = max(fans)
        except Exception:
            pass

    @staticmethod
    def _collect(sensor, temps, fans):
        try:
            name = (sensor.Name or "").lower()
            stype = str(sensor.SensorType)
            val = sensor.Value
            if val is None:
                return
            if stype.endswith("Temperature") and ("cpu" in name or "package" in name or "core" in name or "tctl" in name):
                temps.append(float(val))
            elif stype.endswith("Fan"):
                fans.append(float(val))
        except Exception:
            pass


class SensorHub:
    def __init__(self):
        self._last_net = psutil.net_io_counters()
        self._last_t = time.time()
        psutil.cpu_percent(interval=None)  # ilk çağrıyı pişir
        self.gpu = _NvidiaGPU()
        self.lhm = _LHM()

    def read(self) -> Snapshot:
        snap = Snapshot()
        snap.cpu_percent = psutil.cpu_percent(interval=None)
        try:
            f = psutil.cpu_freq()
            if f:
                snap.cpu_freq_mhz = f.current
        except Exception:
            pass

        vm = psutil.virtual_memory()
        snap.ram_percent = vm.percent
        snap.ram_used_gb = vm.used / (1024**3)
        snap.ram_total_gb = vm.total / (1024**3)

        try:
            du = psutil.disk_usage("C:\\" if os.name == "nt" else "/")
            snap.disk_percent = du.percent
            snap.disk_used_gb = du.used / (1024**3)
            snap.disk_total_gb = du.total / (1024**3)
        except Exception:
            pass

        now = time.time()
        net = psutil.net_io_counters()
        dt = max(now - self._last_t, 1e-6)
        snap.net_up_kbps = (net.bytes_sent - self._last_net.bytes_sent) / dt / 1024
        snap.net_down_kbps = (net.bytes_recv - self._last_net.bytes_recv) / dt / 1024
        self._last_net, self._last_t = net, now

        # psutil sıcaklıkları (Windows'ta genelde boş)
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for key in ("coretemp", "k10temp", "cpu_thermal"):
                    if key in temps and temps[key]:
                        snap.cpu_temp_c = max(t.current for t in temps[key])
                        break
            fans = psutil.sensors_fans() if hasattr(psutil, "sensors_fans") else None
            if fans:
                for arr in fans.values():
                    if arr:
                        snap.cpu_fan_rpm = max(f.current for f in arr)
                        break
        except Exception:
            pass

        self.gpu.read(snap)
        self.lhm.read(snap)
        return snap
