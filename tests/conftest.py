import os
import tempfile

# The data folder is computed when passcrop.yollar is imported: point it at a throw-away folder first, so no test
# reads or writes the real %LOCALAPPDATA%\PassCrop of the person running the tests. The temporary folder is
# isolated too: a test checks that working on a photo leaves no file behind in it.
_GECICI = tempfile.TemporaryDirectory(prefix="passcrop-test-")
os.environ["LOCALAPPDATA"] = os.path.join(_GECICI.name, "yerel")
os.environ["TEMP"] = os.environ["TMP"] = os.path.join(_GECICI.name, "gecici")
for _klasor in (os.environ["LOCALAPPDATA"], os.environ["TEMP"]):
    os.makedirs(_klasor)
tempfile.tempdir = None  # make the tempfile module pick up the new TEMP

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def uygulama():
    from PySide6.QtWidgets import QApplication

    from passcrop.arayuz.gelkansoft_tema import uygula

    app = QApplication.instance() or QApplication([])
    uygula(app)
    return app


@pytest.fixture(autouse=True)
def gercek_iletisim_kutusu_acilmaz(monkeypatch):
    """A test never waits for a real dialog: a box nobody answers hangs the whole run and stays on the screen of the
    person running the tests (it happened: 10 minutes, 2026-10-12). A test that expects a dialog puts its own
    stand-in over these."""
    from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

    def beklenmeyen(ad):
        def ac(*_a, **_k):
            raise AssertionError(f"beklenmeyen iletisim kutusu: {ad}")
        return ac

    for sinif, adlar in ((QMessageBox, ("exec", "warning", "information", "critical", "question")),
                         (QFileDialog, ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory")),
                         (QDialog, ("exec",))):
        for ad in adlar:
            monkeypatch.setattr(sinif, ad, beklenmeyen(f"{sinif.__name__}.{ad}"))


@pytest.fixture(autouse=True)
def lisans_yalitimi(monkeypatch):
    """No test touches the registry of the person running the tests: the second copy of the licence clock value
    (HKCU) lives in this dictionary instead. The licence file is already under the throw-away LOCALAPPDATA; it is
    removed before each test so that no test inherits another one's key."""
    from passcrop.lisans_istemcisi import etkinlestirme, urun_ayari
    from passcrop.sistem import makine

    # No test reaches the real licence server, even if a mistake made the program fall back to the shared client's
    # own address: here that address is a local port nobody listens on.
    monkeypatch.setattr(etkinlestirme, "ADRES", "http://127.0.0.1:9/v1")
    saat = {"deger": 0}
    monkeypatch.setattr(makine, "son_zaman_oku", lambda: saat["deger"])
    monkeypatch.setattr(makine, "son_zaman_yaz", lambda deger: saat.__setitem__("deger", int(deger)))
    for dosya in (urun_ayari.LISANS_DOSYASI, urun_ayari.LISANS_DOSYASI.with_name(urun_ayari.LISANS_DOSYASI.name + ".tmp")):
        dosya.unlink(missing_ok=True)
    monkeypatch.delenv("PASSCROP_YAYIN_GIBI", raising=False)
    monkeypatch.delenv("PASSCROP_UCRETSIZ", raising=False)
    return saat


@pytest.fixture
def pro_acik(monkeypatch):
    """Pro on, the way the program's own question would answer it: for tests of the Pro jobs themselves, which ask
    that question before they work (Katman 3)."""
    from passcrop import ozellikler

    monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: True)


@pytest.fixture
def tr(uygulama):
    """Turkish interface the way main() sets it up: texts and the locale for numbers and dates."""
    from PySide6.QtCore import QLocale

    from passcrop.ceviri import yukle

    onceki = QLocale()
    yukle("tr")
    QLocale.setDefault(QLocale("tr"))
    yield
    yukle("en")
    QLocale.setDefault(onceki)
