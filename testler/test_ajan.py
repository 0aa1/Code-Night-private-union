"""Ajanın HTTP sözleşmesini ağ bağlantısı olmadan denetler."""

import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from ajan import cozumleyici, main as ajan_main
from ajan.main import app, http_istemcisi


SORU = "Taşlıyamaç'tan Mutki'ye saat 10 ambulans"
YERLESIMLER = [
    {"id": "K06", "ad": "Taşlıyamaç"},
    {"id": "K16", "ad": "Kuşkonağı"},
    {"id": "MUT", "ad": "Mutki"},
]
YOL = {
    "id": "Y18", "baslangic_ad": "Kayalıdere", "bitis_ad": "Taşlıyamaç",
    "durum": "acik", "puan": 2, "elle_girilen_durum": "acik", "tip": "stabilize",
    "en_yuksek_rakim_m": 1790,
    "etkenler": {"yol_tipi": 1, "kar": 1, "ruzgar": 0, "rakim": 0, "buzlanma": 0},
    "hava": {"kar_cm": 24, "ruzgar_kmh": 12, "sicaklik_c": -2},
}


@pytest.fixture
def sahte_servis(monkeypatch):
    monkeypatch.setenv("CEKIRDEK_ADRESI", "http://cekirdek.test:8000")
    monkeypatch.setenv("SERVIS_ANAHTARI", "cekirdek-test-anahtari")
    monkeypatch.delenv("YAPAY_ZEKA_ANAHTARI", raising=False)
    monkeypatch.setenv("YAPAY_ZEKA_ADRESI", "http://model.test/v1")
    monkeypatch.setenv("YAPAY_ZEKA_MODELI", "deneme-modeli")
    istekler = []
    yanitlar = {
        "/ic/yerlesimler": YERLESIMLER,
        "/ic/karar": {
            "sonuc": "ULAŞILDI", "hastane_ad": "Mutki", "maliyet": 17,
            "yollar": ["Y18", "Y17"], "rota_yollari": [YOL, {**YOL, "id": "Y17"}],
            "engelleyen_yollar": [], "hava_verisi": "güncel",
        },
    }

    def yanitla(istek):
        istekler.append(istek)
        veri = yanitlar[istek.url.path]
        if veri is None:
            raise httpx.ConnectError("Bağlantı yok", request=istek)
        return httpx.Response(200, json=veri)

    def istemci_ver():
        with httpx.Client(transport=httpx.MockTransport(yanitla)) as istemci:
            yield istemci

    monkeypatch.setitem(app.dependency_overrides, http_istemcisi, istemci_ver)
    with TestClient(app) as istemci:
        yield istemci, istekler, yanitlar


def test_saglik_cekirdege_bakmaz(sahte_servis):
    istemci, istekler, _ = sahte_servis
    assert istemci.get("/health").status_code == 200
    assert istekler == []


def test_cevap_ve_gerekce_cekirdekten_gelir(sahte_servis, caplog):
    istemci, istekler, _ = sahte_servis
    with caplog.at_level("INFO", logger="uvicorn.error.ajan"):
        cevap = istemci.post("/soru", json={"soru": SORU})

    assert cevap.status_code == 200
    veri = cevap.json()
    assert veri["soru"] == SORU
    assert veri["cevap"] == "Mutki, 17 birim maliyetle ulaşılır."
    assert veri["rota"] == ["Y18", "Y17"]
    assert veri["hava_verisi"] == "güncel"
    assert veri["gerekce"][0] == "Y18 açık (skor 2): yol tipi stabilize (+1), kar 24 cm (+1)."
    assert veri["gerekce"][1].startswith("Y17 açık (skor 2)")
    assert [istek.url.path for istek in istekler] == ["/ic/yerlesimler", "/ic/karar"]
    assert all(istek.method == "GET" for istek in istekler)
    assert all(istek.url.host == "cekirdek.test" for istek in istekler)
    assert all(istek.headers["X-Servis-Anahtari"] == "cekirdek-test-anahtari" for istek in istekler)
    assert dict(istekler[-1].url.params) == {"kaynak": "K06", "arac": "4x4", "saat": "10"}
    istek_no = cevap.headers["X-Istek-No"]
    assert all(f"[{istek_no}]" in mesaj for mesaj in caplog.messages)
    assert any("Çözümleme" in mesaj for mesaj in caplog.messages)
    assert "cekirdek-test-anahtari" not in caplog.text


def test_cekirdek_icin_varsayilan_ayarlar(sahte_servis, monkeypatch):
    istemci, istekler, _ = sahte_servis
    monkeypatch.delenv("CEKIRDEK_ADRESI")
    monkeypatch.delenv("SERVIS_ANAHTARI")
    assert istemci.post("/soru", json={"soru": SORU}).status_code == 200
    assert all(istek.url.host == "localhost" and istek.url.port == 8000 for istek in istekler)
    assert all(istek.headers["X-Servis-Anahtari"] == "gelistirme-anahtari" for istek in istekler)


@pytest.mark.parametrize("soru,kaynak,saat,arac", [
    ("Taşlıyamaç'tan 10:00 otomobil", "K06", "10", "standart"),
    ("Kuşkonağı'ndan 10'da araba", "K16", "10", "standart"),
    ("Taslıyamactan sabah 7", "K06", "7", None),
    ("Kuşkonağı’ndan gece 3 4x4", "K16", "3", "4x4"),
    ("Mutki'den Taşlıyamaç'a akşam 8 standart", "MUT", "20", "standart"),
    ("Taşlıyamaç'tan saat 10 ambulansla", "K06", "10", "4x4"),
])
def test_kuralli_cozumleme(sahte_servis, soru, kaynak, saat, arac):
    istemci, istekler, _ = sahte_servis
    cevap = istemci.post("/soru", json={"soru": soru})
    assert cevap.status_code == 200
    assert dict(istekler[-1].url.params) == {"kaynak": kaynak, "arac": arac or "4x4", "saat": saat}
    varsayilan_yazildi = any("Araç belirtilmediği" in gerekce for gerekce in cevap.json()["gerekce"])
    assert varsayilan_yazildi == (arac is None)


def test_ulasilamaz_yanitinda_engel_gorunur(sahte_servis):
    istemci, _, yanitlar = sahte_servis
    kapali_yol = {**YOL, "durum": "kapali", "elle_girilen_durum": "kapali"}
    yanitlar["/ic/karar"] = {
        "sonuc": "ULAŞILAMAZ", "hastane_ad": None, "maliyet": None, "yollar": [],
        "rota_yollari": [], "engelleyen_yollar": [kapali_yol], "hava_verisi": "güncel",
    }
    cevap = istemci.post("/soru", json={"soru": SORU})
    assert cevap.status_code == 200
    veri = cevap.json()
    assert "ulaşılamaz" in veri["cevap"]
    assert veri["rota"] == []
    assert veri["gerekce"][0].startswith("Engel: Y18 kapalı (skor 2)")
    assert "elle girilen durum kapalı" in veri["gerekce"][0]


@pytest.mark.parametrize("soru,eksik", [
    ("saat 10 ambulans", "kaynak köy"),
    ("Taşlıyamaç'tan ambulans", "saat"),
    ("Taşlıyamaç'tan saat 25", "saat"),
])
def test_eksik_bilgi_karar_istemez(sahte_servis, soru, eksik):
    istemci, istekler, _ = sahte_servis
    cevap = istemci.post("/soru", json={"soru": soru})
    assert cevap.status_code == 400
    assert eksik in cevap.json()["hata"]
    assert [istek.url.path for istek in istekler] == ["/ic/yerlesimler"]


@pytest.mark.parametrize("yol", ["/ic/yerlesimler", "/ic/karar"])
def test_cekirdek_ulasim_hatasi(sahte_servis, yol):
    istemci, _, yanitlar = sahte_servis
    yanitlar[yol] = None
    cevap = istemci.post("/soru", json={"soru": SORU})
    assert cevap.status_code == 503
    assert "Çekirdek" in cevap.json()["hata"]


def model_yaniti(icerik):
    return {"choices": [{"message": {"content": icerik}}]}


def test_model_kaynak_secimini_yapar(sahte_servis, monkeypatch):
    istemci, istekler, yanitlar = sahte_servis
    monkeypatch.setenv("YAPAY_ZEKA_ANAHTARI", "model-test-anahtari")
    yanitlar["/v1/chat/completions"] = model_yaniti('{"kaynak":"K06","saat":10,"arac":"4x4"}')
    soru = "Kuşkonağı ile Taşlıyamaç arasında, başlangıç Taşlıyamaç, saat 10 ambulans"
    cevap = istemci.post("/soru", json={"soru": soru})
    assert cevap.status_code == 200
    model_istegi = istekler[1]
    assert model_istegi.url.host == "model.test"
    assert model_istegi.headers["Authorization"] == "Bearer model-test-anahtari"
    assert "X-Servis-Anahtari" not in model_istegi.headers
    assert json.loads(model_istegi.content)["model"] == "deneme-modeli"
    assert istekler[-1].url.params["kaynak"] == "K06"


@pytest.mark.parametrize("icerik", [
    None,
    "{bozuk json",
    '{"kaynak":"K99","saat":10,"arac":"4x4"}',
    '{"kaynak":"K06","saat":24,"arac":"4x4"}',
    '{"kaynak":"K06","saat":true,"arac":"4x4"}',
])
def test_gecersiz_model_ciktisinda_kuralli_cozumleme(sahte_servis, monkeypatch, icerik):
    istemci, istekler, yanitlar = sahte_servis
    monkeypatch.setenv("YAPAY_ZEKA_ANAHTARI", "model-test-anahtari")
    yanitlar["/v1/chat/completions"] = None if icerik is None else model_yaniti(icerik)
    cevap = istemci.post("/soru", json={"soru": "Kuşkonağı'ndan gece 3 otomobil"})
    assert cevap.status_code == 200
    assert istekler[1].url.path == "/v1/chat/completions"
    assert dict(istekler[-1].url.params) == {"kaynak": "K16", "arac": "standart", "saat": "3"}


def test_model_eksik_bilgiyi_uyduramaz(sahte_servis, monkeypatch):
    istemci, istekler, yanitlar = sahte_servis
    monkeypatch.setenv("YAPAY_ZEKA_ANAHTARI", "model-test-anahtari")
    yanitlar["/v1/chat/completions"] = model_yaniti('{"kaynak":"K06","saat":10,"arac":"4x4"}')
    cevap = istemci.post("/soru", json={"soru": "Hastaneye gidebilir miyim?"})
    assert cevap.status_code == 400
    assert "kaynak köy ve saat" in cevap.json()["hata"]
    assert istekler[-1].url.path == "/v1/chat/completions"


@pytest.mark.parametrize("metin, beklenen", [
    ("gece 11'de", 23), ("gece 3'te", 3), ("gece 12'de", 0), ("gece yarısı", 0), ("akşam 8'de", 20),
    ("öğlen 2'de", 14), ("öğleden sonra 3'te", 15), ("öğle 12'de", 12), ("saat 03.00'te", 3), ("22:00'de", 22),
    ("saat üçte", 3), ("saat on birde", 11), ("gece on birde", 23), ("akşam sekizde", 20), ("saat yirmi üçte", 23),
    ("sabah beş buçukta", 5), ("saat on", 10), ("gece birde", 1),
])
def test_3_2_saat_soyleyisleri(metin, beklenen):
    assert cozumleyici.saat_adaylari(cozumleyici.sadelestir(metin)) == {beklenen}


def test_3_2_tarih_saat_sanilmaz():
    assert cozumleyici.saat_adaylari("15.01.2027") == set()


def test_3_2_gerekcedeki_puanlarin_toplami_skora_esittir():
    yol = {"id": "Y1", "durum": "kapali", "puan": 5, "en_yuksek_rakim_m": 1900, "tip": "toprak", "hava": {"sicaklik_c": 2},
           "etkenler": {"yol_tipi": 2, "rakim": 1, "gece": 1, "camur": 1}}
    metin = ajan_main.yol_gerekcesi(yol)
    assert sum(int(p) for p in re.findall(r"\+(\d)", metin)) == yol["puan"]


def test_3_2_ambulans_sayisi_saat_sanilmaz():
    assert cozumleyici.saat_adaylari("gece bir ambulans") == set()
    assert cozumleyici.saat_adaylari("gece iki ambulans") == set()


def test_haritadaki_sor_sekmesi_ajana_sorabilir():
    izin = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    with TestClient(app) as istemci:
        assert istemci.options("/soru", headers={**izin, "Origin": "http://localhost:8000"}).status_code == 200
        assert istemci.options("/soru", headers={**izin, "Origin": "http://baska-site.com"}).status_code == 400


def test_model_kanitli_onerisi_kurallarin_cozemedigini_tamamlar(sahte_servis, monkeypatch):
    istemci, istekler, yanitlar = sahte_servis
    monkeypatch.setenv("YAPAY_ZEKA_ANAHTARI", "model-test-anahtari")
    yanitlar["/v1/chat/completions"] = model_yaniti('{"kaynak":"K06","saat":12,"arac":null,"kanit":{"saat":"gün ortasında"}}')
    cevap = istemci.post("/soru", json={"soru": "Taşlıyamaç'tan gün ortasında hasta var"})
    assert cevap.status_code == 200
    assert dict(istekler[-1].url.params) == {"kaynak": "K06", "arac": "4x4", "saat": "12"}
    assert cevap.json()["anlasilan"] == "Taşlıyamaç, saat 12:00, 4x4"


def test_model_soruda_gecmeyen_kanit_gosterirse_kabul_edilmez(sahte_servis, monkeypatch):
    istemci, istekler, yanitlar = sahte_servis
    monkeypatch.setenv("YAPAY_ZEKA_ANAHTARI", "model-test-anahtari")
    yanitlar["/v1/chat/completions"] = model_yaniti('{"kaynak":"K06","saat":12,"arac":null,"kanit":{"saat":"öğle vakti"}}')
    assert istemci.post("/soru", json={"soru": "Taşlıyamaç'tan hasta var"}).status_code == 400


def test_yedek_rotalar_cevapta_gorunur(sahte_servis):
    istemci, _, yanitlar = sahte_servis
    yedek = {"hastane_ad": "Tatvan", "maliyet": 25.5, "yollar": ["Y19", "Y20"]}
    yanitlar["/ic/karar"] = {**yanitlar["/ic/karar"], "yedekler": [yedek], "yedeksiz_yollar": ["Y17"]}
    veri = istemci.post("/soru", json={"soru": SORU}).json()
    assert veri["yedek_rotalar"] == [yedek]
    assert "Yedek rota: Tatvan, maliyet 25.5, yollar Y19, Y20." in veri["gerekce"]
    assert "Yedeği olmayan yol: Y17. Kapanırsa hastaneye ulaşım kesilir." in veri["gerekce"]


@pytest.mark.parametrize("soru, beklenen", [
    ("Taşlıymaçtan saat 10", {"K06"}), ("Kuşkonagndan saat 10", {"K16"}), ("Ankara'dan saat 10", set()),
    ("hastaneye ambulansla saat onda nereden gidilir", set()),
])
def test_yazim_hatasi_kabul_edilir_baska_yer_uydurulmaz(soru, beklenen):
    assert set(cozumleyici.yer_eslesmeleri(cozumleyici.sadelestir(soru), YERLESIMLER)) == beklenen


def test_hastanesi_olan_yerde_gerekce_bos_kalmaz(sahte_servis):
    istemci, _, yanitlar = sahte_servis
    yanitlar["/ic/karar"] = {**yanitlar["/ic/karar"], "maliyet": 0, "yollar": [], "rota_yollari": []}
    assert "Başlangıç yerinde hastane var" in istemci.post("/soru", json={"soru": SORU}).json()["gerekce"][0]


@pytest.mark.parametrize("metin, beklenen", [
    ("ikindi 4'te", 16), ("akşam üzeri 5'te", 17), ("saat 11 gece", 23), ("saat 23:00 gece", 23), ("gece vardiyası, saat 03:00'te", 3),
])
def test_3_2_gun_donemi_saatten_sonra_da_soylenebilir(metin, beklenen):
    assert cozumleyici.saat_adaylari(cozumleyici.sadelestir(metin)) == {beklenen}


def test_3_2_dort_ceker_olmayan_arac_standarttir():
    assert cozumleyici.kuralli_cozumle("Taşlıyamaç'tan 4x4 olmayan araçla saat 12'de", YERLESIMLER) == ("K06", 12, "standart")
