"""JSON dosyalarını kontrol eder ve veritabanına yazar.

Elle çalıştırmak için: python -m uygulama.ice_aktar
Tekrar çalıştırmak güvenlidir: yetkilinin değiştirdiği yol durumları ve geçmiş korunur.
"""
import json

from .sorgular import DURUMLAR, TIPLER
from .veritabani import KOK, baglan, tablolari_kur


def dosyalari_oku():
    veri = json.loads((KOK / "veri" / "yerlesimler.json").read_text(encoding="utf-8"))
    yollar = json.loads((KOK / "veri" / "yollar.json").read_text(encoding="utf-8"))
    merkezler = [{**m, "tur": "merkez"} for m in veri["merkezler"]]
    koyler = [{**k, "tur": "koy"} for k in veri["koyler"]]
    return merkezler + koyler, yollar


def veriyi_denetle(yerlesimler, yollar):
    """İki liste döndürür: aktarmayı durduran sorunlar ve sadece bildirilen uyarılar."""
    sorunlar, uyarilar = [], []
    for ad, kayitlar in (("yerleşim", yerlesimler), ("yol", yollar)):
        idler = [k["id"] for k in kayitlar]
        for tekrar in {i for i in idler if idler.count(i) > 1}:
            sorunlar.append(f"{tekrar}: aynı numaralı birden fazla {ad} var")
    rakim = {y["id"]: y["rakim_m"] for y in yerlesimler}
    ilceler = {y["ilce"] for y in yerlesimler}
    for yol in yollar:
        uclar = (yol["baslangic"], yol["bitis"])
        if any(u not in rakim for u in uclar):
            sorunlar.append(f"{yol['id']}: olmayan bir yerleşime bağlı")
            continue
        if yol["uzunluk_km"] <= 0:
            sorunlar.append(f"{yol['id']}: uzunluk sıfır veya eksi")
        if yol["tip"] not in TIPLER or yol["durum"] not in DURUMLAR:
            sorunlar.append(f"{yol['id']}: tip veya durum geçersiz")
        if yol["hava_bolgesi"] not in ilceler:
            sorunlar.append(f"{yol['id']}: hava bölgesi bir ilçe değil")
        if yol["en_yuksek_rakim_m"] < max(rakim[u] for u in uclar):
            uyarilar.append(f"{yol['id']}: en yüksek noktası {yol['en_yuksek_rakim_m']} m yazıyor, "
                            f"ama bağladığı yerleşim {max(rakim[u] for u in uclar)} m'de")
    return sorunlar, uyarilar


def aktar():
    yerlesimler, yollar = dosyalari_oku()
    sorunlar, uyarilar = veriyi_denetle(yerlesimler, yollar)
    if sorunlar:
        raise ValueError("Veri aktarılmadı:\n- " + "\n- ".join(sorunlar))
    tablolari_kur()
    with baglan() as vt:
        for y in yerlesimler:
            vt.execute(
                """INSERT INTO yerlesimler (id, ad, ilce, tur, rakim_m, lat, lon, hastane, nufus)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (id) DO UPDATE SET ad = excluded.ad, ilce = excluded.ilce, tur = excluded.tur,
                     rakim_m = excluded.rakim_m, lat = excluded.lat, lon = excluded.lon,
                     hastane = excluded.hastane, nufus = excluded.nufus""",
                # get: merkezlerde nüfus, köylerde hastane alanı yok. Nüfus yoksa boş kalır, 0 yazılmaz.
                (y["id"], y["ad"], y["ilce"], y["tur"], y["rakim_m"], y["lat"], y["lon"],
                 int(y.get("hastane", False)), y.get("nufus")),
            )
        for y in yollar:
            vt.execute(
                """INSERT INTO yollar (id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (id) DO UPDATE SET baslangic = excluded.baslangic, bitis = excluded.bitis,
                     uzunluk_km = excluded.uzunluk_km, tip = excluded.tip,
                     en_yuksek_rakim_m = excluded.en_yuksek_rakim_m, hava_bolgesi = excluded.hava_bolgesi""",
                # durum bilerek güncellenmiyor: yetkilinin girdiği durum dosyadakinden yenidir.
                (y["id"], y["baslangic"], y["bitis"], y["uzunluk_km"], y["tip"],
                 y["en_yuksek_rakim_m"], y["hava_bolgesi"], y["durum"]),
            )
    return len(yerlesimler), len(yollar), uyarilar


def bossa_aktar():
    tablolari_kur()
    with baglan() as vt:
        bos = vt.execute("SELECT COUNT(*) FROM yerlesimler").fetchone()[0] == 0
    if bos:
        aktar()


if __name__ == "__main__":
    yerlesim_sayisi, yol_sayisi, uyarilar = aktar()
    print(f"{yerlesim_sayisi} yerleşim ve {yol_sayisi} yol aktarıldı.")
    for uyari in uyarilar:  # veriyi sessizce düzeltmiyoruz, sadece haber veriyoruz
        print("UYARI", uyari)
