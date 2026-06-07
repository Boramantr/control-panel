"""Sade SQLite katmanı: snapshot tablosu + retention."""
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    ts            REAL PRIMARY KEY,
    cpu_percent   REAL,
    cpu_freq_mhz  REAL,
    cpu_temp_c    REAL,
    cpu_fan_rpm   REAL,
    ram_percent   REAL,
    ram_used_gb   REAL,
    ram_total_gb  REAL,
    disk_percent  REAL,
    disk_used_gb  REAL,
    disk_total_gb REAL,
    net_up_kbps   REAL,
    net_down_kbps REAL,
    gpu_name      TEXT,
    gpu_util      REAL,
    gpu_temp_c    REAL,
    gpu_fan_percent REAL,
    gpu_mem_used_gb  REAL,
    gpu_mem_total_gb REAL
);
CREATE INDEX IF NOT EXISTS idx_snapshots_ts ON snapshots(ts);
"""


class HistoryDB:
    def __init__(self, path: str = "history.db", retain_seconds: int = 24 * 3600):
        self.path = str(Path(path).resolve())
        self.retain = retain_seconds
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.commit()
        self._writes = 0

    def insert(self, row: dict):
        cols = ",".join(row.keys())
        placeholders = ",".join("?" * len(row))
        with self._lock:
            self._conn.execute(
                f"INSERT OR REPLACE INTO snapshots ({cols}) VALUES ({placeholders})",
                list(row.values()),
            )
            self._writes += 1
            if self._writes % 30 == 0:
                self._conn.execute(
                    "DELETE FROM snapshots WHERE ts < ?",
                    (row["ts"] - self.retain,),
                )
                self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.commit()
            self._conn.close()
