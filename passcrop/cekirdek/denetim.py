"""Checklist for a framed photo. Every finding is a warning or a piece of information for the user; nothing here
decides whether an authority accepts the photo.

The head check gives a verdict (in range / out of range) only after the user has confirmed the guide line, and
only for templates whose source states a rule. Texts are language keys; the interface formats the numbers.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from passcrop.cekirdek import kirpma as kirpma_modulu
from passcrop.cekirdek.birim import mm_px
from passcrop.cekirdek.kirpma import Kirpma, Nokta, YuzNoktalari
from passcrop.cekirdek.olculer import Olcu

ARALIKTA, ARALIK_DISI, UYGUN, UYARI, BILGI = "aralikta", "aralik_disi", "uygun", "uyari", "bilgi"

# warning thresholds of this program, not official rules
ORTALAMA_ESIGI = 0.03   # face axis off the centre line by more than this share of the photo width
EGIM_ESIGI_DERECE = 2.0
# Deviation (0-255) of the background strips beside the head: 12 is where a smooth shadow of about 40 brightness
# levels across a strip starts to show (an even ramp deviates by its range / 3.46), well above sensor noise.
# The finding is information, not a warning (manager's decision 2026-10-13): the strip was tuned on the 15 real
# photos of deney/d13_sonuc.md and judged on the same ones. It becomes a warning again only when, on photos not
# used for the tuning, at most 20 % of at least 15 plain light backgrounds and at least 70 % of at least 10
# patterned ones are reported (tasks/todo.md).
FON_ESIGI = 12.0


@dataclass(frozen=True)
class Bulgu:
    kod: str
    durum: str
    anahtar: str
    alanlar: dict = field(default_factory=dict)


def _bas(olcu: Olcu, yuz: YuzNoktalari, cizgi: Nokta, onayli: bool, cerceve: Kirpma) -> Bulgu:
    if olcu.bas_mm is None:
        # a size the user typed in has no rule to speak of: it only has, or lacks, the range they entered
        return Bulgu("bas", BILGI, "denetim.bas.aralik_yok" if olcu.tur == "ozel" else "denetim.bas.kural_yok")
    alanlar = {"olculen": kirpma_modulu.bas_yuksekligi_mm(yuz, cizgi, cerceve), "alt": olcu.bas_mm[0], "ust": olcu.bas_mm[1]}
    if not onayli:
        return Bulgu("bas", BILGI, "denetim.bas.onay_bekliyor", alanlar)
    if olcu.bas_hukum == "bilgi":
        return Bulgu("bas", BILGI, "denetim.bas.bilgi", alanlar)
    icinde = olcu.bas_mm[0] <= alanlar["olculen"] <= olcu.bas_mm[1]
    return Bulgu("bas", ARALIKTA if icinde else ARALIK_DISI, "denetim.bas.aralikta" if icinde else "denetim.bas.aralik_disi", alanlar)


def denetle(olcu: Olcu, yuz: YuzNoktalari | None, cizgi: Nokta | None, cizgi_onayli: bool, cerceve: Kirpma,
            goruntu_boyutu: tuple[int, int], dpi: int, fon_sapmasi: float | None = None, yuz_sayisi: int = 1) -> list[Bulgu]:
    bulgular = []
    if olcu.kullanim_notu:
        # "olcu" lets the interface show its one-sentence summary of a warning instead of the long quotes
        bulgular.append(Bulgu("kullanim", olcu.kullanim_durumu, "denetim.kullanim",
                              {"alinti": " | ".join(olcu.kullanim_notu), "olcu": olcu.kod}))

    if yuz is None or cizgi is None:
        bulgular.append(Bulgu("yuz", UYARI, "denetim.yuz.bulunamadi"))
    else:
        if yuz_sayisi > 1:
            bulgular.append(Bulgu("yuz", UYARI, "denetim.yuz.birden_cok", {"sayi": yuz_sayisi}))
        bulgular.append(_bas(olcu, yuz, cizgi, cizgi_onayli, cerceve))

        sapma = kirpma_modulu.yuz_sapmasi_mm(yuz, cerceve)
        ortali = abs(sapma) <= ORTALAMA_ESIGI * cerceve.genislik_mm
        bulgular.append(Bulgu("ortalama", UYGUN if ortali else UYARI,
                              "denetim.ortalama.uygun" if ortali else "denetim.ortalama.uyari", {"sapma": abs(sapma)}))

        egim = kirpma_modulu.goz_egimi_derece(yuz, cerceve)
        duz = abs(egim) <= EGIM_ESIGI_DERECE
        bulgular.append(Bulgu("egim", UYGUN if duz else UYARI, "denetim.egim.uygun" if duz else "denetim.egim.uyari", {"egim": abs(egim)}))

    gereken = mm_px(olcu.genislik_mm, dpi)
    yeterli = cerceve.genislik_px >= gereken
    bulgular.append(Bulgu("cozunurluk", UYGUN if yeterli else UYARI,
                          "denetim.cozunurluk.uygun" if yeterli else "denetim.cozunurluk.uyari",
                          {"gereken": gereken, "mevcut": int(cerceve.genislik_px), "dpi": dpi}))

    icinde = cerceve.goruntu_icinde(*goruntu_boyutu)
    bulgular.append(Bulgu("kadraj", UYGUN if icinde else UYARI, "denetim.kadraj.uygun" if icinde else "denetim.kadraj.uyari"))

    # outside the photo the frame is filled with repeated edge pixels: they say nothing about the background
    if fon_sapmasi is not None and icinde:
        tekduze = fon_sapmasi <= FON_ESIGI
        bulgular.append(Bulgu("fon", UYGUN if tekduze else BILGI, "denetim.fon.uygun" if tekduze else "denetim.fon.bilgi"))
    return sorted(bulgular, key=_sira)  # stable: inside a group the order above stays


def _sira(bulgu: Bulgu) -> int:
    """What needs a look comes first: in a small window only the top of the list is in view. The source's condition
    goes last; it is long, belongs to the size and not to this photo, and is shown beside the size as well."""
    if bulgu.kod == "kullanim":
        return 3
    if bulgu.durum in (UYARI, ARALIK_DISI):
        return 0
    if bulgu.kod == "bas" or bulgu.durum == BILGI:
        return 1
    return 2
