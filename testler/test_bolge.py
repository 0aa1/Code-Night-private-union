"""Başka bölge kurma testleri. İnternete çıkmaz: OpenStreetMap ve Open-Meteo cevapları burada uydurulur.

Uydurma bölge: bir kasaba (hastaneli) ve üç köy. Köy C'ye giden son parça toprak yoldur.

        A ---- C
        |      |
     Kasaba -- B
"""
import pytest
from fastapi.testclient import TestClient

from uygulama import bolge_olustur, ice_aktar, veritabani
from uygulama.main import app

YERLER = {  # düğüm: (enlem, boylam)
    1: (38.000, 42.000), 2: (38.010, 42.000), 3: (38.020, 42.000),   # Kasaba → A
    4: (38.000, 42.015), 5: (38.000, 42.030),                        # Kasaba → B
    6: (38.020, 42.015), 7: (38.020, 42.030),                        # A → C
    8: (38.010, 42.030),                                             # B → C
}


def yol(no, dugumler, **etiket):
    return {"type": "way", "id": no, "tags": {"highway": "tertiary", **etiket}, "nodes": dugumler,
            "geometry": [{"lat": YERLER[d][0], "lon": YERLER[d][1]} for d in dugumler]}


OSM = [
    {"type": "node", "id": 100, "lat": 38.0001, "lon": 42.0001, "tags": {"place": "town", "name": "Kasaba", "population": "12.400"}},
    {"type": "node", "id": 101, "lat": 38.0201, "lon": 42.0001, "tags": {"place": "village", "name": "Akyol", "population": "310"}},
    {"type": "node", "id": 102, "lat": 38.0001, "lon": 42.0301, "tags": {"place": "village", "name": "Bayır"}},
    {"type": "node", "id": 103, "lat": 38.0201, "lon": 42.0301, "tags": {"place": "village", "name": "Çamlık", "population": "95"}},
    {"type": "way", "id": 200, "tags": {"amenity": "hospital"}, "center": {"lat": 38.001, "lon": 42.001}},
    yol(300, [1, 2, 3]),
    yol(301, [1, 4, 5], surface="asphalt"),
    yol(302, [3, 6, 7], highway="unclassified", surface="gravel"),
    yol(303, [5, 8, 7], highway="track"),
]


def sahte_indir(adres, form=None):
    if adres == bolge_olustur.OVERPASS:
        assert "around:5000" in form["data"]
        return {"elements": OSM}
    if adres.startswith(bolge_olustur.RAKIM_ADRESI):
        adet = adres.count("%2C", 0, adres.index("&")) + 1
        return {"elevation": [1500 + 10 * i for i in range(adet)]}
    if adres.startswith(bolge_olustur.TAHMIN_ADRESI):
        saat = [f"2027-01-15T{s:02}:00" for s in range(24)]
        return {"hourly": {"time": saat, "snow_depth": [0.3] * 24, "wind_speed_10m": [45.4] * 24, "temperature_2m": [-11.6] * 24}}
    raise AssertionError(f"beklenmeyen adres: {adres}")


@pytest.fixture
def kurulan(monkeypatch):
    monkeypatch.setattr(bolge_olustur, "indir", sahte_indir)
    return bolge_olustur.kur("Deneme", 38.01, 42.015, 5, bolge_olustur.date(2027, 1, 15))


def test_yerlesimler_ve_hastane(kurulan):
    dosyalar, _ = kurulan
    veri = dosyalar["yerlesimler.json"]
    assert [(m["id"], m["ad"], m["hastane"]) for m in veri["merkezler"]] == [("KAS", "Kasaba", True)]
    assert [(k["id"], k["ad"], k["nufus"], k["ilce"]) for k in veri["koyler"]] == [
        ("K01", "Akyol", 310, "Kasaba"), ("K02", "Bayır", None, "Kasaba"), ("K03", "Çamlık", 95, "Kasaba")]


def test_yollar_yol_agindan_cikar(kurulan):
    dosyalar, _ = kurulan
    yollar = {(y["baslangic"], y["bitis"]): y for y in dosyalar["yollar.json"]}
    assert set(yollar) == {("K01", "K03"), ("K01", "KAS"), ("K02", "K03"), ("K02", "KAS")}  # çapraz bağlantı yok
    assert yollar[("K02", "K03")]["tip"] == "toprak"
    assert yollar[("K01", "K03")]["tip"] == "stabilize"
    assert yollar[("K02", "KAS")]["tip"] == "asfalt"
    assert 2.0 < yollar[("K01", "KAS")]["uzunluk_km"] < 2.5  # 0,02 derece enlem ≈ 2,2 km


def test_cizgiler_yerlesimden_baslar_ve_biter(kurulan):
    dosyalar, _ = kurulan
    konum = {y["id"]: [y["lon"], y["lat"]] for liste in dosyalar["yerlesimler.json"].values() for y in liste}
    for y in dosyalar["yollar.json"]:
        cizgi = dosyalar["yol-cizimleri.json"][y["id"]]["parcalar"][0]["cizgi"]
        assert cizgi[0] == konum[y["baslangic"]] and cizgi[-1] == konum[y["bitis"]]


def test_kurulan_veri_denetimden_gecer(kurulan):
    dosyalar, bildirimler = kurulan
    yerlesimler = [{**m, "tur": "merkez"} for m in dosyalar["yerlesimler.json"]["merkezler"]] + \
                  [{**k, "tur": "koy"} for k in dosyalar["yerlesimler.json"]["koyler"]]
    sorunlar, uyarilar = ice_aktar.veriyi_denetle(yerlesimler, dosyalar["yollar.json"], nufus_bos_olabilir=True)
    assert sorunlar == []
    assert [u[0] for u in uyarilar if "nüfus" in u[1]] == ["K02"]
    hava = [{**k, "saat": int(k["zaman"][11:13])} for k in dosyalar["hava.json"]]
    assert ice_aktar.havayi_denetle(hava, dosyalar["yollar.json"]) == []
    assert hava[0] == {"ilce": "Kasaba", "zaman": "2027-01-15T00:00", "kar_cm": 30, "ruzgar_kmh": 45, "sicaklik_c": -12, "saat": 0}
    assert any("nüfusu" in b for b in bildirimler)


def test_bilinmeyen_nufus_bitlis_verisinde_hala_sorundur():
    koy = {"id": "K99", "ad": "X", "ilce": "Merkez", "rakim_m": 1500, "lat": 38, "lon": 42, "tur": "koy", "nufus": None}
    assert ice_aktar.veriyi_denetle([koy], [])[0]
    assert not ice_aktar.veriyi_denetle([koy], [], nufus_bos_olabilir=True)[0]


def test_program_kurulan_bolgeyle_calisir(kurulan, tmp_path, monkeypatch):
    dosyalar, _ = kurulan
    bolge_olustur.yaz(tmp_path / "deneme", dosyalar)
    monkeypatch.setenv("BOLGE_KLASORU", str(tmp_path / "deneme"))
    monkeypatch.setattr(veritabani, "VERITABANI_YOLU", tmp_path / "deneme.db")
    with TestClient(app) as istemci:
        assert istemci.get("/api/bolge").json()["baslik"] == "Deneme köy yolları"
        assert len(istemci.get("/api/yerlesimler").json()) == 4
        assert set(istemci.get("/api/yol-cizimleri").json()) == {y["id"] for y in dosyalar["yollar.json"]}
        # 30 cm kar, 45 km/s rüzgâr, -12 °C: asfalt yol riskli (4 puan), toprak ve stabilize yollar kapalı.
        rota = istemci.get("/api/rota", params={"kaynak": "K01", "arac": "4x4", "saat": "03"}).json()
        assert rota["sonuc"] == "ULAŞILDI" and rota["hastane_ad"] == "Kasaba"
        assert istemci.get("/api/rota", params={"kaynak": "K03", "arac": "4x4", "saat": "03"}).json()["sonuc"] == "ULAŞILAMAZ"
        kesilen = istemci.get("/api/ulasim/kesilen-koyler").json()
        assert kesilen["toplam_nufus"] == 0


def test_bitlis_ornegi_varsayilandir(tmp_path, monkeypatch):
    monkeypatch.delenv("BOLGE_KLASORU", raising=False)
    monkeypatch.setattr(veritabani, "VERITABANI_YOLU", tmp_path / "test.db")
    with TestClient(app) as istemci:
        assert istemci.get("/api/bolge").json()["ad"] == "Bitlis"
        assert len(istemci.get("/api/yol-cizimleri").json()) == 30


def test_sadece_hava_yenilenir(kurulan, tmp_path, monkeypatch):
    dosyalar, _ = kurulan
    bolge_olustur.yaz(tmp_path, dosyalar)
    assert bolge_olustur.sadece_havayi_yenile(tmp_path, bolge_olustur.date(2027, 1, 15)) == 24


def test_overpass_mesgulse_yedek_sunucu_denenir(monkeypatch):
    denenen = []

    def mesgul_sonra_tamam(adres, form=None):
        denenen.append(adres)
        if adres == bolge_olustur.OVERPASS:
            raise OSError("HTTP 502")
        return {"elements": OSM}

    monkeypatch.setattr(bolge_olustur, "indir", mesgul_sonra_tamam)
    assert bolge_olustur.osm_indir(38.01, 42.015, 5000) == OSM
    assert denenen == [bolge_olustur.OVERPASS, bolge_olustur.OVERPASS_YEDEKLERI[0]]
