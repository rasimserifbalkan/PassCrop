"""Sheet layout (Pro): the framed photos of one or more people on a paper of the user's choice, as JPG or PDF.

The photos wait in a tray that lives in memory only: never written to disk, emptied by its button and when the main
window closes. Each one is rendered when it is added, at both print resolutions, so what the sheet shows is pixel for
pixel what "save photo" would write, and the photo it came from need not stay in memory. Each entry also keeps what
the checklist said about it at that moment; the question before saving lists it person by person.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QLocale, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from passcrop.arayuz.gelkansoft_tema import BirincilDugme, etkin_belirtecler
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16
from passcrop.arayuz.tuval import pixmap_yap
from passcrop.arayuz.yardim_penceresi import f1_bagla
from passcrop.cekirdek import baski
from passcrop.ceviri import D
from passcrop.ozellikler import Ozellik, acik_mi
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import GoruntuHatasi

_log = logging.getLogger(__name__)

COZUNURLUKLER = (300, 600)
_ONIZLEME_KENARI = 320
_ONIZLEME_DPI = 300


@dataclass
class SepetOgesi:
    """One person's framed photo, ready for a sheet."""

    ad: str                       # name of the size, in the interface language
    olcu: str                     # code of the size
    genislik_mm: float
    yukseklik_mm: float
    fotolar: dict[int, np.ndarray]  # print resolution -> the pixels "save photo" would write
    uyarilar: dict[int, list[str]]  # per print resolution: what the checklist warned about this photo when added
    sart: list[str]               # the source's condition for the size (our summary, then its words); may be empty
    kaynak: Path                  # the photo it came from: only so that a sheet is never saved over it
    adet: int = 1
    sart_onayli: bool = False     # the user has seen and accepted the source's condition for this entry


class SayfaPenceresi(QDialog):
    def __init__(self, sepet: list[SepetOgesi], dpi: int, acik_fotografi_ekle=None, ust=None):
        super().__init__(ust)
        self._f1 = f1_bagla(self, "baski")
        self.setWindowTitle(D("sayfa.baslik"))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self._sepet = sepet
        self._acik_fotografi_ekle = acik_fotografi_ekle
        self.pro_reddi: Ozellik | None = None  # set when the engine refused a job here (Katman 3); see _pro_reddedildi

        duzen = QHBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        self._onizleme = QLabel()
        self._onizleme.setFixedSize(_ONIZLEME_KENARI, _ONIZLEME_KENARI)
        self._onizleme.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._onizleme.setAccessibleName(D("sayfa.onizleme.ad"))
        duzen.addWidget(self._onizleme, 0, Qt.AlignmentFlag.AlignTop)

        sag = QVBoxLayout()
        sag.setSpacing(BOSLUK_16)
        duzen.addLayout(sag, 1)

        kagit = QGroupBox(D("sayfa.kagit"))
        form = QFormLayout(kagit)
        form.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
        form.setSpacing(BOSLUK_8)
        self._kagit = QComboBox()
        self._kagit.setAccessibleName(D("sayfa.kagit"))
        for kod in (*baski.KAGITLAR, "ozel"):
            self._kagit.addItem(D(f"sayfa.kagit.{kod}"), kod)
        self._ozel_kagit = (100.0, 148.0)  # where "custom" starts; afterwards what the user last typed
        self._en, self._boy = QDoubleSpinBox(), QDoubleSpinBox()
        for kutu, ad in ((self._en, D("sayfa.kagit.en")), (self._boy, D("sayfa.kagit.boy"))):
            kutu.setRange(*baski.OZEL_KAGIT_SINIRI)
            kutu.setDecimals(1)
            kutu.setEnabled(False)
            kutu.setAccessibleName(ad)
            kutu.valueChanged.connect(self._yenile)
        self._dpi = QComboBox()
        self._dpi.setAccessibleName(D("panel.dpi"))
        for deger in COZUNURLUKLER:
            self._dpi.addItem(D("panel.dpi.deger", dpi=deger), deger)
        self._dpi.setCurrentIndex(max(0, self._dpi.findData(dpi)))
        form.addRow(D("sayfa.kagit.boyut"), self._kagit)
        form.addRow(D("sayfa.kagit.en"), self._en)
        form.addRow(D("sayfa.kagit.boy"), self._boy)
        form.addRow(D("panel.dpi"), self._dpi)
        self._kagit.currentIndexChanged.connect(self._kagit_degisti)
        sag.addWidget(kagit)

        icerik = QGroupBox(D("sayfa.icerik"))
        self._satirlar = QVBoxLayout(icerik)
        self._satirlar.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
        self._satirlar.setSpacing(BOSLUK_8)
        sag.addWidget(icerik)

        self._durum = QLabel()
        self._durum.setWordWrap(True)
        sag.addWidget(self._durum)
        sag.addStretch()

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        self._ekle = QPushButton(D("sayfa.ekle"))
        self._ekle.clicked.connect(self._ekle_tiklandi)
        self._bosalt = QPushButton(D("sayfa.bosalt"))
        self._bosalt.clicked.connect(self.bosalt)
        self._jpg = BirincilDugme(D("sayfa.jpg"))
        self._jpg.clicked.connect(self.jpg_kaydet)
        self._pdf = QPushButton(D("sayfa.pdf"))
        self._pdf.clicked.connect(self.pdf_kaydet)
        kapat = QPushButton(D("sayfa.kapat"))
        kapat.clicked.connect(self.reject)
        for dugme in (self._ekle, self._bosalt):
            dugmeler.addWidget(dugme)
        dugmeler.addStretch()
        for dugme in (self._jpg, self._pdf, kapat):
            dugmeler.addWidget(dugme)
        sag.addLayout(dugmeler)

        self._kagit_degisti()
        self._satirlari_kur()

    # --- state ---

    def kagit(self) -> tuple[float, float]:
        kod = self._kagit.currentData()
        return (self._en.value(), self._boy.value()) if kod == "ozel" else baski.KAGITLAR[kod]

    def dpi(self) -> int:
        return self._dpi.currentData()

    def kagit_sec(self, kod: str, en_mm: float | None = None, boy_mm: float | None = None) -> None:
        self._kagit.setCurrentIndex(self._kagit.findData(kod))
        if en_mm is not None and boy_mm is not None:
            self._en.setValue(en_mm)
            self._boy.setValue(boy_mm)

    def adet_ata(self, sira: int, adet: int) -> None:
        self._sepet[sira].adet = adet
        self._satirlari_kur()

    def yerlesim(self) -> baski.Sayfa | None:
        """Where everything goes on the chosen paper; None when the tray is empty or it does not fit."""
        if not self._sepet:
            return None
        try:
            return baski.karisik_yerlesim([baski.Oge(o.genislik_mm, o.yukseklik_mm, o.adet) for o in self._sepet], self.kagit())
        except ValueError:
            return None

    def sayfa_goruntusu(self, dpi: int) -> np.ndarray | None:
        sayfa = self.yerlesim()
        return None if sayfa is None else goruntu.sayfa_ciz([o.fotolar[dpi] for o in self._sepet], sayfa, dpi)

    def bosalt(self) -> None:
        self._sepet.clear()
        self._satirlari_kur()

    def kaldir(self, sira: int) -> None:
        del self._sepet[sira]
        self._satirlari_kur()

    # --- building ---

    def _kagit_degisti(self):
        # The two fields always show the paper in use: the chosen standard size (read only), or the user's own.
        kod = self._kagit.currentData()
        if self._en.isEnabled():
            self._ozel_kagit = (self._en.value(), self._boy.value())  # leaving "custom": keep what was typed
        en, boy = self._ozel_kagit if kod == "ozel" else baski.KAGITLAR[kod]
        for kutu, deger in ((self._en, en), (self._boy, boy)):
            kutu.blockSignals(True)
            kutu.setValue(deger)
            kutu.blockSignals(False)
            kutu.setEnabled(kod == "ozel")
        self._yenile()

    def _pro_reddedildi(self, ozellik: Ozellik) -> None:
        """The engine refused a Pro job (Katman 3: the licence ended a moment ago, or the Pro decision does not
        match the certificate). No error box: this window closes, the tray stays as it is, and the main window
        shows the note of the locked feature."""
        if self.pro_reddi is None:
            self.pro_reddi = ozellik
            QTimer.singleShot(0, self.reject)

    def _ekle_tiklandi(self):
        if self._acik_fotografi_ekle is not None:
            try:
                self._acik_fotografi_ekle()
            except GoruntuHatasi as hata:
                if hata.kod != "pro":
                    raise
                self._pro_reddedildi(Ozellik.OZEL_OLCU)  # the open photo uses one of the user's own sizes
                return
            self._satirlari_kur()

    def _satirlari_kur(self):
        while self._satirlar.count():
            oge = self._satirlar.takeAt(0)
            if oge.widget():
                oge.widget().hide()
                oge.widget().deleteLater()
        if not self._sepet:
            bos = QLabel(D("sayfa.bos"))
            bos.setWordWrap(True)
            self._satirlar.addWidget(bos)
        for sira, oge in enumerate(self._sepet):
            satir = QWidget()
            s = QHBoxLayout(satir)
            s.setContentsMargins(0, 0, 0, 0)
            s.setSpacing(BOSLUK_8)
            ad = QLabel(D("sayfa.oge", sira=QLocale().toString(sira + 1), ad=oge.ad))
            ad.setWordWrap(True)
            adet = QSpinBox()
            adet.setRange(1, max(1, baski.sigan_adet(oge.genislik_mm, oge.yukseklik_mm, self.kagit())))
            adet.setValue(min(oge.adet, adet.maximum()))
            oge.adet = adet.value()
            adet.setAccessibleName(D("sayfa.adet.ad", ad=oge.ad))
            adet.valueChanged.connect(lambda deger, o=oge: self._adet_degisti(o, deger))
            kaldir = QPushButton(D("sayfa.kaldir"))
            kaldir.setAccessibleName(D("sayfa.kaldir.ad", ad=oge.ad))
            kaldir.clicked.connect(lambda _=False, i=sira: self.kaldir(i))
            s.addWidget(ad, 1)
            s.addWidget(adet)
            s.addWidget(kaldir)
            self._satirlar.addWidget(satir)
            satir.show()
        self._yenile()

    def _adet_degisti(self, oge: SepetOgesi, deger: int):
        oge.adet = deger
        self._yenile()

    def _yenile(self):
        sayfa = self.yerlesim()
        yerel = QLocale()
        self._ekle.setEnabled(self._acik_fotografi_ekle is not None)
        self._bosalt.setEnabled(bool(self._sepet))
        self._jpg.setEnabled(sayfa is not None)
        self._pdf.setEnabled(sayfa is not None and acik_mi(Ozellik.PDF_CIKTI))
        if sayfa is None:
            self._onizleme.clear()
            self._durum.setText(D("sayfa.durum.sigmiyor") if self._sepet else "")
            return
        self._durum.setText(D("sayfa.durum.sigiyor", adet=yerel.toString(len(sayfa.kutular)),
                              en=yerel.toString(sayfa.genislik_mm, "g", 5), boy=yerel.toString(sayfa.yukseklik_mm, "g", 5)))
        try:
            goruntusu = self.sayfa_goruntusu(_ONIZLEME_DPI)
        except GoruntuHatasi as hata:
            if hata.kod != "pro":
                raise
            self._onizleme.clear()
            self._jpg.setEnabled(False)
            self._pdf.setEnabled(False)
            self._pro_reddedildi(Ozellik.SAYFA_YERLESIMI)
            return
        oran = self.devicePixelRatioF()
        kenar = round(_ONIZLEME_KENARI * oran)
        resim = pixmap_yap(goruntusu).scaled(kenar, kenar, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
        boyaci = QPainter(resim)  # the edge of the paper: white paper on a light window would have none
        boyaci.setPen(QColor(etkin_belirtecler().metin_soluk))
        boyaci.drawRect(resim.rect().adjusted(0, 0, -1, -1))
        boyaci.end()
        resim.setDevicePixelRatio(oran)
        self._onizleme.setPixmap(resim)

    # --- saving ---

    def _onay(self) -> bool:
        """The same rule as for a single photo, person by person: what is wrong with a photo is asked at every save,
        a source's condition alone once for each entry (an entry added later is a new photo: asked again)."""
        yerel = QLocale()
        bolumler = [D("sayfa.uyari.kisi", sira=yerel.toString(sira + 1), ad=oge.ad) + "\n"
                    + "\n".join(f"• {u}" for u in oge.uyarilar[self.dpi()])
                    for sira, oge in enumerate(self._sepet) if oge.uyarilar[self.dpi()]]
        fotograf_uyarisi = bool(bolumler)
        sartli = [oge for oge in self._sepet if oge.sart]
        if not fotograf_uyarisi and all(oge.sart_onayli for oge in sartli):
            return True
        bolumler += [D("sayfa.uyari.sart", ad=oge.ad) + "\n" + "\n".join(oge.sart)
                     for oge in {oge.olcu: oge for oge in sartli}.values()]  # each source once, however many people
        kutu = QMessageBox(QMessageBox.Icon.Warning, D("uygulama.ad"), D("kaydet.uyari.giris"), parent=self)
        kutu.setInformativeText("\n\n".join(bolumler))
        kaydet = kutu.addButton(D("kaydet.uyari.kaydet"), QMessageBox.ButtonRole.AcceptRole)
        geri = kutu.addButton(D("kaydet.uyari.geri"), QMessageBox.ButtonRole.RejectRole)
        kutu.setDefaultButton(geri)
        kutu.setEscapeButton(geri)
        kutu.exec()
        if kutu.clickedButton() is not kaydet:
            return False
        for oge in sartli:
            oge.sart_onayli = True
        return True

    def _hedef_sor(self, uzanti: str) -> Path | None:
        yol, _ = QFileDialog.getSaveFileName(self, D("kaydet.baslik.yerlesim"), f"passcrop-sayfa.{uzanti}",
                                             D(f"kaydet.filtre.{uzanti}"))
        return Path(yol) if yol else None

    def jpg_yaz(self, hedef: Path) -> None:
        self._ozgun_degil(hedef)
        goruntu.jpg_yaz(self.sayfa_goruntusu(self.dpi()), hedef, self.dpi())

    def pdf_yaz(self, hedef: Path) -> None:
        self._ozgun_degil(hedef)
        goruntu.pdf_yaz([o.fotolar[self.dpi()] for o in self._sepet], self.yerlesim(), hedef, self.dpi())

    def _ozgun_degil(self, hedef: Path) -> None:
        if any(goruntu.ayni_dosya(hedef, oge.kaynak) for oge in self._sepet):
            raise GoruntuHatasi("ozgun_dosya")  # never over a photo the user opened

    def _kaydet(self, uzanti: str, yaz) -> None:
        if self.yerlesim() is None or not self._onay():
            return
        hedef = self._hedef_sor(uzanti)
        if hedef is None:
            return
        try:
            yaz(hedef)
        except GoruntuHatasi as hata:
            _log.info("sayfa kaydedilemedi: %s", hata.kod)
            if hata.kod == "pro":
                self._pro_reddedildi(Ozellik.PDF_CIKTI if uzanti == "pdf" else Ozellik.SAYFA_YERLESIMI)
            else:
                QMessageBox.warning(self, D("uygulama.ad"), D(f"goruntu.hata.{hata.kod}"))
            return
        _log.info("sayfa kaydedildi: %s, %d kutu, dpi=%d", uzanti, len(self.yerlesim().kutular), self.dpi())

    def jpg_kaydet(self):
        self._kaydet("jpg", self.jpg_yaz)

    def pdf_kaydet(self):
        if acik_mi(Ozellik.PDF_CIKTI):
            self._kaydet("pdf", self.pdf_yaz)
