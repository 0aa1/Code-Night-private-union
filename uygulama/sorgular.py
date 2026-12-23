"""İş kuralları. Veritabanını sadece bu dosya sorgular, API ve sonraki modüller bunu çağırır."""
from datetime import datetime, timezone

from . import hesap, risk, rota
from .veritabani import DURUMLAR, TIPLER, baglan

SIRALAMALAR = ("ad", "rakim", "nufus")


class Bulunamadi(Exception):
    """İstenen kayıt yok. API bunu 404 yapar."""


class GecersizIstek(Exception):
    """Gönderilen değer kurala uymuyor. API bunu 400 yapar."""


def _secenek_kontrol(ad, deger, izinliler):
    if deger is not None and deger not in izinliler:
        raise GecersizIstek(f"Geçersiz {ad}: '{deger}'. Olabilecekler: {', '.join(izinliler)}")


# ---------- Yerleşimler ----------
def yerlesimleri_listele(ilce=None, sirala="ad", yon="artan"):
    _secenek_kontrol("sıralama", sirala, SIRALAMALAR)
    _secenek_kontrol("yön", yon, ("artan", "azalan"))
    # Sütun adı kullanıcıdan gelmez, bu sözlükten seçilir. SQL enjeksiyonu olmaz.
    sutun = {"ad": "ad", "rakim": "rakim_m", "nufus": "nufus"}[sirala]
    yon_sql = "DESC" if yon == "azalan" else "ASC"
    with baglan() as vt:
        satirlar = vt.execute(
            # "sutun IS NULL" önce sıralanır: değeri bilinmeyenler her zaman sona gider, 0 sayılmaz.
            f"SELECT * FROM yerlesimler WHERE (? IS NULL OR ilce = ?) ORDER BY {sutun} IS NULL, {sutun} {yon_sql}, id",
            (ilce, ilce),
        ).fetchall()
    return [_yerlesim(s) for s in satirlar]


def yerlesim_detayi(yerlesim_id):
    with baglan() as vt:
        satir = vt.execute("SELECT * FROM yerlesimler WHERE id = ?", (yerlesim_id,)).fetchone()
        if satir is None:
            raise Bulunamadi(f"'{yerlesim_id}' numaralı yerleşim yok")
        # Yollar çift yönlü: yerleşim yolun başında da sonunda da olabilir.
        yollar = vt.execute(
            YOL_SORGUSU + " WHERE y.baslangic = ? OR y.bitis = ? ORDER BY y.uzunluk_km", (yerlesim_id, yerlesim_id)
        ).fetchall()
    detay = _yerlesim(satir)
    detay["bagli_yollar"] = [dict(y) for y in yollar]
    detay["komsular"] = []
    for y in yollar:
        diger = "bitis" if y["baslangic"] == yerlesim_id else "baslangic"
        detay["komsular"].append({
            "id": y[diger], "ad": y[f"{diger}_ad"], "yol_id": y["id"],
            "uzunluk_km": y["uzunluk_km"], "durum": y["durum"],
        })
    return detay


def _yerlesim(satir):
    kayit = dict(satir)
    kayit["hastane"] = bool(kayit["hastane"])
    return kayit


# ---------- Yollar ----------
YOL_SORGUSU = """
SELECT y.*, b.ad AS baslangic_ad, s.ad AS bitis_ad
FROM yollar y
JOIN yerlesimler b ON b.id = y.baslangic
JOIN yerlesimler s ON s.id = y.bitis
"""


def yollari_listele(durum=None, tip=None, hava_bolgesi=None, saat=None):
    """saat verilirse durumlar o saatin havasına göre hesaplanır. Verilmezse elle girilen durum gelir."""
    _secenek_kontrol("durum", durum, DURUMLAR)
    _secenek_kontrol("tip", tip, TIPLER)
    with baglan() as vt:
        satirlar = vt.execute(
            YOL_SORGUSU + """ WHERE (? IS NULL OR y.tip = ?)
                                AND (? IS NULL OR y.hava_bolgesi = ?)
                              ORDER BY y.id""",
            (tip, tip, hava_bolgesi, hava_bolgesi),
        ).fetchall()
    yollar = [dict(s) for s in satirlar]
    if saat is not None:
        yollar = _riski_ekle(yollar, saat)
    return [yol for yol in yollar if durum in (None, yol["durum"])]  # en sonda: durum saate göre değişir


def yol_getir(yol_id, saat=None):
    with baglan() as vt:
        yol = _yol_getir(vt, yol_id)
    return yol if saat is None else _riski_ekle([yol], saat)[0]


def _yol_getir(vt, yol_id):
    satir = vt.execute(YOL_SORGUSU + " WHERE y.id = ?", (yol_id,)).fetchone()
    if satir is None:
        raise Bulunamadi(f"'{yol_id}' numaralı yol yok")
    return dict(satir)


def yol_durumu_degistir(yol_id, yeni_durum, kim, gerekce):
    """Yolun durumunu değiştirir ve değişikliği geçmişe yazar. İkisi birlikte olur ya da hiçbiri olmaz."""
    with baglan() as vt:
        yol = _yol_getir(vt, yol_id)  # önce 404, sonra 400
        _secenek_kontrol("durum", yeni_durum, DURUMLAR)
        kim, gerekce = kim.strip(), gerekce.strip()
        if not kim or not gerekce:
            raise GecersizIstek("Değişikliği kimin yaptığı ve gerekçesi boş olamaz")
        if yeni_durum == yol["durum"]:
            raise GecersizIstek(f"Yol zaten '{yeni_durum}' durumunda")
        vt.execute("UPDATE yollar SET durum = ? WHERE id = ?", (yeni_durum, yol_id))
        vt.execute(
            "INSERT INTO durum_gecmisi (yol_id, kim, zaman, eski_durum, yeni_durum, gerekce) VALUES (?, ?, ?, ?, ?, ?)",
            (yol_id, kim, datetime.now(timezone.utc).isoformat(timespec="seconds"), yol["durum"], yeni_durum, gerekce),
        )
        return _yol_getir(vt, yol_id)


def yol_gecmisi(yol_id):
    with baglan() as vt:
        _yol_getir(vt, yol_id)
        satirlar = vt.execute("SELECT * FROM durum_gecmisi WHERE yol_id = ? ORDER BY id DESC", (yol_id,)).fetchall()
    return [dict(s) for s in satirlar]


# ---------- Hava ve risk ----------
def saat_oku(metin):
    """"5", "05" ve "05:00" aynı saattir."""
    saat, _, dakika = str(metin).partition(":")
    if not saat.isdecimal() or int(saat) > 23 or dakika not in ("", "00"):
        raise GecersizIstek(f"Geçersiz saat: '{metin}'. 00 ile 23 arasında olmalı")
    return int(saat)


def hava_getir(ilce, saat):
    with baglan() as vt:
        satir = vt.execute("SELECT * FROM hava WHERE ilce = ? AND saat = ?", (ilce, saat_oku(saat))).fetchone()
    if satir is None:
        raise Bulunamadi(f"'{ilce}' ilçesinin hava kaydı yok")
    return dict(satir)


def _riski_ekle(yollar, saat):
    """Her yola kendi hava bölgesinin o saatteki havasını, puanını ve durumunu ekler."""
    with baglan() as vt:
        hava = {s["ilce"]: dict(s) for s in vt.execute("SELECT * FROM hava WHERE saat = ?", (saat_oku(saat),))}
    return [{**risk.yolu_degerlendir(yol, hava[yol["hava_bolgesi"]]), "hava": hava[yol["hava_bolgesi"]]} for yol in yollar]


# ---------- Rota ----------
def hastane_rotasi(kaynak, arac, saat):
    """Yerleşimden o saatte en düşük maliyetle gidilen hastane, adım adım yol ve yedek rotalar."""
    _secenek_kontrol("araç", arac, tuple(rota.GECILEN_DURUMLAR))
    yerler = {yer["id"]: yer for yer in yerlesimleri_listele()}
    if kaynak not in yerler:
        raise Bulunamadi(f"'{kaynak}' numaralı yerleşim yok")
    yollar = {yol["id"]: yol for yol in yollari_listele(saat=saat)}
    ana_rota = rota.en_yakin_hastaneye(yerler, yollar.values(), kaynak, arac)
    return {
        **_rotayi_anlat(ana_rota, yerler, yollar), "saat": saat_oku(saat),
        "yedekler": [_rotayi_anlat(yedek, yerler, yollar) for yedek in rota.yedek_rotalar(yerler, yollar.values(), ana_rota)],
        "yedeksiz_yollar": rota.yedeksiz_yollar(yerler, yollar.values(), ana_rota),
    }


def karar_bilgisi(kaynak, arac, saat):
    """Ajanın cevap ve gerekçe yazması için gereken her şey. Bütün sayılar risk ve rota motorundan gelir."""
    ana_rota = hastane_rotasi(kaynak, arac, saat)
    yerler = {yer["id"]: yer for yer in yerlesimleri_listele()}
    yollar = {yol["id"]: yol for yol in yollari_listele(saat=saat)}
    return {
        "sonuc": ana_rota["sonuc"], "hastane_ad": ana_rota["hastane_ad"], "maliyet": ana_rota["maliyet"], "yollar": ana_rota["yollar"],
        "rota_yollari": [yollar[yol_id] for yol_id in ana_rota["yollar"]],
        "engelleyen_yollar": rota.engelleyen_yollar(yerler, list(yollar.values()), ana_rota),
        "yedekler": [{alan: yedek[alan] for alan in ("hastane_ad", "maliyet", "yollar")} for yedek in ana_rota["yedekler"]],
        "yedeksiz_yollar": ana_rota["yedeksiz_yollar"],
    }


def _rotayi_anlat(bulunan, yerler, yollar):
    """Rotaya yer adlarını ve adım adım yolu ekler."""
    duraklar = bulunan["duraklar"]
    return {
        **bulunan, "kaynak_ad": yerler[bulunan["kaynak"]]["ad"],
        "hastane_ad": yerler[bulunan["hastane"]]["ad"] if bulunan["hastane"] else None,
        "adimlar": [
            {"yol": yol_id, "nereden": yerler[a]["ad"], "nereye": yerler[b]["ad"],
             "uzunluk_km": yollar[yol_id]["uzunluk_km"], "durum": yollar[yol_id]["durum"]}
            for yol_id, a, b in zip(bulunan["yollar"], duraklar, duraklar[1:])
        ],
    }


# ---------- Ulaşım ----------
def ulasimi_kesilen_koyler():
    """Hiçbir hastaneye gidemeyen köyleri bulur. Riskli yol geçilir, kapalı yol geçilmez."""
    return _ulasilamayanlar(yerlesimleri_listele(), yollari_listele())


def _ulasilamayanlar(yerlesimler, yollar):
    komsular = {y["id"]: [] for y in yerlesimler}
    for yol in yollar:
        if yol["durum"] != "kapali":  # yollar çift yönlü, iki uca da yazılır
            komsular[yol["baslangic"]].append(yol["bitis"])
            komsular[yol["bitis"]].append(yol["baslangic"])
    # Köylerden tek tek aramak yerine hastanelerden yola çıkıp gidilebilen her yeri işaretliyoruz.
    gidilecek = [y["id"] for y in yerlesimler if y["hastane"]]
    ulasilan = set(gidilecek)
    while gidilecek:
        for komsu in komsular[gidilecek.pop()]:
            if komsu not in ulasilan:
                ulasilan.add(komsu)
                gidilecek.append(komsu)
    koyler = [y for y in yerlesimler if y["id"] not in ulasilan]
    return {"koyler": sorted(koyler, key=lambda k: k["id"]), "toplam_nufus": sum(k["nufus"] or 0 for k in koyler)}


def kureme_onceligi(saat):
    """O saatte hastaneye gidemeyen köyler, önce açılacak yollar ve açık tutulması gereken yollar. 4x4 için hesaplanır."""
    yerler = {yer["id"]: yer for yer in yerlesimleri_listele()}
    yollar = {yol["id"]: yol for yol in yollari_listele(saat=saat)}

    def adlandir(etki):
        yol = yollar[etki["yol"]]
        return {"yol": yol["id"], "baslangic_ad": yol["baslangic_ad"], "bitis_ad": yol["bitis_ad"], "durum": yol["durum"],
                "nufus": etki["nufus"], "koyler": [yerler[k]["ad"] for k in etki["koyler"]]}

    kesilen = hesap.kesilen_koyler(yerler, hesap.ag_kur(yerler, yollar.values()))
    return {
        "saat": saat_oku(saat), "kesilen_koyler": [yerler[k]["ad"] for k in kesilen], "kesilen_nufus": hesap.nufus(yerler, kesilen),
        "once_acilacak": [adlandir(e) for e in hesap.acilacak_yollar(yerler, list(yollar.values()))],
        "acik_tutulacak": [adlandir(e) for e in hesap.kritik_yollar(yerler, list(yollar.values()))],
    }
