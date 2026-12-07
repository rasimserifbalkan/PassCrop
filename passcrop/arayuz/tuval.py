"""The work area: the photo with the crop frame and the guide line drawn over it.

Mouse: drag the frame to move it, drag the guide line to set it (that also confirms it), wheel to zoom.
Keyboard: arrows move the frame (Shift for larger steps), + and - zoom, PageUp / PageDown turn it.
Colours come from the shared theme at paint time, so a theme change repaints correctly.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from passcrop.arayuz.gelkansoft_tema import etkin_belirtecler
from passcrop.arayuz.oturum import Oturum
from passcrop.ceviri import D

ADIM_MM = 0.5
YAKINLIK_ADIMI = 1.05
DONME_ADIMI = 0.5
_TUTMA_PAYI = 8  # pixels around the guide line that grab it


def pixmap_yap(bgr: np.ndarray) -> QPixmap:
    rgb = np.ascontiguousarray(bgr[:, :, ::-1])
    return QPixmap.fromImage(QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888).copy())


class Tuval(QWidget):
    degisti = Signal()  # the user changed the frame or the guide line

    def __init__(self, ust=None):
        super().__init__(ust)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(D("tuval.ad"))
        self.setAccessibleDescription(D("tuval.aciklama"))
        self._pixmap: QPixmap | None = None
        self._oturum: Oturum | None = None
        self._surukle = ""
        self._son = QPointF()

    def goster(self, pixmap: QPixmap | None, oturum: Oturum | None) -> None:
        self._pixmap, self._oturum = pixmap, oturum
        self.update()

    # --- image <-> widget coordinates ---

    def _gorunum(self) -> tuple[float, float, float]:
        o = self._oturum
        s = min(self.width() / o.genislik, self.height() / o.yukseklik)
        return s, (self.width() - o.genislik * s) / 2, (self.height() - o.yukseklik * s) / 2

    def ekran_noktasi(self, goruntu_noktasi) -> QPointF:
        s, ox, oy = self._gorunum()
        return QPointF(goruntu_noktasi[0] * s + ox, goruntu_noktasi[1] * s + oy)

    def _goruntu_noktasi(self, ekran: QPointF) -> tuple[float, float]:
        s, ox, oy = self._gorunum()
        return ((ekran.x() - ox) / s, (ekran.y() - oy) / s)

    def cizgi_uclari(self) -> tuple[QPointF, QPointF]:
        """Screen ends of the guide line: it crosses the frame at the height of the stored point."""
        cerceve = self._oturum.cerceve()
        y_mm = cerceve.cerceveye(self._oturum.cizgi)[1]
        return (self.ekran_noktasi(cerceve.goruntuye(0, y_mm)), self.ekran_noktasi(cerceve.goruntuye(cerceve.genislik_mm, y_mm)))

    def _cerceve_cokgeni(self) -> QPolygonF:
        return QPolygonF([self.ekran_noktasi(k) for k in self._oturum.cerceve().koseler()])

    def _cizgiye_yakin(self, p: QPointF) -> bool:
        if not self._oturum.yuz_var:
            return False
        a, b = self.cizgi_uclari()
        ab, ap = b - a, p - a
        boy2 = ab.x() ** 2 + ab.y() ** 2
        t = max(0.0, min(1.0, (ap.x() * ab.x() + ap.y() * ab.y()) / boy2)) if boy2 else 0.0
        en_yakin = a + ab * t
        return (p.x() - en_yakin.x()) ** 2 + (p.y() - en_yakin.y()) ** 2 <= _TUTMA_PAYI ** 2

    # --- painting ---

    def paintEvent(self, _olay):
        if self._pixmap is None or self._oturum is None:
            return
        b = etkin_belirtecler()
        boyaci = QPainter(self)
        boyaci.setRenderHint(QPainter.RenderHint.Antialiasing)
        boyaci.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        s, ox, oy = self._gorunum()
        alan = QRectF(ox, oy, self._oturum.genislik * s, self._oturum.yukseklik * s)
        boyaci.drawPixmap(alan, self._pixmap, QRectF(self._pixmap.rect()))

        cokgen = self._cerceve_cokgeni()
        dis, ic = QPainterPath(), QPainterPath()
        dis.addRect(QRectF(self.rect()))
        ic.addPolygon(cokgen)
        ic.closeSubpath()
        golge = QColor(b.zemin)
        golge.setAlpha(175)
        boyaci.fillPath(dis.subtracted(ic), golge)
        boyaci.setPen(QPen(QColor(b.vurgu), 2))
        boyaci.drawPolygon(cokgen)

        o = self._oturum
        if o.yuz_var:
            cerceve = o.cerceve()
            if o.olcu.bas_mm is not None:
                # where the line would sit at the smallest and largest allowed head, for the current zoom
                cene_y = cerceve.cerceveye(o.yuz.cene)[1]
                boyaci.setPen(QPen(QColor(b.metin_soluk), 1, Qt.PenStyle.DotLine))
                for mm in o.olcu.bas_mm:
                    boyaci.drawLine(self.ekran_noktasi(cerceve.goruntuye(0, cene_y - mm)),
                                    self.ekran_noktasi(cerceve.goruntuye(cerceve.genislik_mm, cene_y - mm)))
            # The guide line is always dashed, so it is not taken for an edge of the frame. Whether it is still a
            # suggestion or confirmed is written on it: the colour alone must not carry that.
            bas, son = self.cizgi_uclari()
            boyaci.setPen(QPen(QColor(b.vurgu if o.cizgi_onayli else b.uyari), 2, Qt.PenStyle.DashLine))
            boyaci.drawLine(bas, son)
            tanim = o.olcu.bas_tanimi if o.olcu.bas_tanimi in ("tepe_sac_haric", "sac_bitimi_cene") else "tepe"
            etiket = D(f"tuval.cizgi.{tanim}.{'onayli' if o.cizgi_onayli else 'oneri'}")
            kutu = QRectF(boyaci.fontMetrics().boundingRect(etiket)).adjusted(-4, -2, 4, 2)
            sol = max(0.0, min(bas.x(), son.x())) + 4
            kutu.moveBottomLeft(QPointF(sol, min(bas.y(), son.y()) - 4))
            if kutu.top() < 0:  # no room above the line: write it below
                kutu.moveTopLeft(QPointF(sol, max(bas.y(), son.y()) + 4))
            zemin = QColor(b.zemin)
            zemin.setAlpha(220)
            boyaci.fillRect(kutu, zemin)
            boyaci.setPen(QColor(b.metin))
            boyaci.drawText(kutu, Qt.AlignmentFlag.AlignCenter, etiket)
        if self.hasFocus():
            boyaci.setPen(QPen(QColor(b.vurgu), 1, Qt.PenStyle.DotLine))
            boyaci.drawRect(self.rect().adjusted(1, 1, -2, -2))

    # --- interaction ---

    def _bildir(self):
        self.update()
        self.degisti.emit()

    def mousePressEvent(self, olay):
        if self._oturum is None or olay.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        p = olay.position()
        if self._cizgiye_yakin(p):
            self._surukle = "cizgi"
        elif self._cerceve_cokgeni().containsPoint(p, Qt.FillRule.OddEvenFill):
            self._surukle = "cerceve"
        self._son = p

    def mouseMoveEvent(self, olay):
        if self._oturum is None:
            return
        p = olay.position()
        if self._surukle == "cizgi":
            self._oturum.cizgi_tasi(self._goruntu_noktasi(p))
            self._bildir()
        elif self._surukle == "cerceve":
            cerceve = self._oturum.cerceve()
            s = self._gorunum()[0]
            dx, dy = (p.x() - self._son.x()) / s, (p.y() - self._son.y()) / s
            self._oturum.kaydir((dx * cerceve.saga[0] + dy * cerceve.saga[1]) / cerceve.olcek,
                                -(dx * cerceve.yukari[0] + dy * cerceve.yukari[1]) / cerceve.olcek)
            self._son = p
            self._bildir()
        else:
            if self._cizgiye_yakin(p):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            elif self._cerceve_cokgeni().containsPoint(p, Qt.FillRule.OddEvenFill):
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.unsetCursor()

    def mouseReleaseEvent(self, _olay):
        self._surukle = ""

    def wheelEvent(self, olay):
        if self._oturum is None:
            return
        self._oturum.yakinlastir(YAKINLIK_ADIMI ** (olay.angleDelta().y() / 120))
        self._bildir()

    def keyPressEvent(self, olay):
        if self._oturum is None:
            return super().keyPressEvent(olay)
        adim = ADIM_MM * (4 if olay.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
        tus = olay.key()
        ctrl = bool(olay.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if ctrl and tus in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            # previous / next photo of a queue; at either end of it the keys must not turn the frame instead
            return super().keyPressEvent(olay)
        if ctrl and tus in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._oturum.cizgi_kaydir(adim if tus == Qt.Key.Key_Up else -adim)
        elif tus == Qt.Key.Key_Left:
            self._oturum.kaydir(-adim, 0)
        elif tus == Qt.Key.Key_Right:
            self._oturum.kaydir(adim, 0)
        elif tus == Qt.Key.Key_Up:
            self._oturum.kaydir(0, -adim)
        elif tus == Qt.Key.Key_Down:
            self._oturum.kaydir(0, adim)
        elif tus in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._oturum.yakinlastir(YAKINLIK_ADIMI)
        elif tus == Qt.Key.Key_Minus:
            self._oturum.yakinlastir(1 / YAKINLIK_ADIMI)
        elif tus == Qt.Key.Key_PageUp:
            self._oturum.dondur(-DONME_ADIMI)
        elif tus == Qt.Key.Key_PageDown:
            self._oturum.dondur(DONME_ADIMI)
        else:
            return super().keyPressEvent(olay)
        self._bildir()
