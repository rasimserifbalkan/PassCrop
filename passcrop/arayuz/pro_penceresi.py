"""The Pro page (proje-baslama-talimatlari.md 5.16.3, 5.16.4a): opened from Help > "Get Pro", never by itself.

Pattern taken from CsvDrill (arayuz/pro_penceresi.py, read 2026-10-12, manager's instruction); this file is
PassCrop's own.

What it shows: the one-sentence value, the Free / Pro comparison (generated from ozellikler.py, so a feature that
is not in the code cannot be listed), the price line (price, "one-time" and the number of computers in one
sentence), [Get Pro] (the product page in the browser; the program takes no payment) and the refund sentence. "I
already have a key" appears only when a licence window exists to open (it comes with the shared licence client).
No countdown, no urgency, no pre-ticked box (5.16.6).
"""
from __future__ import annotations

import webbrowser
from html import escape

from PySide6.QtCore import QLocale, Qt, QUrl
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from passcrop import AD
from passcrop.arayuz.gelkansoft_tema import BirincilDugme
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_16, BOSLUK_24, BOSLUK_32
from passcrop.arayuz.gelkansoft_tema.bilesenler import baslik_yazisi
from passcrop.arayuz import yardim_penceresi
from passcrop.baglantilar import pro_al_url
from passcrop.ceviri import D
from passcrop.ozellikler import (
    CIHAZ_SAYISI,
    IADE_GUNU,
    PRO_FIYATI_USD,
    YARDIM_KONUSU,
    pro_ozellikleri,
    ucretsiz_ozellikler,
)


def fiyat_satiri() -> str:
    yerel = QLocale()
    return D("pro_sayfa.fiyat", fiyat=yerel.toString(float(PRO_FIYATI_USD), "f", 2), cihaz=yerel.toString(CIHAZ_SAYISI))


def karsilastirma_html() -> str:
    """Free features (in both columns), then the Pro features with what each does and a link to its help topic.
    No colours: the text takes them from the palette."""
    var, yok = escape(D("pro_sayfa.var")), escape(D("pro_sayfa.yok"))
    satirlar = ["<tr><th align='left'>{}</th><th>{}</th><th>{}</th></tr>".format(
        escape(D("pro_sayfa.sutun_ozellik")), escape(D("pro_sayfa.sutun_ucretsiz")), escape(D("pro_sayfa.sutun_pro")))]
    for o in ucretsiz_ozellikler():
        satirlar.append("<tr><td>{}</td><td align='center'>{}</td><td align='center'>{}</td></tr>".format(
            escape(D(f"ozellik.{o.value}.ad")), var, var))
    for o in pro_ozellikleri():
        satirlar.append(
            "<tr><td><b>{}</b><br>{} <a href='yardim:{}'>{}</a></td><td align='center'>{}</td>"
            "<td align='center'>{}</td></tr>".format(
                escape(D(f"ozellik.{o.value}.ad")), escape(D(f"ozellik.{o.value}.fayda")), YARDIM_KONUSU[o],
                escape(D("pro.nasil_calisir")), yok, var))
    return "<table cellspacing='0' cellpadding='4' width='100%'>{}</table>".format("".join(satirlar))


class ProPenceresi(QDialog):
    def __init__(self, ust=None, lisans_ac=None):
        super().__init__(ust)
        self._f1 = yardim_penceresi.f1_bagla(self, "pro")
        self._lisans_ac = lisans_ac
        self.setWindowTitle(D("pro_sayfa.baslik", urun=AD))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setMinimumWidth(560)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_24, BOSLUK_24, BOSLUK_24, BOSLUK_24)
        duzen.setSpacing(BOSLUK_8)

        baslik = QLabel(D("pro_sayfa.baslik", urun=AD))
        baslik.setFont(baslik_yazisi(baslik))
        duzen.addWidget(baslik)
        self.deger = QLabel(D("pro_sayfa.deger"))
        self.deger.setWordWrap(True)
        duzen.addWidget(self.deger)

        self.tablo = QTextBrowser()
        self.tablo.setOpenLinks(False)  # "yardim:<topic>" links open the built-in help
        self.tablo.anchorClicked.connect(self._bag)
        self.tablo.setHtml(karsilastirma_html())
        self.tablo.setAccessibleName(D("pro_sayfa.tablo_erisim"))
        self.tablo.setMinimumHeight(self.fontMetrics().lineSpacing() * 10)
        duzen.addWidget(self.tablo, 1)

        self.fiyat = QLabel(fiyat_satiri())
        self.fiyat.setWordWrap(True)
        duzen.addWidget(self.fiyat)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_16)
        self.pro_al = BirincilDugme(D("pro.al"))
        self.pro_al.setDefault(True)
        self.pro_al.clicked.connect(lambda: webbrowser.open(pro_al_url()))
        dugmeler.addWidget(self.pro_al)
        self.anahtarim_var = None
        if lisans_ac is not None:
            self.anahtarim_var = QPushButton(D("pro_sayfa.anahtarim_var"))
            self.anahtarim_var.clicked.connect(self._anahtarim_var)
            dugmeler.addWidget(self.anahtarim_var)
        dugmeler.addStretch(1)
        kapat = QPushButton(D("pro_sayfa.kapat"))
        kapat.clicked.connect(self.reject)
        dugmeler.addWidget(kapat)
        duzen.addLayout(dugmeler)

        self.iade = QLabel(D("pro_sayfa.iade", gun=QLocale().toString(IADE_GUNU)))
        self.iade.setWordWrap(True)
        self.iade.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        duzen.addWidget(self.iade)
        self.pro_al.setFocus()

        # opens tall enough to show the whole comparison without scrolling, but never taller than the screen
        ipucu, cerceve = self.sizeHint(), 2 * self.tablo.frameWidth()
        belge = self.tablo.document()
        belge.setTextWidth(max(ipucu.width(), self.minimumWidth()) - 2 * BOSLUK_24 - cerceve)
        istenen = ipucu.height() - self.tablo.sizeHint().height() + round(belge.size().height()) + cerceve
        ekran = (ust or self).screen().availableGeometry().height()
        self.resize(max(ipucu.width(), self.minimumWidth()), min(istenen, ekran - 2 * BOSLUK_32))

    def _anahtarim_var(self):
        """Open the licence window; the user is not led into buying again (5.16.3)."""
        self.accept()
        self._lisans_ac()

    def _bag(self, adres: QUrl):
        if adres.scheme() == "yardim":
            yardim_penceresi.yardim_ac(adres.path(), self)
