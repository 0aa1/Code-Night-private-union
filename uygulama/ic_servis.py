"""Ajan servisinin kullandığı uçlar. Sadece paylaşılan anahtarı bilen çağırabilir.

Anahtar SERVIS_ANAHTARI ortam değişkeninden gelir. İki serviste de aynı olmalıdır.
"""
import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException

from . import hava_kaynagi, sorgular


def anahtari_kontrol_et(x_servis_anahtari: str = Header(default="")):
    dogru = os.environ.get("SERVIS_ANAHTARI") or "gelistirme-anahtari"
    # compare_digest: cevap süresinden anahtar tahmin edilemesin diye düz == kullanmıyoruz.
    if not secrets.compare_digest(x_servis_anahtari.encode(), dogru.encode()):
        raise HTTPException(401, "Servis anahtarı eksik veya yanlış")


uclar = APIRouter(prefix="/ic", dependencies=[Depends(anahtari_kontrol_et)])


@uclar.get("/yerlesimler")
def yerlesimler():
    return [{"id": yer["id"], "ad": yer["ad"]} for yer in sorgular.yerlesimleri_listele()]


@uclar.get("/karar")
def karar(kaynak: str, arac: str, saat: str):
    hava_verisi = hava_kaynagi.havayi_yenile()
    return {**sorgular.karar_bilgisi(kaynak, arac, saat), "hava_verisi": hava_verisi}
