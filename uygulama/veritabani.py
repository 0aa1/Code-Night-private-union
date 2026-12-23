"""Veritabanı bağlantısı ve tablolar (SQLite, tek dosya)."""
import sqlite3
from contextlib import contextmanager

from . import bolge

KOK = bolge.KOK
# Her bölgenin kendi veritabanı olur, Bitlis'in yol durumları başka bölgeye karışmaz.
VERITABANI_YOLU = KOK / ("kis_kalkani.db" if bolge.ornek_mi() else f"kis_kalkani_{bolge.klasor().name}.db")

DURUMLAR = ("acik", "riskli", "kapali")
TIPLER = ("asfalt", "stabilize", "toprak")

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
CREATE TABLE IF NOT EXISTS hava (
    ilce       TEXT NOT NULL,
    saat       INTEGER NOT NULL CHECK (saat BETWEEN 0 AND 23),
    zaman      TEXT NOT NULL,             -- dosyadaki hali, örnek: 2027-01-15T05:00
    kar_cm     REAL NOT NULL,
    ruzgar_kmh REAL NOT NULL,
    sicaklik_c REAL NOT NULL,
    PRIMARY KEY (ilce, saat)
);
CREATE TABLE IF NOT EXISTS hava_alimi (
    id    INTEGER PRIMARY KEY CHECK (id = 1),  -- tek satır: havanın en son alındığı an
    zaman TEXT NOT NULL                        -- UTC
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
