import logging
import os
import webbrowser
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QDate, QLocale, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from passcrop import ayarlar, tek_ornek
from passcrop.arayuz.denetim_paneli import UYARI_DURUMLARI, DenetimAlani, bulgu_metni
from passcrop.arayuz.gelkansoft_tema import BirincilDugme
from passcrop.arayuz.gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16
from passcrop.arayuz.isci import AcmaIsi, AcmaSonucu
from passcrop.arayuz.oturum import Oturum
from passcrop.arayuz.pro_kapisi import ProKapisi
from passcrop.arayuz.sayfa_penceresi import COZUNURLUKLER, SayfaPenceresi, SepetOgesi
from passcrop.arayuz.toplu import (
    HazirlamaIsi,
    IlerlemePenceresi,
    KuyrukOgesi,
    OzetPenceresi,
    YazmaIsi,
    cikti_adi,
    durum_al,
    durum_uygula,
    ozet,
)
from passcrop.arayuz.tuval import ADIM_MM, DONME_ADIMI, YAKINLIK_ADIMI, Tuval, pixmap_yap
from passcrop.cekirdek import baski, denetim, olculer
from passcrop.ceviri import D, var_mi
from passcrop.gunluk import cikis
from passcrop.ozellikler import Ozellik, acik_mi, pro_mu
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import OKUNAN_UZANTILAR, GoruntuHatasi
from passcrop.yollar import gunluk_dizini

_log = logging.getLogger(__name__)

_ONIZLEME_KUTUSU = 96  # side of the square the cropped preview is shown in, beside the save buttons
_PANEL_EN_AZ = 360     # the side column is never narrower than this; a long size name makes it wider


def _kutu_duzeni(kutu: QGroupBox) -> QVBoxLayout:
    """Layout of a panel group with the gaps of the design tokens (the style's own defaults are 9 and 6 px)."""
    duzen = QVBoxLayout(kutu)
    duzen.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
    duzen.setSpacing(BOSLUK_8)
    return duzen


def _dugme_satiri() -> QHBoxLayout:
    satir = QHBoxLayout()
    satir.setSpacing(BOSLUK_8)
    return satir


def log_klasoru_ac():
    gunluk_dizini.mkdir(parents=True, exist_ok=True)
    os.startfile(str(gunluk_dizini))


class AnaPencere(QMainWindow):
    def __init__(self, lisans=None):
        """lisans: the licence watcher (arayuz/lisans_denetcisi). Without one the window has no licence command
        and no edition label; Pro then follows whatever ozellikler is told (tests)."""
        super().__init__()
        self.lisans = lisans
        self._lisans_penceresi = None
        self.setWindowTitle(D("uygulama.ad"))
        self.setMinimumSize(QSize(800, 560))
        self.resize(QSize(1100, 720))
        self.setAcceptDrops(True)

        self._olculer = olculer.yukle()
        self._ozel_olculer = self._ozel_olculeri_oku()
        self._oturum: Oturum | None = None
        self._bgr = None
        self._kucuk = None
        self._kucuk_olcek = 1.0
        self._algilayici = None
        self._is: AcmaIsi | None = None
        self._bulgular: list = []
        self._fon: float | None = None
        self._sart_onayli: str | None = None  # size whose source condition was accepted for the open photo
        self._sepet: list[SepetOgesi] = []    # framed photos waiting for a sheet layout; memory only
        self._kuyruk: list[KuyrukOgesi] = []  # batch work: the photos of this session, each with the work done on it
        self._kuyruk_sira = -1
        self._kuyruk_sorunu = ""              # why the photo the queue moved to could not be opened, until it is told
        self._toplu_sart_onayli = None        # size code whose source condition was accepted for this queue
        self._toplu_is = None                 # the batch worker while it runs
        self._ilerleme = None                 # its progress window

        self._arayuz_kur()
        self._menuler_kur()
        self._durum = QLabel(D("durum.hazir"))
        self.statusBar().addWidget(self._durum, 1)
        if self.lisans is not None:
            # the edition, at the right end of the status line: plain text that answers a click (5.16.4), no banner
            self._lisans_etiketi = QToolButton()
            self._lisans_etiketi.setAutoRaise(True)
            self._lisans_etiketi.clicked.connect(self._lisans_etiketi_tiklandi)
            self.statusBar().addPermanentWidget(self._lisans_etiketi)
            self._lisans_etiketini_guncelle()
            self.lisans.degisti.connect(self._lisans_degisti)
        self._geometri_yukle()

    # --- construction ---

    def _arayuz_kur(self):
        self._sayfalar = QStackedWidget()

        bos = QWidget()
        bos_duzen = QVBoxLayout(bos)
        bos_duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        bos_duzen.setSpacing(BOSLUK_8)
        bos_duzen.addStretch()
        self._bos = QLabel(D("ana.bos"))
        self._bos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._bos.setWordWrap(True)
        gizlilik = QLabel(D("ana.bos.gizlilik"))
        gizlilik.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gizlilik.setWordWrap(True)
        gizlilik.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self._ac_dugmesi = BirincilDugme(D("ana.ac"))
        self._ac_dugmesi.clicked.connect(self.ac_iste)
        bos_duzen.addWidget(self._bos)
        bos_duzen.addWidget(gizlilik)
        bos_duzen.addSpacing(BOSLUK_8)
        bos_duzen.addWidget(self._ac_dugmesi, 0, Qt.AlignmentFlag.AlignCenter)
        bos_duzen.addStretch()
        self._sayfalar.addWidget(bos)

        calisma = QWidget()
        duzen = QHBoxLayout(calisma)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        # Left: the photo and, under it, the checklist over the whole width, where a finding fits on one line. The
        # checklist is what the program is for: in the narrow side column it sat below the fold (measured: the
        # column shows 490 px at the default size, its boxes needed 975 to 1302).
        sol = QVBoxLayout()
        sol.setSpacing(BOSLUK_16)
        # batch work (Pro): where we are in the queue, shown only while a queue is open
        self._kuyruk_cubugu = QWidget()
        kuyruk_duzeni = QHBoxLayout(self._kuyruk_cubugu)
        kuyruk_duzeni.setContentsMargins(0, 0, 0, 0)
        kuyruk_duzeni.setSpacing(BOSLUK_8)
        self._kuyruk_etiketi = QLabel()
        self._onceki = QPushButton(D("toplu.onceki"))
        self._onceki.setShortcut(QKeySequence("Ctrl+PgUp"))
        self._onceki.clicked.connect(lambda: self.kuyruk_git(self._kuyruk_sira - 1))
        self._sonraki = QPushButton(D("toplu.sonraki"))
        self._sonraki.setShortcut(QKeySequence("Ctrl+PgDown"))
        self._sonraki.clicked.connect(lambda: self.kuyruk_git(self._kuyruk_sira + 1))
        self._hepsini_dugmesi = QPushButton(D("toplu.hepsini_kaydet"))
        self._hepsini_dugmesi.clicked.connect(self.hepsini_kaydet)
        for parca in (self._kuyruk_etiketi, self._onceki, self._sonraki):
            kuyruk_duzeni.addWidget(parca)
        kuyruk_duzeni.addStretch()
        kuyruk_duzeni.addWidget(self._hepsini_dugmesi)
        self._kuyruk_cubugu.setVisible(False)
        sol.addWidget(self._kuyruk_cubugu)
        self._tuval = Tuval()
        self._tuval.degisti.connect(self._yenile)
        sol.addWidget(self._tuval, 1)
        denetim_kutusu = QGroupBox(D("denetim.baslik"))
        self._denetim_alani = DenetimAlani()
        self._denetim = self._denetim_alani.liste
        _kutu_duzeni(denetim_kutusu).addWidget(self._denetim_alani)
        sol.addWidget(denetim_kutusu)
        duzen.addLayout(sol, 1)

        self._kaydirma = QScrollArea()
        self._kaydirma.setWidgetResizable(True)
        self._kaydirma.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._kaydirma.setFrameShape(QScrollArea.Shape.NoFrame)
        panel, disa = self._panel_kur(), self._disa_kur()
        self._kaydirma.setWidget(panel)
        # how many findings need a look, next to the save buttons at every window size; a click goes to the list
        self._ozet = QPushButton()
        self._ozet.clicked.connect(self._denetim_alani.uyariya_git)
        # The column is as wide as its widest row needs (the longest size name differs by language): nothing is cut
        # and the panel scrolls only up and down. Saving sits below the scrolling part, so it is always in view.
        sag = QWidget()
        sag.setFixedWidth(max(_PANEL_EN_AZ, disa.minimumSizeHint().width(),
                              panel.minimumSizeHint().width() + self._kaydirma.verticalScrollBar().sizeHint().width()))
        sag_duzen = QVBoxLayout(sag)
        sag_duzen.setContentsMargins(0, 0, 0, 0)
        sag_duzen.setSpacing(BOSLUK_16)
        sag_duzen.addWidget(self._kaydirma, 1)
        sag_duzen.addWidget(self._ozet)
        sag_duzen.addWidget(disa)
        duzen.addWidget(sag)
        self._sayfalar.addWidget(calisma)

        self.setCentralWidget(self._sayfalar)

    def _panel_kur(self) -> QWidget:
        panel = QWidget()
        duzen = QVBoxLayout(panel)
        duzen.setContentsMargins(0, 0, BOSLUK_8, 0)
        duzen.setSpacing(BOSLUK_16)

        sablon = QGroupBox(D("panel.sablon"))
        s = _kutu_duzeni(sablon)
        self._sablon = QComboBox()
        self._sablon.setAccessibleName(D("panel.sablon"))
        self._sablonlari_doldur(ayarlar.al("sablon"))
        self._sablon.currentIndexChanged.connect(self._sablon_degisti)
        self._sablon_bilgi = QLabel()
        self._sablon_bilgi.setWordWrap(True)
        self._sablon_bilgi.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        # The source's own conditions. A warning (the source restricts who may take or print the photo) is always
        # open; plain information is folded behind this button so the column stays short.
        self._sartlar = QToolButton()
        self._sartlar.setText(D("panel.kullanim.baslik"))
        self._sartlar.setCheckable(True)
        self._sartlar.setAutoRaise(True)
        self._sartlar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._sartlar.setArrowType(Qt.ArrowType.RightArrow)
        self._sartlar.toggled.connect(self._sartlari_ac)
        self._kullanim = QLabel()
        self._kullanim.setWordWrap(True)
        self._kullanim.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        s.addWidget(self._sablon)
        s.addWidget(self._sablon_bilgi)
        s.addWidget(self._sartlar, 0, Qt.AlignmentFlag.AlignLeading)
        s.addWidget(self._kullanim)
        duzen.addWidget(sablon)

        kilavuz = QGroupBox(D("panel.kilavuz"))
        k = _kutu_duzeni(kilavuz)
        self._kilavuz = QLabel()
        self._kilavuz.setWordWrap(True)
        self._kilavuz_durumu = QLabel()
        self._kilavuz_durumu.setWordWrap(True)
        # the line can be dragged on the photo; these buttons (and Ctrl+Up/Down there) do the same without a mouse
        cizgi_satiri = _dugme_satiri()
        self._cizgi_dugmeleri = []
        for anahtar, ad, yon in (("kilavuz.yukari", "kilavuz.yukari.ad", 1), ("kilavuz.asagi", "kilavuz.asagi.ad", -1)):
            dugme = QPushButton(D(anahtar))
            dugme.setAccessibleName(D(ad))
            dugme.setAutoRepeat(True)
            dugme.clicked.connect(lambda _=False, y=yon: self._ayarla("cizgi_kaydir", y * ADIM_MM))
            cizgi_satiri.addWidget(dugme)
            self._cizgi_dugmeleri.append(dugme)
        self._onayla = QPushButton(D("kilavuz.onayla"))
        self._onayla.clicked.connect(self._cizgiyi_onayla)
        cizgi_satiri.addWidget(self._onayla, 1)
        k.addWidget(self._kilavuz)
        k.addWidget(self._kilavuz_durumu)
        k.addLayout(cizgi_satiri)
        duzen.addWidget(kilavuz)

        ayar = QGroupBox(D("panel.ayar"))
        a = _kutu_duzeni(ayar)
        satir1, satir2 = _dugme_satiri(), _dugme_satiri()
        for anahtar, islem, satir in (("ayar.yakinlastir", lambda: self._ayarla("yakinlastir", YAKINLIK_ADIMI), satir1),
                                      ("ayar.uzaklastir", lambda: self._ayarla("yakinlastir", 1 / YAKINLIK_ADIMI), satir1),
                                      ("ayar.sola_dondur", lambda: self._ayarla("dondur", -DONME_ADIMI), satir2),
                                      ("ayar.saga_dondur", lambda: self._ayarla("dondur", DONME_ADIMI), satir2)):
            dugme = QPushButton(D(anahtar))
            dugme.setAutoRepeat(True)
            dugme.clicked.connect(islem)
            satir.addWidget(dugme)
        otomatik = QPushButton(D("ayar.otomatik"))
        otomatik.clicked.connect(lambda: self._ayarla("otomatige_don"))
        a.addLayout(satir1)
        a.addLayout(satir2)
        a.addWidget(otomatik)
        duzen.addWidget(ayar)
        duzen.addStretch()
        return panel

    def _disa_kur(self) -> QWidget:
        disa = QGroupBox(D("panel.disa"))
        satir = QHBoxLayout(disa)
        satir.setContentsMargins(BOSLUK_12, BOSLUK_12, BOSLUK_12, BOSLUK_12)
        satir.setSpacing(BOSLUK_12)
        # what will be written, next to the buttons that write it
        self._onizleme = QLabel()
        self._onizleme.setFixedSize(_ONIZLEME_KUTUSU, _ONIZLEME_KUTUSU)
        self._onizleme.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._onizleme.setAccessibleName(D("onizleme.ad"))
        satir.addWidget(self._onizleme)
        x = QVBoxLayout()
        x.setSpacing(BOSLUK_8)
        satir.addLayout(x, 1)
        self._dpi = QComboBox()
        self._dpi.setAccessibleName(D("panel.dpi"))
        for dpi in COZUNURLUKLER:
            self._dpi.addItem(D("panel.dpi.deger", dpi=dpi), dpi)
        self._dpi.setCurrentIndex(max(0, self._dpi.findData(ayarlar.al("dpi"))))
        self._dpi.currentIndexChanged.connect(self._dpi_degisti)
        self._fotograf_dugmesi = BirincilDugme(D("disa.fotograf"))
        self._fotograf_dugmesi.clicked.connect(self.fotograf_kaydet)
        self._sayfa_dugmesi = QPushButton(D("disa.sayfa"))
        self._sayfa_dugmesi.clicked.connect(self.sayfa_kaydet)
        x.addWidget(self._dpi)
        x.addWidget(self._fotograf_dugmesi)
        x.addWidget(self._sayfa_dugmesi)
        return disa

    def _menuler_kur(self):
        cubuk = self.menuBar()
        # Pro commands go through the gate: with Pro an ordinary command, without it a locked row with the badge
        self._pro = ProKapisi(self, self._balon_bagi)

        dosya = cubuk.addMenu(D("menu.dosya"))
        self._ac_eylemi = self._eylem_ekle(dosya, D("menu.dosya.ac"), QKeySequence.StandardKey.Open)
        self._ac_eylemi.triggered.connect(self.ac_iste)
        self._pro.eylem(dosya, "coklu_ac", Ozellik.TOPLU_ISLEM, "menu.dosya.coklu_ac", self.coklu_ac_iste, "Ctrl+Shift+O")
        dosya.addSeparator()
        self._fotograf_eylemi = self._eylem_ekle(dosya, D("menu.dosya.fotograf_kaydet"), QKeySequence.StandardKey.Save)
        self._fotograf_eylemi.triggered.connect(self.fotograf_kaydet)
        self._sayfa_eylemi = self._eylem_ekle(dosya, D("menu.dosya.sayfa_kaydet"), QKeySequence("Ctrl+Shift+S"))
        self._sayfa_eylemi.triggered.connect(self.sayfa_kaydet)
        self._pro.eylem(dosya, "yerlesim", Ozellik.SAYFA_YERLESIMI, "menu.dosya.yerlesim", self.yerlesim_ac, "Ctrl+L")
        self._pro.eylem(dosya, "hepsini_kaydet", Ozellik.TOPLU_ISLEM, "menu.dosya.hepsini_kaydet", self.hepsini_kaydet,
                        "Ctrl+Alt+S")
        dosya.addSeparator()
        cikis_eylemi = self._eylem_ekle(dosya, D("menu.dosya.cikis"), QKeySequence.StandardKey.Quit)
        cikis_eylemi.triggered.connect(self.close)
        for eylem in (self._fotograf_eylemi, self._sayfa_eylemi):
            eylem.setEnabled(False)
        for kod in ("yerlesim", "hepsini_kaydet"):
            self._pro.etkinlestir(kod, False)

        araclar = cubuk.addMenu(D("menu.araclar"))
        self._pro.eylem(araclar, "ozel_ekle", Ozellik.OZEL_OLCU, "menu.araclar.ozel_ekle", self.ozel_olcu_ekle_iste)
        # not a locked command: it needs a usable size of the user's own to work on, so it is only passive
        self._ozel_sil_eylemi = self._eylem_ekle(araclar, D("menu.araclar.ozel_sil"))
        self._ozel_sil_eylemi.triggered.connect(self.ozel_olcu_sil_iste)
        araclar.addSeparator()
        ayarlar_eylemi = self._eylem_ekle(araclar, D("menu.araclar.ayarlar"))
        ayarlar_eylemi.triggered.connect(self._ayarlari_ac)
        self._ozel_komutlarini_guncelle()

        yardim = cubuk.addMenu(D("menu.yardim"))
        kilavuz = self._eylem_ekle(yardim, D("menu.yardim.kilavuz"), QKeySequence.StandardKey.HelpContents)
        kilavuz.triggered.connect(self._kilavuz_ac)
        sss = self._eylem_ekle(yardim, D("menu.yardim.sss"))
        sss.triggered.connect(self._sss_ac)
        if self.lisans is not None:  # no licence watcher, no licence window to open: the command is not shown
            lisans_eylemi = self._eylem_ekle(yardim, D("menu.yardim.lisans"))
            lisans_eylemi.triggered.connect(lambda: self.lisans_ac())
        self._pro_al_eylemi = self._eylem_ekle(yardim, D("pro.al"))
        self._pro_al_eylemi.triggered.connect(self.pro_sayfasini_ac)
        self._pro_al_eylemi.setVisible(not pro_mu())
        yardim.addSeparator()
        log_ac = self._eylem_ekle(yardim, D("menu.yardim.log_klasoru"))
        log_ac.triggered.connect(log_klasoru_ac)
        destek = self._eylem_ekle(yardim, D("menu.yardim.destek"))
        destek.triggered.connect(self._destek_ac)
        yardim.addSeparator()
        hakkinda = self._eylem_ekle(yardim, D("menu.yardim.hakkinda"))
        hakkinda.triggered.connect(self._hakkinda_ac)

    def _eylem_ekle(self, menu, metin, kisayol=None):
        eylem = QAction(metin, self)
        if kisayol is not None:
            eylem.setShortcut(kisayol)
        menu.addAction(eylem)
        return eylem

    # --- opening a photo ---

    def _algilayici_al(self):
        if self._algilayici is None:
            from passcrop.sistem.algilama import YuzAlgilayici

            self._algilayici = YuzAlgilayici()
        return self._algilayici

    def ac_iste(self):
        uzantilar = " ".join(f"*{u}" for u in OKUNAN_UZANTILAR)
        yol, _ = QFileDialog.getOpenFileName(self, D("ac.baslik"), "", D("ac.filtre", uzantilar=uzantilar))
        if yol:
            self.ac(Path(yol))

    def ac(self, yol: Path):
        """Open one photo. That ends batch work: the queue and what was done on its photos are dropped."""
        if self._is is not None or self._toplu_is is not None:
            return
        self._kuyruk, self._kuyruk_sira = [], -1
        self._kuyruk_cubugunu_guncelle()
        self._ac(yol)

    def _ac(self, yol: Path):
        self._ac_eylemi.setEnabled(False)
        self._ac_dugmesi.setEnabled(False)
        self._durum.setText(D("durum.aciliyor"))
        self._is = AcmaIsi(yol, self._algilayici_al, self)
        self._is.bitti.connect(self._acildi)
        self._is.sorun.connect(self._acilamadi)
        self._is.finished.connect(self._is_bitti)
        self._is.start()

    def _is_bitti(self):
        self._is.deleteLater()
        self._is = None
        self._ac_eylemi.setEnabled(True)
        self._ac_dugmesi.setEnabled(True)
        if self._kuyruk_sorunu:
            kod, self._kuyruk_sorunu = self._kuyruk_sorunu, ""
            self._kuyruktan_cikar(kod)

    def _acilamadi(self, kod: str):
        self._durum.setText(D("durum.hazir"))
        if self._kuyruk:
            self._kuyruk_sorunu = kod  # told once the worker has ended (_is_bitti): the queue moves on from there
            return
        QMessageBox.warning(self, D("uygulama.ad"), D(f"goruntu.hata.{kod}"))

    def _acildi(self, sonuc: AcmaSonucu):
        self._bgr = sonuc.bgr
        self._kucuk, self._kucuk_olcek = goruntu.kucult(sonuc.bgr, goruntu.EKRAN_KOPYASI)
        self._son_is_parcacigi = sonuc.is_parcacigi

        def oturum_kur() -> Oturum:
            return Oturum(yol=sonuc.yol, genislik=sonuc.bgr.shape[1], yukseklik=sonuc.bgr.shape[0], yuz=sonuc.yuz,
                          yuz_sayisi=sonuc.yuz_sayisi, olcu=self._secili_olcu(), dpi=self._dpi.currentData())

        try:
            self._oturum, reddedilen = oturum_kur(), False
        except GoruntuHatasi:  # one of the user's own sizes without the licence proof: the photo opens with a document size
            self._belge_olcusunu_sec()
            self._oturum, reddedilen = oturum_kur(), True
        if self._kuyruk:
            durum_uygula(self._oturum, self._kuyruk[self._kuyruk_sira].durum)  # back to a photo of the queue
        self._tuval.goster(pixmap_yap(self._kucuk), self._oturum)
        self._sayfalar.setCurrentIndex(1)
        for eylem in (self._fotograf_eylemi, self._sayfa_eylemi):
            eylem.setEnabled(True)
        self._pro.etkinlestir("yerlesim", True)
        self._durum.setText(D("durum.hazir"))
        self._sart_onayli = None
        self._sablonu_goster()
        self._denetim_alani.sifirla()
        self._yenile()
        self._tuval.setFocus()
        if reddedilen:
            self._pro_reddedildi(Ozellik.OZEL_OLCU)

    @staticmethod
    def _birakilan_dosyalar(olay) -> list[Path]:
        return [Path(u.toLocalFile()) for u in olay.mimeData().urls() if u.isLocalFile()]

    def dragEnterEvent(self, olay):
        yollar = self._birakilan_dosyalar(olay)
        if any(y.suffix.lower() in OKUNAN_UZANTILAR for y in yollar) and self._is is None and self._toplu_is is None:
            olay.acceptProposedAction()

    def dropEvent(self, olay):
        yollar = self._birakilan_dosyalar(olay)
        if len(yollar) == 1:
            self.ac(yollar[0])
        elif acik_mi(Ozellik.TOPLU_ISLEM):
            self.kuyruk_ac(yollar)
        else:
            # Several photos at once is batch work (Pro): none is opened and one sentence says why; no offer, the
            # drop was not a question about Pro. Shown once the drop has ended, or Explorer would wait for the box.
            QTimer.singleShot(0, lambda: QMessageBox.information(self, D("uygulama.ad"), D("toplu.surukle.pro")))

    # --- template, guide line, corrections ---

    def _secili_olcu(self):
        return next(o for o in (*self._olculer, *self._ozel_olculer) if o.kod == self._sablon.currentData())

    @staticmethod
    def olcu_adi(o) -> str:
        """Name of a size: the user's own for a size they defined, otherwise from the language files."""
        return o.ad or D(o.ad_anahtari)

    def _sablonlari_doldur(self, secili: str | None) -> None:
        """Document sizes, then general ones, then the user's own. Without Pro the user's sizes stay in the list,
        passive: they are never deleted, only not usable."""
        self._sablon.blockSignals(True)
        self._sablon.clear()
        onceki = None
        for o in (*self._olculer, *self._ozel_olculer):
            if onceki is not None and o.tur != onceki:
                self._sablon.insertSeparator(self._sablon.count())
            onceki = o.tur
            self._sablon.addItem(self.olcu_adi(o), o.kod)
            if o.tur == "ozel" and not acik_mi(Ozellik.OZEL_OLCU):
                self._sablon.model().item(self._sablon.count() - 1).setEnabled(False)
        sira = self._sablon.findData(secili)
        if sira < 0 or not self._sablon.model().item(sira).isEnabled():
            sira = self._sablon.findData(self._olculer[0].kod)
        self._sablon.setCurrentIndex(sira)
        self._sablon.blockSignals(False)

    # --- sizes the user defines (Pro) ---

    def _ozel_olculeri_oku(self) -> list:
        bulunan = []
        for kayit in ayarlar.al("ozel_olculer") or []:
            try:
                bulunan.append(olculer.ozel_olcu(kayit["kod"], kayit))
            except (ValueError, KeyError, TypeError) as hata:
                # a damaged entry never stops the program; the name the user gave it is not logged
                _log.warning("ozel olcu okunamadi: %s", type(hata).__name__)
        return bulunan

    def _ozel_komutlarini_guncelle(self) -> None:
        self._ozel_sil_eylemi.setEnabled(acik_mi(Ozellik.OZEL_OLCU) and self._secili_olcu().tur == "ozel")

    def ozel_olcu_ekle(self, kayit: dict) -> None:
        """Add a size the user defined, store it and choose it. Raises ValueError naming the wrong field."""
        if not acik_mi(Ozellik.OZEL_OLCU):
            return
        numaralar = [int(o.kod.split("_")[1]) for o in self._ozel_olculer]
        yeni = olculer.ozel_olcu(f"ozel_{max(numaralar, default=0) + 1}", kayit)
        self._ozel_olculer.append(yeni)
        self._ozel_olculeri_yaz()
        self._sablonlari_doldur(yeni.kod)
        self._sablon_degisti()

    def ozel_olcu_sil(self) -> None:
        secili = self._secili_olcu()
        if secili.tur != "ozel" or not acik_mi(Ozellik.OZEL_OLCU):
            return
        self._ozel_olculer.remove(secili)
        self._ozel_olculeri_yaz()
        self._sablonlari_doldur(None)
        self._sablon_degisti()

    def _ozel_olculeri_yaz(self) -> None:
        ayarlar.ata("ozel_olculer", [olculer.ozel_kayit(o) for o in self._ozel_olculer])
        ayarlar.kaydet()

    def ozel_olcu_ekle_iste(self):
        if not acik_mi(Ozellik.OZEL_OLCU):
            return
        from passcrop.arayuz.ozel_olcu_penceresi import OzelOlcuPenceresi

        pencere = OzelOlcuPenceresi(self)
        if pencere.exec() == OzelOlcuPenceresi.DialogCode.Accepted:
            self.ozel_olcu_ekle(pencere.kayit())

    def ozel_olcu_sil_iste(self):
        secili = self._secili_olcu()
        if secili.tur != "ozel" or not acik_mi(Ozellik.OZEL_OLCU):
            return
        kutu = QMessageBox(QMessageBox.Icon.Question, D("uygulama.ad"), D("ozel.sil.soru", ad=secili.ad), parent=self)
        sil = kutu.addButton(D("ozel.sil.sil"), QMessageBox.ButtonRole.AcceptRole)
        vazgec = kutu.addButton(D("ozel.sil.vazgec"), QMessageBox.ButtonRole.RejectRole)
        kutu.setDefaultButton(vazgec)
        kutu.setEscapeButton(vazgec)
        kutu.exec()
        if kutu.clickedButton() is sil:
            self.ozel_olcu_sil()

    def _sablon_degisti(self):
        ayarlar.ata("sablon", self._sablon.currentData())
        self._ozel_komutlarini_guncelle()
        if self._oturum is not None:
            reddedilen = False
            try:
                self._oturum.sablon_sec(self._secili_olcu())
            except GoruntuHatasi:  # one of the user's own sizes without the licence proof: back to a document size
                self._belge_olcusunu_sec()
                self._oturum.sablon_sec(self._secili_olcu())
                reddedilen = True
            self._sart_onayli = None
            self._sablonu_goster()
            self._denetim_alani.sifirla()
            self._yenile()
            if reddedilen:
                self._pro_reddedildi(Ozellik.OZEL_OLCU)

    def _belge_olcusunu_sec(self) -> None:
        """Put the first document size in use without telling anyone (the caller goes on with it)."""
        self._sablon.blockSignals(True)
        self._sablon.setCurrentIndex(self._sablon.findData(self._olculer[0].kod))
        self._sablon.blockSignals(False)
        ayarlar.ata("sablon", self._sablon.currentData())
        self._ozel_komutlarini_guncelle()

    def kullanim_metni(self) -> str:
        """The source's usage conditions for the chosen template: heading, our summary, the source's own words and,
        where there is one, our remark on what the program does about them. Empty when the source has none."""
        o = self._secili_olcu()
        if not o.kullanim_notu:
            return ""
        satirlar = [D(f"panel.kullanim.{o.kullanim_durumu}"), *self._sart_ozeti(o), *(f"“{n}”" for n in o.kullanim_notu)]
        if var_mi(f"sablon.{o.kod}.sart_notu"):
            # what the program does and does not do about this condition: after the condition it speaks of
            satirlar.append(D(f"sablon.{o.kod}.sart_notu"))
        return "\n".join(satirlar)

    @staticmethod
    def _sart_ozeti(o) -> list[str]:
        """Our one-sentence summary of a source's warning in the interface language (the quotes may be in another
        language); the source's words always follow it unchanged."""
        return [D(f"sablon.{o.kod}.ozet")] if var_mi(f"sablon.{o.kod}.ozet") else []

    def _sablonu_goster(self):
        o = self._secili_olcu()
        yerel = QLocale()
        satirlar = [D("panel.boyut", en=yerel.toString(float(o.genislik_mm), "g", 4), boy=yerel.toString(float(o.yukseklik_mm), "g", 4))]
        if o.tur == "genel":
            satirlar.append(D("panel.genel_notu"))
        elif o.tur == "ozel":
            satirlar.append(D("panel.ozel_notu"))
        else:
            # the month as a word: a short date like 10/12/26 reads as two different days depending on the country
            tarih = yerel.toString(QDate.fromString(o.kontrol_tarihi, Qt.DateFormat.ISODate), "d MMMM yyyy")
            satirlar.append(D("panel.kaynak", alan=urlsplit(o.kaynak_url).netloc, tarih=tarih))
        if var_mi(f"sablon.{o.kod}.not"):
            # our own remark on the source (its age, a second source, what the program does not do)
            satirlar.append(D(f"sablon.{o.kod}.not"))
        self._sablon_bilgi.setText("\n".join(satirlar))
        self._kullanim.setText(self.kullanim_metni())
        uyarili = bool(o.kullanim_notu) and o.kullanim_durumu == "uyari"
        self._sartlar.setVisible(bool(o.kullanim_notu) and not uyarili)
        self._sartlar.setChecked(False)  # every size starts folded
        self._kullanim.setVisible(uyarili)
        if o.tur == "ozel":
            # no source to quote and no rule to speak of: only the range the user entered, or none
            self._kilavuz.setText(D(f"kilavuz.ozel.{o.bas_tanimi or 'aralik_yok'}"))
        elif o.bas_tanimi == "tepe":
            self._kilavuz.setText(D("kilavuz.tepe", soz=o.bas_kaynak_sozu))
        else:
            self._kilavuz.setText(D(f"kilavuz.{o.bas_tanimi or 'genel'}"))

    def _sartlari_ac(self, acik: bool):
        self._sartlar.setArrowType(Qt.ArrowType.DownArrow if acik else Qt.ArrowType.RightArrow)
        self._kullanim.setVisible(acik)

    def _cizgiyi_onayla(self):
        self._oturum.cizgi_onayla()
        self._yenile()

    def _ayarla(self, islem: str, *degerler):
        if self._oturum is not None:
            getattr(self._oturum, islem)(*degerler)
            self._yenile()

    def _dpi_degisti(self):
        ayarlar.ata("dpi", self._dpi.currentData())
        if self._oturum is not None:
            self._oturum.dpi = self._dpi.currentData()
            self._yenile()

    def _yenile(self):
        o = self._oturum
        if o is None:
            return
        onizleme = goruntu.denetim_onizlemesi(self._kucuk, self._kucuk_olcek, o.cerceve())
        oran = self.devicePixelRatioF()
        kenar = round(_ONIZLEME_KUTUSU * oran)
        resim = pixmap_yap(onizleme).scaled(kenar, kenar, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
        resim.setDevicePixelRatio(oran)
        self._onizleme.setPixmap(resim)
        self._fon = goruntu.fon_sapmasi(onizleme)
        self._bulgular = o.bulgular(self._fon)
        self._denetim_alani.goster(self._bulgular)
        yerel = QLocale()
        self._ozet.setText(D("denetim.ozet",
                             uyari=yerel.toString(sum(1 for b in self._bulgular if b.durum in UYARI_DURUMLARI)),
                             bilgi=yerel.toString(sum(1 for b in self._bulgular if b.durum == denetim.BILGI))))
        self._onayla.setEnabled(o.yuz_var and not o.cizgi_onayli)
        for dugme in self._cizgi_dugmeleri:
            dugme.setEnabled(o.yuz_var)
        if not o.yuz_var:
            self._kilavuz_durumu.setText(D("kilavuz.yuz_yok"))
        else:
            self._kilavuz_durumu.setText(D("kilavuz.onayli" if o.cizgi_onayli else "kilavuz.onaysiz"))
        self._tuval.update()

    # --- export ---

    def _kaydetme_onayi(self) -> bool:
        """Saving is never blocked and never silent: what needs a look is listed first, and the user decides.

        What is wrong with this photo (frame outside the photo, head out of range, ...) is asked at every save. A
        condition of the size's source on its own is asked once for the photo and the size; it stays in view in the
        panel. The same box at every save would teach clicking through it, and a real problem would get lost."""
        o = self._oturum.olcu
        foto = [bulgu_metni(b) for b in self._bulgular if b.kod != "kullanim" and b.durum in UYARI_DURUMLARI]
        sart = list(o.kullanim_notu) if o.kullanim_notu and o.kullanim_durumu == "uyari" else []
        if not foto and (not sart or self._sart_onayli == o.kod):
            return True
        bolumler = []
        if foto:
            bolumler.append(D("kaydet.uyari.foto") + "\n" + "\n".join(f"• {metin}" for metin in foto))
        if sart:
            bolumler.append("\n".join([D("kaydet.uyari.sart"), *self._sart_ozeti(o), *(f"• “{cumle}”" for cumle in sart)]))
        kutu = QMessageBox(QMessageBox.Icon.Warning, D("uygulama.ad"), D("kaydet.uyari.giris"), parent=self)
        kutu.setInformativeText("\n\n".join(bolumler))
        kaydet = kutu.addButton(D("kaydet.uyari.kaydet"), QMessageBox.ButtonRole.AcceptRole)
        geri = kutu.addButton(D("kaydet.uyari.geri"), QMessageBox.ButtonRole.RejectRole)
        kutu.setDefaultButton(geri)
        kutu.setEscapeButton(geri)
        kutu.exec()
        if kutu.clickedButton() is not kaydet:
            return False
        if sart:
            self._sart_onayli = o.kod
        return True

    def _hedef_sor(self, baslik: str, ad: str) -> Path | None:
        onerilen = self._oturum.yol.with_name(ad)
        yol, _ = QFileDialog.getSaveFileName(self, baslik, str(onerilen), D("kaydet.filtre"))
        return Path(yol) if yol else None

    def fotograf_yaz(self, hedef: Path) -> None:
        o = self._oturum
        goruntu.jpg_yaz(goruntu.fotograf(self._bgr, o.cerceve(), o.dpi), hedef, o.dpi, ozgun=o.yol)

    def sayfa_yaz(self, hedef: Path) -> None:
        o = self._oturum
        foto = goruntu.fotograf(self._bgr, o.cerceve(), o.dpi)
        sayfa = baski.yerlesim(o.olcu.genislik_mm, o.olcu.yukseklik_mm)
        goruntu.jpg_yaz(goruntu.sayfa_ciz(foto, sayfa, o.dpi), hedef, o.dpi, ozgun=o.yol)

    def _kaydet(self, baslik: str, ad: str, yaz) -> None:
        if self._oturum is None or not self._kaydetme_onayi():
            return
        hedef = self._hedef_sor(baslik, ad)
        if hedef is None:
            return
        try:
            yaz(hedef)
        except GoruntuHatasi as hata:
            _log.info("kaydedilemedi: %s", hata.kod)
            QMessageBox.warning(self, D("uygulama.ad"), D(f"goruntu.hata.{hata.kod}"))
            return
        _log.info("kaydedildi: %s dpi=%d", self._oturum.olcu.kod, self._oturum.dpi)
        self._durum.setText(D("durum.kaydedildi"))

    # --- batch work (Pro) ---

    def coklu_ac_iste(self):
        if not acik_mi(Ozellik.TOPLU_ISLEM):
            return
        uzantilar = " ".join(f"*{u}" for u in OKUNAN_UZANTILAR)
        yollar, _ = QFileDialog.getOpenFileNames(self, D("toplu.ac.baslik"), "", D("ac.filtre", uzantilar=uzantilar))
        if yollar:
            self.kuyruk_ac([Path(y) for y in yollar])

    def kuyruk_ac(self, yollar: list[Path]) -> None:
        """Start batch work on these photos: the first one is opened, the others wait their turn."""
        if not yollar or not acik_mi(Ozellik.TOPLU_ISLEM) or self._is is not None or self._toplu_is is not None:
            return
        self._kuyruk = [KuyrukOgesi(yol) for yol in dict.fromkeys(Path(y) for y in yollar)]  # a file once only
        self._kuyruk_sira, self._toplu_sart_onayli = -1, None
        self.kuyruk_git(0)

    def kuyruk_git(self, sira: int) -> None:
        if not 0 <= sira < len(self._kuyruk) or not acik_mi(Ozellik.TOPLU_ISLEM):
            return
        if self._is is not None or self._toplu_is is not None:
            return
        self._kuyruk_durumunu_sakla()
        self._kuyruk_sira = sira
        self._kuyruk_cubugunu_guncelle()
        self._ac(self._kuyruk[sira].yol)

    def _kuyruk_cubugunu_guncelle(self) -> None:
        """The queue bar follows the queue. Without Pro (it ended while a queue was open) the queue is kept and the
        bar stays in view, passive: nothing the user had is thrown away."""
        acik = acik_mi(Ozellik.TOPLU_ISLEM)
        self._kuyruk_cubugu.setVisible(bool(self._kuyruk))
        self._pro.etkinlestir("hepsini_kaydet", bool(self._kuyruk))
        if self._kuyruk:
            yerel, sira = QLocale(), self._kuyruk_sira
            self._kuyruk_etiketi.setText(D("toplu.kuyruk", sira=yerel.toString(sira + 1),
                                           toplam=yerel.toString(len(self._kuyruk))))
            self._onceki.setEnabled(acik and sira > 0)
            self._sonraki.setEnabled(acik and sira < len(self._kuyruk) - 1)
            self._hepsini_dugmesi.setEnabled(acik)

    def _kuyruk_durumunu_sakla(self) -> None:
        """Keep the work done on the open photo with its place in the queue."""
        if 0 <= self._kuyruk_sira < len(self._kuyruk) and self._oturum is not None:
            oge = self._kuyruk[self._kuyruk_sira]
            if oge.yol == self._oturum.yol:  # never the work on one photo under another's name
                oge.durum = durum_al(self._oturum)

    def _kuyruktan_cikar(self, kod: str) -> None:
        """The photo the queue moved to could not be opened: it leaves the queue and the user is told which one and
        why. The window stays on the photo it shows if that one is in the queue, otherwise it moves on."""
        sira = self._kuyruk_sira
        oge = self._kuyruk.pop(sira)
        QMessageBox.warning(self, D("uygulama.ad"), D("toplu.acilamadi", ad=oge.yol.name, neden=D(f"goruntu.hata.{kod}")))
        acik = self._oturum.yol if self._oturum is not None else None
        self._kuyruk_sira = next((i for i, k in enumerate(self._kuyruk) if k.yol == acik), -1)
        if self._kuyruk and self._kuyruk_sira < 0:
            self.kuyruk_git(min(sira, len(self._kuyruk) - 1))
        else:
            self._kuyruk_cubugunu_guncelle()

    def hepsini_kaydet(self):
        """Prepare every photo of the queue off this thread, with a progress window that can cancel; what needs a
        look is asked afterwards, before anything is written."""
        if not self._kuyruk or not acik_mi(Ozellik.TOPLU_ISLEM) or self._is is not None or self._toplu_is is not None:
            return
        self._kuyruk_durumunu_sakla()
        self._ilerleme = IlerlemePenceresi(len(self._kuyruk), self)
        self._toplu_is = HazirlamaIsi(self._kuyruk, self._secili_olcu(), self._dpi.currentData(), self._algilayici_al, self)
        self._toplu_is.ilerleme.connect(self._ilerleme.ilerle)
        self._ilerleme.rejected.connect(self._toplu_is.iptal)  # Cancel, Esc, closing the progress window
        self._toplu_is.bitti.connect(self._toplu_hazir)
        self._ilerleme.open()
        self._toplu_is.start()

    def _toplu_isi_bitir(self):
        is_, self._toplu_is = self._toplu_is, None
        is_.wait()
        is_.deleteLater()
        return is_

    def _toplu_hazir(self, hazirlar: list):
        is_ = self._toplu_isi_bitir()
        self._son_is_parcacigi = is_.is_parcacigi
        self._ilerleme.hide()
        self._ilerleme.deleteLater()
        self._ilerleme = None
        if is_.pro_reddi:
            self._durum.setText(D("durum.hazir"))
            self._pro_reddedildi(Ozellik.TOPLU_ISLEM)
            return
        if is_.iptal_edildi:
            self._durum.setText(D("toplu.iptal_edildi"))
            return
        yazilacak = self._toplu_sor(hazirlar, is_.olcu)
        klasor = self._klasor_sor() if yazilacak else None
        if klasor is None:
            return
        self._durum.setText(D("toplu.yaziliyor"))
        isler = [(hazirlar[sira].jpeg, cikti_adi(hazirlar[sira].yol, is_.olcu.kod)) for sira in yazilacak]
        self._toplu_is = YazmaIsi(isler, klasor, self)
        self._toplu_is.bitti.connect(self._toplu_yazildi)
        self._toplu_is.start()

    def _toplu_sor(self, hazirlar: list, olcu) -> list[int]:
        """Which photos of the queue to write (their places in it). Asked whenever a photo needs a look. No button
        saves "everything anyway": the one that writes photos with warnings says how many they are."""
        o, yerel = ozet(hazirlar), QLocale()
        sart = list(olcu.kullanim_notu) if olcu.kullanim_notu and olcu.kullanim_durumu == "uyari" else []
        if not (o["uyarili"] or o["acilamayan"] or o["onaysiz"] or (sart and self._toplu_sart_onayli != olcu.kod)):
            return o["temiz"]

        def n(sayi: int) -> str:
            return yerel.toString(sayi)

        def foto(sira: int) -> str:
            return D("toplu.ozet.foto", sira=n(sira + 1), ad=hazirlar[sira].yol.name)

        bolumler = []
        if o["uyarili"]:
            satirlar = [D("toplu.ozet.uyarili", adet=n(len(o["uyarili"])))]
            for sira in o["uyarili"]:
                satirlar.append(foto(sira))
                satirlar += [f"    • {bulgu_metni(b)}" for b in hazirlar[sira].bulgular
                             if b.kod != "kullanim" and b.durum in UYARI_DURUMLARI]
            bolumler.append("\n".join(satirlar))
        if o["onaysiz"]:
            bolumler.append("\n".join([D("toplu.ozet.onaysiz", adet=n(len(o["onaysiz"]))), *map(foto, o["onaysiz"])]))
        if o["acilamayan"]:
            satirlar = [D("toplu.ozet.acilamayan", adet=n(len(o["acilamayan"])))]
            satirlar += [D("toplu.ozet.acilamayan_foto", sira=n(sira + 1), ad=hazirlar[sira].yol.name,
                           neden=D(f"goruntu.hata.{hazirlar[sira].sorun}")) for sira in o["acilamayan"]]
            bolumler.append("\n".join(satirlar))
        if sart:
            bolumler.append("\n".join([D("kaydet.uyari.sart"), *self._sart_ozeti(olcu), *(f"• “{cumle}”" for cumle in sart)]))

        yazilabilir = sorted(o["temiz"] + o["uyarili"])
        secenekler = []
        if o["uyarili"]:
            secenekler.append((D("toplu.ozet.hepsini", toplam=n(len(yazilabilir)), uyarili=n(len(o["uyarili"]))), yazilabilir))
            if o["temiz"]:
                secenekler.append((D("toplu.ozet.temizleri", adet=n(len(o["temiz"]))), o["temiz"]))
        elif o["temiz"]:
            secenekler.append((D("toplu.ozet.kaydet", adet=n(len(o["temiz"]))), o["temiz"]))
        pencere = OzetPenceresi(D("toplu.ozet.giris", toplam=n(len(hazirlar))), bolumler, secenekler, self)
        pencere.exec()
        pencere.deleteLater()
        if pencere.secilen and sart:
            self._toplu_sart_onayli = olcu.kod
        return pencere.secilen

    def _klasor_sor(self) -> Path | None:
        klasor = QFileDialog.getExistingDirectory(self, D("toplu.klasor.baslik"), str(self._kuyruk[0].yol.parent))
        return Path(klasor) if klasor else None

    def _toplu_yazildi(self, yazilan: int, yazilamayan: int):
        is_ = self._toplu_isi_bitir()
        yerel = QLocale()
        self._durum.setText(D("toplu.kaydedildi", adet=yerel.toString(yazilan)))
        if is_.pro_reddi:  # the files not written are not a disk problem: the note says why, no error box
            self._pro_reddedildi(Ozellik.TOPLU_ISLEM)
        elif yazilamayan:
            QMessageBox.warning(self, D("uygulama.ad"), D("toplu.yazilamadi", adet=yerel.toString(yazilamayan)))

    # --- sheet layout (Pro) ---

    def sepete_ekle(self) -> None:
        """Put the framed photo, as it is now, on the sheet being laid out: rendered at both print resolutions, with
        what the checklist says about it at each. Only in memory; the tray is emptied when this window closes."""
        o = self._oturum
        if o is None or not acik_mi(Ozellik.SAYFA_YERLESIMI):
            return
        cerceve, olcu = o.cerceve(), o.olcu
        # with one of the user's own sizes this can raise GoruntuHatasi("pro") (Katman 3): the layout window, which
        # calls this, closes itself and the note is shown from yerlesim_ac
        uyarilar = {dpi: [bulgu_metni(b) for b in replace(o, dpi=dpi).bulgular(self._fon)
                          if b.kod != "kullanim" and b.durum in UYARI_DURUMLARI] for dpi in COZUNURLUKLER}
        uyarili = bool(olcu.kullanim_notu) and olcu.kullanim_durumu == "uyari"
        sart = [*self._sart_ozeti(olcu), *(f"• “{cumle}”" for cumle in olcu.kullanim_notu)] if uyarili else []
        self._sepet.append(SepetOgesi(
            ad=self.olcu_adi(olcu), olcu=olcu.kod, genislik_mm=olcu.genislik_mm, yukseklik_mm=olcu.yukseklik_mm,
            fotolar={dpi: goruntu.fotograf(self._bgr, cerceve, dpi) for dpi in COZUNURLUKLER},
            uyarilar=uyarilar, sart=sart, kaynak=o.yol))

    def yerlesim_ac(self):
        if acik_mi(Ozellik.SAYFA_YERLESIMI):
            ekle = self.sepete_ekle if self._oturum is not None else None
            pencere = SayfaPenceresi(self._sepet, self._dpi.currentData(), ekle, self)
            pencere.exec()
            if pencere.pro_reddi is not None:  # the engine refused inside the window: it closed itself, the tray stays
                self._pro_reddedildi(pencere.pro_reddi)

    def fotograf_kaydet(self):
        if self._oturum is not None:
            self._kaydet(D("kaydet.baslik.fotograf"), f"passcrop-{self._oturum.olcu.kod}.jpg", self.fotograf_yaz)

    def sayfa_kaydet(self):
        if self._oturum is not None:
            self._kaydet(D("kaydet.baslik.sayfa"), f"passcrop-{self._oturum.olcu.kod}-10x15.jpg", self.sayfa_yaz)

    # --- other windows ---

    def _ayarlari_ac(self):
        from passcrop.arayuz.ayarlar_penceresi import AyarlarPenceresi

        AyarlarPenceresi(self).exec()

    def _konu_ac(self, konu: str):
        from passcrop.arayuz.yardim_penceresi import yardim_ac

        yardim_ac(konu, self)

    def _kilavuz_ac(self):
        self._konu_ac("fotograf" if self._oturum is not None else "baslarken")

    # --- Pro ---

    def pro_sayfasini_ac(self):
        """Help > "Get Pro" and the note of the status line's label; only ever opened by the user. "I already have
        a key" is offered only when there is a licence window to open."""
        from passcrop.arayuz.pro_penceresi import ProPenceresi

        ProPenceresi(self, self.lisans_ac if self.lisans is not None else None).exec()

    def _pro_reddedildi(self, ozellik: Ozellik) -> None:
        """The engine refused a Pro job the commands had let through (Katman 3: the licence ended a moment ago, or
        the Pro decision does not match the certificate). No error box: the note of the locked feature, and the
        licence is looked at again so that the commands lock. Nothing the user has is touched."""
        _log.info("pro reddi: %s", ozellik.value)
        if self.lisans is not None:
            self.lisans.denetle()
        self._pro.balon_ac(ozellik)

    def _balon_bagi(self, konu: str):
        """The link under a Pro note: a help topic for a feature, the Pro page for the note of the edition label."""
        if konu == "pro":
            self.pro_sayfasini_ac()
        else:
            self._konu_ac(konu)

    # --- licence (6.5, 5.16.5) ---

    def lisans_ac(self, anahtar: str = ""):
        """The licence window. anahtar: from the one-click link; it fills the field and NEVER activates by itself
        ([M] 5.16.5). If the window is already open it is only filled and brought to the front."""
        from passcrop.arayuz.lisans_penceresi import LisansPenceresi

        if self.lisans is None:
            return
        if self._lisans_penceresi is not None:
            if anahtar:
                self._lisans_penceresi.anahtari_doldur(anahtar)
            self._lisans_penceresi.raise_()
            self._lisans_penceresi.activateWindow()
            return
        self._lisans_penceresi = LisansPenceresi(self.lisans, self, anahtar)
        try:
            self._lisans_penceresi.exec()
        finally:
            # deleted when closed: left alive it would stay connected to the watcher and run at every licence job
            self._lisans_penceresi.deleteLater()
            self._lisans_penceresi = None

    def _lisans_etiketi_tiklandi(self):
        if pro_mu():
            self.lisans_ac()
        else:
            self._pro.tanitim_ac()

    def _lisans_etiketini_guncelle(self):
        metin = D(f"durum.lisans.{self.lisans.son.durum.value}") if self.lisans.hazir else D("durum.lisans_denetleniyor")
        self._lisans_etiketi.setText(metin)
        self._lisans_etiketi.setToolTip(D("durum.lisans_ipucu"))
        self._lisans_etiketi.setAccessibleName(D("durum.lisans_erisim", durum=metin))

    def _lisans_degisti(self):
        self.pro_durumu_degisti()
        self._lisans_etiketini_guncelle()

    def pro_durumu_degisti(self) -> None:
        """The licence state changed while the program runs (the licence window calls this): every Pro command is
        rebuilt in its place, locked or open. What the user had stays: their own sizes in the list and an open
        queue, usable with Pro, passive without it."""
        self._pro.yenile()
        self._pro_al_eylemi.setVisible(not pro_mu())
        secili = self._sablon.currentData()
        self._sablonlari_doldur(secili)
        if self._sablon.currentData() != secili:
            self._sablon_degisti()  # the size in use was one of the user's own and is passive now
        else:
            self._ozel_komutlarini_guncelle()
        self._kuyruk_cubugunu_guncelle()

    def _sss_ac(self):
        from passcrop.baglantilar import sss_url

        webbrowser.open(sss_url())

    def _destek_ac(self):
        from passcrop.baglantilar import destek_postasi

        webbrowser.open(destek_postasi())

    def _hakkinda_ac(self):
        from passcrop.arayuz.hakkinda import HakkindaPenceresi

        HakkindaPenceresi(self).exec()

    # --- single instance ---

    def one_getir(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def one_getir_istegi(self):
        """A second start of the program knocked on the local channel: show this window instead. If that start
        came from the one-click activation link, its message carries the key; it is read when it arrives."""
        kanal = self.sender()
        soket = kanal.nextPendingConnection() if kanal is not None else None
        if soket is not None:
            soket.disconnected.connect(soket.deleteLater)
            soket.readyRead.connect(lambda: self.kanal_mesaji(bytes(soket.read(tek_ornek.AZAMI))))
        _log.info("ikinci acilis: pencere one getirildi")
        self.one_getir()

    def kanal_mesaji(self, veri: bytes) -> None:
        """A message of the single-instance channel. Only an activation key is acted on, and only after it passes
        the same check as a link given to this process: any local program can write to the channel. The key only
        fills the licence window; it is never logged."""
        if not veri.startswith(tek_ornek.ETKINLESTIR) or self.lisans is None:
            return
        from passcrop.lisans_istemcisi import lisans, urun_ayari

        try:
            aday = veri[len(tek_ornek.ETKINLESTIR):].decode("ascii")
        except UnicodeDecodeError:
            return
        bag = f"{lisans.BAGLANTI_SEMA_ONEKI}{urun_ayari.SITE_KODU}://etkinlestir?anahtar={aday}"
        anahtar = lisans.baglanti_anahtari([bag], urun_ayari.URUN)
        if anahtar:
            _log.info("etkinlestirme_bagi alindi")
            QTimer.singleShot(0, lambda: self.lisans_ac(anahtar))  # the window opens once this message is done with

    # --- window geometry ---

    def _geometri_yukle(self):
        kayit = ayarlar.al("pencere")
        if not (isinstance(kayit, list) and len(kayit) == 4 and all(isinstance(v, int) for v in kayit)):
            return
        alan = QRect(*kayit)
        # the saved place is used only if it is still on a connected screen
        if any(ekran.availableGeometry().intersects(alan) for ekran in QGuiApplication.screens()):
            self.setGeometry(alan)

    def closeEvent(self, olay):
        self._sepet.clear()  # the photos waiting for a sheet exist in memory only and go with the window
        if isinstance(self._toplu_is, HazirlamaIsi):
            self._toplu_is.iptal()
        for is_ in (self._is, self._toplu_is):
            if is_ is not None:
                is_.wait(5000)
        if not self.isMaximized():
            g = self.geometry()
            ayarlar.ata("pencere", [g.x(), g.y(), g.width(), g.height()])
        ayarlar.kaydet()
        cikis("pencere_menusu")
        super().closeEvent(olay)
