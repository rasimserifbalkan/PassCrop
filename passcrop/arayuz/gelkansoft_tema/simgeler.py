# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
"""Tek renkli Fluent UI simgeleri (proje-baslama-talimatlari.md 5.15.4).

Kaynak dosyalar simgeler/ altinda (kullanilan kucuk alt kume, tum set degil; lisans:
simgeler/LICENSE-fluentui.txt, kaynak listesi simgeler/KAYNAK.md). Her SVG'nin gorunur yolu
fill="#212121" ile boyali gelir (Fluent UI System Icons kaynak bicimi); simge() bu degeri
etkin temanin metin rengiyle degistirip tek renkli bir QIcon uretir. Coklu renkli simge yok.
"""
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .tema import etkin_belirtecler

SIMGELER_KLASORU = Path(__file__).resolve().parent / "simgeler"
_KAYNAK_FILL = "#212121"


def simge(ad: str, boyut: int = 20, dolu: bool = False) -> QIcon:
    """<ad> (ornek: "settings", "checkmark_circle") icin tek renkli bir QIcon dondurur.

    ad: simgeler/ic_fluent_<ad>_20_<regular|filled>.svg dosya adinin gövde kismi.
    boyut: uretilecek QIcon piksel boyutu (kaynak SVG vektor oldugu icin serbestce olceklenir).
    dolu: True ise "filled" (secili/etkin durum), aksi halde "regular" varyant aranir.

    Dosya paket icinde yoksa -- ya da beklenmeyen bicimdeyse -- acik bir istisna firlatilir;
    sessizce bos bir simge dondurulmez (yanlislikla eksik simgeyi fark etmeden yayinlamamak icin).
    """
    stil = "filled" if dolu else "regular"
    dosya = SIMGELER_KLASORU / f"ic_fluent_{ad}_20_{stil}.svg"
    if not dosya.exists():
        mevcutlar = ", ".join(sorted(p.name for p in SIMGELER_KLASORU.glob("*.svg")))
        raise FileNotFoundError(
            f"Simge bulunamadi: {dosya}\n"
            f"Once dosyayi bu paketin simgeler/ klasorune ekleyin (kaynak: Microsoft Fluent UI "
            f"System Icons, bkz. simgeler/KAYNAK.md).\nPakette mevcut simgeler: {mevcutlar or '(yok)'}"
        )

    svg_metni = dosya.read_text(encoding="utf-8")
    if _KAYNAK_FILL not in svg_metni:
        raise ValueError(
            f"Simge beklenmeyen bicimde, fill={_KAYNAK_FILL!r} bulunamadi: {dosya}"
        )
    renk = etkin_belirtecler().metin
    boyali_svg = svg_metni.replace(_KAYNAK_FILL, renk)

    olusturucu = QSvgRenderer(QByteArray(boyali_svg.encode("utf-8")))
    if not olusturucu.isValid():
        raise ValueError(f"Simge SVG'si Qt tarafindan gecersiz sayildi: {dosya}")

    pixmap = QPixmap(QSize(boyut, boyut))
    pixmap.fill(Qt.GlobalColor.transparent)
    ressam = QPainter(pixmap)
    try:
        olusturucu.render(ressam)
    finally:
        ressam.end()
    return QIcon(pixmap)
