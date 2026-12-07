"""Checklist panel: one row per finding, an icon and a sentence. The state is always said in words too (the
accessible name starts with it), never by colour alone."""
from __future__ import annotations

from PySide6.QtCore import QLocale, QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from passcrop.arayuz.gelkansoft_tema import simge, tema_degisti_sinyali
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_4, BOSLUK_8
from passcrop.cekirdek import denetim
from passcrop.cekirdek.denetim import Bulgu
from passcrop.ceviri import D, var_mi

_SIMGELER = {denetim.ARALIKTA: "checkmark_circle", denetim.UYGUN: "checkmark_circle", denetim.ARALIK_DISI: "error_circle",
             denetim.UYARI: "warning", denetim.BILGI: "info"}
_ONDALIKLI = ("olculen", "sapma", "egim")
UYARI_DURUMLARI = (denetim.UYARI, denetim.ARALIK_DISI)  # what the user should look at before saving
_EN_AZ_YUKSEKLIK = 48  # the list never gets smaller than about two rows; below that it scrolls


def bulgu_metni(bulgu: Bulgu) -> str:
    """The finding as a sentence in the interface language; numbers follow the interface locale."""
    if bulgu.kod == "kullanim" and var_mi(f"sablon.{bulgu.alanlar['olcu']}.ozet"):
        # A warning from the source is said once, short, in the user's language. The source's own words stay
        # beside the size and in the question asked before saving.
        return D("denetim.kullanim.ozetli", ozet=D(f"sablon.{bulgu.alanlar['olcu']}.ozet"))
    yerel = QLocale()
    alanlar = {}
    for ad, deger in bulgu.alanlar.items():
        if ad in _ONDALIKLI:
            alanlar[ad] = yerel.toString(float(deger), "f", 1)
        elif isinstance(deger, float):
            alanlar[ad] = yerel.toString(deger, "g", 4)
        elif isinstance(deger, int):
            alanlar[ad] = yerel.toString(deger)
        else:
            alanlar[ad] = deger
    return D(bulgu.anahtar, **alanlar)


def durum_adi(durum: str) -> str:
    return D(f"denetim.durum.{durum}")


class DenetimPaneli(QWidget):
    def __init__(self, ust=None):
        super().__init__(ust)
        self._duzen = QVBoxLayout(self)
        self._duzen.setContentsMargins(0, 0, 0, 0)
        self._duzen.setSpacing(BOSLUK_4)
        self._bulgular: list[Bulgu] = []
        self.setAccessibleName(D("denetim.baslik"))
        tema_degisti_sinyali().connect(self._yeniden_ciz)

    def goster(self, bulgular: list[Bulgu]) -> None:
        self._bulgular = list(bulgular)
        self._yeniden_ciz()

    def satirlar(self) -> list[tuple[str, str]]:
        """(state, sentence) of every row shown; used by tests and screen readers alike."""
        return [(b.durum, bulgu_metni(b)) for b in self._bulgular]

    def uyarilar(self) -> list[str]:
        return [metin for durum, metin in self.satirlar() if durum in UYARI_DURUMLARI]

    def ilk_uyari_satiri(self) -> QWidget | None:
        for sira, bulgu in enumerate(self._bulgular):
            if bulgu.durum in UYARI_DURUMLARI:
                return self._duzen.itemAt(sira).widget()
        return None

    def _yeniden_ciz(self):
        while self._duzen.count():
            oge = self._duzen.takeAt(0)
            if oge.widget():
                oge.widget().hide()  # gone at once; the object itself is freed when the event loop comes round
                oge.widget().deleteLater()
        for bulgu in self._bulgular:
            satir = QWidget()
            duzen = QHBoxLayout(satir)
            duzen.setContentsMargins(0, 0, 0, 0)
            duzen.setSpacing(BOSLUK_8)
            isaret = QLabel()
            isaret.setPixmap(simge(_SIMGELER[bulgu.durum]).pixmap(20, 20))
            isaret.setAlignment(Qt.AlignmentFlag.AlignTop)
            isaret.setContentsMargins(0, BOSLUK_4 // 2, 0, 0)
            metin = QLabel(bulgu_metni(bulgu))
            metin.setWordWrap(True)
            metin.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            metin.setAccessibleName(f"{durum_adi(bulgu.durum)}: {metin.text()}")
            duzen.addWidget(isaret)
            duzen.addWidget(metin, 1)
            self._duzen.addWidget(satir)
            satir.show()  # at once: a row waiting for Qt's queued show does not count when the list is measured


class DenetimAlani(QScrollArea):
    """The checklist in a scroll area that asks for the height of its rows, so it scrolls only when the window has
    no room for them. The height it asks for grows with the rows but does not shrink until `sifirla()`: a finding
    that comes and goes while the frame is dragged must not make the photo above it jump."""

    def __init__(self, ust=None):
        super().__init__(ust)
        self.liste = DenetimPaneli()
        self.setWidget(self.liste)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setAccessibleName(D("denetim.baslik"))
        self._istenen = 0

    def goster(self, bulgular: list[Bulgu]) -> None:
        self.liste.goster(bulgular)
        self._olc()

    def sifirla(self) -> None:
        """A new photo or another size: the list may take less room again."""
        self._istenen = 0
        self._olc()

    def uyariya_git(self) -> None:
        """Bring the first warning into view and give the list the keyboard focus."""
        satir = self.liste.ilk_uyari_satiri()
        if satir is not None:
            self.ensureWidgetVisible(satir, 0, BOSLUK_8)
        self.setFocus()

    def _gereken(self) -> int:
        """Height the rows need when they have the whole width (no scroll bar beside them)."""
        boy = self.liste.heightForWidth(max(1, self.width() - 2 * self.frameWidth()))
        return boy if boy >= 0 else self.liste.sizeHint().height()

    def _olc(self) -> None:
        gereken = self._gereken()
        if gereken > self._istenen or self._istenen == 0:
            self._istenen = gereken
            self.updateGeometry()
        self._cubugu_ayarla()

    def _cubugu_ayarla(self) -> None:
        # Decided here instead of "as needed". A bar that appears for a moment (the rows change before the box gets
        # its new height) narrows the rows; they wrap, grow taller and keep the bar although they fit without it.
        # Measured both ways: left to Qt, the bar stayed for the Canadian size in the Turkish interface.
        sigiyor = self._gereken() <= self.height() - 2 * self.frameWidth()
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if sigiyor
                                        else Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt name)
        return QSize(super().sizeHint().width(), max(_EN_AZ_YUKSEKLIK, self._istenen) + 2 * self.frameWidth())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt name)
        return QSize(super().minimumSizeHint().width(), _EN_AZ_YUKSEKLIK)

    def resizeEvent(self, olay):  # noqa: N802 (Qt name)
        super().resizeEvent(olay)
        if olay.size().width() != olay.oldSize().width():
            self.sifirla()  # the rows wrap differently at another width
        else:
            self._cubugu_ayarla()
