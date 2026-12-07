import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from passcrop import SURUM
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_24, PUNTO_BASLIK
from passcrop.arayuz.yardim_penceresi import f1_bagla
from passcrop.baglantilar import DESTEK_EPOSTA, gizlilik_url, lisanslar_url
from passcrop.ceviri import D


def _link(etiket, url):
    lbl = QLabel(f'<a href="{url}">{etiket}</a>')
    lbl.setOpenExternalLinks(True)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


class HakkindaPenceresi(QDialog):
    def __init__(self, ust=None):
        super().__init__(ust)
        self._f1 = f1_bagla(self, "gizlilik")
        self.setWindowTitle(D("hakkinda.baslik"))
        self.setMinimumWidth(400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        duzen = QVBoxLayout(self)
        duzen.setSpacing(BOSLUK_8)
        duzen.setContentsMargins(BOSLUK_24, BOSLUK_24, BOSLUK_24, BOSLUK_24)

        ad = QLabel(D("uygulama.ad"))
        yaztipi = ad.font()
        yaztipi.setPointSize(PUNTO_BASLIK)
        yaztipi.setBold(True)
        ad.setFont(yaztipi)
        ad.setAlignment(Qt.AlignmentFlag.AlignCenter)
        duzen.addWidget(ad)

        surum = QLabel(D("hakkinda.surum", surum=SURUM))
        surum.setAlignment(Qt.AlignmentFlag.AlignCenter)
        duzen.addWidget(surum)

        duzen.addSpacing(BOSLUK_8)

        aciklama = QLabel(D("hakkinda.aciklama"))
        aciklama.setAlignment(Qt.AlignmentFlag.AlignCenter)
        aciklama.setWordWrap(True)
        duzen.addWidget(aciklama)
        # one sentence, the same as the architecture (5.16.8): what leaves this computer, and when
        veri = QLabel(D("hakkinda.veri"))
        veri.setAlignment(Qt.AlignmentFlag.AlignCenter)
        veri.setWordWrap(True)
        duzen.addWidget(veri)

        duzen.addSpacing(BOSLUK_8)

        telif = QLabel(D("hakkinda.telif", yil=datetime.date.today().year))
        telif.setAlignment(Qt.AlignmentFlag.AlignCenter)
        duzen.addWidget(telif)

        duzen.addWidget(_link(D("hakkinda.web"), "https://gelkansoft.com"))
        duzen.addWidget(_link(DESTEK_EPOSTA, f"mailto:{DESTEK_EPOSTA}"))
        duzen.addWidget(_link(D("hakkinda.gizlilik"), gizlilik_url()))
        duzen.addWidget(_link(D("hakkinda.lisanslar"), lisanslar_url()))

        duzen.addStretch()

        dugme_duzen = QHBoxLayout()
        dugme_duzen.addStretch()
        log_ac = QPushButton(D("hakkinda.log_klasoru"))
        log_ac.clicked.connect(self._log_klasoru_ac)
        dugme_duzen.addWidget(log_ac)
        kapat = QPushButton(D("hakkinda.kapat"))
        kapat.setDefault(True)
        kapat.clicked.connect(self.accept)
        dugme_duzen.addWidget(kapat)
        dugme_duzen.addStretch()
        duzen.addLayout(dugme_duzen)

        self.adjustSize()
        self.setFixedSize(max(self.sizeHint().width(), 400), self.sizeHint().height())

    def _log_klasoru_ac(self):
        from passcrop.arayuz.ana_pencere import log_klasoru_ac

        log_klasoru_ac()
