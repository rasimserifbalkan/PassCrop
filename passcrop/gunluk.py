import faulthandler
import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from passcrop.yollar import cokme_dosyasi, gunluk_dizini

_MAX_BAYT = 1_048_576  # 1 MB
_YEDEK_SAYISI = 3
_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
_DOSYA_ADI = "passcrop.log"
_KAYDEDICI = "passcrop"

_kuruldu = False
_cokme = None


def kur() -> logging.Logger:
    global _kuruldu, _cokme
    kok = logging.getLogger(_KAYDEDICI)
    if _kuruldu:
        return kok

    gunluk_dizini.mkdir(parents=True, exist_ok=True)
    isleyici = RotatingFileHandler(
        gunluk_dizini / _DOSYA_ADI,
        maxBytes=_MAX_BAYT,
        backupCount=_YEDEK_SAYISI,
        encoding="utf-8",
    )
    isleyici.setFormatter(logging.Formatter(_FORMAT))
    kok.setLevel(logging.DEBUG)
    kok.addHandler(isleyici)
    # only our own named logger writes here: a library's lines (they may carry user paths) never reach the file
    kok.propagate = False

    # crashes Python cannot catch go to their own file, kept open for the life of the process
    _cokme = open(cokme_dosyasi, "a", encoding="utf-8")  # noqa: SIM115
    faulthandler.enable(file=_cokme)
    sys.excepthook = _istisna
    threading.excepthook = _is_parcacigi_istisnasi

    _kuruldu = True
    return kok


def iz_ozeti(tur, iz) -> str:
    """Exception type + frames as file name, line and function. The exception message and full paths are left
    out on purpose: both can carry user content (a photo path, the user name in the install folder)."""
    kareler = " < ".join(
        f"{Path(k.filename).name}:{k.lineno} {k.name}" for k in reversed(traceback.extract_tb(iz))
    )
    return f"{tur.__name__} [{kareler}]"


def _istisna(tur, deger, iz):
    logging.getLogger(_KAYDEDICI).critical("yakalanmamis istisna: %s", iz_ozeti(tur, iz))


def _is_parcacigi_istisnasi(args):
    logging.getLogger(_KAYDEDICI).critical(
        "yakalanmamis istisna (is parcacigi): %s", iz_ozeti(args.exc_type, args.exc_traceback)
    )


def cikis(sebep: str) -> None:
    """Every exit path leaves one line: pencere_menusu | oturum_kapanisi | tek_ornek | kurulum | hata."""
    logging.getLogger(_KAYDEDICI).info("cikis sebep=%s", sebep)
