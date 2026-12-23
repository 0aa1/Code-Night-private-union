"""Hesap alet çantası: en kısa yol, en yakın hastane, kesilen köyler, kritik yollar.

Her hesap temiz veriden başlar: yollar.json + verilen kapatma listeleri.
Bizim denemelerimizin durduğu veritabanına bakmaz, o yüzden sonuç bozulmaz.

Örnekler:
  python -m uygulama.hesap hastane K08
  python -m uygulama.hesap rota K08 M --kapatma veri/S1_kapatma_listesi.json
  python -m uygulama.hesap kesilen --kapat Y13 Y15
  python -m uygulama.hesap kritik
  python -m uygulama.hesap hastane K15 --saat 5     o saatin havasıyla, riskli yol 1,5 kat sayılır
  python -m uygulama.hesap yol Y22 --saat 12        yolun o saatteki puanı ve durumu
Riskli yollar geçilir sayılır. Geçilmesin isteniyorsa --risklisiz ekle.
"""
import argparse
import heapq
import json
from pathlib import Path

from . import ice_aktar, risk


# ---------- Veri ----------
def temiz_veri(kapatma_dosyalari=(), kapat=()):
    yerlesimler, yollar = ice_aktar.dosyalari_oku()
    kapanacak = set(kapat)
    for dosya in kapatma_dosyalari:
        kapanacak |= set(json.loads(Path(dosya).read_text(encoding="utf-8"))["kapatilan_yollar"])
    olmayan = kapanacak - {yol["id"] for yol in yollar}
    if olmayan:
        raise ValueError(f"Böyle bir yol yok: {', '.join(sorted(olmayan))}")
    for yol in yollar:
        if yol["id"] in kapanacak:
            yol["durum"] = "kapali"
    return {y["id"]: y for y in yerlesimler}, yollar


def saate_gore(yollar, saat):
    """Her yola o saatin havasıyla puan ve durum verir. Riskli yolun uzunluğu 1,5 kat sayılır."""
    hava = {k["ilce"]: {**k, "saat": saat} for k in ice_aktar.havayi_oku() if int(k["zaman"][11:13]) == saat}
    sonuc = [risk.yolu_degerlendir(yol, hava[yol["hava_bolgesi"]]) for yol in yollar]
    return [{**yol, "uzunluk_km": yol["uzunluk_km"] * (1.5 if yol["durum"] == "riskli" else 1)} for yol in sonuc]


def ag_kur(yerler, yollar, riskli_gecilir=True):
    """Her yerleşimden hangi yollarla nereye gidilir? Yollar çift yönlü olduğu için iki uca da yazılır."""
    gecilen = {"acik", "riskli"} if riskli_gecilir else {"acik"}
    ag = {yer_id: [] for yer_id in yerler}
    for yol in yollar:
        if yol["durum"] in gecilen:
            ag[yol["baslangic"]].append((yol["bitis"], yol["uzunluk_km"], yol["id"]))
            ag[yol["bitis"]].append((yol["baslangic"], yol["uzunluk_km"], yol["id"]))
    return ag


# ---------- Hesaplar ----------
def mesafeler(ag, baslangic):
    """Dijkstra: hep en yakındaki yere gider, oradan komşulara uzanır. (km, önceki yer, kullanılan yol) döndürür."""
    sonuc = {baslangic: (0, None, None)}
    kuyruk = [(0, baslangic)]
    while kuyruk:
        km, yer = heapq.heappop(kuyruk)
        if km > sonuc[yer][0]:
            continue  # bu yere daha kısa bir yol sonradan bulunmuş
        for komsu, uzunluk, yol_id in ag[yer]:
            yeni_km = km + uzunluk
            if komsu not in sonuc or yeni_km < sonuc[komsu][0]:
                sonuc[komsu] = (yeni_km, yer, yol_id)
                heapq.heappush(kuyruk, (yeni_km, komsu))
    return sonuc


def rota(ag, baslangic, bitis):
    """En kısa yol. Yol yoksa None."""
    for yer in (baslangic, bitis):
        if yer not in ag:
            raise ValueError(f"Böyle bir yerleşim yok: {yer}")
    sonuc = mesafeler(ag, baslangic)
    if bitis not in sonuc:
        return None
    duraklar, yollar, yer = [bitis], [], bitis
    while yer != baslangic:  # sondan başa doğru iz sürülür
        _, onceki, yol_id = sonuc[yer]
        duraklar.append(onceki)
        yollar.append(yol_id)
        yer = onceki
    return {"km": sonuc[bitis][0], "duraklar": duraklar[::-1], "yollar": yollar[::-1]}


def en_yakin_hastane(yerler, ag, yer_id):
    """En yakın hastaneye rota. Aynı uzaklıkta başka hastane varsa 'berabere' içinde yazar."""
    if yer_id not in ag:
        raise ValueError(f"Böyle bir yerleşim yok: {yer_id}")
    sonuc = mesafeler(ag, yer_id)
    hastaneler = sorted((sonuc[y][0], y) for y in sonuc if yerler[y].get("hastane"))
    if not hastaneler:
        return None
    km, en_yakin = hastaneler[0]
    return {**rota(ag, yer_id, en_yakin), "hastane": en_yakin, "berabere": [h for uzaklik, h in hastaneler[1:] if uzaklik == km]}


def kesilen_koyler(yerler, ag):
    """Hiçbir hastaneye gidemeyen köylerin id'leri."""
    return sorted(y for y in yerler if en_yakin_hastane(yerler, ag, y) is None)


def nufus(yerler, idler):
    return sum(yerler[y]["nufus"] or 0 for y in idler)  # bilinmeyen nüfus (kendi kurulan bölgelerde) sayılmaz


def kritik_yollar(yerler, yollar, riskli_gecilir=True):
    """Her yolu tek tek kapatıp yeni kesilen köylere bakar. En çok kişiyi etkileyen başta."""
    simdiki = set(kesilen_koyler(yerler, ag_kur(yerler, yollar, riskli_gecilir)))
    etkiler = []
    for kapanan in yollar:
        if kapanan["durum"] == "kapali":
            continue
        kalan = [yol for yol in yollar if yol["id"] != kapanan["id"]]
        yeni = sorted(set(kesilen_koyler(yerler, ag_kur(yerler, kalan, riskli_gecilir))) - simdiki)
        if yeni:
            etkiler.append({"yol": kapanan["id"], "koyler": yeni, "nufus": nufus(yerler, yeni)})
    return sorted(etkiler, key=lambda e: (-e["nufus"], e["yol"]))


def acilacak_yollar(yerler, yollar):
    """Kapalı yolları tek tek açıp hangi köylerin hastaneye kavuştuğuna bakar. En çok kişiye yarayan başta."""
    simdiki = set(kesilen_koyler(yerler, ag_kur(yerler, yollar)))
    etkiler = []
    for kapali in (yol for yol in yollar if yol["durum"] == "kapali"):
        acilmis = [{**yol, "durum": "acik"} if yol["id"] == kapali["id"] else yol for yol in yollar]
        kavusan = sorted(simdiki - set(kesilen_koyler(yerler, ag_kur(yerler, acilmis))))
        if kavusan:
            etkiler.append({"yol": kapali["id"], "koyler": kavusan, "nufus": nufus(yerler, kavusan)})
    return sorted(etkiler, key=lambda e: (-e["nufus"], e["yol"]))


# ---------- Komut satırı ----------
def main(argumanlar=None):
    okuyucu = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    okuyucu.add_argument("islem", choices=["yol", "rota", "hastane", "hastaneler", "kesilen", "kritik"])
    okuyucu.add_argument("yerler", nargs="*")
    okuyucu.add_argument("--kapatma", nargs="*", default=[], help="kapatma listesi dosyaları")
    okuyucu.add_argument("--kapat", nargs="*", default=[], help="ayrıca kapatılacak yollar")
    okuyucu.add_argument("--risklisiz", action="store_true", help="riskli yollar geçilmesin (standart araç)")
    okuyucu.add_argument("--saat", type=int, choices=range(24), metavar="0-23", help="o saatin havasıyla hesapla")
    a = okuyucu.parse_args(argumanlar)
    yerler, yollar = temiz_veri(a.kapatma, a.kapat)
    if a.islem == "yol" and a.saat is None:
        okuyucu.error("yol için --saat gerekli")
    if a.saat is not None:
        yollar = saate_gore(yollar, a.saat)
    birim = "km" if a.saat is None else "maliyet"
    ag = ag_kur(yerler, yollar, not a.risklisiz)
    adli = lambda y: f"{y} {yerler[y]['ad']}"  # noqa: E731

    def yaz(baslik, r):
        if r is None:
            return print(f"{baslik}: ULAŞIM YOK")
        print(f"{baslik}: {r['km']:g} {birim}, {' > '.join(map(adli, r['duraklar']))} ({', '.join(r['yollar']) or 'yol gerekmiyor'})")
        if r.get("berabere"):
            print(f"  DİKKAT, aynı uzaklıkta başka hastane de var: {', '.join(map(adli, r['berabere']))}")

    if a.islem == "yol":
        for yol in (y for y in yollar if y["id"] in a.yerler):
            print(f"{yol['id']}: {yol['puan']} puan, {yol['durum']} {({ad: p for ad, p in yol['etkenler'].items() if p})}")
    elif a.islem == "rota":
        yaz("Rota", rota(ag, *a.yerler))
    elif a.islem == "hastane":
        for y in a.yerler:
            yaz(adli(y), en_yakin_hastane(yerler, ag, y))
    elif a.islem == "hastaneler":
        for y in sorted(y for y in yerler if yerler[y]["tur"] == "koy"):
            yaz(adli(y), en_yakin_hastane(yerler, ag, y))
    elif a.islem == "kesilen":
        koyler = kesilen_koyler(yerler, ag)
        print("Ulaşımı kesilen köyler:", ", ".join(map(adli, koyler)) or "yok")
        print("Toplam nüfus:", nufus(yerler, koyler))
    else:
        kritikler = kritik_yollar(yerler, yollar, not a.risklisiz)
        if not kritikler:
            print("Tek bir yolun kapanması yeni bir köyün ulaşımını kesmiyor.")
        for e in kritikler:
            print(f"{e['yol']} kapanırsa {e['nufus']} kişi kesilir: {', '.join(map(adli, e['koyler']))}")


if __name__ == "__main__":
    main()
