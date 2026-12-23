"""API uçları ve web sayfası. Burada iş kuralı yok, sadece sorgular.py çağrılır."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import bolge, ic_servis, ice_aktar, sorgular
from .veritabani import KOK


@asynccontextmanager
async def baslangic(_):
    ice_aktar.bossa_aktar()  # ilk açılışta veriyi kendisi yükler
    yield


app = FastAPI(title="Kış Kalkanı API", description="Kardan kapanan köy yolları için karar destek sistemi", lifespan=baslangic)


# ---------- Hatalar: hepsi {"hata": "..."} biçiminde ----------
@app.exception_handler(sorgular.Bulunamadi)
async def bulunamadi(_, hata):
    return JSONResponse({"hata": str(hata)}, status_code=404)


@app.exception_handler(sorgular.GecersizIstek)
async def gecersiz(_, hata):
    return JSONResponse({"hata": str(hata)}, status_code=400)


@app.exception_handler(RequestValidationError)
async def eksik_alan(_, hata):
    # FastAPI eksik veya bozuk gövdede 422 döndürür, görev 400 istiyor.
    alanlar = ", ".join(str(h["loc"][-1]) for h in hata.errors())
    return JSONResponse({"hata": f"Eksik veya hatalı alan: {alanlar}"}, status_code=400)


@app.exception_handler(HTTPException)
async def http_hatasi(_, hata):
    return JSONResponse({"hata": hata.detail}, status_code=hata.status_code)


# ---------- Servis ----------
@app.get("/health")
def saglik():
    return {"durum": "calisiyor", "servis": "cekirdek"}


app.include_router(ic_servis.uclar)  # ajan servisinin uçları, anahtar ister


# ---------- Yerleşimler ----------
@app.get("/api/yerlesimler")
def yerlesimler(ilce: str | None = None, sirala: str = "ad", yon: str = "artan"):
    return sorgular.yerlesimleri_listele(ilce, sirala, yon)


@app.get("/api/yerlesimler/{yerlesim_id}")
def yerlesim(yerlesim_id: str):
    return sorgular.yerlesim_detayi(yerlesim_id)


# ---------- Yollar ----------
@app.get("/api/yollar")
def yollar(durum: str | None = None, tip: str | None = None, hava_bolgesi: str | None = None, saat: str | None = None):
    return sorgular.yollari_listele(durum, tip, hava_bolgesi, saat)


@app.get("/api/yollar/{yol_id}")
def yol(yol_id: str, saat: str | None = None):
    return sorgular.yol_getir(yol_id, saat)


class DurumDegisikligi(BaseModel):
    durum: str
    kim: str
    gerekce: str


@app.patch("/api/yollar/{yol_id}/durum")
def durum_degistir(yol_id: str, istek: DurumDegisikligi):
    return sorgular.yol_durumu_degistir(yol_id, istek.durum, istek.kim, istek.gerekce)


@app.get("/api/yollar/{yol_id}/gecmis")
def gecmis(yol_id: str):
    return sorgular.yol_gecmisi(yol_id)


# ---------- Hava ve rota ----------
@app.get("/hava")  # görev metnindeki örnek adres
@app.get("/api/hava")
def hava(ilce: str, saat: str):
    return sorgular.hava_getir(ilce, saat)


@app.get("/api/rota")
def rota(kaynak: str, arac: str, saat: str):
    return sorgular.hastane_rotasi(kaynak, arac, saat)


# ---------- Ulaşım ----------
@app.get("/api/ulasim/kureme-onceligi")
def kureme_onceligi(saat: str):
    return sorgular.kureme_onceligi(saat)


@app.get("/api/ulasim/kesilen-koyler")
def kesilen_koyler():
    return sorgular.ulasimi_kesilen_koyler()


# ---------- Bölge ----------
@app.get("/api/bolge")
def bolge_bilgisi():
    """Ekranın başlığı için: hangi bölgenin verisiyle çalışıldığı."""
    return bolge.bilgi()


@app.get("/api/yol-cizimleri")
def yol_cizimleri():
    """Haritadaki yol çizgileri. Sadece görünüm içindir, hesaplar verideki uzunluk_km ile yapılır."""
    dosya = bolge.dosya("yol-cizimleri.json")
    if not dosya.exists():
        return {}
    return FileResponse(dosya, media_type="application/json")


# Web sayfası en sonda: /api dışındaki her adres web/ klasöründen gelir.
app.mount("/", StaticFiles(directory=KOK / "web", html=True), name="web")
