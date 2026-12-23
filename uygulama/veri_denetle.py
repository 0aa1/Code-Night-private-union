"""Gelen kayıtları denetler. Bozuk kayıtta çökmez, her sorunu (kayıt id, açıklama) olarak bildirir."""
from .veritabani import DURUMLAR, TIPLER

YERLESIM_ALANLARI = ("id", "ad", "ilce", "rakim_m", "lat", "lon")
YOL_ALANLARI = ("id", "baslangic", "bitis", "uzunluk_km", "tip", "en_yuksek_rakim_m", "hava_bolgesi", "durum")


def sayi_mi(deger):
    return isinstance(deger, (int, float)) and not isinstance(deger, bool)


def eksik_alanlar(kayit, alanlar):
    return [f"{alan} alanı eksik veya boş" for alan in alanlar if kayit.get(alan) in (None, "")]


def sayi_sorunu(kayit, alan, en_az):
    """Boş değeri eksik_alanlar bildirir, burada sadece yanlış yazılan değere bakılır."""
    deger = kayit.get(alan)
    if deger is None:
        return []
    if not sayi_mi(deger):
        return [f"{alan} sayı değil: {deger!r}"]
    return [f"{alan} geçersiz: {deger}"] if deger < en_az else []


def tekrar_edenler(kayitlar, ad):
    idler = [k.get("id") for k in kayitlar]
    return [(i, f"aynı numaralı birden fazla {ad} var") for i in sorted({i for i in idler if i and idler.count(i) > 1})]


def yerlesim_sorunlari(yer, nufus_bos_olabilir=False):
    """Kendi kurulan bölgelerde köyün nüfusu OpenStreetMap'te yazmıyor olabilir: orada boş nüfus uyarıdır."""
    zorunlu_nufus = yer.get("tur") == "koy" and not (nufus_bos_olabilir and yer.get("nufus") is None)
    alanlar = YERLESIM_ALANLARI + (("nufus",) if zorunlu_nufus else ())
    return eksik_alanlar(yer, alanlar) + sayi_sorunu(yer, "rakim_m", 0) + sayi_sorunu(yer, "nufus", 0)


def yol_sorunlari(yol, yer_idleri, ilceler):
    sorunlar = eksik_alanlar(yol, YOL_ALANLARI) + sayi_sorunu(yol, "en_yuksek_rakim_m", 0) + sayi_sorunu(yol, "uzunluk_km", 0)
    if yol.get("uzunluk_km") == 0:
        sorunlar.append("uzunluk sıfır")
    uclar = [yol.get("baslangic"), yol.get("bitis")]
    sorunlar += [f"olmayan bir yerleşime bağlı: {u}" for u in uclar if u and u not in yer_idleri]
    if uclar[0] and uclar[0] == uclar[1]:
        sorunlar.append(f"başlangıç ve bitiş aynı yer: {uclar[0]}")
    for alan, izinliler in (("tip", TIPLER), ("durum", DURUMLAR), ("hava_bolgesi", ilceler)):
        if yol.get(alan) and yol[alan] not in izinliler:
            sorunlar.append(f"{alan} geçersiz: {yol[alan]}")
    return sorunlar


def rakim_uyarisi(yol, rakimlar):
    """Yol, bağladığı yerleşimden alçakta kalamaz."""
    en_yuksek, uclar = yol.get("en_yuksek_rakim_m"), [rakimlar.get(yol.get("baslangic")), rakimlar.get(yol.get("bitis"))]
    uclar = [r for r in uclar if sayi_mi(r)]
    if not sayi_mi(en_yuksek) or not uclar or en_yuksek >= max(uclar):
        return []
    return [(yol.get("id"), f"en yüksek noktası {en_yuksek} m yazıyor, ama bağladığı yerleşim {max(uclar)} m'de")]


def nufus_uyarisi(yer):
    if yer.get("tur") == "koy" and yer.get("nufus") is None:
        return [(yer.get("id"), "nüfusu bilinmiyor, kesilen nüfus hesaplarına katılmaz")]
    return []


def veriyi_denetle(yerlesimler, yollar, nufus_bos_olabilir=False):
    """İki liste döndürür: aktarmayı durduran sorunlar ve sadece bildirilen uyarılar."""
    rakimlar = {y.get("id"): y.get("rakim_m") for y in yerlesimler}
    ilceler = {y.get("ilce") for y in yerlesimler}
    sorunlar = tekrar_edenler(yerlesimler, "yerleşim") + tekrar_edenler(yollar, "yol")
    sorunlar += [(y.get("id"), s) for y in yerlesimler for s in yerlesim_sorunlari(y, nufus_bos_olabilir)]
    sorunlar += [(y.get("id"), s) for y in yollar for s in yol_sorunlari(y, set(rakimlar), ilceler)]
    uyarilar = [u for yol in yollar for u in rakim_uyarisi(yol, rakimlar)]
    if nufus_bos_olabilir:
        uyarilar += [u for yer in yerlesimler for u in nufus_uyarisi(yer)]
    return sorunlar, uyarilar
