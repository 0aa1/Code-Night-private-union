"""S5 testleri: bozuk kayıtlar yakalanır, içe aktarma çökmez. Çalıştırmak için: python -m pytest"""
import pytest

from uygulama import ice_aktar, sorgular
from uygulama.veritabani import KOK

from .test_modul1 import istemci  # noqa: F401  aynı deneme veritabanını kullanır

S5 = (KOK / "veri" / "S5_yerlesimler_v2.json", KOK / "veri" / "S5_yollar_v2.json")


def test_s5_butun_bozuk_kayitlar_bulunur():
    sorunlar, uyarilar = ice_aktar.veriyi_denetle(*ice_aktar.dosyalari_oku(*S5))
    assert {i for i, _ in sorunlar} == {"K06", "K07", "K09", "K12", "K14", "Y03", "Y10", "Y18", "Y21", "Y24", "Y29"}
    assert {i for i, _ in uyarilar} == {"Y05", "Y11"}


def test_s5_kirli_dosya_eldeki_veriyi_bozmaz(istemci):
    once = sorgular.yollari_listele()
    with pytest.raises(ValueError, match="Veri aktarılmadı"):
        ice_aktar.aktar(*S5)
    assert sorgular.yollari_listele() == once


@pytest.mark.parametrize("bozuk", [None, "", "abc", -5, 0, True])
def test_s5_hangi_alan_bozulursa_bozulsun_cokmez(bozuk):
    for liste_no in (0, 1):
        for alan in ice_aktar.dosyalari_oku()[liste_no][-1]:
            veri = ice_aktar.dosyalari_oku()
            veri[liste_no][-1][alan] = bozuk
            ice_aktar.veriyi_denetle(*veri)
            del veri[liste_no][-1][alan]
            ice_aktar.veriyi_denetle(*veri)
