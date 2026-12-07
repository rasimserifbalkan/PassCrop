# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
"""Style + palette setup for the shared Gelkansoft Qt theme (proje-baslama-talimatlari.md 5.15.1).

Measured on this dev machine (Windows 10 IoT Enterprise LTSC, build 19044, PySide6 6.11.2):
"windows11" is listed in QStyleFactory.keys() and QApplication.setStyle("windows11") reports
success even here, but Qt's own release notes and the Windows 10 dark-theme threads cited in
the spec agree it does not render natively pre-Windows-11 (no Mica/rounded corners, inconsistent
control metrics). Per spec 5.15.1 the choice is therefore made from the OS build number, not from
whether Qt merely accepts the style name: build >= 22000 -> "windows11", else "Fusion" + the
Gelkansoft QPalette. On this machine (build 19044) that means Fusion is always chosen.
"""
import platform
import sys

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QPalette, QPen
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleFactory

from .belirtecler import ACIK, KOYU, Belirtecler

# Windows 11 taban surum numarasi (derleme). Bu ve uzeri "windows11" stili yerli gorunur.
WINDOWS11_TABAN_DERLEME = 22000


class _TemaSinyalleri(QObject):
    degisti = Signal()


_sinyaller = _TemaSinyalleri()
_gecerli_sema = Qt.ColorScheme.Light  # uygula() cagrilana kadarki varsayilan


def tema_degisti_sinyali() -> Signal:
    """Kod: `gelkansoft_tema.tema.tema_degisti_sinyali().connect(fonksiyon)`.

    Tema (acik/koyu) degistiginde -- ya da uygula() yeniden cagrildiginda -- yayinlanir.
    Uzun omurlu widget'lar sabit renk yerine bu sinyale abone olup etkin_belirtecler()'i
    yeniden okumali (proje-baslama-talimatlari.md 5.15.1: "renk palet rolunden gelir").
    """
    return _sinyaller.degisti


def etkin_belirtecler() -> Belirtecler:
    """Su an uygulanmis olan tema (acik/koyu) icin belirtec kumesini dondurur."""
    return KOYU if _gecerli_sema == Qt.ColorScheme.Dark else ACIK


def _stil_adi(derleme: int, sistem: str, mevcut_stiller) -> str:
    """Saf mantik (Windows surumunden bagimsiz), test icin sahte deger kabul eder.

    derleme: sys.getwindowsversion().build ile ayni anlamda bir tam sayi.
    sistem: platform.system() ile ayni bicimde ("Windows", "Linux", ...).
    mevcut_stiller: QStyleFactory.keys() ile ayni bicimde bir dizi/liste.
    """
    if sistem == "Windows" and derleme >= WINDOWS11_TABAN_DERLEME and "windows11" in mevcut_stiller:
        return "windows11"
    return "Fusion"


def secilecek_stil() -> str:
    """Bu makinede gercekten secilecek Qt stilinin adi ("windows11" ya da "Fusion")."""
    sistem = platform.system()
    derleme = sys.getwindowsversion().build if sistem == "Windows" else 0
    return _stil_adi(derleme, sistem, QStyleFactory.keys())


def _palet_kur(sema: Qt.ColorScheme) -> QPalette:
    b = KOYU if sema == Qt.ColorScheme.Dark else ACIK
    p = QPalette()

    def ayarla(rol, renk, grup=None):
        c = QColor(renk)
        if grup is None:
            p.setColor(rol, c)
        else:
            p.setColor(grup, rol, c)

    # Etkin (Active/Inactive, QPalette varsayilan grubu ikisini de kapsar)
    ayarla(QPalette.ColorRole.Window, b.zemin)
    ayarla(QPalette.ColorRole.WindowText, b.metin)
    # Koyu temada Fusion kenarligi zeminin koyulastirilmisidir (gorunmez): giris alani bir ton acik zeminle ayrisir
    ayarla(QPalette.ColorRole.Base, b.zemin_alt if b is KOYU else b.zemin)
    ayarla(QPalette.ColorRole.AlternateBase, b.zemin_alt)
    ayarla(QPalette.ColorRole.ToolTipBase, b.zemin_alt)
    ayarla(QPalette.ColorRole.ToolTipText, b.metin)
    ayarla(QPalette.ColorRole.Text, b.metin)
    ayarla(QPalette.ColorRole.PlaceholderText, b.metin_soluk)
    ayarla(QPalette.ColorRole.Button, b.zemin_alt)
    ayarla(QPalette.ColorRole.ButtonText, b.metin)
    ayarla(QPalette.ColorRole.BrightText, b.olumsuz)
    # Baglanti kucuk yazidir: vurgu (#3A7BFD) beyazda 3,9:1; dolgu vurgusu 5,5:1 (5.15.2)
    ayarla(QPalette.ColorRole.Link, b.vurgu_dolgu)
    ayarla(QPalette.ColorRole.LinkVisited, b.vurgu_dolgu)
    # Secili satir/oge zemini: 5.15.3 "secili oge vurgu acik zeminli"; metin normal metin rengiyle okunur.
    ayarla(QPalette.ColorRole.Highlight, b.vurgu_acik)
    ayarla(QPalette.ColorRole.HighlightedText, b.metin)
    if hasattr(QPalette.ColorRole, "Accent"):
        ayarla(QPalette.ColorRole.Accent, b.vurgu)

    # Devre disi grup: metin soluklasir, secim de soner (proje-baslama-talimatlari.md 5.15.1)
    devre_disi = QPalette.ColorGroup.Disabled
    ayarla(QPalette.ColorRole.WindowText, b.metin_soluk, devre_disi)
    ayarla(QPalette.ColorRole.Text, b.metin_soluk, devre_disi)
    ayarla(QPalette.ColorRole.ButtonText, b.metin_soluk, devre_disi)
    ayarla(QPalette.ColorRole.PlaceholderText, b.metin_soluk, devre_disi)
    ayarla(QPalette.ColorRole.Highlight, b.zemin_alt, devre_disi)
    ayarla(QPalette.ColorRole.HighlightedText, b.metin_soluk, devre_disi)
    ayarla(QPalette.ColorRole.Base, b.zemin, devre_disi)
    ayarla(QPalette.ColorRole.Button, b.zemin_alt, devre_disi)

    return p


class _GelkansoftStili(QProxyStyle):
    """Fusion + gorunur onay/secim kutusu cercevesi (v1.2.1).

    Fusion kutu cercevesini zeminin koyulastirilmisiyla cizer: koyu temada gorunmez, acik temada 1,9:1
    (WCAG 1.4.11 ve talimat 5.16.9 en az 3:1 ister; Attestshot buldu). Cerceve metin_soluk ile yeniden cizilir:
    koyuda ~7:1, acikta ~6:1. Devre disi kutuda soluk kalir. Isaret (tik) Fusion'un kendisi.
    """

    def drawPrimitive(self, oge, secenek, boyaci, widget=None):  # noqa: N802 (Qt adi)
        super().drawPrimitive(oge, secenek, boyaci, widget)
        if oge not in (QStyle.PrimitiveElement.PE_IndicatorCheckBox,
                       QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck,
                       QStyle.PrimitiveElement.PE_IndicatorRadioButton):
            return
        renk = QColor(etkin_belirtecler().metin_soluk)
        if not secenek.state & QStyle.StateFlag.State_Enabled:
            renk.setAlpha(110)
        boyaci.save()
        boyaci.setPen(QPen(renk, 1))
        boyaci.setBrush(Qt.BrushStyle.NoBrush)
        dikdortgen = secenek.rect.adjusted(0, 0, -1, -1)
        if oge == QStyle.PrimitiveElement.PE_IndicatorRadioButton:
            boyaci.setRenderHint(boyaci.RenderHint.Antialiasing)
            boyaci.drawEllipse(dikdortgen)
        else:
            boyaci.drawRect(dikdortgen)
        boyaci.restore()


_stil_nesnesi = None  # QApplication stil nesnesini sahiplenir; Python tarafi da referansi tutar


def _yeniden_uygula(app: QApplication) -> None:
    global _gecerli_sema
    _gecerli_sema = app.styleHints().colorScheme()
    if _gecerli_sema == Qt.ColorScheme.Unknown:
        _gecerli_sema = Qt.ColorScheme.Light
    app.setPalette(_palet_kur(_gecerli_sema))
    _sinyaller.degisti.emit()


def uygula(app: QApplication) -> None:
    """Uygulama basinda BIR KEZ cagirilir (ilk pencere olusmadan once).

    Stili secer (secilecek_stil), Gelkansoft paletini kurar ve sistem acik/koyu tema
    degisimini izlemeye baslar (QStyleHints.colorSchemeChanged -> palet yeniden kurulur,
    tema_degisti_sinyali() yayinlanir). Widget'lar renklerini sabit yazmak yerine palet
    rolunden ya da etkin_belirtecler()'den okumali.
    """
    global _stil_nesnesi
    stil = secilecek_stil()
    if stil == "Fusion":
        _stil_nesnesi = _GelkansoftStili(QStyleFactory.create("Fusion"))
        app.setStyle(_stil_nesnesi)
    else:
        app.setStyle(stil)
    _yeniden_uygula(app)
    app.styleHints().colorSchemeChanged.connect(lambda _sema: _yeniden_uygula(app))
