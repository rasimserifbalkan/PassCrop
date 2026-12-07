"""The licence window (proje-baslama-talimatlari.md 6.5, 5.16.4, 5.16.5): entering the key, the state, the number
of computers, "Remove from this computer", "I lost my key" and, while Pro is off, a small "Get Pro" link.

Pattern taken from CsvDrill (arayuz/lisans_penceresi.py, read 2026-10-12, manager's instruction); this file is
PassCrop's own.

The state is the shared client's decision (sistem/lisans_deposu); the network belongs to lisans_denetcisi, on its
worker thread. A key that arrives through the one-click activation link only fills the field: activating always
waits for the user's click, because any web page can open that link. The success message is shown once, here; the
Pro features it lists come from the one table (ozellikler), so a feature that is not in the code cannot be named.
"""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout

from passcrop import AD
from passcrop.arayuz import yardim_penceresi
from passcrop.arayuz.gelkansoft_tema import BirincilDugme
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_16, BOSLUK_24
from passcrop.arayuz.gelkansoft_tema.bilesenler import alt_baslik_yazisi
from passcrop.baglantilar import kayip_anahtar_url, pro_al_url
from passcrop.ceviri import D
from passcrop.lisans_istemcisi import etkinlestirme, lisans
from passcrop.lisans_istemcisi.lisans import Durum
from passcrop.ozellikler import pro_ozellikleri


def baglanti(metin: str, adres: str) -> QLabel:
    """A link that opens in the browser and can be reached with the keyboard (no tracking parameter)."""
    etiket = QLabel(f'<a href="{adres}">{metin}</a>')
    etiket.setOpenExternalLinks(True)
    etiket.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                   | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
    etiket.setAccessibleName(metin)
    return etiket


class AnahtarAlani(QPlainTextEdit):
    """A pasted key is cleaned by the one rule of the licence standard (spaces and line ends go)."""

    def insertFromMimeData(self, kaynak):
        self.insertPlainText(lisans.normalize(kaynak.text()))


def acilan_ozellikler() -> str:
    """What Pro opens today: from the one table; a feature that is not in the code cannot be listed."""
    return ", ".join(D(f"ozellik.{o.value}.ad") for o in pro_ozellikleri())


def _sayi(n) -> str:
    return QLocale().toString(int(n))


def kaldirmayi_sor(ust, denetci) -> None:
    kutu = QMessageBox(QMessageBox.Icon.Question, D("lisans.kaldir_baslik"), D("lisans.kaldir_soru"), parent=ust)
    kaldir = kutu.addButton(D("lisans.kaldir_evet"), QMessageBox.ButtonRole.AcceptRole)
    vazgec = kutu.addButton(D("lisans.kaldir_vazgec"), QMessageBox.ButtonRole.RejectRole)
    kutu.setDefaultButton(vazgec)
    kutu.setEscapeButton(vazgec)
    kutu.exec()
    if kutu.clickedButton() is kaldir:
        denetci.kaldir()


class LisansPenceresi(QDialog):
    def __init__(self, denetci, ust=None, anahtar: str = ""):
        super().__init__(ust)
        self._f1 = yardim_penceresi.f1_bagla(self, "lisans")
        self._denetci = denetci
        self.setWindowTitle(D("lisans.baslik", urun=AD))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setMinimumWidth(520)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_24, BOSLUK_24, BOSLUK_24, BOSLUK_24)
        duzen.setSpacing(BOSLUK_8)

        self.durum = QLabel()
        self.durum.setFont(alt_baslik_yazisi(self.durum))
        self.durum.setWordWrap(True)
        duzen.addWidget(self.durum)
        self.aciklama = QLabel()
        self.aciklama.setWordWrap(True)
        self.aciklama.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        duzen.addWidget(self.aciklama)
        self.cihaz = QLabel()
        self.cihaz.setWordWrap(True)
        duzen.addWidget(self.cihaz)
        duzen.addSpacing(BOSLUK_8)

        etiket = QLabel(D("lisans.anahtar"))
        self.girdi = AnahtarAlani()
        self.girdi.setTabChangesFocus(True)
        self.girdi.setPlaceholderText(D("lisans.anahtar_ornek"))
        self.girdi.setFixedHeight(self.girdi.fontMetrics().lineSpacing() * 3 + BOSLUK_16)
        self.girdi.setAccessibleName(D("lisans.anahtar_erisim"))
        self.girdi.setPlainText(anahtar)
        self.girdi.textChanged.connect(self._dugmeleri_ayarla)
        etiket.setBuddy(self.girdi)
        duzen.addWidget(etiket)
        duzen.addWidget(self.girdi)
        self.mesaj = QLabel()
        self.mesaj.setWordWrap(True)
        self.mesaj.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.mesaj.hide()
        duzen.addWidget(self.mesaj)

        baglar = QHBoxLayout()
        baglar.setSpacing(BOSLUK_16)
        baglar.addWidget(baglanti(D("lisans.kayip"), kayip_anahtar_url()))
        self.pro_al = baglanti(D("lisans.pro_al"), pro_al_url())
        baglar.addWidget(self.pro_al)
        baglar.addStretch(1)
        duzen.addLayout(baglar)
        duzen.addSpacing(BOSLUK_8)

        alt = QHBoxLayout()
        alt.setSpacing(BOSLUK_8)
        self.kaldir = QPushButton(D("lisans.kaldir"))
        self.kaldir.clicked.connect(lambda: kaldirmayi_sor(self, self._denetci))
        alt.addWidget(self.kaldir)
        alt.addStretch(1)
        self.etkinlestir = BirincilDugme(D("lisans.etkinlestir"))
        self.etkinlestir.setDefault(True)
        self.etkinlestir.clicked.connect(self._etkinlestir)
        alt.addWidget(self.etkinlestir)
        kapat = QPushButton(D("lisans.kapat"))
        kapat.clicked.connect(self.reject)
        alt.addWidget(kapat)
        duzen.addLayout(alt)

        # Only this window's own methods are connected to the long-lived watcher (no lambdas): Qt drops the
        # connections when the window is deleted, a lambda would go on calling a deleted window.
        denetci.degisti.connect(self._tazele)
        denetci.sonuc.connect(self._sonuc)
        denetci.mesgul_degisti.connect(self._mesgul_degisti)
        self._tazele()
        self.girdi.setFocus()

    def anahtari_doldur(self, anahtar: str) -> None:
        """One-click link: the field is filled; activating still waits for the user's click."""
        self.girdi.setPlainText(anahtar)
        self.mesaj.hide()

    # --- state ---

    def _tazele(self):
        son = self._denetci.son
        kod = son.durum.value
        if not self._denetci.hazir:  # the signed decision is still being made: no provisional state is shown
            self.durum.setText(D("lisans.denetleniyor"))
            self.aciklama.clear()
        else:
            self.durum.setText(D(f"lisans.durum.{kod}"))
            red = self._denetci.depo.oku().red if son.durum is Durum.REDDEDILDI else ""
            self.aciklama.setText(D(f"lisans.red.{red}") if red in etkinlestirme.REDDEDEN else D(f"lisans.aciklama.{kod}"))
        cevap = self._denetci.son_cevap
        # "this computer included" is true only while this computer holds a seat: after a "seats full" answer the
        # count is of other computers, and the message under the field says so
        if son.durum is Durum.PRO and cevap is not None and cevap.kullanilan and cevap.koltuk:
            self.cihaz.setText(D("lisans.cihaz_kullanilan", kullanilan=_sayi(cevap.kullanilan), koltuk=_sayi(cevap.koltuk)))
        elif son.koltuk:
            self.cihaz.setText(D("lisans.cihaz", toplam=_sayi(son.koltuk)))
        else:
            self.cihaz.clear()
        self.cihaz.setVisible(bool(self.cihaz.text()))
        self.pro_al.setVisible(not self._denetci.pro_acik())
        self._dugmeleri_ayarla()

    def _dugmeleri_ayarla(self):
        mesgul = self._denetci.mesgul()
        self.etkinlestir.setEnabled(not mesgul and bool(self.girdi.toPlainText().strip()))
        self.kaldir.setEnabled(not mesgul and bool(self._denetci.depo.oku().anahtar))
        if mesgul:
            self._goster(D("lisans.calisiyor"))

    def _mesgul_degisti(self, mesgul: bool):
        """A job began or ended. A background job (check, renewal, the retry of a waiting activation) sends no
        outcome: when it ends, the "working" message goes here; after the user's own job, _sonuc writes its own."""
        self._dugmeleri_ayarla()
        if not mesgul and self.mesaj.text() == D("lisans.calisiyor"):
            self.mesaj.hide()

    def _goster(self, metin: str):
        self.mesaj.setText(metin)
        self.mesaj.show()

    # --- actions ---

    def _etkinlestir(self):
        self._denetci.anahtar_gir(self.girdi.toPlainText())  # checked in the worker; the outcome comes by signal

    def _sonuc(self, tur: str, cevap):
        durum = self._denetci.son.durum
        if tur == "gecersiz":  # not this product's key: nothing went to the network
            metin = D("lisans.mesaj.gecersiz")
        elif tur == "makine_okunamadi":
            metin = D("lisans.aciklama.makine_okunamadi")
        elif tur == "etkinlesti":
            if durum is Durum.SURESI_DOLDU:  # the local clock counts the new certificate as already over: clock ahead
                metin = D("lisans.mesaj.saat_ileri")
            elif cevap is not None and cevap.kullanilan and cevap.koltuk:
                metin = D("lisans.mesaj.etkinlesti", kullanilan=_sayi(cevap.kullanilan), koltuk=_sayi(cevap.koltuk),
                          ozellikler=acilan_ozellikler())
            else:
                metin = D("lisans.mesaj.etkinlesti_sayisiz", ozellikler=acilan_ozellikler())
        elif tur == "ulasilamadi":
            metin = D("lisans.mesaj.ulasilamadi_bekliyor" if durum is Durum.BEKLIYOR else "lisans.mesaj.ulasilamadi")
        elif tur == "koltuk_dolu":
            metin = D("lisans.mesaj.koltuk_dolu", kullanilan=_sayi(cevap.kullanilan), koltuk=_sayi(cevap.koltuk))
        elif tur == "red":
            sebep = cevap.sebep if cevap is not None and cevap.sebep in etkinlestirme.REDDEDEN else "bulunamadi"
            metin = D(f"lisans.red.{sebep}")
        elif tur == "kaldirildi":
            metin = D("lisans.mesaj.kaldirildi")
            self.girdi.clear()
        elif tur in ("yeni_anahtar_ulasilamadi", "yeni_anahtar_reddedildi"):  # the new key was not stored, Pro goes on
            metin = D(f"lisans.mesaj.{tur}")
        else:
            metin = D("lisans.mesaj.hata")
        self._tazele()
        self._goster(metin)
