"""Köyden en yakın hastaneye güvenli rota.

Standart araç yalnızca açık yoldan gider. 4x4 riskli yoldan da gider, ama o yolun uzunluğu 1,5 kat sayılır.
"""
from itertools import product

from . import hesap

RISKLI_KATSAYI = 1.5
YEDEK_SAYISI = 2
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


def kapatip_ara(yerler, yollar, ana_rota, kapananlar):
    """Bu yollar kapansaydı en yakın hastaneye nasıl gidilirdi?"""
    kalan_yollar = [yol for yol in yollar if yol["id"] not in kapananlar]
    return en_yakin_hastaneye(yerler, kalan_yollar, ana_rota["kaynak"], ana_rota["arac"])


def yedek_rotalar(yerler, yollar, ana_rota):
    """En iyi rotadan sonraki en ucuz iki rota.

    Yedek rota, önceki rotaların her birinden en az bir yolu kullanmaz. O yüzden her rotadan bir yol
    kapatıp yeniden ararız. Bütün kapatma seçeneklerini dener, en ucuz sonucu alırız.
    """
    rotalar = [ana_rota]
    while len(rotalar) <= YEDEK_SAYISI:
        secenekler = product(*[rota["yollar"] for rota in rotalar])
        adaylar = [kapatip_ara(yerler, yollar, ana_rota, kapananlar) for kapananlar in secenekler]
        adaylar = [aday for aday in adaylar if aday["hastane"]]
        if not adaylar:
            break
        rotalar.append(min(adaylar, key=lambda aday: aday["maliyet"]))
    return rotalar[1:]


def yedeksiz_yollar(yerler, yollar, ana_rota):
    """En iyi rotada, kapanınca hastaneye ulaşımı tamamen kesen yollar."""
    return [yol_id for yol_id in ana_rota["yollar"] if kapatip_ara(yerler, yollar, ana_rota, [yol_id])["hastane"] is None]


def engelleyen_yollar(yerler, yollar, ana_rota):
    """Aracın giremediği, rotanın uğradığı yerlere bağlı yollar.

    Hiç rota yoksa aracın gidebildiği bütün yerlere bakılır: çıkışı kapatan yollar bunlardır.
    """
    gecilen = GECILEN_DURUMLAR[ana_rota["arac"]]
    gidilen_yerler = ana_rota["duraklar"]
    if not gidilen_yerler:
        acik_ag = hesap.ag_kur(yerler, [yol for yol in yollar if yol["durum"] in gecilen])
        gidilen_yerler = hesap.mesafeler(acik_ag, ana_rota["kaynak"])
    return [yol for yol in yollar if yol["durum"] not in gecilen
            and (yol["baslangic"] in gidilen_yerler or yol["bitis"] in gidilen_yerler)]
