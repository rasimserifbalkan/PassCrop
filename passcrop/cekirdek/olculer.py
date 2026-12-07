"""Photo templates. The data lives in olculer.json; every document template names its official source, the date it
was checked and the source's own words. A template whose source could not be read is not in the file."""
from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path

DOSYA = Path(__file__).with_name("olculer.json")

TURLER = ("belge", "genel")  # what olculer.json may hold; a size the user types in ("ozel") is never in the file
# what the source measures: the guide line and the head check follow it
BAS_TANIMLARI = ("tepe_sac_haric", "tepe", "sac_bitimi_cene")
OZEL_KENAR_MM = (10.0, 200.0)  # side of a size the user defines
OZEL_AD_UZUNLUGU = 40
BAS_HUKUMLERI = ("kural", "bilgi")
KULLANIM_DURUMLARI = ("uyari", "bilgi")
_KURAL_ALANLARI = ("bas_mm", "bas_hukum", "bas_tanimi", "bas_kaynak_sozu", "kullanim_notu", "kullanim_durumu",
                   "kullanim_tarama", "kullanim_kaynak_url", "kaynak_url", "kontrol_tarihi", "kaynak_alinti", "ek_kaynak_url",
                   "ek_kaynak_alinti")


@dataclass(frozen=True)
class Olcu:
    kod: str
    tur: str
    genislik_mm: float
    yukseklik_mm: float
    bas_mm: tuple[float, float] | None = None
    bas_hukum: str | None = None
    bas_tanimi: str | None = None
    bas_kaynak_sozu: str = ""
    kullanim_notu: tuple[str, ...] = ()
    kullanim_durumu: str | None = None
    kullanim_tarama: str = ""
    kullanim_kaynak_url: tuple[str, ...] = ()  # pages other than kaynak_url that usage conditions were quoted from
    kaynak_url: str = ""
    kontrol_tarihi: str = ""
    kaynak_alinti: str = ""
    ek_kaynak_url: str = ""
    ek_kaynak_alinti: str = ""
    ad: str = ""  # only for a size the user defined: the name they gave it (the others are named in the language files)

    @property
    def ad_anahtari(self) -> str:
        return f"sablon.{self.kod}.ad"

    @property
    def bas_hedef_mm(self) -> float | None:
        """Middle of the head range: automatic placement aims here so an estimate that is a little off stays
        inside the range."""
        return None if self.bas_mm is None else (self.bas_mm[0] + self.bas_mm[1]) / 2


def _tarih_mi(deger) -> bool:
    try:
        datetime.date.fromisoformat(deger)
    except (TypeError, ValueError):
        return False
    return True


def hatalar(kayit: dict) -> list[str]:
    """Why a template record is not acceptable; empty when it is."""
    h = []
    kod = kayit.get("kod")
    if not isinstance(kod, str) or not re.fullmatch(r"[a-z0-9_]+", kod):
        return [f"kod gecersiz: {kod!r}"]
    tur = kayit.get("tur")
    if tur not in TURLER:
        h.append("tur 'belge' ya da 'genel' olmali")
    for alan in ("genislik_mm", "yukseklik_mm"):
        if not isinstance(kayit.get(alan), (int, float)) or kayit[alan] <= 0:
            h.append(f"{alan} pozitif sayi olmali")
    if tur == "genel":
        # a general size makes no claim: it may not carry any rule or source field
        h += [f"genel olcude {alan} bulunamaz" for alan in _KURAL_ALANLARI if alan in kayit]
        return [f"{kod}: {x}" for x in h]

    if not str(kayit.get("kaynak_url", "")).startswith("https://"):
        h.append("kaynak_url zorunlu (https)")
    if not _tarih_mi(kayit.get("kontrol_tarihi")):
        h.append("kontrol_tarihi zorunlu (YYYY-AA-GG)")
    if not str(kayit.get("kaynak_alinti", "")).strip():
        h.append("kaynak_alinti zorunlu")
    if not _tarih_mi(kayit.get("kullanim_tarama")):
        h.append("kullanim_tarama zorunlu: kisit taramasinin tarihi")
    notlar = kayit.get("kullanim_notu")
    if not isinstance(notlar, list) or not all(isinstance(n, str) and n.strip() for n in notlar):
        h.append("kullanim_notu liste olmali (kisit bulunmadiysa bos liste)")
    elif notlar and kayit.get("kullanim_durumu") not in KULLANIM_DURUMLARI:
        h.append("kullanim_notu doluysa kullanim_durumu 'uyari' ya da 'bilgi' olmali")
    elif not notlar and kayit.get("kullanim_durumu") is not None:
        h.append("kullanim_notu bossa kullanim_durumu bos olmali")
    if "kullanim_kaynak_url" in kayit:
        adresler = kayit["kullanim_kaynak_url"]
        gecerli = (isinstance(adresler, list) and adresler and len(set(map(str, adresler))) == len(adresler)
                   and all(isinstance(a, str) and re.fullmatch(r"https://[^/\s]+\.[^/\s]+(/\S*)?", a) for a in adresler))
        if not gecerli:
            h.append("kullanim_kaynak_url https adreslerinin listesi olmali (bos ve tekrarli adres olmaz)")
        elif not notlar:
            h.append("kullanim_kaynak_url yalniz kullanim_notu doluyken verilir")
    if ("ek_kaynak_url" in kayit) != ("ek_kaynak_alinti" in kayit):
        h.append("ek_kaynak_url ve ek_kaynak_alinti birlikte verilir")

    bas = kayit.get("bas_mm")
    if bas is None:
        h += [f"bas_mm yokken {alan} verilemez" for alan in ("bas_hukum", "bas_tanimi", "bas_kaynak_sozu") if kayit.get(alan)]
    else:
        gecerli = (isinstance(bas, list) and len(bas) == 2 and all(isinstance(v, (int, float)) for v in bas)
                   and 0 < bas[0] < bas[1])
        if not gecerli:
            h.append("bas_mm [alt, ust] olmali, alt < ust")
        elif isinstance(kayit.get("yukseklik_mm"), (int, float)) and bas[1] >= kayit["yukseklik_mm"]:
            h.append("bas_mm fotograf yuksekliginden kucuk olmali")
        if kayit.get("bas_hukum") not in BAS_HUKUMLERI:
            h.append("bas_hukum 'kural' ya da 'bilgi' olmali")
        if kayit.get("bas_tanimi") not in BAS_TANIMLARI:
            h.append("bas_tanimi kaynagin olctugu seyi soylemeli")
        if not str(kayit.get("bas_kaynak_sozu", "")).strip():
            h.append("bas_kaynak_sozu zorunlu: kaynagin kendi sozu")
    return [f"{kod}: {x}" for x in h]


def _sayi_mi(deger) -> bool:
    return isinstance(deger, (int, float)) and not isinstance(deger, bool)


def ozel_olcu(kod: str, kayit: dict) -> Olcu:
    """A size the user typed in (Pro). It has no official source: no rule, no source field, and the interface says so.
    A head range is optional; with one the head is judged "in range / out of range" like any other size.

    Raises ValueError naming the field that is wrong ("ad", "boyut", "bas", "tanim"); the interface has the sentence."""
    if not re.fullmatch(r"ozel_\d+", kod):
        raise ValueError("kod")
    ad = kayit.get("ad")
    if not isinstance(ad, str) or not ad.strip() or len(ad.strip()) > OZEL_AD_UZUNLUGU:
        raise ValueError("ad")
    en, boy = kayit.get("genislik_mm"), kayit.get("yukseklik_mm")
    alt, ust = OZEL_KENAR_MM
    if not (_sayi_mi(en) and _sayi_mi(boy) and alt <= en <= ust and alt <= boy <= ust):
        raise ValueError("boyut")
    bas = kayit.get("bas_mm")
    if bas is None:
        return Olcu(kod, "ozel", float(en), float(boy), ad=ad.strip())
    if not (isinstance(bas, (list, tuple)) and len(bas) == 2 and all(_sayi_mi(v) for v in bas) and 0 < bas[0] < bas[1] < boy):
        raise ValueError("bas")
    if kayit.get("bas_tanimi") not in BAS_TANIMLARI:
        raise ValueError("tanim")
    return Olcu(kod, "ozel", float(en), float(boy), (float(bas[0]), float(bas[1])), "kural", kayit["bas_tanimi"], ad=ad.strip())


def ozel_kayit(olcu: Olcu) -> dict:
    """What is stored for a user-defined size: enough to build it again with `ozel_olcu`."""
    kayit = {"kod": olcu.kod, "ad": olcu.ad, "genislik_mm": olcu.genislik_mm, "yukseklik_mm": olcu.yukseklik_mm}
    if olcu.bas_mm is not None:
        kayit |= {"bas_mm": list(olcu.bas_mm), "bas_tanimi": olcu.bas_tanimi}
    return kayit


def yukle(dosya: Path = DOSYA) -> tuple[Olcu, ...]:
    kayitlar = json.loads(dosya.read_text(encoding="utf-8"))
    sorunlar = [s for k in kayitlar for s in hatalar(k)]
    kodlar = [k.get("kod") for k in kayitlar]
    sorunlar += [f"{kod}: kod tekrar ediyor" for kod in sorted({k for k in kodlar if kodlar.count(k) > 1})]
    if sorunlar:
        raise ValueError("; ".join(sorunlar))
    olculer = []
    for k in kayitlar:
        alanlar = dict(k)
        if alanlar.get("bas_mm") is not None:
            alanlar["bas_mm"] = tuple(alanlar["bas_mm"])
        alanlar["kullanim_notu"] = tuple(alanlar.get("kullanim_notu") or ())
        alanlar["kullanim_kaynak_url"] = tuple(alanlar.get("kullanim_kaynak_url") or ())
        olculer.append(Olcu(**alanlar))
    return tuple(olculer)
