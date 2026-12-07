import json
import logging

from passcrop.yollar import ayarlar_dosyasi

_log = logging.getLogger(__name__)

# only program preferences are kept; no photo, folder or file name is ever stored here
_VARSAYILAN = {
    "dil": "sistem",
    "tema": "sistem",
    "sablon": "tr_biyometrik",
    "dpi": 300,
    "pencere": None,  # [x, y, width, height] of the main window
    # Sizes the user defined (Pro): name and millimetres. Never changed in place (this list is the shared default):
    # a new list is stored with ata(). They stay here when Pro ends; they are only not usable then.
    "ozel_olculer": [],
}

_ayarlar = dict(_VARSAYILAN)


def yukle():
    global _ayarlar
    _ayarlar = dict(_VARSAYILAN)
    if ayarlar_dosyasi.exists():
        try:
            veri = json.loads(ayarlar_dosyasi.read_text(encoding="utf-8"))
            _ayarlar.update({k: v for k, v in veri.items() if k in _VARSAYILAN})
        except (OSError, ValueError, AttributeError) as hata:
            # a broken settings file never stops the program: defaults stay, only the error class is logged
            _log.warning("ayarlar okunamadi: %s", type(hata).__name__)


def kaydet():
    try:
        ayarlar_dosyasi.parent.mkdir(parents=True, exist_ok=True)
        ayarlar_dosyasi.write_text(
            json.dumps(_ayarlar, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError as hata:
        _log.warning("ayarlar yazilamadi: %s", type(hata).__name__)


def al(anahtar):
    return _ayarlar.get(anahtar, _VARSAYILAN.get(anahtar))


def ata(anahtar, deger):
    _ayarlar[anahtar] = deger
