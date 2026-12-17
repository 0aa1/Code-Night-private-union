"""Modül 2 testleri: risk motoru ve hava. Çalıştırmak için: python -m pytest"""
import json

import pytest

from uygulama import risk
from uygulama.veritabani import KOK

from .test_modul1 import degistir, istemci  # noqa: F401  aynı deneme veritabanını kullanır

ORNEKLER = json.loads((KOK / "veri" / "ornek_testler.json").read_text(encoding="utf-8"))
YOL_ORNEKLERI = [o for o in ORNEKLER if "yol" in o]


def puan(tip="asfalt", rakim=1000, kar=0, ruzgar=0, sicaklik=0):
    hava = {"kar_cm": kar, "ruzgar_kmh": ruzgar, "sicaklik_c": sicaklik}
    return sum(risk.risk_etkenleri({"tip": tip, "en_yuksek_rakim_m": rakim}, hava).values())


# ---------- 2.2 Risk motoru ----------
@pytest.mark.parametrize("ozellik, beklenen", [
    ({"tip": "asfalt"}, 0), ({"tip": "stabilize"}, 1), ({"tip": "toprak"}, 2),
    ({"kar": 9}, 0), ({"kar": 10}, 1), ({"kar": 29}, 1), ({"kar": 30}, 2), ({"kar": 49}, 2), ({"kar": 50}, 3),
    ({"ruzgar": 39}, 0), ({"ruzgar": 40}, 1), ({"ruzgar": 59}, 1), ({"ruzgar": 60}, 2),
    ({"rakim": 1799}, 0), ({"rakim": 1800}, 1),
    ({"sicaklik": -9}, 0), ({"sicaklik": -10}, 1),
])
def test_2_2_her_etken_sinir_degerde_dogru_puan_verir(ozellik, beklenen):
    assert puan(**ozellik) == beklenen


def test_2_2_puanlar_toplanir():
    assert puan(tip="toprak", rakim=1900, kar=30, ruzgar=45, sicaklik=-12) == 7


@pytest.mark.parametrize("puani, beklenen", [(0, "acik"), (2, "acik"), (3, "riskli"), (4, "riskli"), (5, "kapali"), (9, "kapali")])
def test_2_2_puan_duruma_cevrilir(puani, beklenen):
    assert risk.puandan_durum(puani) == beklenen


@pytest.mark.parametrize("puani, elle, beklenen", [
    (0, "kapali", "kapali"),   # elle kapalı: hava ne olursa olsun kapalı
    (0, "riskli", "riskli"),   # elle riskli: en az riskli
    (6, "riskli", "kapali"),   # ama hava daha kötüyse kapalı
    (6, "acik", "kapali"),     # elle açık havayı ezmez
])
def test_2_2_elle_girilen_durum_kurallari(puani, elle, beklenen):
    assert risk.son_durum(puani, elle) == beklenen


@pytest.mark.parametrize("ornek", YOL_ORNEKLERI, ids=lambda o: o["yol"])
def test_2_2_organizatorun_yol_ornekleri(istemci, ornek):
    yollar = {y["id"]: y for y in istemci.get(f"/api/yollar?saat={ornek['saat']}").json()}
    yol = yollar[ornek["yol"]]
    assert (yol["puan"], yol["durum"]) == (ornek["beklenen_skor"], ornek["beklenen_durum"])


def test_2_2_elle_kapatilan_yol_her_saat_kapalidir(istemci):
    degistir(istemci, yol="Y01")
    assert all(istemci.get(f"/api/yollar/Y01?saat={saat}").json()["durum"] == "kapali" for saat in range(24))


def test_2_2_durum_filtresi_saate_gore_calisir(istemci):
    kapalilar = istemci.get("/api/yollar?saat=3&durum=kapali").json()
    assert "Y29" in {y["id"] for y in kapalilar} and all(y["durum"] == "kapali" for y in kapalilar)


# ---------- 2.1 Hava ----------
@pytest.mark.parametrize("adres", ["/hava", "/api/hava"])
@pytest.mark.parametrize("saat", ["05", "5", "05:00"])
def test_2_1_hava_uc_noktasi(istemci, adres, saat):
    hava = istemci.get(adres, params={"ilce": "Hizan", "saat": saat}).json()
    assert (hava["kar_cm"], hava["ruzgar_kmh"], hava["sicaklik_c"]) == (42, 50, -12)


def test_2_1_olmayan_ilce_ve_bozuk_saat(istemci):
    assert istemci.get("/hava?ilce=Van&saat=5").status_code == 404
    for saat in ("24", "-1", "abc", "05:30", ""):
        assert istemci.get("/hava", params={"ilce": "Hizan", "saat": saat}).status_code == 400


def test_2_1_modul1_veritabanina_hava_sonradan_eklenir(istemci):
    from uygulama import ice_aktar, veritabani
    degistir(istemci)
    with veritabani.baglan() as vt:
        vt.execute("DROP TABLE hava")
    ice_aktar.bossa_aktar()
    assert istemci.get("/hava?ilce=Hizan&saat=5").status_code == 200
    assert istemci.get("/api/yollar/Y01").json()["durum"] == "kapali"  # elle girilen durum kaybolmadı
