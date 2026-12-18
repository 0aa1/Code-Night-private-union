"""Alet çantasını bambaşka bir yöntemle (Floyd-Warshall) yeniden hesaplayıp karşılaştırır."""
import itertools
import random

import pytest

from uygulama import hesap
from uygulama.veritabani import KOK

S1 = KOK / "veri" / "S1_kapatma_listesi.json"


def bagimsiz_mesafeler(yerler, yollar, riskli_gecilir):
    """Bütün ikililer arası en kısa mesafe. Dijkstra kodundan hiçbir şey kullanmaz."""
    sonsuz = float("inf")
    d = {(a, b): 0 if a == b else sonsuz for a in yerler for b in yerler}
    for yol in yollar:
        if yol["durum"] == "acik" or (riskli_gecilir and yol["durum"] == "riskli"):
            for uc in ((yol["baslangic"], yol["bitis"]), (yol["bitis"], yol["baslangic"])):
                d[uc] = min(d[uc], yol["uzunluk_km"])
    for k, a, b in itertools.product(yerler, repeat=3):
        d[a, b] = min(d[a, b], d[a, k] + d[k, b])
    return d


@pytest.mark.parametrize("deneme", range(60))
def test_iki_yontem_ayni_sonucu_verir(deneme):
    rasgele = random.Random(deneme)
    yerler, yollar = hesap.temiz_veri()
    for yol in rasgele.sample(yollar, rasgele.randint(0, 15)):  # rasgele fırtına
        yol["durum"] = rasgele.choice(["kapali", "riskli"])
    riskli = deneme % 2 == 0
    ag, d = hesap.ag_kur(yerler, yollar, riskli), bagimsiz_mesafeler(yerler, yollar, riskli)
    uzunluk = {yol["id"]: yol["uzunluk_km"] for yol in yollar}
    hastaneler = [y for y in yerler if yerler[y].get("hastane")]
    for a in yerler:
        bulunan = hesap.mesafeler(ag, a)
        assert all(bulunan.get(b, (float("inf"),))[0] == d[a, b] for b in yerler)
        en_kisa = min(d[a, h] for h in hastaneler)
        r = hesap.en_yakin_hastane(yerler, ag, a)
        assert (r is None) == (en_kisa == float("inf"))
        if r:  # yazılan yolların km toplamı da tutmalı, beraberlikler de eksiksiz olmalı
            assert r["km"] == en_kisa == sum(uzunluk[y] for y in r["yollar"])
            assert {r["hastane"], *r["berabere"]} == {h for h in hastaneler if d[a, h] == en_kisa}


def test_s1_cevabi():
    yerler, yollar = hesap.temiz_veri([S1])
    koyler = hesap.kesilen_koyler(yerler, hesap.ag_kur(yerler, yollar))
    assert koyler == ["K03", "K04", "K05", "K08"] and hesap.nufus(yerler, koyler) == 915


def test_olmayan_yol_ve_yer_sessizce_gecilmez():
    with pytest.raises(ValueError):
        hesap.temiz_veri(kapat=["Y99"])
    yerler, yollar = hesap.temiz_veri()
    with pytest.raises(ValueError):
        hesap.rota(hesap.ag_kur(yerler, yollar), "K99", "M")


@pytest.mark.parametrize("komut, beklenen", [
    (["hastane", "K15", "--saat", "5"], "ULAŞIM YOK"),
    (["hastane", "K15", "--saat", "6"], "19.5 maliyet"),
    (["hastane", "K10", "--saat", "1"], "30 maliyet"),
    (["hastane", "K05", "--saat", "3", "--risklisiz"], "ULAŞIM YOK"),
    (["yol", "Y22", "--saat", "12"], "5 puan, kapali"),
])
def test_komut_satiri_saate_gore_hesaplar(capsys, komut, beklenen):
    hesap.main(komut)
    assert beklenen in capsys.readouterr().out
