"""The one gate of the Pro commands (urun-standardi A.1; proje-baslama-talimatlari.md 5.16.2, 5.16.9).

Pattern taken from CsvDrill (arayuz/pro_kapisi.py, read 2026-10-12, manager's instruction); this file is PassCrop's
own, not a shared copy.

With Pro a command is an ordinary menu command. Without it the command stays in its place as a locked row: its text
in the muted colour, the shared "Pro" badge at the right (a QWidgetAction, because a disabled QAction cannot be
chosen). The row is reached with the keyboard and with the mouse; Enter, a click or the command's shortcut opens a
small note: the feature's name, one sentence on what it does, [Get Pro] (the product page in the browser, no
tracking parameter) and "How does it work?" (built-in help). Esc closes it. The note opens only when the user asks
for it; nothing about Pro opens by itself (5.16.1). No lock icon: the badge is enough.
"""
from __future__ import annotations

import webbrowser
from dataclasses import dataclass

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence, QPainter, QPalette
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QVBoxLayout, QWidget, QWidgetAction

from passcrop.arayuz.gelkansoft_tema import BirincilDugme, ProRozeti
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_4, BOSLUK_8, BOSLUK_12, BOSLUK_16
from passcrop.arayuz.gelkansoft_tema.bilesenler import alt_baslik_yazisi
from passcrop.baglantilar import pro_al_url
from passcrop.ceviri import D
from passcrop.ozellikler import YARDIM_KONUSU, Ozellik, acik_mi

_SATIR_SOL = 28  # the text starts where the texts of the other menu rows start (room of the icon column)


def gorunen_metin(anahtar: str) -> str:
    """A menu text as it is read: without the access-key mark ("&")."""
    return D(anahtar).replace("&&", "\x00").replace("&", "").replace("\x00", "&")


class KilitliSatir(QWidget):
    """A locked Pro command in a menu: muted text, the Pro badge at the right, the menu's highlight when it is the
    active row (keyboard or mouse)."""

    def __init__(self, metin: str, eylem: QWidgetAction, ust=None):
        super().__init__(ust)
        self._eylem = eylem
        self.setMouseTracking(True)
        duzen = QHBoxLayout(self)
        duzen.setContentsMargins(_SATIR_SOL, BOSLUK_4, BOSLUK_12, BOSLUK_4)
        duzen.setSpacing(BOSLUK_16)
        self.etiket = QLabel(metin)
        self.etiket.setForegroundRole(QPalette.ColorRole.PlaceholderText)  # muted but readable (5.16.9; tested 3:1)
        duzen.addWidget(self.etiket)
        duzen.addStretch(1)
        self.rozet = ProRozeti()
        duzen.addWidget(self.rozet)
        self.setAccessibleName(eylem.text().replace("&", ""))

    def _etkin(self) -> bool:
        menu = self.parentWidget()
        return isinstance(menu, QMenu) and menu.activeAction() is self._eylem

    def vurgu_degisti(self, _eylem) -> None:
        """Receiver of QMenu.hovered. A method of this row, so Qt drops the connection when the row is deleted (a
        lambda left in the menu would call a deleted row after the licence state changed)."""
        self.etiket.setForegroundRole(QPalette.ColorRole.HighlightedText if self._etkin()
                                      else QPalette.ColorRole.PlaceholderText)
        self.update()

    def paintEvent(self, olay):
        if self._etkin():
            QPainter(self).fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Highlight))
        super().paintEvent(olay)

    def mouseReleaseEvent(self, olay):
        if olay.button() == Qt.MouseButton.LeftButton:
            self._eylem.trigger()


class KilitliEylem(QWidgetAction):
    def __init__(self, metin_anahtari: str, ust):
        super().__init__(ust)
        # the action's own text keeps the access key and tells a screen reader about the lock
        self.setText(D("pro.kilitli_erisim", eylem=D(metin_anahtari)))
        self.satir_metni = gorunen_metin(metin_anahtari)

    def createWidget(self, ust):
        satir = KilitliSatir(self.satir_metni, self, ust)
        if isinstance(ust, QMenu):
            ust.hovered.connect(satir.vurgu_degisti)
        return satir


class Balon(QFrame):
    """The note of a locked feature (5.16.2): a small pop-up, not a modal window; Esc or a click outside closes it.
    The same note introduces Pro as a whole when the "Free" label of the status line is clicked (5.16.4); its link
    then leads to the Pro page instead of a help topic."""

    yardim_istendi = Signal(str)

    def __init__(self, ad: str, fayda: str, konu: str, ust=None, baglanti_metni: str | None = None):
        """konu: what the link under the text asks for (a help topic, or "pro" for the Pro page)."""
        super().__init__(ust, Qt.WindowType.Popup)
        self.konu = konu
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setAccessibleName(D("pro.balon_erisim", ozellik=ad))
        self.setAccessibleDescription(fayda)  # the focus goes straight to the button: a screen reader reads this too
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_8)
        ust_satir = QHBoxLayout()
        ust_satir.setSpacing(BOSLUK_8)
        self.baslik = QLabel(ad)
        self.baslik.setFont(alt_baslik_yazisi(self.baslik))
        ust_satir.addWidget(self.baslik)
        ust_satir.addWidget(ProRozeti())
        ust_satir.addStretch(1)
        duzen.addLayout(ust_satir)
        self.fayda = QLabel(fayda)
        self.fayda.setWordWrap(True)
        self.fayda.setMinimumWidth(320)
        duzen.addWidget(self.fayda)
        alt_satir = QHBoxLayout()
        alt_satir.setSpacing(BOSLUK_16)
        self.pro_al = BirincilDugme(D("pro.al"))
        self.pro_al.setDefault(True)
        self.pro_al.clicked.connect(self._pro_al)
        alt_satir.addWidget(self.pro_al)
        self.nasil = QLabel(f'<a href="yardim">{baglanti_metni or D("pro.nasil_calisir")}</a>')
        self.nasil.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse
                                           | Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
        self.nasil.linkActivated.connect(self._yardim)
        alt_satir.addWidget(self.nasil)
        alt_satir.addStretch(1)
        duzen.addLayout(alt_satir)
        # Tab goes between the button and the link only; Esc reaches this frame because the button does not use it
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def _pro_al(self):
        webbrowser.open(pro_al_url())  # the sale is on the website; the program takes no payment (5.16.1)
        self.close()

    def _yardim(self, _bag=None):
        self.close()
        self.yardim_istendi.emit(self.konu)

    def keyPressEvent(self, olay):
        if olay.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(olay)

    def goster(self, nokta: QPoint) -> None:
        self.adjustSize()
        self.move(nokta)
        self.show()
        self.pro_al.setFocus()


@dataclass
class _Giris:
    menu: QMenu
    ozellik: Ozellik
    metin: str              # language key of the menu text
    islev: object           # what the command does when Pro is on
    kisayol: str | None
    etkin: bool = True      # whether the window wants the open command enabled right now
    eylem: QAction | None = None


class ProKapisi:
    """Builds the main window's Pro commands and keeps track of them (tests find every entry point here)."""

    def __init__(self, pencere, yardim_ac):
        self._pencere, self._yardim_ac = pencere, yardim_ac
        self._girisler: dict[str, _Giris] = {}
        self.balon: Balon | None = None

    def eylem(self, menu: QMenu, kod: str, ozellik: Ozellik, metin: str, islev, kisayol: str | None = None) -> None:
        giris = _Giris(menu, ozellik, metin, islev, kisayol)
        giris.eylem = self._kur(giris)
        menu.addAction(giris.eylem)
        self._girisler[kod] = giris

    def al(self, kod: str) -> QAction:
        """The command as it stands in its menu right now: open or locked."""
        return self._girisler[kod].eylem

    def kilitli_mi(self, kod: str) -> bool:
        return isinstance(self._girisler[kod].eylem, KilitliEylem)

    def etkinlestir(self, kod: str, etkin: bool) -> None:
        """Whether the open command can be used right now (a photo is open, a queue exists, ...). A locked row
        does not follow this: it always answers, with the note."""
        giris = self._girisler[kod]
        giris.etkin = etkin
        giris.eylem.setEnabled(etkin or self.kilitli_mi(kod))

    def _kur(self, giris: _Giris) -> QAction:
        if acik_mi(giris.ozellik):
            eylem = QAction(D(giris.metin), self._pencere)
            eylem.triggered.connect(giris.islev)
            eylem.setEnabled(giris.etkin)
        else:
            eylem = KilitliEylem(giris.metin, self._pencere)
            eylem.triggered.connect(lambda _secili=False, ozellik=giris.ozellik: self.balon_ac(ozellik))
        if giris.kisayol is not None:
            eylem.setShortcut(QKeySequence(giris.kisayol))
        return eylem

    def yenile(self) -> None:
        """The licence state changed: every entry is rebuilt in the same menu at the same place, locked or open."""
        for giris in self._girisler.values():
            eski, giris.eylem = giris.eylem, self._kur(giris)
            giris.menu.insertAction(eski, giris.eylem)
            giris.menu.removeAction(eski)
            eski.deleteLater()

    def balon_ac(self, ozellik: Ozellik) -> Balon:
        """The note of a locked feature: its name, what it does, and a link to its help topic."""
        return self._goster(Balon(D(f"ozellik.{ozellik.value}.ad"), D(f"ozellik.{ozellik.value}.fayda"),
                                  YARDIM_KONUSU[ozellik], self._pencere))

    def tanitim_ac(self) -> Balon:
        """Pro as a whole, for the "Free" label of the status line: the link leads to the Pro page."""
        return self._goster(Balon(D("uygulama.ad"), D("pro_sayfa.deger"), "pro", self._pencere, D("pro_sayfa.neler_var")))

    def _goster(self, balon: Balon) -> Balon:
        if self.balon is not None:
            self.balon.close()
            self.balon.deleteLater()
        self.balon = balon
        self.balon.yardim_istendi.connect(self._yardim_ac)
        self.balon.adjustSize()
        alan = self._pencere.geometry()
        self.balon.goster(QPoint(alan.center().x() - self.balon.width() // 2, alan.top() + 64))
        return self.balon
