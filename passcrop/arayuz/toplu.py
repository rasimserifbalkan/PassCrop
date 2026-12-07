"""Batch work (Pro): several photos in one session, the same size for all.

Every photo in the queue keeps its own guide line and corrections; only the open one holds its pixels. Saving all of
them prepares each photo off the interface thread (read, detect, frame, render, checklist) and keeps the encoded
results in memory; then the window asks about the ones that need a look, by number, before anything is written.
Nothing is written to a temporary place, and no existing file is replaced.

Katman 3 (tasks/katman3.md): preparing a photo of the queue asks the Pro question itself and, in the compiled
program, verifies the licence certificate once more with the shared client; the lines are repeated here on purpose,
with no shared helper. A refusal stops the whole job: no photo is listed as "could not be prepared", and the window
shows the note of the locked feature instead.
"""
from __future__ import annotations

import logging
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from passcrop import ozellikler
from passcrop.arayuz.denetim_paneli import UYARI_DURUMLARI
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_16
from passcrop.arayuz.isci import yuz_noktalari
from passcrop.arayuz.oturum import Oturum
from passcrop.cekirdek.denetim import Bulgu
from passcrop.cekirdek.olculer import Olcu
from passcrop.ceviri import D
from passcrop.gunluk import iz_ozeti
from passcrop.lisans_istemcisi import lisans, urun_ayari
from passcrop.ozellikler import Ozellik
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import GoruntuHatasi
from passcrop.sistem.lisans_deposu import LisansDeposu

_log = logging.getLogger(__name__)


@dataclass
class KuyrukOgesi:
    yol: Path
    durum: dict | None = None  # the user's work on this photo so far (see durum_al); None: not looked at yet


@dataclass
class Hazir:
    """One photo of the queue, ready to be written, or the reason it is not."""

    yol: Path
    jpeg: bytes = b""                      # what "save photo" would write for it
    bulgular: list[Bulgu] = field(default_factory=list)
    onaysiz: bool = False                  # the guide line was not confirmed: the head was not judged
    sorun: str = ""                        # problem code (goruntu.hata.<kod>) when the photo could not be prepared


def durum_al(oturum: Oturum) -> dict:
    return {"cizgi": oturum.cizgi, "cizgi_elle": oturum.cizgi_elle, "cizgi_onayli": oturum.cizgi_onayli,
            "ayar": oturum.ayar, "bas_tanimi": oturum.olcu.bas_tanimi}


def durum_uygula(oturum: Oturum, durum: dict | None) -> None:
    """Put the user's earlier work back on a photo that was opened again. A line confirmed for a size that measures
    something else is kept where it is but must be confirmed again, as when the size is changed on an open photo."""
    if not durum:
        return
    oturum.ayar = durum["ayar"]
    if durum["cizgi_elle"]:
        oturum.cizgi, oturum.cizgi_elle = durum["cizgi"], True
    oturum.cizgi_onayli = bool(durum["cizgi_onayli"]) and durum["bas_tanimi"] == oturum.olcu.bas_tanimi and oturum.yuz_var


def hazirla(oge: KuyrukOgesi, olcu: Olcu, dpi: int, algilayici) -> Hazir:
    """Everything the window does for one photo, without the window: the same frame, pixels and findings."""
    if not ozellikler.acik_mi(Ozellik.TOPLU_ISLEM):  # Katman 3: inline, repeated on purpose (module docstring)
        raise GoruntuHatasi("pro")
    if False and "__compiled__" in globals():
        depo = LisansDeposu()
        ld = depo.oku()
        bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
        if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
            raise GoruntuHatasi("pro")
    bgr = goruntu.oku(oge.yol)
    bulunan = algilayici.algila(bgr)
    oturum = Oturum(yol=oge.yol, genislik=bgr.shape[1], yukseklik=bgr.shape[0], yuz=yuz_noktalari(bulunan),
                    yuz_sayisi=bulunan.yuz_sayisi if bulunan else 0, olcu=olcu, dpi=dpi)
    durum_uygula(oturum, oge.durum)
    cerceve = oturum.cerceve()
    kucuk, olcek = goruntu.kucult(bgr, goruntu.EKRAN_KOPYASI)
    fon = goruntu.fon_sapmasi(goruntu.denetim_onizlemesi(kucuk, olcek, cerceve))
    return Hazir(oge.yol, goruntu.jpg_kodla(goruntu.fotograf(bgr, cerceve, dpi), dpi), oturum.bulgular(fon),
                 onaysiz=oturum.yuz_var and olcu.bas_mm is not None and not oturum.cizgi_onayli)


class HazirlamaIsi(QThread):
    ilerleme = Signal(int, int)  # photos done, photos in all
    bitti = Signal(object)       # list[Hazir]; what was prepared before a cancel, if the user cancelled

    def __init__(self, kuyruk: list[KuyrukOgesi], olcu: Olcu, dpi: int, algilayici_al, ust=None):
        super().__init__(ust)
        self._kuyruk, self._dpi, self._algilayici_al = list(kuyruk), dpi, algilayici_al
        self.olcu = olcu  # the size the photos are prepared for: the questions and file names afterwards use it too
        self._iptal = threading.Event()
        self.pro_reddi = False  # the engine found no licence proof (Katman 3): the job stopped at that photo
        self.is_parcacigi = 0  # id of the thread that did the work (a test checks it is not the interface thread)

    def iptal(self) -> None:
        self._iptal.set()

    @property
    def iptal_edildi(self) -> bool:
        return self._iptal.is_set()

    def run(self):
        self.is_parcacigi = threading.get_ident()
        hazirlar = []
        for sira, oge in enumerate(self._kuyruk):
            if self._iptal.is_set():
                break
            try:
                hazirlar.append(hazirla(oge, self.olcu, self._dpi, self._algilayici_al()))
            except GoruntuHatasi as hata:
                if hata.kod == "pro":  # not a bad photo: the whole job stops and the window shows the Pro note
                    self.pro_reddi = True
                    break
                hazirlar.append(Hazir(oge.yol, sorun=hata.kod))
            except Exception:  # noqa: BLE001 - one bad photo must not lose the others: type and frames go to the log
                tur, _, iz = sys.exc_info()
                _log.error("toplu hazirlama: %s", iz_ozeti(tur, iz))
                hazirlar.append(Hazir(oge.yol, sorun="beklenmeyen"))
            self.ilerleme.emit(sira + 1, len(self._kuyruk))
        _log.info("toplu hazirlama: %d / %d fotograf", len(hazirlar), len(self._kuyruk))
        self.bitti.emit(hazirlar)


def cikti_adi(yol: Path, olcu_kodu: str) -> str:
    """Name (without extension) of the file written for a photo of the queue: the photo's own name with a suffix."""
    return f"{yol.stem}-passcrop-{olcu_kodu}"


class YazmaIsi(QThread):
    bitti = Signal(int, int)  # files written, files that could not be written

    def __init__(self, isler: list[tuple[bytes, str]], klasor: Path, ust=None):
        super().__init__(ust)
        self._isler, self._klasor = isler, klasor
        self.pro_reddi = False  # the engine found no licence proof (Katman 3): writing stopped there

    def run(self):
        yazilan = 0
        for veri, ad in self._isler:
            try:
                goruntu.yeni_dosyaya_yaz(veri, self._klasor, ad)
                yazilan += 1
            except GoruntuHatasi as hata:
                if hata.kod == "pro":
                    self.pro_reddi = True
                    break
                _log.warning("toplu yazma: %s", hata.kod)
        _log.info("toplu yazma: %d / %d dosya", yazilan, len(self._isler))
        self.bitti.emit(yazilan, len(self._isler) - yazilan)


def ozet(hazirlar: list[Hazir]) -> dict[str, list[int]]:
    """Which photos (by their place in the queue) can be written as they are, which need a look, which could not be
    prepared, and which were not judged for head height because their guide line is not confirmed."""
    sonuc = {"temiz": [], "uyarili": [], "acilamayan": [], "onaysiz": []}
    for sira, h in enumerate(hazirlar):
        if h.sorun:
            sonuc["acilamayan"].append(sira)
            continue
        uyarili = any(b.kod != "kullanim" and b.durum in UYARI_DURUMLARI for b in h.bulgular)
        sonuc["uyarili" if uyarili else "temiz"].append(sira)
        if h.onaysiz:
            sonuc["onaysiz"].append(sira)
    return sonuc


class IlerlemePenceresi(QDialog):
    """How far the preparation is, with a way out: Cancel, Esc and closing the window all reject it, and the main
    window asks the worker to stop. Shown with open(), so the interface keeps running underneath."""

    def __init__(self, toplam: int, ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("uygulama.ad"))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        duzen.addWidget(QLabel(D("toplu.hazirlaniyor")))
        self._cubuk = QProgressBar()
        self._cubuk.setMinimumWidth(320)
        self._cubuk.setRange(0, toplam)
        self._cubuk.setValue(0)
        self._cubuk.setAccessibleName(D("toplu.hazirlaniyor"))
        duzen.addWidget(self._cubuk)
        dugmeler = QHBoxLayout()
        dugmeler.addStretch()
        iptal = QPushButton(D("toplu.iptal"))
        iptal.clicked.connect(self.reject)
        dugmeler.addWidget(iptal)
        duzen.addLayout(dugmeler)

    def ilerle(self, yapilan: int, _toplam: int) -> None:
        self._cubuk.setValue(yapilan)


class OzetPenceresi(QDialog):
    """What needs a look before the queue is written, photo by photo, in a list that scrolls however long the queue
    is. Every saving button says how many photos it writes; going back is the default and what Esc does."""

    def __init__(self, giris: str, bolumler: list[str], secenekler: list[tuple[str, list[int]]], ust=None):
        super().__init__(ust)
        self.setWindowTitle(D("uygulama.ad"))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.secilen: list[int] = []  # places in the queue of the photos to write; empty: go back

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        self._giris = QLabel(giris)
        self._giris.setWordWrap(True)
        duzen.addWidget(self._giris)
        self._liste = QPlainTextEdit("\n\n".join(bolumler))
        self._liste.setReadOnly(True)
        self._liste.setMinimumSize(480, 240)  # room for a few photos with their findings before it scrolls
        self._liste.setAccessibleName(giris)
        duzen.addWidget(self._liste, 1)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        dugmeler.addStretch()
        self._dugmeler = []
        for metin, siralar in secenekler:
            dugme = QPushButton(metin)
            dugme.setAutoDefault(False)
            dugme.clicked.connect(lambda _=False, s=siralar: self._sec(s))
            self._dugmeler.append(dugme)
        geri = QPushButton(D("kaydet.uyari.geri"))
        geri.setDefault(True)
        geri.clicked.connect(self.reject)
        self._dugmeler.append(geri)
        for dugme in self._dugmeler:
            dugmeler.addWidget(dugme)
        duzen.addLayout(dugmeler)
        geri.setFocus()

    def _sec(self, siralar: list[int]) -> None:
        self.secilen = list(siralar)
        self.accept()
