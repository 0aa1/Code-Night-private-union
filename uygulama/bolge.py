"""Programın hangi bölgenin verisiyle çalıştığını söyler.

Her bölge bir klasördür: yerlesimler.json, yollar.json, hava.json, yol-cizimleri.json ve bolge.json.
BOLGE_KLASORU verilmezse Bitlis örneği (veri/) kullanılır. Başka bir bölge kurmak için:
python -m uygulama.bolge_olustur --help
"""
import json
import os
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
ORNEK = KOK / "veri"
VARSAYILAN_BILGI = {"ad": "Bitlis", "baslik": "Bitlis köy yolları"}


def klasor():
    """Ortam değişkeni göreli yazılabilir: BOLGE_KLASORU=bolgeler/erzurum"""
    yol = Path(os.environ.get("BOLGE_KLASORU") or ORNEK)
    return yol if yol.is_absolute() else KOK / yol


def ornek_mi():
    return klasor().resolve() == ORNEK.resolve()


def bilgi():
    """bolge.json yoksa Bitlis örneğinin bilgisi döner."""
    dosya = klasor() / "bolge.json"
    if not dosya.exists():
        return dict(VARSAYILAN_BILGI)
    return {**VARSAYILAN_BILGI, **json.loads(dosya.read_text(encoding="utf-8"))}


def dosya(ad):
    return klasor() / ad
