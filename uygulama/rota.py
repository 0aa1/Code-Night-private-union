"""Köyden en yakın hastaneye güvenli rota.

Standart araç yalnızca açık yoldan gider. 4x4 riskli yoldan da gider, ama o yolun uzunluğu 1,5 kat sayılır.
"""
from . import hesap

RISKLI_KATSAYI = 1.5
GECILEN_DURUMLAR = {"standart": {"acik"}, "4x4": {"acik", "riskli"}}


def yol_maliyeti(yol):
    return yol["uzunluk_km"] * (RISKLI_KATSAYI if yol["durum"] == "riskli" else 1)


def en_yakin_hastaneye(yerler, yollar, kaynak, arac):
    """yollar: durumu o saate göre hesaplanmış yollar. Hiçbir hastaneye yol yoksa sonuc ULAŞILAMAZ olur."""
    uygun = [{**yol, "uzunluk_km": yol_maliyeti(yol)} for yol in yollar if yol["durum"] in GECILEN_DURUMLAR[arac]]
    bulunan = hesap.en_yakin_hastane(yerler, hesap.ag_kur(yerler, uygun), kaynak)
    if bulunan is None:
        return {"sonuc": "ULAŞILAMAZ", "kaynak": kaynak, "arac": arac, "hastane": None, "maliyet": None, "uzunluk_km": None, "yollar": [], "duraklar": []}
    gercek_km = {yol["id"]: yol["uzunluk_km"] for yol in yollar}
    return {
        "sonuc": "ULAŞILDI", "kaynak": kaynak, "arac": arac, "hastane": bulunan["hastane"],
        "maliyet": bulunan["km"], "uzunluk_km": sum(gercek_km[y] for y in bulunan["yollar"]),
        "yollar": bulunan["yollar"], "duraklar": bulunan["duraklar"], "ayni_maliyetli_hastaneler": bulunan["berabere"],
    }
