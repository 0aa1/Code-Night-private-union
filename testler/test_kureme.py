"""Küreme önceliği testleri (ekstra). Çalıştırmak için: python -m pytest"""
from uygulama import hesap

from .test_modul1 import istemci  # noqa: F401  aynı deneme veritabanını kullanır

YERLER = {"H": {"hastane": True}, "A": {"nufus": 100}, "B": {"nufus": 50}}


def yol(yol_id, baslangic, bitis, durum):
    return {"id": yol_id, "baslangic": baslangic, "bitis": bitis, "uzunluk_km": 1, "durum": durum}


def test_en_cok_kisiye_yarayan_yol_basta():
    yollar = [yol("1", "H", "B", "kapali"), yol("2", "H", "A", "kapali")]
    assert [(e["yol"], e["nufus"]) for e in hesap.acilacak_yollar(YERLER, yollar)] == [("2", 100), ("1", 50)]


def test_acilmasi_ise_yaramayan_yol_listeye_girmez():
    yollar = [yol("1", "H", "A", "kapali"), yol("2", "A", "B", "kapali")]
    assert [e["yol"] for e in hesap.acilacak_yollar(YERLER, yollar)] == ["1"]


def test_ucun_sonucu_rota_motoruyla_ayni(istemci):
    for saat in (3, 5, 12):
        veri = istemci.get(f"/api/ulasim/kureme-onceligi?saat={saat}").json()
        koyler = [y for y in istemci.get("/api/yerlesimler").json() if y["tur"] == "koy"]
        kesik = {y["ad"] for y in koyler if istemci.get("/api/rota", params={"kaynak": y["id"], "arac": "4x4", "saat": saat}).json()["sonuc"] == "ULAŞILAMAZ"}
        assert set(veri["kesilen_koyler"]) == kesik


def test_gecersiz_saat_400(istemci):
    assert istemci.get("/api/ulasim/kureme-onceligi?saat=25").status_code == 400
