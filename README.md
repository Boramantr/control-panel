# Control Panel — System Monitor

A clean, modern Windows desktop app that shows live system metrics: CPU/GPU usage and temperature, fan speeds, RAM, disk, and network throughput. Every sample is written to a small SQLite history file.

Built with `customtkinter` for the UI, `psutil` + `pynvml` for sensors, and (optionally) `LibreHardwareMonitorLib` via `pythonnet` for CPU temperatures and motherboard fans.

## Features

- 60 FPS smoothed UI (value & color interpolation, no choppy jumps)
- Background sensor thread (500 ms sampling) decoupled from the UI thread
- Six metric cards with sparklines: CPU %, CPU °C, GPU %, GPU °C, RAM %, Disk %
- Network up/down, CPU fan RPM, GPU fan %
- SQLite history with 24-hour retention, auto-pruned

## Download

Grab the latest Windows installer from the [Releases page](https://github.com/Boramantr/control-panel/releases) and run it. The installer is signed-free, ~33 MB, and bundles everything — including `LibreHardwareMonitorLib.dll` for CPU temperature support.

After install, launch **Control Panel** from the Start menu (it requests admin rights automatically so sensors can be read).

## Run from source

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## CPU temperature / motherboard fans (optional but recommended)

Windows does not expose CPU temperatures through standard APIs. To enable those readings, drop **LibreHardwareMonitorLib.dll** into the project:

1. Download the latest release from https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases
2. Place `LibreHardwareMonitorLib.dll` under `lib/`:
   ```
   control-panel/
     ├── lib/
     │   └── LibreHardwareMonitorLib.dll
     └── main.py
   ```
3. Run the app **as Administrator** (required to read low-level sensors).

Without the DLL the app still runs — the CPU temperature / fan cards just show "no data".

## GPU support

- **NVIDIA**: automatic if the driver is installed (usage, temperature, fan %, VRAM).
- **AMD / Intel**: temperature via LibreHardwareMonitor DLL; utilization is not exposed.

## Database

Single table `snapshots(ts PRIMARY KEY, …)`. Inserts are thread-safe; rows older than 24 hours are removed periodically. File: `history.db` next to the app.

## Files

- `main.py` — UI (customtkinter), 60 FPS render loop with interpolation
- `sensors.py` — sensor abstraction (psutil + pynvml + LibreHardwareMonitor)
- `db.py` — SQLite layer with retention

## Build a standalone .exe

```powershell
pip install pyinstaller
pyinstaller --noconfirm --windowed --onefile --name ControlPanel `
  --collect-all customtkinter --hidden-import clr main.py
```

The resulting `dist\ControlPanel.exe` is portable. Keep the `lib\` folder next to it for full sensor coverage.
