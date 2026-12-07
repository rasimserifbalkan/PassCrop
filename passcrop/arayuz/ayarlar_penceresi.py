from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from passcrop import ayarlar
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16
from passcrop.arayuz.yardim_penceresi import f1_bagla
from passcrop.ceviri import D, diller

_DIL_ETIKETLERI = {"tr": "Türkçe", "en": "English"}

_RENK_SEMALARI = {"sistem": Qt.ColorScheme.Unknown, "acik": Qt.ColorScheme.Light, "koyu": Qt.ColorScheme.Dark}


def tema_uygula(deger: str):
    """Apply the theme setting; "sistem" follows Windows. The shared theme rebuilds the palette on the change."""
    QApplication.styleHints().setColorScheme(_RENK_SEMALARI.get(deger, Qt.ColorScheme.Unknown))


class AyarlarPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self._f1 = f1_bagla(self, "baslarken")
        self.setWindowTitle(D("ayarlar.baslik"))
        self.setMinimumWidth(400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)

        genel = QGroupBox(D("ayarlar.genel"))
        form = QFormLayout(genel)
        form.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
        form.setSpacing(BOSLUK_8)

        self._dil = QComboBox()
        self._dil.setAccessibleName(D("ayarlar.dil"))
        self._dil.addItem(D("ayarlar.dil.sistem"), "sistem")
        for kod in diller():
            self._dil.addItem(_DIL_ETIKETLERI.get(kod, kod), kod)
        self._dil.setCurrentIndex(max(0, self._dil.findData(ayarlar.al("dil"))))
        form.addRow(D("ayarlar.dil"), self._dil)

        self._tema = QComboBox()
        self._tema.setAccessibleName(D("ayarlar.tema"))
        self._tema.addItem(D("ayarlar.tema.sistem"), "sistem")
        self._tema.addItem(D("ayarlar.tema.acik"), "acik")
        self._tema.addItem(D("ayarlar.tema.koyu"), "koyu")
        self._tema.setCurrentIndex(max(0, self._tema.findData(ayarlar.al("tema"))))
        form.addRow(D("ayarlar.tema"), self._tema)

        duzen.addWidget(genel)
        duzen.addStretch()

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        dugmeler.addStretch()
        tamam = QPushButton(D("ayarlar.tamam"))
        tamam.setDefault(True)
        tamam.clicked.connect(self._kaydet)
        iptal = QPushButton(D("ayarlar.iptal"))
        iptal.clicked.connect(self.reject)
        dugmeler.addWidget(tamam)
        dugmeler.addWidget(iptal)
        duzen.addLayout(dugmeler)

    def showEvent(self, olay):
        super().showEvent(olay)
        self.setFixedSize(max(self.sizeHint().width(), 400), self.sizeHint().height())

    def _kaydet(self):
        eski_dil = ayarlar.al("dil")
        yeni_dil = self._dil.currentData()
        yeni_tema = self._tema.currentData()

        ayarlar.ata("dil", yeni_dil)
        ayarlar.ata("tema", yeni_tema)
        tema_uygula(yeni_tema)
        ayarlar.kaydet()

        if yeni_dil != eski_dil:
            QMessageBox.information(self, D("ayarlar.baslik"), D("ayarlar.yeniden_baslatma"))

        self.accept()
