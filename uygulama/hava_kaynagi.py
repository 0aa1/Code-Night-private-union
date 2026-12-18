"""Havayı kaynağından alır ve veritabanına yazar. Alamazsa veritabanındaki son bilinen hava kullanılır."""
import logging
import os
from datetime import datetime
from pathlib import Path

from . import ice_aktar
from .veritabani import KOK, baglan

kayit = logging.getLogger("uvicorn.error")


def havayi_yenile():
    """Cevaba yazılacak bilgiyi döndürür: "güncel" ya da "son bilinen veri (alınma zamanı ...)"."""
    dosya = Path(os.environ.get("HAVA_KAYNAGI") or KOK / "veri" / "hava.json")
    try:
        hava = ice_aktar.havayi_oku(dosya)
        sorunlar = ice_aktar.havayi_denetle(hava, ice_aktar.dosyalari_oku()[1])
        if sorunlar:
            raise ValueError(sorunlar[0])
        with baglan() as vt:
            ice_aktar.havayi_yaz(vt, hava)
        return "güncel"
    except Exception as hata:  # kaynak yok, bozuk veya eksik olabilir: hiçbiri servisi durdurmamalı
        kayit.warning("Hava alınamadı, son bilinen veri kullanılıyor: %s", hata)
        return f"son bilinen veri (alınma zamanı {son_alinma_zamani()})"


def son_alinma_zamani():
    with baglan() as vt:
        satir = vt.execute("SELECT zaman FROM hava_alimi").fetchone()
    if satir is None:
        return "bilinmiyor"
    return datetime.fromisoformat(satir["zaman"]).strftime("%d.%m.%Y %H:%M UTC")

