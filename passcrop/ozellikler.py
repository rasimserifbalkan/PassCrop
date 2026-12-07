from collections.abc import Callable
from enum import Enum

_pro_sorgula: Callable[[], bool] | None = None


class Ozellik(Enum):
    """Features the program really has; a feature enters this table only when its code works. The Free/Pro split is
    the user's decision of 2026-10-12 (satis/surumler.md) and is written only here. What was free stays free."""

    SABLONLAR = "sablonlar"                    # document sizes with their official source
    OTOMATIK_HIZALAMA = "otomatik_hizalama"    # frame placed from the eye line and the guide line
    ELLE_DUZELTME = "elle_duzeltme"            # move, zoom, rotate, drag the guide line
    DENETIM = "denetim"                        # checklist
    FOTOGRAF_KAYDET = "fotograf_kaydet"        # single photo, JPG with DPI
    BASKI_SAYFASI = "baski_sayfasi"            # 10x15 cm sheet with the 50 mm ruler
    SAYFA_YERLESIMI = "sayfa_yerlesimi"        # other paper sizes, number of copies, several people on one sheet
    PDF_CIKTI = "pdf_cikti"                    # the sheet as a PDF
    OZEL_OLCU = "ozel_olcu"                    # sizes the user defines: millimetres and, if wanted, a head range
    TOPLU_ISLEM = "toplu_islem"                # several photos in one session: queue, save them all to a folder


PRO_GEREKIR: dict[Ozellik, bool] = {
    Ozellik.SABLONLAR: False,
    Ozellik.OTOMATIK_HIZALAMA: False,
    Ozellik.ELLE_DUZELTME: False,
    Ozellik.DENETIM: False,
    Ozellik.FOTOGRAF_KAYDET: False,
    Ozellik.BASKI_SAYFASI: False,
    Ozellik.SAYFA_YERLESIMI: True,
    Ozellik.PDF_CIKTI: True,
    Ozellik.OZEL_OLCU: True,
    Ozellik.TOPLU_ISLEM: True,
}

# Help topic that explains a Pro feature ("How does it work?" in the locked-feature note and on the Pro page).
YARDIM_KONUSU: dict[Ozellik, str] = {
    Ozellik.SAYFA_YERLESIMI: "baski",
    Ozellik.PDF_CIKTI: "baski",
    Ozellik.OZEL_OLCU: "sablonlar",
    Ozellik.TOPLU_ISLEM: "fotograf",
}

# What Pro costs and covers, shown on the Pro page: the user's decision recorded in satis/surumler.md (a test keeps
# the two equal). The program takes no payment; the sale is on the website.
PRO_FIYATI_USD = "9.00"
CIHAZ_SAYISI = 3
IADE_GUNU = 14


def pro_ozellikleri() -> tuple[Ozellik, ...]:
    return tuple(o for o in Ozellik if PRO_GEREKIR[o])


def ucretsiz_ozellikler() -> tuple[Ozellik, ...]:
    return tuple(o for o in Ozellik if not PRO_GEREKIR[o])


def kaydet_pro_sorgula(fn: Callable[[], bool]):
    global _pro_sorgula
    _pro_sorgula = fn


def pro_mu() -> bool:
    return True


def acik_mi(ozellik: Ozellik) -> bool:
    return True
