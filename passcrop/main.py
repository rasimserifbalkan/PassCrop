import hashlib
import logging
import sys
import time

from passcrop.tek_ornek import ETKINLESTIR, GOSTER

_log = logging.getLogger(__name__)


def _kanal_adi(dizin):
    return "PassCrop-" + hashlib.sha256(str(dizin).lower().encode()).hexdigest()[:16]


def _baglanti_anahtari(argv):
    """The key of a one-click activation link (gelkansoft-passcrop://etkinlestir?anahtar=...; [M] 5.16.5): only a
    key signed for this product. The program NEVER activates with it by itself: the licence window is filled and
    the user presses the button. The key is not logged."""
    from passcrop.lisans_istemcisi import lisans, urun_ayari

    anahtar = lisans.baglanti_anahtari(argv[1:], urun_ayari.URUN)
    if anahtar:
        _log.info("etkinlestirme_bagi alindi")
    return anahtar


def _ilk_ornege_haber_ver(ad, mesaj=GOSTER):
    """Ask the instance that is already running to come to the front (and hand it an activation key, if any)."""
    from PySide6.QtNetwork import QLocalSocket

    soket = QLocalSocket()
    soket.connectToServer(ad)
    if not soket.waitForConnected(1000):
        return False
    soket.write(mesaj)
    son = time.monotonic() + 2
    while soket.bytesToWrite() > 0 and time.monotonic() < son:
        soket.waitForBytesWritten(100)
    yazildi = soket.bytesToWrite() == 0
    soket.disconnectFromServer()
    return yazildi


def _ikinci_ornek_cikisi(kanal_adi, log, anahtar=None):
    """This start is the second one: say why it leaves, then ask the first one to show its window (with the key
    of an activation link, if this start came from one: the running instance's licence window is filled).

    The order matters. Both processes write to the same log file, and on Windows two lines appended at the same
    moment by two processes can land on top of each other: with the exit line written after the hand-over it was
    lost to the first instance's own line (seen 2026-10-12). Written first, it is on disk before the first
    instance hears anything."""
    from passcrop.gunluk import cikis

    cikis("tek_ornek")
    mesaj = ETKINLESTIR + anahtar.encode("ascii") if anahtar else GOSTER
    if not _ilk_ornege_haber_ver(kanal_adi, mesaj):
        log.info("zaten calisiyor, iletim basarisiz")


def _oturum_kapaniyor(_yonetici):
    from passcrop.gunluk import cikis

    cikis("oturum_kapanisi")


def main():
    from PySide6.QtCore import QLocale, QLockFile, Qt, QTimer
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication

    from passcrop import AD, SURUM, ayarlar
    from passcrop.ceviri import dil_sec, qt_ceviri_yukle, yukle
    from passcrop.gunluk import kur
    from passcrop.yollar import veri_dizini

    log = kur()
    if "--oz-denetim" in sys.argv:
        # the build's smoke test: no window, no single-instance lock, only the folder given (exit code 2: none given)
        from passcrop import oz_denetim
        from passcrop.gunluk import cikis

        sira = sys.argv.index("--oz-denetim")
        kod = oz_denetim.calistir(sys.argv[sira + 1]) if sira + 1 < len(sys.argv) else 2
        cikis("oz_denetim")
        sys.exit(kod)
    log.info("baslatiliyor")
    from passcrop.sistem import derleme

    derleme.butunlugu_baslat()  # compiled exe: the signature is checked in the background while Qt starts

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(AD)
    app.setOrganizationName("Gelkansoft")
    app.commitDataRequest.connect(_oturum_kapaniyor)

    # single instance: the second start hands over to the first one and leaves
    veri_dizini.mkdir(parents=True, exist_ok=True)
    kanal_adi = _kanal_adi(veri_dizini)
    kilit = QLockFile(str(veri_dizini / "calisiyor.lock"))
    bagli = _baglanti_anahtari(sys.argv)
    if not kilit.tryLock(100):
        _ikinci_ornek_cikisi(kanal_adi, log, bagli)
        sys.exit(0)

    from passcrop.arayuz.uygulama_simgesi import uygulama_simgesi

    app.setWindowIcon(uygulama_simgesi())

    ayarlar.yukle()
    dil_kodu = dil_sec(ayarlar.al("dil"))
    yukle(dil_kodu)
    # numbers and dates follow the interface language, not the system locale
    QLocale.setDefault(QLocale(dil_kodu))
    qt_ceviri_yukle(app, dil_kodu)

    from passcrop.arayuz.gelkansoft_tema import uygula

    uygula(app)

    from passcrop.arayuz.ayarlar_penceresi import tema_uygula

    tema_uygula(ayarlar.al("tema"))

    # The licence state before the menus are built: Pro is asked in one place (ozellikler), and the answer is the
    # watcher's last decision. Free features never ask.
    from passcrop import ozellikler
    from passcrop.arayuz.lisans_denetcisi import LisansDenetcisi

    denetci = LisansDenetcisi(ust=app)
    denetci.baslat()
    ozellikler.kaydet_pro_sorgula(denetci.pro_acik)

    from passcrop.arayuz.ana_pencere import AnaPencere

    pencere = AnaPencere(denetci)
    pencere.show()
    if bagli:
        QTimer.singleShot(0, lambda: pencere.lisans_ac(bagli))  # the window opens filled; activating is the user's

    kanal = QLocalServer(app)
    QLocalServer.removeServer(kanal_adi)
    if kanal.listen(kanal_adi):
        kanal.newConnection.connect(pencere.one_getir_istegi)
    else:
        log.warning("tek ornek kanali acilamadi")

    log.info("hazir surum=%s dil=%s", SURUM, dil_kodu)  # the build's smoke test waits for this line
    cikis_kodu = app.exec()
    denetci.kapat()
    log.info("kapaniyor (kod=%d)", cikis_kodu)
    sys.exit(cikis_kodu)


if __name__ == "__main__":
    main()
