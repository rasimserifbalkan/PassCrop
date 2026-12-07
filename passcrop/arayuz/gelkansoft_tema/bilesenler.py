# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
# Kaynak: Interlimiter interlimiter/arayuz/bilesenler.py, 2026-09-27 (urunler/Interlimiter-netlimiter/11-ortak-tema-istekleri.md
# istegiyle ortak module tasindi, 2026-09-29). Olcumler S5.15.2'ye gore: kart/panel 8px, kontrol 4px.
"""Ozel bilesenler: Kart, IstatistikKutusu, BirincilDugme (proje-baslama-talimatlari.md 5.15.3).

Bunlar S5.15.1'in QSS istisnasidir ("stil sayfasi yalniz ozel bilesenlerde -- Pro rozeti, kart,
tek birincil dugme"): uzun omurlu genel widget'a (QPushButton, QFrame ... dogrudan) QSS yazilmaz,
ama bu uc sinif ozel bilesen sayilir ve rozet.py ile ayni desende `tema_degisti_sinyali()`'ne
abone olup rengini yeniden okur. Sabit renk yok, hepsi `etkin_belirtecler()`'den gelir.

Kullanim kurali (S5.15.3 "Pencere basina tek birincil dugme"): bir pencerede/diyalogda **en fazla
bir** BirincilDugme olur; digerleri standart QPushButton kalir. Bu Qt tarafindan zorlanmaz --
ekleyen kisi sorumludur.
"""
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from .belirtecler import (
    BOSLUK_4,
    BOSLUK_8,
    BOSLUK_12,
    BOSLUK_16,
    KALIN_ALT_BASLIK,
    KALIN_BASLIK,
    PUNTO_ALT_BASLIK,
    PUNTO_BASLIK,
    YARICAP_KONTROL,
    YARICAP_PANEL,
)
from .tema import etkin_belirtecler, tema_degisti_sinyali


def _yazi(kaynak: QWidget, punto: int | None, kalin: bool):
    """Widget'in kendi yazi tipinden, standardin tanimladigi basamaga gecer.

    punto None ise govde boyutu (sistem varsayilani) korunur -- S5.15.2 pencerede
    en cok uc boyut istiyor: govde, alt baslik (11pt), baslik (14pt).
    """
    yazi = kaynak.font()
    yazi = type(yazi)(yazi)
    if punto is not None:
        yazi.setPointSize(punto)
    yazi.setBold(kalin)
    return yazi


def baslik_yazisi(kaynak: QWidget):
    """Baslik basamagi: 14 pt yari kalin (S5.15.2)."""
    return _yazi(kaynak, PUNTO_BASLIK, KALIN_BASLIK)


def alt_baslik_yazisi(kaynak: QWidget):
    """Alt baslik basamagi: 11 pt yari kalin (S5.15.2)."""
    return _yazi(kaynak, PUNTO_ALT_BASLIK, KALIN_ALT_BASLIK)


class Kart(QFrame):
    """Yuvarlak koseli bolum kutusu (S5.15.2: kart/panel 8px, S5.15.3 gruplama).

    Icerik `kart.duzen`'e eklenir. Baslik verilirse ustte alt baslik basamaginda bir
    etiket olusur, `kart.baslik_etiketi` ile erisilir. Kenar boslugu 16px (pencere
    kenar boslugu ile ayni belirtec, S5.15.2), ic bosluk 8px.
    """

    def __init__(self, baslik: str = "", ebeveyn: QWidget | None = None):
        super().__init__(ebeveyn)
        self.setObjectName("GelkansoftKart")
        self.duzen = QVBoxLayout(self)
        self.duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        self.duzen.setSpacing(BOSLUK_8)

        self.baslik_etiketi = None
        if baslik:
            self.baslik_etiketi = QLabel(baslik, self)
            self.baslik_etiketi.setFont(alt_baslik_yazisi(self))
            self.duzen.addWidget(self.baslik_etiketi)

        self._boya()
        tema_degisti_sinyali().connect(self._boya)

    def baslik_ayarla(self, metin: str) -> None:
        """Dil degisiminde baslik yeniden yazilir."""
        if self.baslik_etiketi is not None:
            self.baslik_etiketi.setText(metin)

    def _boya(self) -> None:
        b = etkin_belirtecler()
        self.setStyleSheet(
            f"QFrame#GelkansoftKart {{"
            f" background-color: {b.zemin_alt};"
            f" border: 1px solid {b.cizgi};"
            f" border-radius: {YARICAP_PANEL}px;"
            f" }}"
        )


class IstatistikKutusu(Kart):
    """Buyuk deger + kucuk soluk aciklama ("418 KB/sn" / "Indirme"), bir Kart icinde.

    S5.15.3 gruplama kalibi: sayiyi baslik basamaginda (14pt yari kalin) buyutup
    aciklamayi soluk metinde birakmak, "su an ne oluyor" sorusunu bir bakista
    cevaplar. Deger `ayarla(deger, ipucu="")` ile guncellenir.
    """

    def __init__(self, aciklama: str = "", ebeveyn: QWidget | None = None):
        super().__init__(ebeveyn=ebeveyn)
        self.duzen.setSpacing(BOSLUK_4)

        self.deger = QLabel("--", self)
        self.deger.setFont(baslik_yazisi(self.deger))
        self.duzen.addWidget(self.deger)

        self.aciklama = QLabel(aciklama, self)
        self._aciklama_boya()
        self.duzen.addWidget(self.aciklama)
        tema_degisti_sinyali().connect(self._aciklama_boya)

    def ayarla(self, deger: str, ipucu: str = "") -> None:
        self.deger.setText(deger)
        self.setToolTip(ipucu)

    def aciklama_ayarla(self, metin: str) -> None:
        """Dil degisiminde aciklama yeniden yazilir."""
        self.aciklama.setText(metin)

    def _aciklama_boya(self) -> None:
        # QPalette.PlaceholderText rol degil, dogrudan metin_soluk kullanilir: bu
        # etiket palet rolu degil sabit bir "ikincil bilgi" metnidir (S5.15.2).
        b = etkin_belirtecler()
        self.aciklama.setStyleSheet(f"color: {b.metin_soluk};")


class BirincilDugme(QPushButton):
    """Pencere/diyalog basina TEK tane olur (S5.15.3): vurgu dolgulu, uzerinde okunur
    yazi. Ikinci bir BirincilDugme eklemeyin -- diger eylemler standart QPushButton olur.

    Dolgu rengi `vurgu_dolgu`, uzerindeki yazi `vurgu_dolgu_metin`; S5.15.2 bu ikiliyi
    kucuk yazida >= 4,5:1 kontrast icin ayirmis (ince vurgu `vurgu` bu is icin yetersiz).
    """

    def __init__(self, metin: str = "", ebeveyn: QWidget | None = None):
        super().__init__(metin, ebeveyn)
        self.setObjectName("GelkansoftBirincilDugme")
        self._boya()
        tema_degisti_sinyali().connect(self._boya)

    def _boya(self) -> None:
        b = etkin_belirtecler()
        self.setStyleSheet(
            f"QPushButton#GelkansoftBirincilDugme {{"
            f" color: {b.vurgu_dolgu_metin};"
            f" background-color: {b.vurgu_dolgu};"
            f" border: 1px solid {b.vurgu_dolgu};"
            f" border-radius: {YARICAP_KONTROL}px;"
            f" padding: {BOSLUK_4}px {BOSLUK_12}px;"
            f" font-weight: 600;"
            f" }}"
            f"QPushButton#GelkansoftBirincilDugme:disabled {{"
            f" color: {b.metin_soluk};"
            f" background-color: {b.zemin_alt};"
            f" border-color: {b.cizgi};"
            f" }}"
        )
