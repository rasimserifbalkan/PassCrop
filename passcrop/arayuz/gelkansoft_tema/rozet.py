# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
"""Ortak Pro rozeti (proje-baslama-talimatlari.md 5.15.4): "her urunde ayni -- kucuk yuvarlak
etiket, vurgu acik zemin ustunde dolgu vurgusu renginde 'Pro' (kucuk yazi: >= 4,5:1)". Renkler etkin_belirtecler()'den gelir,
sabit yazilmaz; tema degisince (tema_degisti_sinyali) yeniden boyanir. Stil sayfasi (QSS) burada
kullaniliyor cunku ozel bir bilesen -- uzun omurlu genel widget'lara QSS yazilmaz (5.15.1).
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from .belirtecler import YARICAP_PANEL
from .tema import etkin_belirtecler, tema_degisti_sinyali


class ProRozeti(QLabel):
    """Kucuk "Pro" etiketi. Kullanim: `ProRozeti(ebeveyn)` -- metni sabittir, degistirilmez."""

    def __init__(self, ebeveyn: QWidget | None = None):
        super().__init__("Pro", ebeveyn)
        self.setObjectName("GelkansoftProRozeti")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._boya()
        tema_degisti_sinyali().connect(self._boya)

    def _boya(self) -> None:
        b = etkin_belirtecler()
        self.setStyleSheet(
            f"QLabel#GelkansoftProRozeti {{"
            f" color: {b.vurgu_dolgu};"
            f" background-color: {b.vurgu_acik};"
            f" border-radius: {YARICAP_PANEL}px;"
            f" padding: 1px 8px;"
            f" font-weight: 600;"
            f" }}"
        )
