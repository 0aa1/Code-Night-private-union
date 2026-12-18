"""Çekirdek servisin rota kararını doğal dilde açıklayan HTTP servisi."""

import logging
import os
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .cozumleyici import cozumle


app = FastAPI(title="Kış Kalkanı Ajanı")
# Haritadaki "Sor" sekmesi 8000'den gelir. Tarayıcı başka porta ancak bu izinle sorabilir.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"], allow_methods=["POST"], allow_headers=["Content-Type"])
gunluk = logging.getLogger("uvicorn.error.ajan")
DURUM_ADLARI = {"acik": "açık", "riskli": "riskli", "kapali": "kapalı"}
ETKENLER = (
    ("yol_tipi", "yol tipi", "tip", ""),
    ("kar", "kar", "kar_cm", " cm"),
    ("ruzgar", "rüzgâr", "ruzgar_kmh", " km/sa"),
    ("rakim", "rakım", "en_yuksek_rakim_m", " m"),
    ("buzlanma", "buzlanma", "sicaklik_c", " °C"),
    ("gece", "gece ve rakım", "en_yuksek_rakim_m", " m"),
    ("camur", "çamur", "sicaklik_c", " °C"),
)


class Soru(BaseModel):
    soru: str


@app.middleware("http")
async def istegi_logla(istek: Request, sonraki):
    istek.state.istek_no = uuid4().hex
    gunluk.info("[%s] %s %s", istek.state.istek_no, istek.method, istek.url.path)
    cevap = await sonraki(istek)
    cevap.headers["X-Istek-No"] = istek.state.istek_no
    gunluk.info("[%s] Yanıt: %s", istek.state.istek_no, cevap.status_code)
    return cevap


def http_istemcisi():
    with httpx.Client(timeout=5.0) as istemci:
        yield istemci


def cekirdek_getir(istemci, yol, istek_no, sorgu=None):
    adres = os.getenv("CEKIRDEK_ADRESI", "http://localhost:8000").rstrip("/")
    anahtar = os.getenv("SERVIS_ANAHTARI", "gelistirme-anahtari")
    gunluk.info("[%s] Çekirdeğe GET %s", istek_no, yol)
    cevap = istemci.get(f"{adres}{yol}", params=sorgu, headers={"X-Servis-Anahtari": anahtar})
    gunluk.info("[%s] Çekirdek %s: %s", istek_no, yol, cevap.status_code)
    cevap.raise_for_status()
    return cevap.json()


def sade(deger):
    return f"{deger:g}" if isinstance(deger, (int, float)) else deger  # 17.0 yerine 17


def yol_gerekcesi(yol):
    etkenler = []
    bilgiler = {**yol, **yol.get("hava", {})}
    for anahtar, ad, bilgi, birim in ETKENLER:
        puan = yol["etkenler"].get(anahtar)
        if puan:
            deger = bilgiler.get(bilgi)
            olcum = f" {sade(deger)}{birim}" if deger is not None else ""
            etkenler.append(f"{ad}{olcum} (+{puan})")
    elle = yol.get("elle_girilen_durum")
    if elle in ("riskli", "kapali"):
        etkenler.append(f"elle girilen durum {DURUM_ADLARI[elle]}")
    durum = DURUM_ADLARI[yol["durum"]]
    neden = ", ".join(etkenler) or "puan ekleyen etken yok"
    return f'{yol["id"]} {durum} (skor {yol["puan"]}): {neden}.'


def yedek_gerekcesi(karar):
    """Yedek rotaları ve yedeği olmayan yolları yazar. Hepsi çekirdekten hazır gelir."""
    satirlar = [f'Yedek rota: {y["hastane_ad"]}, maliyet {sade(y["maliyet"])}, yollar {", ".join(y["yollar"])}.' for y in karar.get("yedekler", [])]
    if karar.get("yedeksiz_yollar"):
        satirlar.append(f'Yedeği olmayan yol: {", ".join(karar["yedeksiz_yollar"])}. Kapanırsa hastaneye ulaşım kesilir.')
    return satirlar


def karari_acikla(soru, karar, varsayilan_arac):
    if karar["sonuc"] == "ULAŞILAMAZ":
        cevap = "Bu araçla seçilen saatte hiçbir hastaneye ulaşılamaz."
    elif karar["sonuc"] == "ULAŞILDI" and karar["hastane_ad"] is not None and karar["maliyet"] is not None:
        cevap = f'{karar["hastane_ad"]}, {sade(karar["maliyet"])} birim maliyetle ulaşılır.'
    else:
        raise ValueError("Çekirdek bilinmeyen rota sonucu döndürdü")
    gerekce = ["Araç belirtilmediği için ambulans (4x4) seçildi."] if varsayilan_arac else []
    if karar["sonuc"] == "ULAŞILDI" and not karar["yollar"]:
        gerekce.append("Başlangıç yerinde hastane var, yola çıkmak gerekmiyor.")
    gerekce.extend(yol_gerekcesi(yol) for yol in karar["rota_yollari"])
    gerekce.extend(f"Engel: {yol_gerekcesi(yol)}" for yol in karar["engelleyen_yollar"])
    gerekce.extend(yedek_gerekcesi(karar))
    return {
        "soru": soru,
        "cevap": cevap,
        "rota": karar["yollar"],
        "gerekce": gerekce,
        "yedek_rotalar": karar.get("yedekler", []),
        "hava_verisi": karar["hava_verisi"],
    }


@app.get("/health")
def saglik():
    return {"durum": "calisiyor", "servis": "ajan"}


@app.post("/soru")
def sor(istek: Request, veri: Soru, istemci: httpx.Client = Depends(http_istemcisi)):
    istek_no = istek.state.istek_no
    if not veri.soru.strip():
        return JSONResponse({"hata": "Kaynak köy ve saat belirtilmeli."}, status_code=400)
    try:
        yerlesimler = cekirdek_getir(istemci, "/ic/yerlesimler", istek_no)
        (kaynak, saat, arac), yontem = cozumle(istemci, veri.soru, yerlesimler)
        gunluk.info("[%s] Çözümleme (%s): kaynak=%s saat=%s araç=%s", istek_no, yontem, kaynak, saat, arac)
        eksikler = [ad for ad, deger in (("kaynak köy", kaynak), ("saat", saat)) if deger is None]
        if eksikler:
            return JSONResponse({"hata": f'Belirtilmesi gereken: {" ve ".join(eksikler)}.'}, status_code=400)
        sorgu = {"kaynak": kaynak, "arac": arac or "4x4", "saat": saat}
        karar = cekirdek_getir(istemci, "/ic/karar", istek_no, sorgu)
        cevap = karari_acikla(veri.soru, karar, varsayilan_arac=arac is None)
        kaynak_ad = next(yer["ad"] for yer in yerlesimler if yer["id"] == kaynak)
        cevap["anlasilan"] = f"{kaynak_ad}, saat {saat:02}:00, {sorgu['arac']}"  # yanlış anladıysa soran kişi görsün
        gunluk.info("[%s] Karar açıklandı: %s", istek_no, karar["sonuc"])
        return cevap
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as hata:
        gunluk.warning("[%s] Çekirdek yanıtı alınamadı: %s", istek_no, type(hata).__name__)
        return JSONResponse({"hata": "Çekirdek servise ulaşılamıyor veya geçerli yanıt alınamadı."}, status_code=503)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, port=8001)
