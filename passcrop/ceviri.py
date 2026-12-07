import json
from pathlib import Path

DILLER = Path(__file__).parent / "diller"
_metin = {}
_yedek = {}
_kod = "en"


def _oku(kod):
    return json.loads((DILLER / f"{kod}.json").read_text(encoding="utf-8"))


def yukle(kod):
    global _metin, _yedek, _kod
    _yedek = _oku("en")
    _kod = kod if (DILLER / f"{kod}.json").exists() else "en"
    _metin = _oku(_kod)


def etkin_dil():
    return _kod


def diller():
    return sorted(p.stem for p in DILLER.glob("*.json"))


def qt_ceviri_klasorleri():
    import PySide6
    from PySide6.QtCore import QLibraryInfo

    return [
        Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)),
        Path(PySide6.__file__).parent / "translations",
    ]


def qt_ceviri_yukle(uygulama, kod):
    import logging

    from PySide6.QtCore import QTranslator

    if kod == "en":
        return None
    cevirmen = QTranslator(uygulama)
    for klasor in qt_ceviri_klasorleri():
        if cevirmen.load(f"qtbase_{kod}", str(klasor)):
            uygulama.installTranslator(cevirmen)
            return cevirmen
    logging.getLogger(__name__).warning("qt translation missing: %s", kod)
    return None


def dil_sec(tercih):
    if tercih in diller():
        return tercih
    from PySide6.QtCore import QLocale

    for dil in QLocale.system().uiLanguages():
        kod = dil.split("-")[0].lower()
        if kod in diller():
            return kod
    return "en"


def var_mi(anahtar):
    return anahtar in _metin or anahtar in _yedek


def D(anahtar, **alanlar):
    metin = _metin.get(anahtar) or _yedek.get(anahtar) or anahtar
    return metin.format(**alanlar) if alanlar else metin
