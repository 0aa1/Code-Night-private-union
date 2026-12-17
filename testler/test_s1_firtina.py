"""Sürpriz görev 1: fırtına kapatmaları ve hastaneye ulaşımı kesilen köyler."""
from uygulama import kapatma_aktar, sorgular
from uygulama.veritabani import KOK

from .test_modul1 import istemci  # noqa: F401

DOSYA = KOK / "veri" / "S1_kapatma_listesi.json"


def test_firtinadan_once_herkes_ulasir(istemci):
    assert istemci.get("/api/ulasim/kesilen-koyler").json() == {"koyler": [], "toplam_nufus": 0}


def test_firtinadan_sonra_kesilen_koyler(istemci):
    assert len(kapatma_aktar.kapatmalari_aktar(DOSYA)) == 7
    sonuc = istemci.get("/api/ulasim/kesilen-koyler").json()
    assert [k["id"] for k in sonuc["koyler"]] == ["K03", "K04", "K05", "K08"]
    assert sonuc["toplam_nufus"] == 915


def test_ikinci_aktarma_gecmisi_cogaltmaz(istemci):
    kapatma_aktar.kapatmalari_aktar(DOSYA)
    assert kapatma_aktar.kapatmalari_aktar(DOSYA) == []
    kayitlar = sorgular.yol_gecmisi("Y08")
    assert len(kayitlar) == 1 and kayitlar[0]["kim"] == "AKOM"
