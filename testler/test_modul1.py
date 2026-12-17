"""Modül 1 testleri. Çalıştırmak için: python -m pytest"""
import pytest
from fastapi.testclient import TestClient

from uygulama import ice_aktar, veritabani
from uygulama.main import app


@pytest.fixture
def istemci(tmp_path, monkeypatch):
    monkeypatch.setattr(veritabani, "VERITABANI_YOLU", tmp_path / "test.db")  # gerçek veriye dokunma
    with TestClient(app) as i:
        yield i


def degistir(istemci, yol="Y01", **alanlar):
    return istemci.patch(f"/api/yollar/{yol}/durum", json={"durum": "kapali", "kim": "Ayşe", "gerekce": "Çığ düştü", **alanlar})


def test_1_1_veri_aktarilir(istemci):
    assert len(istemci.get("/api/yerlesimler").json()) == 23
    assert len(istemci.get("/api/yollar").json()) == 30


def test_1_1_tekrar_aktarma_durumu_ve_gecmisi_korur(istemci):
    degistir(istemci)
    ice_aktar.aktar()
    assert istemci.get("/api/yollar/Y01").json()["durum"] == "kapali"
    assert len(istemci.get("/api/yollar/Y01/gecmis").json()) == 1


def test_1_1_celiskili_rakim_bildirilir():
    sorunlar, uyarilar = ice_aktar.veriyi_denetle(*ice_aktar.dosyalari_oku())
    assert sorunlar == [] and len(uyarilar) == 1 and uyarilar[0].startswith("Y11")


def test_1_2_filtre_ve_siralama(istemci):
    hizan = istemci.get("/api/yerlesimler?ilce=Hizan").json()
    assert {y["id"] for y in hizan} == {"HIZ", "K03", "K04", "K05"}
    rakimlar = [y["rakim_m"] for y in istemci.get("/api/yerlesimler?sirala=rakim&yon=azalan").json()]
    assert rakimlar == sorted(rakimlar, reverse=True)


@pytest.mark.parametrize("yon, ilk", [("artan", 85), ("azalan", 740)])
def test_1_2_nufusu_bilinmeyen_sona_gider(istemci, yon, ilk):
    nufuslar = [y["nufus"] for y in istemci.get(f"/api/yerlesimler?sirala=nufus&yon={yon}").json()]
    assert nufuslar[0] == ilk and nufuslar[-7:] == [None] * 7


def test_1_3_yol_filtreleri(istemci):
    assert [y["id"] for y in istemci.get("/api/yollar?durum=riskli").json()] == ["Y16", "Y27"]
    assert [y["id"] for y in istemci.get("/api/yollar?tip=toprak&hava_bolgesi=Merkez").json()] == ["Y12", "Y16", "Y30"]


def test_1_5_degisiklik_gecmise_yazilir(istemci):
    assert degistir(istemci).json()["durum"] == "kapali"
    kayit = istemci.get("/api/yollar/Y01/gecmis").json()[0]
    assert (kayit["kim"], kayit["eski_durum"], kayit["yeni_durum"], kayit["gerekce"]) == ("Ayşe", "acik", "kapali", "Çığ düştü")
    assert kayit["zaman"]


def test_1_6_komsular_iki_yonlu(istemci):
    kusko = istemci.get("/api/yerlesimler/K16").json()  # Y12'de başlangıç, Y14 ve Y16'da bitiş
    assert {k["id"] for k in kusko["komsular"]} == {"K01", "K02", "K03"}


@pytest.mark.parametrize("adres", ["/api/yollar/YOK", "/api/yollar/YOK/gecmis", "/api/yerlesimler/YOK"])
def test_1_7_olmayan_kayit_404(istemci, adres):
    assert istemci.get(adres).status_code == 404


def test_1_7_olmayan_yolu_degistirme_404(istemci):
    assert degistir(istemci, yol="YOK").status_code == 404


@pytest.mark.parametrize("bozuk", [{"durum": "buzlu"}, {"durum": None}, {"kim": "  "}, {"gerekce": ""}, {"durum": "acik"}])
def test_1_7_gecersiz_istek_400_ve_hicbir_sey_degismez(istemci, bozuk):
    cevap = degistir(istemci, **bozuk)
    assert cevap.status_code == 400 and cevap.json()["hata"]
    assert istemci.get("/api/yollar/Y01").json()["durum"] == "acik"
    assert istemci.get("/api/yollar/Y01/gecmis").json() == []


def test_1_7_gecersiz_filtre_400(istemci):
    assert istemci.get("/api/yollar?durum=buzlu").status_code == 400
