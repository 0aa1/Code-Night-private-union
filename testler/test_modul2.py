"""Modül 2 testleri: risk motoru, rota ve hava. Çalıştırmak için: python -m pytest"""
import json

import pytest

from uygulama import risk, rota
from uygulama.veritabani import KOK

from .test_modul1 import degistir, istemci  # noqa: F401  aynı deneme veritabanını kullanır

ORNEKLER = json.loads((KOK / "veri" / "ornek_testler.json").read_text(encoding="utf-8"))
YOL_ORNEKLERI = [o for o in ORNEKLER if "yol" in o]
ROTA_ORNEKLERI = [o for o in ORNEKLER if "sorgu" in o]


def puan(tip="asfalt", rakim=1000, kar=0, ruzgar=0, sicaklik=0, saat=12):
    hava = {"saat": saat, "kar_cm": kar, "ruzgar_kmh": ruzgar, "sicaklik_c": sicaklik}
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
    # Örnekler Valilik kararından (S4) önce yazıldı. O iki ek puan çıkınca aynı sonuç gelmeli.
    eski_puan = yol["puan"] - yol["etkenler"]["gece"] - yol["etkenler"]["camur"]
    assert (eski_puan, risk.puandan_durum(eski_puan)) == (ornek["beklenen_skor"], ornek["beklenen_durum"])


def test_2_2_elle_kapatilan_yol_her_saat_kapalidir(istemci):
    degistir(istemci, yol="Y01")
    assert all(istemci.get(f"/api/yollar/Y01?saat={saat}").json()["durum"] == "kapali" for saat in range(24))


def test_2_2_durum_filtresi_saate_gore_calisir(istemci):
    kapalilar = istemci.get("/api/yollar?saat=3&durum=kapali").json()
    assert "Y29" in {y["id"] for y in kapalilar} and all(y["durum"] == "kapali" for y in kapalilar)


# ---------- 2.3 Rota ----------
YERLER = {i: {"id": i, "hastane": i.startswith("H")} for i in ("KOY", "ARA", "H1", "H2")}


def deneme_yolu(yol_id, baslangic, bitis, km, durum="acik"):
    return {"id": yol_id, "baslangic": baslangic, "bitis": bitis, "uzunluk_km": km, "durum": durum}


def test_2_3_riskli_yol_bir_bucuk_kat_sayilir():
    yollar = [deneme_yolu("A", "KOY", "H1", 10, "riskli"), deneme_yolu("B", "KOY", "H2", 14)]
    sonuc = rota.en_yakin_hastaneye(YERLER, yollar, "KOY", "4x4")  # 10 × 1,5 = 15, 14'ten pahalı
    assert (sonuc["hastane"], sonuc["maliyet"]) == ("H2", 14)


def test_2_3_standart_arac_riskli_yoldan_gitmez():
    yollar = [deneme_yolu("A", "KOY", "H1", 5, "riskli"), deneme_yolu("B", "KOY", "ARA", 20), deneme_yolu("C", "H2", "ARA", 20)]
    assert rota.en_yakin_hastaneye(YERLER, yollar, "KOY", "4x4")["yollar"] == ["A"]
    assert rota.en_yakin_hastaneye(YERLER, yollar, "KOY", "standart")["yollar"] == ["B", "C"]


def test_2_3_kapali_yoldan_kimse_gecemez():
    yollar = [deneme_yolu("A", "KOY", "H1", 5, "kapali")]
    assert rota.en_yakin_hastaneye(YERLER, yollar, "KOY", "4x4")["sonuc"] == "ULAŞILAMAZ"


@pytest.mark.parametrize("ornek", ROTA_ORNEKLERI, ids=lambda o: o["sorgu"].split()[0])
def test_2_3_organizatorun_rota_ornekleri(istemci, ornek):
    sorgu = {"kaynak": ornek["sorgu"].split()[0], "arac": ornek["arac"], "saat": ornek["saat"]}
    sonuc = istemci.get("/api/rota", params=sorgu).json()
    assert sonuc["hastane"] == ornek["beklenen_hedef"]
    assert sonuc["maliyet"] == ornek["beklenen_maliyet"]
    assert sonuc["yollar"] == ornek["beklenen_yollar"]


def test_2_3_hatali_istekler(istemci):
    assert istemci.get("/api/rota?kaynak=K99&arac=4x4&saat=7").status_code == 404
    assert istemci.get("/api/rota?kaynak=K06&arac=ucak&saat=7").status_code == 400
    assert istemci.get("/api/rota?kaynak=K06&arac=4x4&saat=24").status_code == 400
    assert istemci.get("/api/rota?kaynak=K06&arac=4x4").status_code == 400


def test_2_3_dereboyundan_gece_sadece_4x4_ulasir(istemci):
    sorgu = {"kaynak": "K05", "saat": "03"}
    cevap = istemci.get("/api/rota", params={**sorgu, "arac": "4x4"})
    assert cevap.status_code == 200
    sonuc = cevap.json()
    assert (sonuc["sonuc"], sonuc["hastane"], sonuc["maliyet"]) == ("ULAŞILDI", "HIZ", 13.5)

    cevap = istemci.get("/api/rota", params={**sorgu, "arac": "standart"})
    assert cevap.status_code == 200
    sonuc = cevap.json()
    assert (sonuc["sonuc"], sonuc["hastane"], sonuc["maliyet"]) == ("ULAŞILAMAZ", None, None)


def test_2_3_dereboyundan_ogle_iki_arac_da_ulasir(istemci):
    for arac in ("4x4", "standart"):
        cevap = istemci.get("/api/rota", params={"kaynak": "K05", "arac": arac, "saat": "12"})
        assert cevap.status_code == 200
        sonuc = cevap.json()
        assert (sonuc["sonuc"], sonuc["hastane"], sonuc["maliyet"]) == ("ULAŞILDI", "HIZ", 9)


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
