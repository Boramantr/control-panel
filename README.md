# Control Panel — Sistem İzleme

Sade, modern bir Windows masaüstü uygulaması. CPU/GPU kullanımı, sıcaklık, fan, RAM, disk ve ağ trafiğini canlı gösterir; her saniyenin anlık değerini SQLite'e yazar.

## Kurulum

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## CPU sıcaklığı / anakart fanı (opsiyonel ama önerilir)

Windows, CPU sıcaklığını standart API'lerle vermez. Tam veri için **LibreHardwareMonitorLib.dll** gerekir:

1. https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases adresinden son sürümü indir.
2. Zip içindeki `LibreHardwareMonitorLib.dll` dosyasını proje altında `lib/` klasörüne koy:
   ```
   control panel/
     ├── lib/
     │   └── LibreHardwareMonitorLib.dll
     └── main.py
   ```
3. Uygulamayı **yönetici olarak** çalıştır (sensör okuma için gerekli).

DLL yoksa uygulama yine çalışır — yalnız CPU sıcaklığı / fan kartları "veri yok" gösterir.

## GPU

- NVIDIA: sürücü kuruluysa otomatik (kullanım, sıcaklık, fan%, VRAM).
- AMD/Intel: LibreHardwareMonitor DLL'i ile sıcaklık okunabilir (kullanım yok).

## Veritabanı

Tek tablo: `snapshots` (PK = `ts`). Son 24 saat saklanır, eskisi otomatik silinir.
Dosya: `history.db` (proje klasöründe).

## Dosyalar

- `main.py` — UI (customtkinter)
- `sensors.py` — psutil + pynvml + LibreHardwareMonitor soyutlaması
- `db.py` — SQLite (thread-safe, retention'lı)
