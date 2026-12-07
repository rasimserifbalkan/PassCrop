"""The product icon from one glyph (proje-baslama-talimatlari.md 5.15.4 / 5.15.5). The frame every Gelkansoft icon
shares (rounded square, gradient) comes from koruma/tema/araclar/simge_uret.py: it is CALLED there, not copied
(pattern: CsvDrill araclar/simge.py, read 2026-10-13).

    python araclar/simge.py --adaylar <folder>   # preview sheets of the candidates, for the choice (manager, 2026-10-13)
    python araclar/simge.py --sec <A|B>          # writes araclar/simge.ico (16/20/24/32/48/256 px; exe and installer
                                                 # icon) and passcrop/arayuz/simge.svg (window icon, About)

The icon is the face of the brand: a candidate is not written into the product until it has been chosen. Glyphs are
one colour (the frame's line colour `{cizgi}`) on a 64-unit canvas and plain enough to read at 16 px.
  A  a portrait photo: an upright sheet with a head and shoulders (the icon the program has carried since Faz 1)
  B  the crop: four corner marks around a head and shoulders ("crop to the size of the document")
"""
import argparse
import importlib.util
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
ORTAK = Path(r"C:\pp\gelkansoft.com\koruma\tema\araclar\simge_uret.py")
ICO = KOK / "araclar" / "simge.ico"
SVG = KOK / "passcrop" / "arayuz" / "simge.svg"

GLIFLER = {
    "A": ('<rect x="19" y="13" width="26" height="36" rx="3" fill="none" stroke="{cizgi}" stroke-width="4" stroke-linejoin="round"/>'
          '<circle cx="32" cy="26" r="5" fill="none" stroke="{cizgi}" stroke-width="4"/>'
          '<path d="M24 43 C24 36 40 36 40 43" fill="none" stroke="{cizgi}" stroke-width="4" stroke-linecap="round"/>'),
    "B": ('<path d="M14 22 V14 H22 M42 14 H50 V22 M50 42 V50 H42 M22 50 H14 V42" fill="none" stroke="{cizgi}" stroke-width="4" '
          'stroke-linecap="round" stroke-linejoin="round"/>'
          '<circle cx="32" cy="25" r="5.5" fill="{cizgi}"/>'
          '<path d="M23 42 C23 34.5 41 34.5 41 42" fill="none" stroke="{cizgi}" stroke-width="4" stroke-linecap="round"/>'),
}
ZEMINLER = {"acik": "#FFFFFF", "koyu": "#1F1F1F"}


def _ortak():
    tanim = importlib.util.spec_from_file_location("simge_uret", ORTAK)
    modul = importlib.util.module_from_spec(tanim)
    tanim.loader.exec_module(modul)
    return modul


def _uygulama():
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.instance() or QGuiApplication([])


def adaylar(klasor: Path) -> list[Path]:
    """One sheet per candidate: 256, 48, 32, 24 and 16 px on a light and on a dark ground, as the icon will be seen
    in the taskbar, the title bar and the Start menu."""
    from PySide6.QtGui import QColor, QImage, QPainter

    _ = _uygulama()
    ortak = _ortak()
    klasor.mkdir(parents=True, exist_ok=True)
    yazilan = []
    boyutlar = (256, 48, 32, 24, 16)
    for ad, glif in GLIFLER.items():
        en = 22 + sum(boyutlar) + 22 * len(boyutlar)  # every size with the same gap, and a margin on both sides
        sayfa = QImage(2 * en, 300, QImage.Format.Format_ARGB32)
        ressam = QPainter(sayfa)
        try:
            for sira, renk in enumerate(ZEMINLER.values()):
                ressam.fillRect(sira * en, 0, en, 300, QColor(renk))
                x = sira * en + 22
                for boyut in boyutlar:
                    resim = QImage.fromData(ortak.png_uret(glif, boyut), "PNG")
                    ressam.drawImage(x, 22 if boyut == 256 else 300 - 22 - boyut, resim)
                    x += boyut + 22
        finally:
            ressam.end()
        hedef = klasor / f"simge-aday-{ad}.png"
        if not sayfa.save(str(hedef), "PNG"):
            raise OSError(f"onizleme yazilamadi: {hedef.name}")
        yazilan.append(hedef)
    return yazilan


def sec(ad: str) -> Path:
    """The chosen candidate becomes the product's icon: the .ico for the exe and the installer, the .svg for the window."""
    _ = _uygulama()
    ortak = _ortak()
    glif = GLIFLER[ad]
    ortak.ico_uret(glif, ICO)
    SVG.write_text(ortak.cerceve_svg(glif), encoding="utf-8", newline="\n")
    return ICO


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--adaylar", type=Path, help="folder for the preview sheets of the candidates")
    a.add_argument("--sec", choices=sorted(GLIFLER), help="write the chosen candidate into the product")
    args = a.parse_args(argv)
    if not args.adaylar and not args.sec:
        a.print_help()
        return 2
    if args.adaylar:
        for yol in adaylar(args.adaylar):
            print(f"yazildi: {yol}")
    if args.sec:
        print(f"yazildi: {sec(args.sec)} ve {SVG.relative_to(KOK)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
