"""Print sheet layout: as many copies of the photo as fit on the sheet, with a gap to cut along and a scale line
the user can check with a ruler (a sheet printed "fit to page" comes out at the wrong size). Millimetres only."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

SAYFA_10X15 = (150.0, 100.0)
# Paper sizes of the layout feature, in the orientation tried first (the sheet is turned if the photos need it).
KAGITLAR = {"10x15": SAYFA_10X15, "13x18": (180.0, 130.0), "a4": (210.0, 297.0), "letter": (215.9, 279.4)}
OZEL_KAGIT_SINIRI = (50.0, 500.0)  # shortest and longest side accepted for a paper size the user types in
KENAR_MM = 5.0
ARALIK_MM = 2.0
CETVEL_MM = 50.0
CETVEL_SERIDI_MM = 7.0  # height kept free at the bottom of the sheet for the scale line
_PAY = 1e-9             # two sums of the same millimetres must not differ by a rounding


@dataclass(frozen=True)
class Oge:
    """One photo on a sheet: its size and how many copies of it."""

    genislik_mm: float
    yukseklik_mm: float
    adet: int = 1


@dataclass(frozen=True)
class Sayfa:
    genislik_mm: float
    yukseklik_mm: float
    kutular: tuple[tuple[float, float, float, float], ...]  # x, y, width, height of each photo
    cetvel: tuple[float, float, float]                       # x, y of the left end and the length
    icerik: tuple[int, ...] = ()  # which photo each box holds (index); empty: every box holds the same photo


def _izgara(sayfa_w: float, sayfa_h: float, foto_w: float, foto_h: float) -> tuple[int, int]:
    alan_w = sayfa_w - 2 * KENAR_MM
    alan_h = sayfa_h - 2 * KENAR_MM - CETVEL_SERIDI_MM
    sutun = int((alan_w + ARALIK_MM) // (foto_w + ARALIK_MM))
    satir = int((alan_h + ARALIK_MM) // (foto_h + ARALIK_MM))
    return max(sutun, 0), max(satir, 0)


def yerlesim(foto_w_mm: float, foto_h_mm: float, sayfa: tuple[float, float] = SAYFA_10X15) -> Sayfa:
    """Photos are never rotated or scaled; the sheet is turned if that fits more of them."""
    yatay, dikey = (max(sayfa), min(sayfa)), (min(sayfa), max(sayfa))
    secenekler = [(s, _izgara(*s, foto_w_mm, foto_h_mm)) for s in (yatay, dikey)]
    (sayfa_w, sayfa_h), (sutun, satir) = max(secenekler, key=lambda s: s[1][0] * s[1][1])
    if sutun * satir == 0:
        raise ValueError("fotograf bu sayfaya sigmiyor")
    izgara_w = sutun * foto_w_mm + (sutun - 1) * ARALIK_MM
    izgara_h = satir * foto_h_mm + (satir - 1) * ARALIK_MM
    x0 = (sayfa_w - izgara_w) / 2
    y0 = KENAR_MM + (sayfa_h - 2 * KENAR_MM - CETVEL_SERIDI_MM - izgara_h) / 2
    kutular = tuple((x0 + s * (foto_w_mm + ARALIK_MM), y0 + r * (foto_h_mm + ARALIK_MM), foto_w_mm, foto_h_mm)
                    for r in range(satir) for s in range(sutun))
    cetvel = ((sayfa_w - CETVEL_MM) / 2, sayfa_h - KENAR_MM - CETVEL_SERIDI_MM / 2, CETVEL_MM)
    return Sayfa(sayfa_w, sayfa_h, kutular, cetvel)


def sigan_adet(foto_w_mm: float, foto_h_mm: float, sayfa: tuple[float, float]) -> int:
    """How many copies of one size fit on the paper, in its better orientation."""
    return max(s * r for s, r in (_izgara(*yon, foto_w_mm, foto_h_mm) for yon in (sayfa, sayfa[::-1])))


def ozel_kagit(genislik_mm: float, yukseklik_mm: float) -> tuple[float, float]:
    alt, ust = OZEL_KAGIT_SINIRI
    if not (alt <= min(genislik_mm, yukseklik_mm) and max(genislik_mm, yukseklik_mm) <= ust):
        raise ValueError("kagit olcusu sinirlarin disinda")
    return (float(genislik_mm), float(yukseklik_mm))


def _raflar(ogeler: Sequence[Oge], sayfa_w: float, sayfa_h: float):
    """Rows of boxes in the order given, a new row when the next photo does not fit; None if the paper is too small."""
    alan_w = sayfa_w - 2 * KENAR_MM
    alan_h = sayfa_h - 2 * KENAR_MM - CETVEL_SERIDI_MM
    raflar, raf, x = [], [], 0.0
    for sira, oge in enumerate(ogeler):
        for _ in range(oge.adet):
            if oge.genislik_mm > alan_w + _PAY:
                return None
            if raf and x + oge.genislik_mm > alan_w + _PAY:
                raflar.append(raf)
                raf, x = [], 0.0
            raf.append((sira, x, oge.genislik_mm, oge.yukseklik_mm))
            x += oge.genislik_mm + ARALIK_MM
    raflar.append(raf)
    toplam_h = sum(max(k[3] for k in r) for r in raflar) + (len(raflar) - 1) * ARALIK_MM
    return None if toplam_h > alan_h + _PAY else (raflar, alan_h, toplam_h)


def karisik_yerlesim(ogeler: Sequence[Oge], sayfa: tuple[float, float]) -> Sayfa:
    """Several photos, each with its own size and number of copies, on one sheet: rows in the order given, every row
    and the whole block centred. Photos are never rotated or scaled; the paper is turned only if they need it."""
    if not ogeler or any(o.adet < 1 or o.genislik_mm <= 0 or o.yukseklik_mm <= 0 for o in ogeler):
        raise ValueError("yerlestirilecek fotograf yok ya da olcusu gecersiz")
    for sayfa_w, sayfa_h in (sayfa, sayfa[::-1]):
        sonuc = _raflar(ogeler, sayfa_w, sayfa_h)
        if sonuc is not None:
            break
    else:
        raise ValueError("fotograflar bu sayfaya sigmiyor")
    raflar, alan_h, toplam_h = sonuc
    kutular, icerik = [], []
    y = KENAR_MM + (alan_h - toplam_h) / 2
    for raf in raflar:
        raf_w = raf[-1][1] + raf[-1][2]
        x0 = (sayfa_w - raf_w) / 2
        for sira, x, w, h in raf:
            kutular.append((x0 + x, y, w, h))
            icerik.append(sira)
        y += max(k[3] for k in raf) + ARALIK_MM
    cetvel = ((sayfa_w - CETVEL_MM) / 2, sayfa_h - KENAR_MM - CETVEL_SERIDI_MM / 2, CETVEL_MM)
    return Sayfa(sayfa_w, sayfa_h, tuple(kutular), cetvel, tuple(icerik))
