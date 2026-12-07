"""Activation, renewal, "Remove from this computer" and the signed licence decision on a worker thread
(etkinlestirme-protokolu.md 5). One job at a time; windows hear by signal and never wait for the network or for a
signature check.

Pattern taken from CsvDrill (arayuz/lisans_denetcisi.py, read 2026-10-12, manager's instruction); this file is
PassCrop's own.

Why the decision is made in the worker too: the shared client verifies signatures in pure Python, which is too
slow for the interface thread. Where no signature is needed (run from source, no key, empty public keys) the
decision is immediate and final; with a key, Pro stays off, on the safe side, until the first decision arrives
(hazir == False) and the windows say "checking the licence".

Timers: every 15 minutes while a first activation is waiting; at start and every 6 hours once the renewal time (y)
has come or the certificate has ended (b). Run from source (developer mode) no request is ever made.
Log: fixed words, the outcome and the HTTP status; never the key, the machine digest or the certificate.
"""
from __future__ import annotations

import logging
import sys
import threading

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from passcrop.gunluk import iz_ozeti
from passcrop.lisans_istemcisi import etkinlestirme, lisans, urun_ayari
from passcrop.lisans_istemcisi.lisans import Durum
from passcrop.sistem import lisans_deposu
from passcrop.sistem.lisans_deposu import LisansDeposu

_log = logging.getLogger(__name__)

BEKLEYEN_MS = 15 * 60 * 1000
YENILEME_MS = 6 * 60 * 60 * 1000


class _Is(QThread):
    bitti = Signal(object)  # (outcome, server answer or None, lisans.Sonuc or None)

    def __init__(self, gorev, ust=None):
        super().__init__(ust)
        self._gorev = gorev
        self.is_parcacigi = 0  # id of the thread that did the work (a test checks it is not the interface thread)

    def run(self):
        self.is_parcacigi = threading.get_ident()
        try:
            sonuc = self._gorev()
        except Exception:  # noqa: BLE001 - a licence job never takes the program down: type and frames go to the log
            tur, _, iz = sys.exc_info()
            _log.error("lisans isi: %s", iz_ozeti(tur, iz))
            sonuc = ("hata", None, None)
        self.bitti.emit(sonuc)


class LisansDenetcisi(QObject):
    degisti = Signal()             # state, seats or readiness changed: menus, the status label and windows refresh
    sonuc = Signal(str, object)    # outcome of a job the user started, and the server's answer (Cevap or None)
    mesgul_degisti = Signal(bool)

    def __init__(self, depo: LisansDeposu | None = None, adres: str | None = None, ust=None):
        """adres: the licence server. None is the shared client's own address and the only value outside tests:
        no setting and no environment variable changes it."""
        super().__init__(ust)
        self.depo = depo or LisansDeposu()
        self._adres = adres
        self.son = lisans.Sonuc(Durum.UCRETSIZ, 0)  # the last decision
        self.son_cevap = None       # the server's last answer: the seat count shown in the licence window
        self.hazir = False          # has the signed decision been made (False: provisional, Pro off)
        self.son_is_parcacigi = 0
        self._is = None
        self._arka_plan = False
        self._zamanlayici = QTimer(self)
        self._zamanlayici.setSingleShot(True)
        self._zamanlayici.timeout.connect(self._arka_planda_dene)

    def pro_acik(self) -> bool:
        """The one answer ozellikler asks for: the last decision, through the rule kept beside the store."""
        return lisans_deposu.pro_acik(self.son)

    def baslat(self) -> None:
        """The state before the menus are built: final where no signature is needed, otherwise provisional (Pro
        off) with the check running in the worker."""
        sonuc = self.depo.hizli_durum()
        if sonuc is not None:
            self._uygula(sonuc, True)
            QTimer.singleShot(0, self._arka_planda_dene)
        else:
            self._uygula(lisans.Sonuc(Durum.UCRETSIZ, 0), False)
            self.denetle()

    def kapat(self) -> None:
        """The program is leaving: no new attempt; a request on its way ends by the shared client's own timeout."""
        self._zamanlayici.stop()
        if self._is is not None:
            self._is.wait((etkinlestirme.ZAMAN_ASIMI + 5) * 1000)

    def mesgul(self) -> bool:
        return self._is is not None

    def denetle(self) -> None:
        """Judge the licence file again (no network); then a renewal is tried in the background if it is due."""
        self._calistir(lambda: ("denetlendi", None, self.depo.durum()), True)

    def anahtar_gir(self, anahtar: str) -> None:
        """The key is checked offline in the worker: if it is not this product's, "gecersiz" and nothing is sent
        (protocol 5). A failed request never takes a valid certificate away: the same key only sends the request;
        a different key entered while a valid certificate exists is stored only if its request succeeds."""
        makine = self.depo.makine()

        def gorev():
            temiz = lisans.normalize(anahtar)
            if lisans.anahtar_coz(temiz, urun_ayari.URUN) is None:
                return "gecersiz", None, None
            yeni = None
            if temiz != self.depo.oku().anahtar:
                if self.depo.gecerli_belge_var():
                    yeni = temiz
                else:
                    self.depo.anahtar_kaydet(temiz)  # first activation: the key is stored before the request
            if not makine:
                return "makine_okunamadi", None, self.depo.durum()
            return self._istek(temiz, makine, yeni)

        self._calistir(gorev, False)

    def etkinlestir(self, arka_plan: bool = False) -> None:
        anahtar, makine = self.depo.oku().anahtar, self.depo.makine()
        if not anahtar or not makine:
            return
        self._calistir(lambda: self._istek(anahtar, makine, None), arka_plan)

    def kaldir(self) -> None:
        """Tell the server (best effort, also without a network), then remove key and certificate here anyway."""
        anahtar, makine = self.depo.oku().anahtar, self.depo.makine()

        def gorev():
            if anahtar and makine:
                etkinlestirme.birak(anahtar, makine, self._adres)
            self.depo.kaldir()
            return "kaldirildi", None, self.depo.durum()

        self._calistir(gorev, False)

    # --- inside (what runs in the worker: _istek and the gorev functions) ---

    def _istek(self, anahtar, makine, yeni_anahtar):
        cevap = etkinlestirme.etkinlestir(anahtar, makine, self._adres)
        sonuc = self.depo.cevap_isle(cevap, yeni_anahtar)
        # only the outcome and the HTTP status (0 = no connection); never the key, the machine digest, the certificate
        _log.info("lisans cevabi sonuc=%s http=%s", sonuc if sonuc != "red" else "red_" + cevap.sebep, cevap.http_kodu)
        return sonuc, cevap, self.depo.durum()

    def _calistir(self, gorev, arka_plan: bool) -> None:
        if self._is is not None:
            return
        self._zamanlayici.stop()
        self._arka_plan = arka_plan
        self._is = _Is(gorev, self)
        self._is.bitti.connect(self._is_bitti)
        self.mesgul_degisti.emit(True)
        self._is.start()

    def _is_bitti(self, cikti) -> None:
        is_, self._is = self._is, None
        is_.wait()
        is_.deleteLater()
        self.son_is_parcacigi = is_.is_parcacigi
        sonuc, cevap, durum = cikti
        if cevap is not None:
            self.son_cevap = cevap
        if sonuc == "kaldirildi":
            self.son_cevap = None  # the seat count belonged to the licence that was removed
            _log.info("lisans bu bilgisayardan kaldirildi")
        if durum is not None:
            self._uygula(durum, True)
        self.mesgul_degisti.emit(False)
        if not self._arka_plan:
            self.sonuc.emit(sonuc, cevap)
        if sonuc == "denetlendi":
            self._arka_planda_dene()
        else:
            self._planla()

    def _uygula(self, simdi, hazir: bool) -> None:
        onceki, onceki_hazir = self.son, self.hazir
        self.son, self.hazir = simdi, hazir
        if (onceki.durum, onceki.koltuk) != (simdi.durum, simdi.koltuk) or onceki_hazir != hazir:
            if hazir:
                _log.info("lisans durumu=%s", simdi.durum.value)
            self.degisti.emit()

    def _denenmeli(self) -> bool:
        return self.hazir and (self.son.durum in (Durum.BEKLIYOR, Durum.SURESI_DOLDU) or self.son.yenile)

    def _planla(self) -> None:
        self._zamanlayici.stop()
        if self._is is not None or not self.hazir:
            return
        if self.son.durum is Durum.BEKLIYOR:
            self._zamanlayici.start(BEKLEYEN_MS)
        elif self.son.yenile or self.son.durum is Durum.SURESI_DOLDU:
            self._zamanlayici.start(YENILEME_MS)

    def _arka_planda_dene(self) -> None:
        if self._denenmeli():
            self.etkinlestir(arka_plan=True)
        else:
            self._planla()
