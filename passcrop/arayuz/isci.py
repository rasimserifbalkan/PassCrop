"""Opening a photo off the interface thread: decoding and face detection run in a worker thread, the window is
told by signal. One job at a time; the detector (model loading takes a moment) is created on first use and kept."""
from __future__ import annotations

import logging
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal

from passcrop.cekirdek.kirpma import YuzNoktalari
from passcrop.gunluk import iz_ozeti
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import GoruntuHatasi

_log = logging.getLogger(__name__)


def yuz_noktalari(bulunan) -> YuzNoktalari | None:
    """The four points the crop geometry needs, from what the detector found (None: no face)."""
    if bulunan is None:
        return None
    sag, sol = bulunan.gozler
    return YuzNoktalari(tuple(map(float, sag)), tuple(map(float, sol)), tuple(map(float, bulunan.cene)),
                        tuple(map(float, bulunan.alin)))


@dataclass(frozen=True)
class AcmaSonucu:
    yol: Path
    bgr: np.ndarray
    yuz: YuzNoktalari | None
    yuz_sayisi: int
    is_parcacigi: int  # id of the thread that did the work (a test checks it is not the interface thread)


class AcmaIsi(QThread):
    bitti = Signal(object)  # AcmaSonucu
    sorun = Signal(str)     # problem code: language key goruntu.hata.<kod>

    def __init__(self, yol: Path, algilayici_al, ust=None):
        super().__init__(ust)
        self._yol = Path(yol)
        self._algilayici_al = algilayici_al

    def run(self):
        try:
            bgr = goruntu.oku(self._yol)
            bulunan = self._algilayici_al().algila(bgr)
        except GoruntuHatasi as hata:
            _log.info("fotograf acilamadi: %s", hata.kod)
            self.sorun.emit(hata.kod)
            return
        except Exception:  # noqa: BLE001 - a worker must never die silently: type and frames go to the log
            tur, _, iz = sys.exc_info()
            _log.error("acma isi: %s", iz_ozeti(tur, iz))
            self.sorun.emit("beklenmeyen")
            return
        _log.info("fotograf acildi: %dx%d, yuz=%d", bgr.shape[1], bgr.shape[0], bulunan.yuz_sayisi if bulunan else 0)
        self.bitti.emit(AcmaSonucu(self._yol, bgr, yuz_noktalari(bulunan), bulunan.yuz_sayisi if bulunan else 0,
                                   threading.get_ident()))
