"""JSON dosyalarını kontrol eder ve veritabanına yazar.

Elle çalıştırmak için: python -m uygulama.ice_aktar
Tekrar çalıştırmak güvenlidir: yetkilinin değiştirdiği yol durumları ve geçmiş korunur.
"""
import json
from datetime import datetime, timezone

from .veritabani import DURUMLAR, KOK, TIPLER, baglan, tablolari_kur


def dosyalari_oku():
    veri = json.loads((KOK / "veri" / "yerlesimler.json").read_text(encoding="utf-8"))
    yollar = json.loads((KOK / "veri" / "yollar.json").read_text(encoding="utf-8"))
    merkezler = [{**m, "tur": "merkez"} for m in veri["merkezler"]]
    koyler = [{**k, "tur": "koy"} for k in veri["koyler"]]
    return merkezler + koyler, yollar


def havayi_oku(dosya=KOK / "veri" / "hava.json"):
    """Saati ayrı alana çıkarır: "2027-01-15T05:00" → 5"""
    kayitlar = json.loads(dosya.read_text(encoding="utf-8"))
    return [{**k, "saat": int(k["zaman"][11:13])} for k in kayitlar]


def havayi_denetle(hava, yollar):
    """Her hava bölgesinin 24 saati de tam bir kez olmalı. Eksik saati tahmin etmiyoruz, aktarmayı durduruyoruz."""
    var_olan = [(k["ilce"], k["saat"]) for k in hava]
    gereken = [(bolge, saat) for bolge in sorted({y["hava_bolgesi"] for y in yollar}) for saat in range(24)]
    return [f"{ilce} {saat:02}:00: {var_olan.count((ilce, saat))} hava kaydı var, 1 olmalı"
            for ilce, saat in gereken if var_olan.count((ilce, saat)) != 1]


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


def havayi_yaz(vt, hava):
    for h in hava:
        vt.execute(
            "INSERT OR REPLACE INTO hava (ilce, saat, zaman, kar_cm, ruzgar_kmh, sicaklik_c) VALUES (?, ?, ?, ?, ?, ?)",
            (h["ilce"], h["saat"], h["zaman"], h["kar_cm"], h["ruzgar_kmh"], h["sicaklik_c"]),
        )
    simdi = datetime.now(timezone.utc).isoformat(timespec="seconds")
    vt.execute("INSERT OR REPLACE INTO hava_alimi (id, zaman) VALUES (1, ?)", (simdi,))


def aktar():
    yerlesimler, yollar = dosyalari_oku()
    hava = havayi_oku()
    sorunlar, uyarilar = veriyi_denetle(yerlesimler, yollar)
    sorunlar += havayi_denetle(hava, yollar)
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
        havayi_yaz(vt, hava)
    return len(yerlesimler), len(yollar), uyarilar


def bossa_aktar():
    tablolari_kur()
    with baglan() as vt:
        # hava tablosu Modül 2'de geldi: Modül 1'den kalan veritabanında yerleşimler dolu, hava boştur.
        bos = any(vt.execute(f"SELECT COUNT(*) FROM {tablo}").fetchone()[0] == 0 for tablo in ("yerlesimler", "hava"))
    if bos:
        aktar()


if __name__ == "__main__":
    yerlesim_sayisi, yol_sayisi, uyarilar = aktar()
    print(f"{yerlesim_sayisi} yerleşim ve {yol_sayisi} yol aktarıldı.")
    for uyari in uyarilar:  # veriyi sessizce düzeltmiyoruz, sadece haber veriyoruz
        print("UYARI", uyari)
