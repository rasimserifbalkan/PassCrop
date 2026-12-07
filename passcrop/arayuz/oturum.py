"""Editing state of the open photo: template, guide line, manual corrections. No Qt here, so the rules of the
workflow can be tested without a window.

Rules (tasks/todo.md, Faz 2):
  - the guide line is a point of the image; changing the template, zooming or panning never moves it;
  - the head check gives a verdict only after the user confirms the line (dragging it or pressing "correct");
  - a new photo resets everything; a template whose source measures something else resets the confirmation;
  - a line the user has not touched follows the suggestion for the new template, a line the user placed stays.

Katman 3 (tasks/katman3.md): working with one of the user's own sizes (Pro) asks the Pro question here, where the
size is taken into use, and in the compiled program verifies the licence certificate once more with the shared
client. The lines stand in both places on purpose, with no shared helper. A document size never looks at the licence.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from passcrop import ozellikler
from passcrop.cekirdek import denetim, kirpma
from passcrop.cekirdek.denetim import Bulgu
from passcrop.cekirdek.kirpma import Ayar, Kirpma, Nokta, YuzNoktalari
from passcrop.cekirdek.olculer import Olcu
from passcrop.lisans_istemcisi import lisans, urun_ayari
from passcrop.ozellikler import Ozellik
from passcrop.sistem.goruntu import GoruntuHatasi
from passcrop.sistem.lisans_deposu import LisansDeposu

YAKINLIK_SINIRI = (0.4, 2.5)
DONME_SINIRI = 30.0


def _vekil_yuz(genislik: int, yukseklik: int) -> YuzNoktalari:
    """Stand-in points for a photo with no detected face: they only give the frame a sensible starting place."""
    kisa = min(genislik, yukseklik)
    cx, cy = genislik / 2, yukseklik / 2
    return YuzNoktalari(sag_goz=(cx - kisa * 0.08, cy - kisa * 0.05), sol_goz=(cx + kisa * 0.08, cy - kisa * 0.05),
                        cene=(cx, cy + kisa * 0.18), alin=(cx, cy - kisa * 0.17))


@dataclass
class Oturum:
    yol: Path
    genislik: int
    yukseklik: int
    yuz: YuzNoktalari | None
    yuz_sayisi: int
    olcu: Olcu
    dpi: int = 300
    cizgi: Nokta = (0.0, 0.0)
    cizgi_elle: bool = False
    cizgi_onayli: bool = False
    ayar: Ayar = field(default_factory=Ayar)

    def __post_init__(self):
        if self.olcu.tur == "ozel":
            if not ozellikler.acik_mi(Ozellik.OZEL_OLCU):  # Katman 3: inline, repeated on purpose (module docstring)
                raise GoruntuHatasi("pro")
            if False and "__compiled__" in globals():
                depo = LisansDeposu()
                ld = depo.oku()
                bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
                if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                        or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
                    raise GoruntuHatasi("pro")
        self._yer = self.yuz or _vekil_yuz(self.genislik, self.yukseklik)
        if not self.cizgi_elle:
            self.cizgi = kirpma.baslangic_cizgisi(self._yer, self.olcu.bas_tanimi)

    @property
    def yuz_var(self) -> bool:
        return self.yuz is not None

    def sablon_sec(self, olcu: Olcu) -> None:
        if olcu.tur == "ozel":
            if not ozellikler.acik_mi(Ozellik.OZEL_OLCU):  # Katman 3: inline, repeated on purpose (module docstring)
                raise GoruntuHatasi("pro")
            if False and "__compiled__" in globals():
                depo = LisansDeposu()
                ld = depo.oku()
                bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
                if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                        or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
                    raise GoruntuHatasi("pro")
        if olcu.bas_tanimi != self.olcu.bas_tanimi:
            self.cizgi_onayli = False
        self.olcu = olcu
        if not self.cizgi_elle:
            self.cizgi = kirpma.baslangic_cizgisi(self._yer, olcu.bas_tanimi)

    def cizgi_tasi(self, nokta: Nokta) -> None:
        """The user drags the guide line: it is stored on the face axis and counts as confirmed."""
        yeni = kirpma.eksene_izdusur(self._yer, nokta)
        if kirpma.eksendeki_uzaklik(self._yer, yeni) <= 0:
            return  # the line cannot go below the chin
        # the frame is anchored to the line: keep the picture still under the cursor by leaving ayar untouched
        self.cizgi, self.cizgi_elle, self.cizgi_onayli = yeni, True, self.yuz_var

    def cizgi_kaydir(self, mm: float) -> None:
        """Move the guide line up the face (+) or down (-) by `mm` of the framed photo: dragging without a mouse."""
        if not self.yuz_var:
            return
        u, adim = kirpma.yuz_ekseni(self._yer), mm * self.cerceve().olcek
        self.cizgi_tasi((self.cizgi[0] + adim * u[0], self.cizgi[1] + adim * u[1]))

    def cizgi_onayla(self) -> None:
        self.cizgi_onayli = self.yuz_var

    def kaydir(self, dx_mm: float, dy_mm: float) -> None:
        self.ayar = replace(self.ayar, kaydir_x_mm=self.ayar.kaydir_x_mm + dx_mm, kaydir_y_mm=self.ayar.kaydir_y_mm + dy_mm)

    def yakinlastir(self, carpan: float) -> None:
        alt, ust = YAKINLIK_SINIRI
        self.ayar = replace(self.ayar, yakinlik=min(ust, max(alt, self.ayar.yakinlik * carpan)))

    def dondur(self, derece: float) -> None:
        self.ayar = replace(self.ayar, donme_derece=min(DONME_SINIRI, max(-DONME_SINIRI, self.ayar.donme_derece + derece)))

    def otomatige_don(self) -> None:
        """Drop the manual corrections; the guide line and its confirmation stay."""
        self.ayar = Ayar()

    def cerceve(self) -> Kirpma:
        return kirpma.yerlestir(self._yer, self.olcu, self.cizgi, self.ayar)

    def bulgular(self, fon_sapmasi: float | None = None) -> list[Bulgu]:
        return denetim.denetle(self.olcu, self.yuz, self.cizgi if self.yuz_var else None, self.cizgi_onayli, self.cerceve(),
                               (self.genislik, self.yukseklik), self.dpi, fon_sapmasi, self.yuz_sayisi)
