"""Adding a size of the user's own (Pro): a name, millimetres and, if wanted, a head range.

Such a size has no official source and the window says so. The head range is the user's own number: the program
judges the head against it like against any other range, without calling it a rule."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from passcrop.arayuz.gelkansoft_tema import BirincilDugme
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_16
from passcrop.arayuz.yardim_penceresi import f1_bagla
from passcrop.cekirdek import olculer
from passcrop.ceviri import D


class OzelOlcuPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self._f1 = f1_bagla(self, "sablonlar")
        self.setWindowTitle(D("ozel.baslik"))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        aciklama = QLabel(D("panel.ozel_notu"))
        aciklama.setWordWrap(True)
        aciklama.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        duzen.addWidget(aciklama)

        form = QFormLayout()
        form.setSpacing(BOSLUK_8)
        self._ad = QLineEdit()
        self._ad.setMaxLength(olculer.OZEL_AD_UZUNLUGU)
        self._ad.setAccessibleName(D("ozel.ad"))
        self._en, self._boy = self._mm(35.0, D("ozel.en")), self._mm(45.0, D("ozel.boy"))
        self._bas_var = QCheckBox(D("ozel.bas_var"))  # not ticked: a range is something the user chooses to give
        self._alt, self._ust = self._mm(32.0, D("ozel.alt"), 1.0), self._mm(36.0, D("ozel.ust"), 1.0)
        self._tanim = QComboBox()
        self._tanim.setAccessibleName(D("ozel.tanim"))
        for tanim in ("tepe", "tepe_sac_haric", "sac_bitimi_cene"):
            self._tanim.addItem(D(f"ozel.tanim.{tanim}"), tanim)
        form.addRow(D("ozel.ad"), self._ad)
        form.addRow(D("ozel.en"), self._en)
        form.addRow(D("ozel.boy"), self._boy)
        form.addRow(self._bas_var)
        form.addRow(D("ozel.alt"), self._alt)
        form.addRow(D("ozel.ust"), self._ust)
        form.addRow(D("ozel.tanim"), self._tanim)
        duzen.addLayout(form)
        self._bas_var.toggled.connect(self._bas_alanlari)
        self._bas_alanlari(False)

        self._sorun = QLabel()
        self._sorun.setWordWrap(True)
        duzen.addWidget(self._sorun)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        dugmeler.addStretch()
        ekle = BirincilDugme(D("ozel.kaydet"))
        ekle.setDefault(True)
        ekle.clicked.connect(self.dene)
        iptal = QPushButton(D("ozel.iptal"))
        iptal.clicked.connect(self.reject)
        dugmeler.addWidget(ekle)
        dugmeler.addWidget(iptal)
        duzen.addLayout(dugmeler)

    @staticmethod
    def _mm(deger: float, ad: str, en_az: float = olculer.OZEL_KENAR_MM[0]) -> QDoubleSpinBox:
        kutu = QDoubleSpinBox()
        kutu.setRange(en_az, olculer.OZEL_KENAR_MM[1])
        kutu.setDecimals(1)
        kutu.setValue(deger)
        kutu.setAccessibleName(ad)
        return kutu

    def _bas_alanlari(self, acik: bool):
        for kutu in (self._alt, self._ust, self._tanim):
            kutu.setEnabled(acik)

    def kayit(self) -> dict:
        kayit = {"ad": self._ad.text(), "genislik_mm": self._en.value(), "yukseklik_mm": self._boy.value()}
        if self._bas_var.isChecked():
            kayit |= {"bas_mm": [self._alt.value(), self._ust.value()], "bas_tanimi": self._tanim.currentData()}
        return kayit

    def dene(self):
        """Accept the window if the size is valid; otherwise say what to correct."""
        try:
            olculer.ozel_olcu("ozel_0", self.kayit())
        except ValueError as hata:
            yerel = QLocale()
            alt, ust = olculer.OZEL_KENAR_MM
            self._sorun.setText(D(f"ozel.sorun.{hata}", uzunluk=yerel.toString(olculer.OZEL_AD_UZUNLUGU),
                                  alt=yerel.toString(alt, "g", 4), ust=yerel.toString(ust, "g", 4)))
            return
        self.accept()
