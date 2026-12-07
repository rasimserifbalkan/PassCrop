"""Built-in offline help (proje-baslama-talimatlari.md 5.14.6): yardim/<dil>/<konu>.md shown with QTextBrowser
(Qt renders Markdown itself; no extra dependency, no JavaScript, no CHM). F1 opens the topic of the window the
user is on. Headings are brought down to the theme's two heading sizes so the window keeps at most three font
sizes (5.15.2)."""

from pathlib import Path

from PySide6.QtGui import QFont, QKeySequence, QShortcut, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QTextBrowser

from passcrop import AD
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_12, PUNTO_ALT_BASLIK, PUNTO_BASLIK
from passcrop.ceviri import D, etkin_dil

YARDIM = Path(__file__).resolve().parent.parent / "yardim"
KONULAR = ("baslarken", "fotograf", "sablonlar", "denetim", "baski", "pro", "lisans", "klavye", "gizlilik",
           "sorun_giderme", "sss")


def konu_metni(konu: str, dil: str) -> str:
    """Markdown of a topic; falls back to English like the UI strings do."""
    for kod in (dil, "en"):
        yol = YARDIM / kod / f"{konu}.md"
        if yol.is_file():
            return yol.read_text(encoding="utf-8")
    return ""


def markdown_goster(tarayici: QTextBrowser, metin: str):
    """setMarkdown + headings at the theme's heading (level 1) and subheading (level 2+) sizes, semibold."""
    tarayici.setMarkdown(metin)
    blok = tarayici.document().begin()
    while blok.isValid():
        duzey = blok.blockFormat().headingLevel()
        if duzey:
            bicim = QTextCharFormat()
            bicim.setFontPointSize(PUNTO_BASLIK if duzey == 1 else PUNTO_ALT_BASLIK)
            bicim.setFontWeight(QFont.Weight.DemiBold)
            imlec = QTextCursor(blok)
            imlec.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            imlec.mergeCharFormat(bicim)
        blok = blok.next()


def yardim_ac(konu: str, ust=None):
    YardimPenceresi(konu, ust).exec()


def f1_bagla(pencere, konu: str) -> QShortcut:
    """F1 in a dialog opens its own topic (5.14.6): the main window's F1 does not reach a modal dialog."""
    kisayol = QShortcut(QKeySequence(QKeySequence.StandardKey.HelpContents), pencere)
    kisayol.activated.connect(lambda: yardim_ac(konu, pencere))
    return kisayol


class YardimPenceresi(QDialog):
    def __init__(self, konu: str = "baslarken", ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("yardim.baslik", urun=AD))
        self.resize(840, 580)
        duzen = QHBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
        duzen.setSpacing(BOSLUK_12)

        self.liste = QListWidget()
        self.liste.setFixedWidth(220)
        self.liste.setAccessibleName(D("yardim.konular"))
        self.liste.addItems([D(f"yardim.konu.{kod}") for kod in KONULAR])

        self.metin = QTextBrowser()
        self.metin.setOpenExternalLinks(True)
        self.metin.setAccessibleName(D("yardim.icerik"))

        duzen.addWidget(self.liste)
        duzen.addWidget(self.metin, 1)
        self.liste.currentRowChanged.connect(self._konu_goster)
        self.liste.setCurrentRow(KONULAR.index(konu) if konu in KONULAR else 0)

    def _konu_goster(self, sira: int):
        if 0 <= sira < len(KONULAR):
            markdown_goster(self.metin, konu_metni(KONULAR[sira], etkin_dil()))
