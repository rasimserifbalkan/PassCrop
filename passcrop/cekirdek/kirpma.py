"""Crop geometry: from face points and a template to an oriented frame in the image. Numbers only.

The face axis is the line through the midpoint of the eyes, at a right angle to the eye line: the frame stands on it,
so the eyes come out level and the face centred. (An axis from the chin to the eyes was measured and dropped: the chin
point slides sideways when the head is slightly turned and tilted the eye line by more than 1 degree in 166 of 300
images, deney/d8_sonuc.md.) The head is measured up that axis from the level of the chin to the guide line, which is
its height on the print. The model gives the top of the forehead, not the top of the head, and the estimate of the crown did
not pass its accuracy gate (deney/d6_tepe_sonuc.md): the guide line starts as a suggestion and the user sets it.
The line is kept as a point in image coordinates, so cropping, zooming or changing the template does not move it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from passcrop.cekirdek.olculer import Olcu

Nokta = tuple[float, float]

# crown ~ chin + 1.355 x (forehead point - chin) along the face axis; measured in deney/d6_tepe_sonuc.md
# (median error 2.5 %, p95 4.9 % of the head height): a starting suggestion only
TEPE_KATSAYISI = 1.355
# hairline (or the edge of a head cover) ~ chin + 1.124 x (forehead point - chin): the median of 15 real photos read
# to about 0.5 mm, deney/d13_sac_bitimi.md (leaving one out: median miss 1.1 mm, largest 5.5 mm; with 1.0, the
# forehead point itself, 3.1 mm). A starting suggestion only, like the crown.
SAC_BITIMI_KATSAYISI = 1.124
# composition defaults, not official rules: share of the free height left above the head, and the head size used
# for a general (rule-less) size
UST_BOSLUK_PAYI = 0.4
GENEL_BAS_ORANI = 0.75


@dataclass(frozen=True)
class YuzNoktalari:
    sag_goz: Nokta  # the eye on the left of the image
    sol_goz: Nokta
    cene: Nokta
    alin: Nokta


@dataclass(frozen=True)
class Ayar:
    """Manual corrections on top of the automatic placement, in frame units."""

    kaydir_x_mm: float = 0.0  # frame moves right over the photo
    kaydir_y_mm: float = 0.0  # frame moves down
    yakinlik: float = 1.0     # > 1: the head gets larger
    donme_derece: float = 0.0  # frame turns clockwise


@dataclass(frozen=True)
class Kirpma:
    """Oriented frame in image pixels. Frame coordinates are mm from its top-left corner, y down."""

    merkez: Nokta
    olcek: float   # image pixels per mm
    yukari: Nokta  # unit vector: the frame's "up" in image coordinates
    genislik_mm: float
    yukseklik_mm: float

    @property
    def saga(self) -> Nokta:
        return (-self.yukari[1], self.yukari[0])

    @property
    def genislik_px(self) -> float:
        return self.genislik_mm * self.olcek

    @property
    def yukseklik_px(self) -> float:
        return self.yukseklik_mm * self.olcek

    def cerceveye(self, nokta: Nokta) -> Nokta:
        q = _cikar(nokta, self.merkez)
        return (self.genislik_mm / 2 + _ic(q, self.saga) / self.olcek,
                self.yukseklik_mm / 2 - _ic(q, self.yukari) / self.olcek)

    def goruntuye(self, x_mm: float, y_mm: float) -> Nokta:
        dx = (x_mm - self.genislik_mm / 2) * self.olcek
        dy = (y_mm - self.yukseklik_mm / 2) * self.olcek
        return (self.merkez[0] + dx * self.saga[0] - dy * self.yukari[0],
                self.merkez[1] + dx * self.saga[1] - dy * self.yukari[1])

    def koseler(self) -> tuple[Nokta, Nokta, Nokta, Nokta]:
        """Top left, top right, bottom right, bottom left in image coordinates."""
        w, h = self.genislik_mm, self.yukseklik_mm
        return (self.goruntuye(0, 0), self.goruntuye(w, 0), self.goruntuye(w, h), self.goruntuye(0, h))

    def goruntu_icinde(self, genislik: int, yukseklik: int) -> bool:
        return all(-0.5 <= x <= genislik + 0.5 and -0.5 <= y <= yukseklik + 0.5 for x, y in self.koseler())


def _cikar(a: Nokta, b: Nokta) -> Nokta:
    return (a[0] - b[0], a[1] - b[1])


def _ic(a: Nokta, b: Nokta) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _dondur(v: Nokta, aci: float) -> Nokta:
    # image coordinates have y down: a positive angle turns clockwise on screen
    c, s = math.cos(aci), math.sin(aci)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def _goz_ortasi(yuz: YuzNoktalari) -> Nokta:
    return ((yuz.sag_goz[0] + yuz.sol_goz[0]) / 2, (yuz.sag_goz[1] + yuz.sol_goz[1]) / 2)


def yuz_ekseni(yuz: YuzNoktalari) -> Nokta:
    """Unit vector up the face: at a right angle to the eye line, on the side away from the chin."""
    e = _cikar(yuz.sol_goz, yuz.sag_goz)
    boy = math.hypot(*e)
    if boy == 0:
        raise ValueError("gozler ayni noktada")
    u = (e[1] / boy, -e[0] / boy)
    if _ic(_cikar(_goz_ortasi(yuz), yuz.cene), u) < 0:  # the photo is upside down
        u = (-u[0], -u[1])
    return u


def eksendeki_uzaklik(yuz: YuzNoktalari, nokta: Nokta) -> float:
    """Height of a point above the level of the chin, measured up the face axis, in image pixels."""
    return _ic(_cikar(nokta, yuz.cene), yuz_ekseni(yuz))


def _eksen_noktasi(yuz: YuzNoktalari, t: float) -> Nokta:
    """The point of the face axis at height `t` above the level of the chin."""
    u, orta = yuz_ekseni(yuz), _goz_ortasi(yuz)
    k = t - _ic(_cikar(orta, yuz.cene), u)
    return (orta[0] + k * u[0], orta[1] + k * u[1])


def eksene_izdusur(yuz: YuzNoktalari, nokta: Nokta) -> Nokta:
    """The point of the face axis level with `nokta`: where a dragged guide line is stored."""
    return _eksen_noktasi(yuz, eksendeki_uzaklik(yuz, nokta))


def baslangic_cizgisi(yuz: YuzNoktalari, bas_tanimi: str | None) -> Nokta:
    """Suggested guide line: the hairline for templates that measure to it, the estimated crown otherwise."""
    katsayi = SAC_BITIMI_KATSAYISI if bas_tanimi == "sac_bitimi_cene" else TEPE_KATSAYISI
    return _eksen_noktasi(yuz, eksendeki_uzaklik(yuz, yuz.alin) * katsayi)


def bas_hedef_mm(olcu: Olcu) -> float:
    if olcu.bas_hedef_mm is not None:
        return olcu.bas_hedef_mm
    return min(GENEL_BAS_ORANI * olcu.yukseklik_mm, olcu.genislik_mm)


def yerlestir(yuz: YuzNoktalari, olcu: Olcu, cizgi: Nokta, ayar: Ayar = Ayar()) -> Kirpma:
    """Frame that puts the measured head (chin to guide line) at the middle of the template's range, the eye line
    level and the face axis centred, then applies the manual corrections."""
    t_cizgi = eksendeki_uzaklik(yuz, cizgi)
    if t_cizgi <= 0:
        raise ValueError("kilavuz cizgisi cenenin ustunde olmali")
    if ayar.yakinlik <= 0:
        raise ValueError("yakinlik pozitif olmali")
    olcek = t_cizgi / bas_hedef_mm(olcu) / ayar.yakinlik

    # vertical composition uses the top of the head even when the template measures to the hairline: the crown as
    # far above the hairline as the two suggestions are apart (at the suggested line, the crown estimate itself)
    t_tepe = t_cizgi * TEPE_KATSAYISI / SAC_BITIMI_KATSAYISI if olcu.bas_tanimi == "sac_bitimi_cene" else t_cizgi
    yukseklik_px = olcu.yukseklik_mm * olcek
    ust_bosluk = max(UST_BOSLUK_PAYI * (yukseklik_px - t_tepe), 0.0)
    t_merkez = t_tepe + ust_bosluk - yukseklik_px / 2

    yukari = _dondur(yuz_ekseni(yuz), math.radians(ayar.donme_derece))
    saga = (-yukari[1], yukari[0])
    kx, ky = ayar.kaydir_x_mm * olcek, ayar.kaydir_y_mm * olcek
    eksende = _eksen_noktasi(yuz, t_merkez)
    merkez = (eksende[0] + kx * saga[0] - ky * yukari[0], eksende[1] + kx * saga[1] - ky * yukari[1])
    return Kirpma(merkez=merkez, olcek=olcek, yukari=yukari, genislik_mm=olcu.genislik_mm, yukseklik_mm=olcu.yukseklik_mm)


def bas_yuksekligi_mm(yuz: YuzNoktalari, cizgi: Nokta, kirpma: Kirpma) -> float:
    return eksendeki_uzaklik(yuz, cizgi) / kirpma.olcek


def yuz_sapmasi_mm(yuz: YuzNoktalari, kirpma: Kirpma) -> float:
    """How far the face axis (at eye level) sits from the vertical centre line of the frame; + is right."""
    orta = ((yuz.sag_goz[0] + yuz.sol_goz[0]) / 2, (yuz.sag_goz[1] + yuz.sol_goz[1]) / 2)
    return kirpma.cerceveye(orta)[0] - kirpma.genislik_mm / 2


def goz_egimi_derece(yuz: YuzNoktalari, kirpma: Kirpma) -> float:
    """Tilt of the eye line in the frame; 0 is level."""
    e = _cikar(yuz.sol_goz, yuz.sag_goz)
    return math.degrees(math.atan2(-_ic(e, kirpma.yukari), _ic(e, kirpma.saga)))
