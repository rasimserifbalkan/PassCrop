import logging
import sys
import threading

import pytest


@pytest.fixture
def gunluk(tmp_path, monkeypatch):
    """kur() against a temporary folder; hooks, handlers and faulthandler state are put back afterwards."""
    import passcrop.gunluk as mod

    monkeypatch.setattr(mod, "gunluk_dizini", tmp_path / "log")
    monkeypatch.setattr(mod, "cokme_dosyasi", tmp_path / "cokme.log")
    monkeypatch.setattr(mod, "_kuruldu", False)
    monkeypatch.setattr(mod, "_cokme", None)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    cokme_hedefi = []
    monkeypatch.setattr(mod.faulthandler, "enable", lambda file=None, **_: cokme_hedefi.append(file))

    kok = logging.getLogger("passcrop")
    onceki, onceki_yayilma = list(kok.handlers), kok.propagate
    mod.kur()

    def oku():
        return (tmp_path / "log" / "passcrop.log").read_text(encoding="utf-8")

    yield mod, oku, cokme_hedefi

    for isleyici in list(kok.handlers):
        if isleyici not in onceki:
            kok.removeHandler(isleyici)
            isleyici.close()
    kok.propagate = onceki_yayilma
    for dosya in cokme_hedefi:
        dosya.close()


def test_kur_dosyaya_yazar(gunluk):
    mod, oku, _ = gunluk
    logging.getLogger("passcrop.deneme").info("merhaba gunluk")
    assert "passcrop.deneme: merhaba gunluk" in oku()
    assert mod.kur() is logging.getLogger("passcrop"), "ikinci cagri ayni kaydediciyi verir"
    assert len([h for h in logging.getLogger("passcrop").handlers
                if h.__class__.__name__ == "RotatingFileHandler"]) == 1, "ikinci cagri yeni isleyici eklemez"


def test_baska_kutuphanenin_satiri_dosyaya_girmez(gunluk):
    _, oku, _ = gunluk
    assert logging.getLogger("passcrop").propagate is False
    logging.getLogger("baskakutuphane").warning(r"C:\Users\ayse\Pictures\gizli_foto.jpg")
    logging.getLogger().warning("kok kaydedici satiri")
    logging.getLogger("passcrop").info("bizim satir")
    metin = oku()
    assert "bizim satir" in metin
    assert "gizli_foto" not in metin and "kok kaydedici" not in metin


def test_cikis_sebep_satiri(gunluk):
    mod, oku, _ = gunluk
    mod.cikis("pencere_menusu")
    assert "cikis sebep=pencere_menusu" in oku()


def test_yakalanmamis_istisna_iz_birakir_icerik_sizdirmaz(gunluk):
    _, oku, _ = gunluk
    try:
        raise FileNotFoundError(r"C:\Users\ayse\Pictures\gizli_foto.jpg")
    except FileNotFoundError:
        sys.excepthook(*sys.exc_info())
    metin = oku()
    assert "yakalanmamis istisna: FileNotFoundError [test_gunluk.py:" in metin
    assert "gizli_foto" not in metin and "\\Users\\" not in metin and "ayse" not in metin


def test_is_parcacigi_istisnasi_iz_birakir(gunluk):
    _, oku, _ = gunluk

    def patla():
        raise ValueError("gizli icerik")

    is_parcacigi = threading.Thread(target=patla)
    is_parcacigi.start()
    is_parcacigi.join()
    metin = oku()
    assert "yakalanmamis istisna (is parcacigi): ValueError [test_gunluk.py:" in metin
    assert "gizli icerik" not in metin


def test_cokme_izi_ayri_dosyaya(gunluk, tmp_path):
    _, _, cokme_hedefi = gunluk
    assert len(cokme_hedefi) == 1 and cokme_hedefi[0].name == str(tmp_path / "cokme.log")


def test_iz_ozeti_tam_yol_yazmaz():
    from passcrop.gunluk import iz_ozeti

    try:
        raise KeyError("anahtar")
    except KeyError:
        tur, _, iz = sys.exc_info()
    ozet = iz_ozeti(tur, iz)
    assert ozet.startswith("KeyError [test_gunluk.py:") and "\\" not in ozet and "/" not in ozet
