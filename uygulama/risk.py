"""Risk motoru: bir yolun o saatteki havaya göre puanı ve durumu.

Buradaki fonksiyonlar veritabanına bakmaz. Verilen yol ve havadan hesaplar, o yüzden kâğıtta da yapılabilir.
"""
TIP_PUANI = {"asfalt": 0, "stabilize": 1, "toprak": 2}
DURUM_SIRASI = ["acik", "riskli", "kapali"]  # soldan sağa kötüleşir


def gece_mi(saat):
    """Gece 22:00'de başlar, 06:00'da biter. 22 dahil, 06 hariç."""
    return saat >= 22 or saat < 6


def risk_etkenleri(yol, hava):
    """Puanın nereden geldiğini tek tek gösterir. Toplamı yolun risk puanıdır."""
    kar, ruzgar, sicaklik = hava["kar_cm"], hava["ruzgar_kmh"], hava["sicaklik_c"]
    return {
        "yol_tipi": TIP_PUANI[yol["tip"]],
        "kar": 3 if kar >= 50 else 2 if kar >= 30 else 1 if kar >= 10 else 0,
        "ruzgar": 2 if ruzgar >= 60 else 1 if ruzgar >= 40 else 0,
        "rakim": 1 if yol["en_yuksek_rakim_m"] >= 1800 else 0,
        "buzlanma": 1 if sicaklik <= -10 else 0,
        "gece": 1 if gece_mi(hava["saat"]) and yol["en_yuksek_rakim_m"] >= 1800 else 0,  # Valilik kararı (S4)
        "camur": 1 if yol["tip"] == "toprak" and sicaklik > 0 else 0,  # Valilik kararı (S4)
    }


def puandan_durum(puan):
    return "kapali" if puan >= 5 else "riskli" if puan >= 3 else "acik"


def son_durum(puan, elle_girilen):
    """Hava ile yetkilinin kararından hangisi daha kötüyse o geçerlidir.

    Elle kapalı: hep kapalı. Elle riskli: en az riskli. Elle açık: kararı hava verir.
    """
    return max(puandan_durum(puan), elle_girilen, key=DURUM_SIRASI.index)


def yolu_degerlendir(yol, hava):
    etkenler = risk_etkenleri(yol, hava)
    puan = sum(etkenler.values())
    return {**yol, "elle_girilen_durum": yol["durum"], "puan": puan, "etkenler": etkenler, "durum": son_durum(puan, yol["durum"])}
