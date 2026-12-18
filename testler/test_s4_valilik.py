"""S4 testleri: Valiliğin gece ve çamur kuralları. Çalıştırmak için: python -m pytest"""
import pytest

from .test_modul1 import istemci  # noqa: F401  aynı deneme veritabanını kullanır
from .test_modul2 import puan


@pytest.mark.parametrize("saat, beklenen", [(21, 1), (22, 2), (23, 2), (0, 2), (5, 2), (6, 1)])
def test_gece_kurali_22_dahil_06_haric(saat, beklenen):
    assert puan(rakim=1800, saat=saat) == beklenen  # 1 puan zaten rakımdan gelir


def test_gece_kurali_alcak_yola_uygulanmaz():
    assert puan(rakim=1799, saat=23) == 0


@pytest.mark.parametrize("tip, sicaklik, beklenen", [("toprak", 0, 2), ("toprak", 1, 3), ("stabilize", 1, 1), ("asfalt", 1, 0)])
def test_camur_kurali_sadece_sifirin_ustunde_toprak_yola(tip, sicaklik, beklenen):
    assert puan(tip=tip, sicaklik=sicaklik) == beklenen


@pytest.mark.parametrize("kaynak, saat, hastane, maliyet, yollar", [
    ("K15", "05", None, None, []),
    ("K15", "06", "GUR", 19.5, ["Y29", "Y28"]),
    ("K10", "01", "AHL", 30, ["Y24", "Y23"]),
    ("K12", "23", "ADC", 25, ["Y26", "Y25"]),
])
def test_teslim_edilen_rotalar(istemci, kaynak, saat, hastane, maliyet, yollar):
    sonuc = istemci.get("/api/rota", params={"kaynak": kaynak, "arac": "4x4", "saat": saat}).json()
    assert (sonuc["hastane"], sonuc["maliyet"], sonuc["yollar"]) == (hastane, maliyet, yollar)


def test_teslim_edilen_y22(istemci):
    yol = istemci.get("/api/yollar/Y22?saat=12").json()
    assert (yol["puan"], yol["durum"]) == (5, "kapali")
