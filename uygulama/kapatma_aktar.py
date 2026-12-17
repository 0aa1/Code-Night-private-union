"""Valiliğin kapatma listesini sisteme işler.

Çalıştırmak için: python -m uygulama.kapatma_aktar veri/S1_kapatma_listesi.json
"""
import json
import sys
from pathlib import Path

from . import ice_aktar, sorgular


def kapatmalari_aktar(dosya):
    liste = json.loads(Path(dosya).read_text(encoding="utf-8"))
    yollar = [sorgular.yol_getir(yol_id) for yol_id in liste["kapatilan_yollar"]]  # biri bile yoksa hiçbirine dokunma
    kapatilan = []
    for yol in yollar:
        if yol["durum"] != "kapali":  # zaten kapalıysa geçmişe boş kayıt yazma
            sorgular.yol_durumu_degistir(yol["id"], "kapali", kim="AKOM", gerekce=liste["kaynak"])
            kapatilan.append(yol["id"])
    return kapatilan


if __name__ == "__main__":
    ice_aktar.bossa_aktar()
    print("Kapatılan yollar:", ", ".join(kapatmalari_aktar(sys.argv[1])) or "yok, hepsi zaten kapalı")
    sonuc = sorgular.ulasimi_kesilen_koyler()
    print("Hastaneye ulaşımı kalmayan köyler:")
    for koy in sonuc["koyler"]:
        print(f"  {koy['id']} {koy['ad']}: {koy['nufus']} kişi")
    print("Toplam nüfus:", sonuc["toplam_nufus"])
