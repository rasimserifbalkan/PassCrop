from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# the shared Gelkansoft icon frame with this product's glyph (made once with koruma/tema/araclar/simge_uret.py);
# drawn with QSvgRenderer, so no Qt icon plugin is needed
SVG = Path(__file__).resolve().parent / "simge.svg"
BOYUTLAR = (16, 20, 24, 32, 48, 256)


def uygulama_simgesi() -> QIcon:
    olusturucu = QSvgRenderer(str(SVG))
    simge = QIcon()
    if not olusturucu.isValid():
        return simge
    for boyut in BOYUTLAR:
        resim = QPixmap(boyut, boyut)
        resim.fill(Qt.GlobalColor.transparent)
        boyaci = QPainter(resim)
        olusturucu.render(boyaci)
        boyaci.end()
        simge.addPixmap(resim)
    return simge
