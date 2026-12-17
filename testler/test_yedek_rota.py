"""Yedek rota testleri. Çalıştırmak için: python -m pytest"""
from uygulama import rota

from .test_modul1 import istemci  # noqa: F401
from .test_modul2 import YERLER, deneme_yolu


def bul(yollar):
    ana_rota = rota.en_yakin_hastaneye(YERLER, yollar, "KOY", "4x4")
    yedekler = [yedek["yollar"] for yedek in rota.yedek_rotalar(YERLER, yollar, ana_rota)]
    return ana_rota["yollar"], yedekler, rota.yedeksiz_yollar(YERLER, yollar, ana_rota)


def test_yedekler_ucuzdan_pahaliya_siralanir():
    yollar = [deneme_yolu("A", "KOY", "ARA", 5), deneme_yolu("B", "ARA", "H1", 5), deneme_yolu("C", "KOY", "H2", 30), deneme_yolu("D", "ARA", "H2", 9)]
    assert bul(yollar) == (["A", "B"], [["A", "D"], ["C"]], [])


def test_tek_yolluk_rotanin_da_iki_yedegi_bulunur():
    yollar = [deneme_yolu("A", "KOY", "H1", 5), deneme_yolu("B", "KOY", "H1", 8), deneme_yolu("C", "KOY", "H2", 9), deneme_yolu("D", "KOY", "H2", 20)]
    assert bul(yollar) == (["A"], [["B"], ["C"]], [])


def test_tek_yol_varsa_yedegi_yoktur():
    assert bul([deneme_yolu("A", "KOY", "H1", 5)]) == (["A"], [], ["A"])


def test_yedek_de_kapali_yoldan_gecmez():
    assert bul([deneme_yolu("A", "KOY", "H1", 5), deneme_yolu("B", "KOY", "H2", 6, "kapali")]) == (["A"], [], ["A"])


def test_api_yedekleri_ve_yedeksiz_yollari_verir(istemci):
    sonuc = istemci.get("/api/rota?kaynak=K06&arac=4x4&saat=7").json()
    assert sonuc["yollar"] == ["Y18", "Y17"]  # en iyi rota değişmedi
    assert sonuc["yedekler"] and all(yedek["maliyet"] >= sonuc["maliyet"] and yedek["adimlar"] for yedek in sonuc["yedekler"])


def test_api_ulasilamazsa_yedek_bos(istemci):
    sonuc = istemci.get("/api/rota?kaynak=K03&arac=standart&saat=3").json()
    assert (sonuc["sonuc"], sonuc["yedekler"], sonuc["yedeksiz_yollar"]) == ("ULAŞILAMAZ", [], [])
