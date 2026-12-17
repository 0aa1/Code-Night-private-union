"""Veritabanı bağlantısı ve tablolar (SQLite, tek dosya)."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERITABANI_YOLU = KOK / "kis_kalkani.db"

TABLOLAR = """
CREATE TABLE IF NOT EXISTS yerlesimler (
    id       TEXT PRIMARY KEY,
    ad       TEXT NOT NULL,
    ilce     TEXT NOT NULL,
    tur      TEXT NOT NULL CHECK (tur IN ('merkez', 'koy')),
    rakim_m  REAL,
    lat      REAL NOT NULL,
    lon      REAL NOT NULL,
    hastane  INTEGER NOT NULL DEFAULT 0,  -- 1: hastane var, 0: yok
    nufus    INTEGER                      -- boş olabilir: bilinmiyor
);
CREATE TABLE IF NOT EXISTS yollar (
    id                TEXT PRIMARY KEY,
    baslangic         TEXT NOT NULL REFERENCES yerlesimler(id),
    bitis             TEXT NOT NULL REFERENCES yerlesimler(id),
    uzunluk_km        REAL NOT NULL,
    tip               TEXT NOT NULL CHECK (tip IN ('asfalt', 'stabilize', 'toprak')),
    en_yuksek_rakim_m REAL,
    hava_bolgesi      TEXT NOT NULL,
    durum             TEXT NOT NULL CHECK (durum IN ('acik', 'riskli', 'kapali'))
);
CREATE TABLE IF NOT EXISTS durum_gecmisi (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    yol_id     TEXT NOT NULL REFERENCES yollar(id),
    kim        TEXT NOT NULL,
    zaman      TEXT NOT NULL,             -- UTC, örnek: 2026-12-17T19:30:00+00:00
    eski_durum TEXT NOT NULL,
    yeni_durum TEXT NOT NULL,
    gerekce    TEXT NOT NULL
);
"""


@contextmanager
def baglan():
    """Bağlantı açar. İş hatasız biterse kaydeder, hata çıkarsa her şeyi geri alır."""
    vt = sqlite3.connect(VERITABANI_YOLU)
    vt.row_factory = sqlite3.Row
    vt.execute("PRAGMA foreign_keys = ON")
    try:
        with vt:
            yield vt
    finally:
        vt.close()


def tablolari_kur():
    with baglan() as vt:
        vt.executescript(TABLOLAR)
