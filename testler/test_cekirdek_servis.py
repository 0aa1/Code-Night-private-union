"""Modül 3, çekirdek servis testleri. Çalıştırmak için: python -m pytest"""
import pytest

from uygulama import veritabani

from .test_modul1 import degistir, istemci  # noqa: F401

ANAHTAR = {"X-Servis-Anahtari": "deneme-anahtari"}


@pytest.fixture(autouse=True)
def ortam(monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", "deneme-anahtari")
    monkeypatch.delenv("HAVA_KAYNAGI", raising=False)


def karar(istemci, kaynak, arac, saat):
    return istemci.get("/ic/karar", params={"kaynak": kaynak, "arac": arac, "saat": saat}, headers=ANAHTAR).json()


def test_3_4_saglik_anahtar_istemez(istemci):
    assert istemci.get("/health").json()["durum"] == "calisiyor"


@pytest.mark.parametrize("basliklar", [{}, {"X-Servis-Anahtari": "yanlis"}, {"X-Servis-Anahtari": ""}])
def test_3_1_anahtarsiz_istek_reddedilir(istemci, basliklar):
    for adres in ("/ic/yerlesimler", "/ic/karar?kaynak=K06&arac=4x4&saat=10"):
        assert istemci.get(adres, headers=basliklar).status_code == 401


def test_3_1_dogru_anahtarla_yerlesimler_gelir(istemci):
    assert {"id": "K06", "ad": "Taşlıyamaç"} in istemci.get("/ic/yerlesimler", headers=ANAHTAR).json()


def test_3_3_gorevdeki_soru(istemci):
    sonuc = karar(istemci, "K06", "4x4", "10:00")
    assert (sonuc["hastane_ad"], sonuc["maliyet"], sonuc["yollar"], sonuc["hava_verisi"]) == ("Mutki", 17, ["Y18", "Y17"], "güncel")
    assert [(y["id"], y["puan"], y["durum"]) for y in sonuc["rota_yollari"]] == [("Y18", 2, "acik"), ("Y17", 1, "acik")]


def test_3_2_ulasilamazsa_engelleyen_yollar_gelir(istemci):
    sonuc = karar(istemci, "K03", "4x4", 3)
    assert (sonuc["sonuc"], sonuc["yollar"]) == ("ULAŞILAMAZ", [])
    assert {(y["id"], y["puan"]) for y in sonuc["engelleyen_yollar"]} == {("Y09", 7), ("Y10", 8), ("Y12", 8)}


def test_3_2_standart_araci_riskli_yol_da_engeller(istemci):
    assert "Y08" in {y["id"] for y in karar(istemci, "K05", "standart", 3)["engelleyen_yollar"]}


@pytest.mark.parametrize("icerik", [None, "bozuk {", "[]", '[{"ilce": "Hizan"}]'])
def test_3_5_hava_alinamazsa_son_bilinen_veri(istemci, tmp_path, monkeypatch, icerik):
    dosya = tmp_path / "hava.json"
    if icerik is not None:
        dosya.write_text(icerik, encoding="utf-8")
    monkeypatch.setenv("HAVA_KAYNAGI", str(dosya))
    sonuc = karar(istemci, "K06", "4x4", 10)
    assert sonuc["maliyet"] == 17 and sonuc["hava_verisi"].startswith("son bilinen veri (alınma zamanı ")


def test_3_5_modul2_veritabaninda_alinma_zamani_yoksa_da_cokmez(istemci, monkeypatch):
    monkeypatch.setenv("HAVA_KAYNAGI", "olmayan.json")
    with veritabani.baglan() as vt:
        vt.execute("DELETE FROM hava_alimi")
    assert "bilinmiyor" in karar(istemci, "K06", "4x4", 10)["hava_verisi"]


def test_yedekler_rota_ekraniyla_ayni(istemci):
    for yer in istemci.get("/api/yerlesimler").json():
        for saat in (3, 12):
            ekran = istemci.get("/api/rota", params={"kaynak": yer["id"], "arac": "4x4", "saat": saat}).json()
            sonuc = karar(istemci, yer["id"], "4x4", saat)
            assert [y["yollar"] for y in sonuc["yedekler"]] == [y["yollar"] for y in ekran["yedekler"]]
            assert sonuc["yedeksiz_yollar"] == ekran["yedeksiz_yollar"]
