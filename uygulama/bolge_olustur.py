"""Herhangi bir bölge için Kış Kalkanı verisi kurar. Kimse elle yol çizmez.

Köyler, ilçe merkezleri, hastaneler ve yollar OpenStreetMap'ten, rakımlar ve hava Open-Meteo'dan gelir.
İkisi de ücretsizdir ve anahtar istemez. İnternet gerekir.

Örnekler:
  python -m uygulama.bolge_olustur --ad Hizan --yaricap 20
  python -m uygulama.bolge_olustur --ad "Erzurum" --merkez 39.905,41.267 --yaricap 35 --tarih 2027-01-15
  python -m uygulama.bolge_olustur --sadece-hava bolgeler/hizan --tarih yarin

Sonra çalıştırmak için:
  BOLGE_KLASORU=bolgeler/hizan python -m uvicorn uygulama.main:app      (Windows: set BOLGE_KLASORU=bolgeler\\hizan)

Kurulan veri bir başlangıçtır: yol tiplerini, nüfusları ve hastaneleri yerel bilgiyle kontrol edin.
"""
import argparse
import heapq
import json
import math
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .bolge import KOK

OVERPASS = "https://overpass-api.de/api/interpreter"
# Ana sunucu yoğunken 502 verebilir. Aynı veriyi veren yedek sunucular sırayla denenir.
OVERPASS_YEDEKLERI = ("https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.private.coffee/api/interpreter")
NOMINATIM = "https://nominatim.openstreetmap.org/search"
RAKIM_ADRESI = "https://api.open-meteo.com/v1/elevation"
TAHMIN_ADRESI = "https://api.open-meteo.com/v1/forecast"
ARSIV_ADRESI = "https://archive-api.open-meteo.com/v1/archive"
TARAYICI_ADI = "KisKalkani/1.0 (https://github.com/abdulaziz-1akraa/Code-Night-private-union)"

ARABA_YOLLARI = "motorway|trunk|primary|secondary|tertiary|unclassified|residential|track|service|road"
ASFALT_YUZEYLER = {"asphalt", "paved", "concrete", "concrete:plates", "concrete:lanes", "paving_stones", "chipseal"}
STABILIZE_YUZEYLER = {"gravel", "fine_gravel", "compacted", "pebblestone", "unhewn_cobblestone", "sett", "cobblestone"}
TOPRAK_YUZEYLER = {"unpaved", "dirt", "ground", "earth", "mud", "grass", "sand", "soil"}
TIP_SIRASI = {"asfalt": 0, "stabilize": 1, "toprak": 2}


# ---------- İnternetten okuma: testlerde bu tek fonksiyon değiştirilir ----------
def indir(adres, form=None):
    """JSON döndürür. form verilirse POST edilir (Overpass sorgusu)."""
    govde = urlencode(form).encode() if form else None
    istek = Request(adres, data=govde, headers={"User-Agent": TARAYICI_ADI})
    with urlopen(istek, timeout=240) as cevap:
        return json.loads(cevap.read().decode("utf-8"))


# ---------- Yardımcılar ----------
def mesafe_m(lat1, lon1, lat2, lon2):
    """İki nokta arası kuş uçuşu metre (haversine)."""
    r = 6_371_000
    f1, f2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((f2 - f1) / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def ascii_harf(metin):
    """"Güroymak" → "GUROYMAK". Kısa kimlik üretmek için."""
    metin = metin.replace("ı", "i").replace("İ", "I")
    return re.sub(r"[^A-Z]", "", unicodedata.normalize("NFKD", metin).encode("ascii", "ignore").decode().upper())


def nufus_oku(etiketler):
    """OpenStreetMap'te nüfus "1.250" veya "1250" yazılabilir. Yazmıyorsa bilinmiyor: None, 0 değil."""
    sayi = re.sub(r"[.,\s]", "", etiketler.get("population", ""))
    return int(sayi) if sayi.isdigit() else None


# ---------- 1. Bölgenin merkezi ----------
def yeri_bul(ad):
    sonuc = indir(f"{NOMINATIM}?{urlencode({'q': ad, 'format': 'json', 'limit': 1})}")
    if not sonuc:
        raise ValueError(f'"{ad}" haritada bulunamadı. --merkez enlem,boylam verin.')
    return float(sonuc[0]["lat"]), float(sonuc[0]["lon"])


# ---------- 2. OpenStreetMap verisi ----------
def osm_sorgusu(lat, lon, yaricap_m):
    alan = f"(around:{yaricap_m:.0f},{lat},{lon})"
    return f"""[out:json][timeout:180];
node["place"~"^(city|town|village)$"]{alan};out;
nwr["amenity"="hospital"]{alan};out center;
way["highway"~"^({ARABA_YOLLARI})$"]{alan};out geom;"""


def osm_indir(lat, lon, yaricap_m):
    hata = None
    for adres in (OVERPASS, *OVERPASS_YEDEKLERI):
        try:
            return indir(adres, {"data": osm_sorgusu(lat, lon, yaricap_m)})["elements"]
        except (OSError, ValueError, KeyError) as h:  # sunucu meşgul ya da cevap bozuk: sıradakini dene
            hata = h
    raise OSError(f"OpenStreetMap sunucularına ulaşılamadı: {hata}")


# ---------- 3. Yerleşimler ----------
def yerlesimleri_sec(elemanlar, en_cok_koy):
    """Şehir ve kasabalar ilçe merkezi, köyler köy olur. Hastanesi olan yerleşim hastane sayılır."""
    yerler = [e for e in elemanlar if e["type"] == "node" and "place" in e.get("tags", {}) and e["tags"].get("name")]
    merkezler = [e for e in yerler if e["tags"]["place"] in ("city", "town")]
    koyler = [e for e in yerler if e["tags"]["place"] == "village"]
    if not merkezler and koyler:  # bölgede kasaba yoksa en kalabalık köy merkez olur
        koyler.sort(key=lambda e: -(nufus_oku(e["tags"]) or 0))
        merkezler = [koyler.pop(0)]
    koyler.sort(key=lambda e: -(nufus_oku(e["tags"]) or 0))
    koyler = koyler[:en_cok_koy]

    sonuc, kullanilan = [], set()
    for e in sorted(merkezler, key=lambda e: e["tags"]["name"]):
        kok = ascii_harf(e["tags"]["name"])[:3] or "M"
        kimlik = kok
        while kimlik in kullanilan:
            kimlik = f"{kok}{len(kullanilan)}"
        kullanilan.add(kimlik)
        sonuc.append({"id": kimlik, "ad": e["tags"]["name"], "tur": "merkez", "hastane": False,
                      "lat": round(e["lat"], 6), "lon": round(e["lon"], 6), "nufus": nufus_oku(e["tags"])})
    for sira, e in enumerate(sorted(koyler, key=lambda e: e["tags"]["name"]), 1):
        sonuc.append({"id": f"K{sira:02}", "ad": e["tags"]["name"], "tur": "koy",
                      "lat": round(e["lat"], 6), "lon": round(e["lon"], 6), "nufus": nufus_oku(e["tags"])})
    ilceleri_ata(sonuc)
    return sonuc


def ilceleri_ata(yerlesimler):
    """Merkez kendi ilçesidir. Köy en yakın merkezin ilçesindedir; havası da o ilçeden okunur."""
    merkezler = [m for m in yerlesimler if m["tur"] == "merkez"]
    for yer in yerlesimler:
        yer["ilce"] = yer["ad"] if yer["tur"] == "merkez" else \
            min(merkezler, key=lambda m: mesafe_m(yer["lat"], yer["lon"], m["lat"], m["lon"]))["ad"]


def hastaneleri_isle(yerlesimler, elemanlar, en_uzak_m=5000):
    """Her hastane en yakın yerleşime yazılır. Köyde hastane varsa o köy merkez sayılır."""
    for e in elemanlar:
        if e.get("tags", {}).get("amenity") != "hospital":
            continue
        konum = e if "lat" in e else e.get("center")
        if not konum:
            continue
        yakin = min(yerlesimler, key=lambda y: mesafe_m(y["lat"], y["lon"], konum["lat"], konum["lon"]))
        if mesafe_m(yakin["lat"], yakin["lon"], konum["lat"], konum["lon"]) <= en_uzak_m:
            yakin["hastane"], yakin["tur"] = True, "merkez"
    ilceleri_ata(yerlesimler)


# ---------- 4. Yol ağı ----------
def parca_tipi(etiketler):
    yuzey, sinif = etiketler.get("surface", ""), etiketler.get("highway", "")
    if yuzey in ASFALT_YUZEYLER:
        return "asfalt"
    if yuzey in STABILIZE_YUZEYLER:
        return "stabilize"
    if yuzey in TOPRAK_YUZEYLER or sinif == "track":
        return "toprak"
    return "stabilize" if sinif in ("unclassified", "service", "road") else "asfalt"  # bilinmeyen köy yolu temkinli


def yol_agi(elemanlar):
    """Düğüm → [(komşu düğüm, metre, tip)] ve düğüm → (enlem, boylam)."""
    komsular, konum = {}, {}
    for e in elemanlar:
        if e["type"] != "way" or "highway" not in e.get("tags", {}) or "geometry" not in e:
            continue
        tip = parca_tipi(e["tags"])
        tek_yon = e["tags"].get("oneway") == "yes"
        for (d1, d2), (n1, n2) in zip(zip(e["nodes"], e["nodes"][1:]), zip(e["geometry"], e["geometry"][1:])):
            konum[d1], konum[d2] = (n1["lat"], n1["lon"]), (n2["lat"], n2["lon"])
            m = mesafe_m(n1["lat"], n1["lon"], n2["lat"], n2["lon"])
            komsular.setdefault(d1, []).append((d2, m, tip))
            if not tek_yon:
                komsular.setdefault(d2, []).append((d1, m, tip))
    return komsular, konum


def en_yakin_dugum(konum, lat, lon):
    return min(konum, key=lambda d: mesafe_m(lat, lon, *konum[d]))


def en_kisa_yollar(komsular, baslangic, sinir_m):
    """Dijkstra: başlangıçtan sinir_m'ye kadar her düğümün uzaklığı ve bir önceki düğümü."""
    uzaklik, onceki, kuyruk = {baslangic: 0.0}, {}, [(0.0, baslangic)]
    while kuyruk:
        u, d = heapq.heappop(kuyruk)
        if u > uzaklik.get(d, math.inf) or u > sinir_m:
            continue
        for k, m, tip in komsular.get(d, ()):
            yeni = u + m
            if yeni < uzaklik.get(k, math.inf):
                uzaklik[k], onceki[k] = yeni, (d, m, tip)
                heapq.heappush(kuyruk, (yeni, k))
    return uzaklik, onceki


def yolu_cikar(onceki, hedef):
    """Hedeften geriye: düğüm listesi ve tip başına metre."""
    dugumler, metreler = [hedef], {}
    while hedef in onceki:
        hedef, m, tip = onceki[hedef]
        dugumler.append(hedef)
        metreler[tip] = metreler.get(tip, 0) + m
    return dugumler[::-1], metreler


def yol_tipi(metreler):
    """Yolun en kötü parçası küçük değilse yol o tiptir: %25'i toprak olan yol toprak sayılır."""
    toplam = sum(metreler.values()) or 1
    for tip in ("toprak", "stabilize"):
        if sum(m for t, m in metreler.items() if TIP_SIRASI[t] >= TIP_SIRASI[tip]) / toplam >= 0.25:
            return tip
    return "asfalt"


def yollari_kur(yerlesimler, komsular, konum, komsu_sayisi=3, en_uzun_km=40, en_uzak_baglanti_m=3000):
    """Her yerleşimi yol ağı üzerinden en yakın komşularına bağlar.

    Bir başka yerleşimin içinden geçen bağlantı alınmaz: o zaman yol iki parçaya bölünmüş olur.
    Yol ağına uzak kalan yerleşim (3 km'den uzak) bağlanamaz, listeden çıkarılır ve bildirilir.
    """
    duraklar, disarida = {}, []
    for yer in yerlesimler:
        dugum = en_yakin_dugum(konum, yer["lat"], yer["lon"])
        if mesafe_m(yer["lat"], yer["lon"], *konum[dugum]) <= en_uzak_baglanti_m:
            duraklar[yer["id"]] = dugum
        else:
            disarida.append(yer["ad"])
    durak_idleri = {d: i for i, d in duraklar.items()}

    baglantilar = {}
    for yer_id, dugum in duraklar.items():
        uzaklik, onceki = en_kisa_yollar(komsular, dugum, en_uzun_km * 1000)
        adaylar = sorted((uzaklik[d], i) for i, d in duraklar.items() if i != yer_id and d in uzaklik)
        secilen = 0
        for metre, hedef_id in adaylar:
            if secilen == komsu_sayisi:
                break
            dugumler, metreler = yolu_cikar(onceki, duraklar[hedef_id])
            if any(d in durak_idleri for d in dugumler[1:-1]):
                continue
            secilen += 1
            cift = tuple(sorted((yer_id, hedef_id)))
            if cift not in baglantilar or baglantilar[cift]["metre"] > metre:
                if cift[0] != yer_id:
                    dugumler = dugumler[::-1]
                baglantilar[cift] = {"metre": metre, "dugumler": dugumler, "tip": yol_tipi(metreler)}
    return baglantilar, disarida


# ---------- 5. Rakım ----------
def rakimlari_al(noktalar):
    """[(enlem, boylam)] → [metre]. Open-Meteo bir seferde 100 nokta alır."""
    rakimlar = []
    for i in range(0, len(noktalar), 100):
        grup = noktalar[i:i + 100]
        sorgu = urlencode({"latitude": ",".join(f"{a:.5f}" for a, _ in grup), "longitude": ",".join(f"{b:.5f}" for _, b in grup)})
        rakimlar += indir(f"{RAKIM_ADRESI}?{sorgu}")["elevation"]
    return [round(r) for r in rakimlar]


def ornek_noktalar(cizgi, adet=12):
    """Yolun üstünden eşit aralıklı birkaç nokta: en yüksek noktayı bulmak için yeter."""
    if len(cizgi) <= adet:
        return cizgi
    return [cizgi[round(i * (len(cizgi) - 1) / (adet - 1))] for i in range(adet)]


# ---------- 6. Hava ----------
def tarihi_coz(metin):
    if metin in (None, "", "bugun"):
        return date.today()
    if metin == "yarin":
        return date.today() + timedelta(days=1)
    return date.fromisoformat(metin)


def havayi_indir(ilceler, gun):
    """İlçe adı → (enlem, boylam). Her ilçe için o günün 24 saati: kar (cm), rüzgâr (km/s), sıcaklık (°C)."""
    adlar = sorted(ilceler)
    sorgu = {"latitude": ",".join(f"{ilceler[a][0]:.4f}" for a in adlar), "longitude": ",".join(f"{ilceler[a][1]:.4f}" for a in adlar),
             "hourly": "temperature_2m,snow_depth,wind_speed_10m", "start_date": gun.isoformat(), "end_date": gun.isoformat(),
             "timezone": "auto", "wind_speed_unit": "kmh"}
    adres = TAHMIN_ADRESI if gun >= date.today() - timedelta(days=60) else ARSIV_ADRESI
    cevap = indir(f"{adres}?{urlencode(sorgu)}")
    cevaplar = cevap if isinstance(cevap, list) else [cevap]
    kayitlar = []
    for ad, c in zip(adlar, cevaplar):
        saatlik = c["hourly"]
        for i, zaman in enumerate(saatlik["time"][:24]):
            kar_m = saatlik["snow_depth"][i]
            kayitlar.append({"ilce": ad, "zaman": zaman[:16],
                             "kar_cm": round((kar_m or 0) * 100),  # ölçüm yoksa kar yok sayılır
                             "ruzgar_kmh": round(saatlik["wind_speed_10m"][i] or 0),
                             "sicaklik_c": round(saatlik["temperature_2m"][i] if saatlik["temperature_2m"][i] is not None else 0)})
    return kayitlar


def ilce_merkezleri(yerlesimler):
    return {y["ad"]: (y["lat"], y["lon"]) for y in yerlesimler if y["tur"] == "merkez" and y["ilce"] == y["ad"]}


# ---------- Hepsi bir arada ----------
def kur(ad, lat, lon, yaricap_km, gun, en_cok_koy=40, komsu_sayisi=3):
    """Beş dosyanın içeriğini ve bildirimleri döndürür. Diske yazmaz."""
    elemanlar = osm_indir(lat, lon, yaricap_km * 1000)
    yerlesimler = yerlesimleri_sec(elemanlar, en_cok_koy)
    if len(yerlesimler) < 2:
        raise ValueError("Bu alanda yeterli yerleşim yok. Yarıçapı büyütün.")
    hastaneleri_isle(yerlesimler, elemanlar)
    komsular, konum = yol_agi(elemanlar)
    if not konum:
        raise ValueError("Bu alanda araç yolu bulunamadı.")
    baglantilar, disarida = yollari_kur(yerlesimler, komsular, konum, komsu_sayisi)
    bagli = {i for cift in baglantilar for i in cift}
    yerlesimler = [y for y in yerlesimler if y["id"] in bagli]
    yer = {y["id"]: y for y in yerlesimler}
    ilceleri_ata(yerlesimler)
    cizgiler = {}
    for sira, (cift, b) in enumerate(sorted(baglantilar.items(), key=lambda kv: kv[0]), 1):
        bas, son = yer[cift[0]], yer[cift[1]]
        orta = [[round(konum[d][1], 6), round(konum[d][0], 6)] for d in b["dugumler"]]
        cizgiler[f"Y{sira:02}"] = (cift, [[bas["lon"], bas["lat"]], *orta, [son["lon"], son["lat"]]], b)

    yer_rakimlari = rakimlari_al([(y["lat"], y["lon"]) for y in yerlesimler])
    for y, r in zip(yerlesimler, yer_rakimlari):
        y["rakim_m"] = r
    ornekler = {yol_id: ornek_noktalar(cizgi) for yol_id, (_, cizgi, _) in cizgiler.items()}
    hepsi = [(enlem, boylam) for noktalar in ornekler.values() for boylam, enlem in noktalar]
    yol_rakimlari, i = rakimlari_al(hepsi), 0

    yollar, cizimler = [], {}
    for yol_id, (cift, cizgi, b) in cizgiler.items():
        n = len(ornekler[yol_id])
        en_yuksek = max(yol_rakimlari[i:i + n] + [yer[cift[0]]["rakim_m"], yer[cift[1]]["rakim_m"]])
        i += n
        koy_ucu = next((yer[c] for c in cift if yer[c]["tur"] == "koy"), yer[cift[0]])
        yollar.append({"id": yol_id, "baslangic": cift[0], "bitis": cift[1], "uzunluk_km": round(b["metre"] / 1000, 1) or 0.1,
                       "tip": b["tip"], "en_yuksek_rakim_m": en_yuksek, "hava_bolgesi": koy_ucu["ilce"], "durum": "acik"})
        cizimler[yol_id] = {"gercek": True, "parcalar": [{"kay": 0, "cizgi": cizgi}]}

    for y in yerlesimler:
        if y["tur"] == "merkez" and y["nufus"] is None:
            del y["nufus"]  # Bitlis verisinde de merkezlerin nüfusu yok
    veri = {"merkezler": [{k: v for k, v in y.items() if k != "tur"} for y in yerlesimler if y["tur"] == "merkez"],
            "koyler": [{k: v for k, v in y.items() if k not in ("tur", "hastane")} for y in yerlesimler if y["tur"] == "koy"]}
    hava = havayi_indir(ilce_merkezleri(yerlesimler), gun)
    bilgi = {"ad": ad, "baslik": f"{ad} köy yolları", "merkez": [lat, lon], "yaricap_km": yaricap_km,
             "tarih": gun.isoformat(), "nufus_bos_olabilir": True,
             "kaynak": "OpenStreetMap katkıcıları (ODbL), Open-Meteo (CC BY 4.0)"}
    bildirimler = []
    if disarida:
        bildirimler.append("Yol ağına uzak kaldığı için alınmayan yerleşimler: " + ", ".join(disarida))
    if not any(y.get("hastane") for y in veri["merkezler"]):
        bildirimler.append("Bu alanda hastane bulunamadı. Yarıçapı büyütün ya da yerlesimler.json'da bir merkeze \"hastane\": true yazın.")
    bilinmeyen = [y["ad"] for y in veri["koyler"] if y["nufus"] is None]
    if bilinmeyen:
        bildirimler.append(f"{len(bilinmeyen)} köyün nüfusu OpenStreetMap'te yok, bilinmiyor diye bırakıldı: " + ", ".join(bilinmeyen[:8]) + ("..." if len(bilinmeyen) > 8 else ""))
    return {"bolge.json": bilgi, "yerlesimler.json": veri, "yollar.json": yollar, "hava.json": hava, "yol-cizimleri.json": cizimler}, bildirimler


def yaz(klasor, dosyalar):
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, icerik in dosyalar.items():
        sikistir = ad == "yol-cizimleri.json"
        (klasor / ad).write_text(json.dumps(icerik, ensure_ascii=False, indent=None if sikistir else 2,
                                            separators=(",", ":") if sikistir else None), encoding="utf-8")


def sadece_havayi_yenile(klasor, gun):
    veri = json.loads((klasor / "yerlesimler.json").read_text(encoding="utf-8"))
    merkezler = [{**m, "tur": "merkez"} for m in veri["merkezler"]]
    hava = havayi_indir(ilce_merkezleri(merkezler), gun)
    (klasor / "hava.json").write_text(json.dumps(hava, ensure_ascii=False, indent=2), encoding="utf-8")
    bilgi_dosyasi = klasor / "bolge.json"
    bilgi = json.loads(bilgi_dosyasi.read_text(encoding="utf-8")) if bilgi_dosyasi.exists() else {}
    bilgi_dosyasi.write_text(json.dumps({**bilgi, "tarih": gun.isoformat()}, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(hava)


def klasor_adi(ad):
    return ascii_harf(ad).lower() or "bolge"


def main(argumanlar=None):
    okuyucu = argparse.ArgumentParser(prog="python -m uygulama.bolge_olustur", description=__doc__.split("\n\n")[0])
    okuyucu.add_argument("--ad", help='Bölgenin adı. Örnek: "Hizan" veya "Erzurum"')
    okuyucu.add_argument("--merkez", help="enlem,boylam. Verilmezse ad haritada aranır")
    okuyucu.add_argument("--yaricap", type=float, default=25, help="km cinsinden (varsayılan 25)")
    okuyucu.add_argument("--tarih", help='hava günü: 2027-01-15, "bugun" veya "yarin" (varsayılan bugün)')
    okuyucu.add_argument("--en-cok-koy", type=int, default=40, help="en fazla kaç köy alınsın (varsayılan 40)")
    okuyucu.add_argument("--cikis", help="klasör (varsayılan bolgeler/<ad>)")
    okuyucu.add_argument("--sadece-hava", metavar="KLASOR", help="var olan bölgenin sadece havasını yeniler")
    a = okuyucu.parse_args(argumanlar)
    gun = tarihi_coz(a.tarih)
    if a.sadece_hava:
        print(f"{sadece_havayi_yenile(Path(a.sadece_hava), gun)} hava kaydı yazıldı ({gun}).")
        return
    if not a.ad:
        okuyucu.error("--ad gerekli")
    lat, lon = map(float, a.merkez.split(",")) if a.merkez else yeri_bul(a.ad)
    dosyalar, bildirimler = kur(a.ad, lat, lon, a.yaricap, gun, a.en_cok_koy)
    klasor = Path(a.cikis) if a.cikis else KOK / "bolgeler" / klasor_adi(a.ad)
    yaz(klasor, dosyalar)
    veri = dosyalar["yerlesimler.json"]
    print(f"{klasor}: {len(veri['merkezler'])} merkez, {len(veri['koyler'])} köy, {len(dosyalar['yollar.json'])} yol, hava {gun}.")
    for b in bildirimler:
        print("NOT", b)
    goreli = klasor.relative_to(KOK) if klasor.is_relative_to(KOK) else klasor
    print(f"\nÇalıştırmak için:\n  BOLGE_KLASORU={goreli} python -m uvicorn uygulama.main:app"
          f"\n  Windows: set BOLGE_KLASORU={str(goreli).replace('/', chr(92))} && python -m uvicorn uygulama.main:app")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as hata:
        sys.exit(f"Bölge kurulamadı: {hata}")
