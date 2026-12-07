"""Screenshots of the real windows for the interface checklist: every scale x language x theme.

The windows are real (the Windows platform plugin and style, not Qt's offscreen drawing), placed outside the
visible area and never activated; the mouse is not touched. Each scale needs its own process (the scale factor is
read once at start-up), so this script starts itself once per scale.

Every picture is also checked for clipped text: a label or button narrower than its text needs. The script ends
with exit code 1 if anything is clipped.

  python araclar/ekran_goruntuleri.py <output folder>

Files: <view>-<language>-<theme>-<scale>.png; views: bos (empty), calisma (photo open), uyari (a size whose source
restricts use, guide line confirmed), kilitli_menu (the File menu without Pro: locked commands with the badge),
kuyruk (Pro batch work: the queue bar above the photo), yuz_yok (a face too small to be found: the "no face was
found" line); at 100 % also kaydet_onayi (the question before saving),
yerlesim (the Pro sheet layout window), ozel_olcu (the Pro window for a size of the user's own), lisans_ucretsiz /
lisans_pro / lisans_bekliyor / lisans_koltuk_dolu (the licence window in four states), pro_balon (the note of a
locked command), pro_sayfasi (the Pro page), toplu_ilerleme and toplu_ozet (the progress window of batch work and
its question before saving), ayarlar, hakkinda, yardim and sagdan_sola (right-to-left layout). For views with a
photo the output says whether the whole checklist is in view.
The photo is the synthetic face of the tests (tests/veri/KAYNAK.md). The data folder is a temporary one.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
OLCEKLER = ("1", "1.25", "1.5", "2")
FOTO = KOK / "tests" / "veri" / "sentetik_1.jpg"


def kesik_metinler(pencere) -> list[str]:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel, QScrollArea, QScrollBar, QWidget

    bulunan = []
    for w in pencere.findChildren(QWidget):
        if not w.isVisibleTo(pencere):
            continue
        if isinstance(w, QScrollBar) and w.orientation() == Qt.Orientation.Horizontal:
            bulunan.append("yatay kaydirma cubugu gorunuyor")
        elif isinstance(w, QScrollArea) and w.widget() is not None and w.widget().width() > w.viewport().width():
            bulunan.append(f"kaydirma alani icerigi kesiyor: {w.widget().width()} > {w.viewport().width()}")
        elif isinstance(w, QComboBox) and w.sizeHint().width() > w.width() + 1:
            bulunan.append(f"acilir kutu: {w.currentText()[:50]!r} {w.sizeHint().width()} > {w.width()}")
        elif isinstance(w, QLabel) and w.text() and (w.pixmap() is None or w.pixmap().isNull()):
            if w.wordWrap():
                if w.heightForWidth(w.width()) > w.height() + 1:
                    bulunan.append(f"etiket (satir sigmiyor): {w.text()[:50]!r}")
            elif w.sizeHint().width() > w.width() + 1:
                bulunan.append(f"etiket: {w.text()[:50]!r} {w.sizeHint().width()} > {w.width()}")
        elif isinstance(w, QAbstractButton) and w.text() and w.sizeHint().width() > w.width() + 1:
            bulunan.append(f"dugme: {w.text()[:50]!r} {w.sizeHint().width()} > {w.width()}")
    return bulunan


def tek_olcek(cikti: Path) -> int:
    veri = tempfile.TemporaryDirectory(prefix="passcrop-ekran-")
    os.environ["LOCALAPPDATA"] = veri.name
    sys.path.insert(0, str(KOK))

    from PySide6.QtCore import QLocale, Qt
    from PySide6.QtWidgets import QApplication

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv[:1])

    from passcrop import ayarlar
    from passcrop.arayuz.gelkansoft_tema import uygula
    from passcrop.yollar import ayarlar_dosyasi

    uygula(app)

    from passcrop import ozellikler
    from passcrop.arayuz.ana_pencere import AnaPencere
    from passcrop.arayuz.ayarlar_penceresi import AyarlarPenceresi, tema_uygula
    from passcrop.arayuz.hakkinda import HakkindaPenceresi
    from passcrop.arayuz.lisans_denetcisi import LisansDenetcisi
    from passcrop.arayuz.yardim_penceresi import YardimPenceresi
    from passcrop.ceviri import qt_ceviri_yukle, yukle
    from passcrop.lisans_istemcisi import etkinlestirme
    from passcrop.sistem import makine

    # The window is built the way the program builds it: with the licence watcher, as the installed program would
    # see things ("like a release", no key: the free edition). Nothing leaves this process: the registry copy of
    # the licence clock is kept in memory and the licence server's address is a local port nobody listens on.
    saat = {"deger": 0}
    makine.son_zaman_oku = lambda: saat["deger"]
    makine.son_zaman_yaz = lambda deger: saat.__setitem__("deger", int(deger))
    etkinlestirme.ADRES = "http://127.0.0.1:9/v1"
    os.environ["PASSCROP_YAYIN_GIBI"] = "1"
    denetci = LisansDenetcisi()
    denetci.baslat()
    ozellikler.kaydet_pro_sorgula(denetci.pro_acik)

    olcek = round(100 * app.primaryScreen().devicePixelRatio())
    kesik_sayisi = 0

    def isle(n=8):
        for _ in range(n):
            app.processEvents()

    def goster(pencere):
        pencere.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        pencere.move(-4000, -4000)
        pencere.show()
        isle()

    def cek(pencere, ad, dil, tema):
        nonlocal kesik_sayisi
        isle()
        resim = pencere.grab()
        if not resim.save(str(cikti / f"{ad}-{dil}-{tema}-{olcek}.png")):
            raise OSError(f"ekran goruntusu yazilamadi: {ad}-{dil}-{tema}-{olcek}.png")
        kesik = kesik_metinler(pencere)
        kesik_sayisi += len(kesik)
        liste = ""
        alan = getattr(pencere, "_denetim_alani", None)
        if alan is not None and alan.isVisibleTo(pencere):
            # reported, not judged: on a screen too small for the default window the list scrolls inside its box
            tam = alan.liste.height() <= alan.viewport().height()
            liste = (f", denetim listesi {'tamami gorunur' if tam else 'kendi icinde kayiyor'} "
                     f"({alan.liste.height()}/{alan.viewport().height()} px, {len(alan.liste.satirlar())} satir), "
                     f"tuval {pencere._tuval.width()}x{pencere._tuval.height()}")
        print(f"{ad}-{dil}-{tema}-{olcek}: pencere {pencere.width()}x{pencere.height()}, resim {resim.width()}x{resim.height()}, "
              f"kesik metin {len(kesik)}{liste}", flush=True)
        for satir in kesik:
            print("    " + satir, flush=True)

    def onay_penceresini_cek(pencere, dil, tema):
        """The question asked before saving, as the real box: shown, pictured, answered with "go back" (so nothing
        is written and no file dialog opens)."""
        from PySide6.QtWidgets import QMessageBox

        asil = QMessageBox.exec

        def cek_ve_don(kutu):
            goster(kutu)
            cek(kutu, "kaydet_onayi", dil, tema)
            kutu.buttons()[1].click()

        QMessageBox.exec = cek_ve_don
        try:
            pencere.fotograf_kaydet()
        finally:
            QMessageBox.exec = asil

    def yerlesim_penceresini_cek(pencere, dil, tema):
        """The sheet layout window (Pro) with two sizes on A4. Pro is switched on for this picture only, through the
        one question the licence will answer; nothing is saved."""
        from passcrop import ozellikler
        from passcrop.arayuz.sayfa_penceresi import SayfaPenceresi

        ozellikler.kaydet_pro_sorgula(lambda: True)
        try:
            pencere.sepete_ekle()
            pencere._sablon.setCurrentIndex(pencere._sablon.findData("tr_biyometrik"))
            isle()
            pencere.sepete_ekle()
            yerlesim = SayfaPenceresi(pencere._sepet, 300, pencere.sepete_ekle, pencere)
            yerlesim.kagit_sec("a4")
            yerlesim.adet_ata(0, 2)
            yerlesim.adet_ata(1, 4)
            goster(yerlesim)
            cek(yerlesim, "yerlesim", dil, tema)
            yerlesim.close()
        finally:
            pencere._sepet.clear()
            ozellikler.kaydet_pro_sorgula(denetci.pro_acik)

    def ozel_olcu_penceresini_cek(pencere, dil, tema):
        """The window that adds a size of the user's own (Pro), filled in with a head range; nothing is stored."""
        from passcrop.arayuz.ozel_olcu_penceresi import OzelOlcuPenceresi

        form = OzelOlcuPenceresi(pencere)
        form._ad.setText("40 × 50")
        form._en.setValue(40.0)
        form._boy.setValue(50.0)
        form._bas_var.setChecked(True)
        goster(form)
        cek(form, "ozel_olcu", dil, tema)
        form.close()

    def is_bitsin(pencere):
        son = time.monotonic() + 60
        while (pencere._is is not None or pencere._toplu_is is not None) and time.monotonic() < son:
            app.processEvents()
            time.sleep(0.002)

    def genis_foto(hedef: Path) -> None:
        """The test face with room around it (the recipe of the tests' `genis_foto`): no size warns about it, so the
        pictures of batch work can show photos with and without warnings."""
        import cv2
        import numpy as np

        yuz = cv2.imdecode(np.fromfile(str(FOTO), np.uint8), cv2.IMREAD_COLOR)
        tam = np.full((2200, 1800, 3), 235, np.uint8)
        tam[500:1524, 388:1412] = cv2.resize(yuz, (1024, 1024), interpolation=cv2.INTER_CUBIC)
        hedef.write_bytes(cv2.imencode(".jpg", tam)[1].tobytes())

    def uzak_foto(hedef: Path) -> None:
        """The test face small in a large picture, as in a full-length shot: smaller than the detector finds
        (deney/d19_sonuc.md), so the checklist shows its "no face was found" line."""
        import cv2
        import numpy as np

        yuz = cv2.imdecode(np.fromfile(str(FOTO), np.uint8), cv2.IMREAD_COLOR)
        tam = np.full((2200, 1800, 3), 235, np.uint8)
        tam[600:800, 800:1000] = cv2.resize(yuz, (200, 200), interpolation=cv2.INTER_AREA)
        hedef.write_bytes(cv2.imencode(".jpg", tam)[1].tobytes())

    def toplu_islemi_cek(pencere, dil, tema):
        """Batch work (Pro): the queue bar above the photo at every scale; at 100 % also the progress window as it
        opens and the question before saving, answered with "go back" (nothing is written). Three people from the
        same test photo: the first confirmed, the second moved out of the photo, the third left as placed. Pro is
        switched on for these pictures only."""
        from passcrop import ozellikler
        from passcrop.arayuz import toplu

        klasor = Path(veri.name) / f"kuyruk-{dil}-{tema}"
        klasor.mkdir()
        yollar = [klasor / ad for ad in ("ayse.jpg", "baris.jpg", "cagla.jpg")]
        genis_foto(yollar[0])
        for yol in yollar[1:]:
            yol.write_bytes(yollar[0].read_bytes())
        asil_exec, asil_ac = toplu.OzetPenceresi.exec, toplu.IlerlemePenceresi.open

        def ilerlemeyi_cek(kutu):
            kutu.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            asil_ac(kutu)  # the worker starts only after this returns: the window is pictured as it opens
            cek(kutu, "toplu_ilerleme", dil, tema)

        def ozeti_cek(kutu):
            goster(kutu)
            cek(kutu, "toplu_ozet", dil, tema)
            kutu._dugmeler[-1].click()

        ozellikler.kaydet_pro_sorgula(lambda: True)
        toplu.OzetPenceresi.exec, toplu.IlerlemePenceresi.open = ozeti_cek, ilerlemeyi_cek
        try:
            pencere.kuyruk_ac(yollar)
            is_bitsin(pencere)
            pencere._onayla.click()
            pencere._sonraki.click()
            is_bitsin(pencere)
            pencere._ayarla("kaydir", 60.0, 0.0)
            cek(pencere, "kuyruk", dil, tema)
            if olcek == 100:
                pencere.hepsini_kaydet()
                is_bitsin(pencere)
        finally:
            toplu.OzetPenceresi.exec, toplu.IlerlemePenceresi.open = asil_exec, asil_ac
            ozellikler.kaydet_pro_sorgula(denetci.pro_acik)

    def lisans_pencerelerini_cek(pencere, dil, tema):
        """The licence window in four states: free, Pro just activated, waiting for the internet, seats full. The
        states are put into the watcher by hand (no server, no real key: the key in the field is a made-up text);
        the window draws them as it would after the corresponding answer."""
        from passcrop.arayuz.lisans_penceresi import LisansPenceresi
        from passcrop.lisans_istemcisi import lisans
        from passcrop.lisans_istemcisi.etkinlestirme import Cevap
        from passcrop.lisans_istemcisi.lisans import Durum, LisansDosyasi

        ornek = "PC-1-ORNEK-ANAHTAR-GERCEK-DEGIL"
        onceki = (denetci.son, denetci.son_cevap, denetci.hazir)
        try:
            for ad, durum, cevap, sonuc in (
                    ("ucretsiz", Durum.UCRETSIZ, None, None),
                    ("pro", Durum.PRO, Cevap(belge="-", koltuk=3, kullanilan=1), "etkinlesti"),
                    ("bekliyor", Durum.BEKLIYOR, Cevap(ulasilamadi=True), "ulasilamadi"),
                    ("koltuk_dolu", Durum.BEKLIYOR, Cevap(sebep="koltuk_dolu", koltuk=3, kullanilan=3), "koltuk_dolu")):
                anahtarli = durum is not Durum.UCRETSIZ
                denetci.depo.yaz(LisansDosyasi(anahtar=ornek if anahtarli else ""))
                denetci.son, denetci.son_cevap, denetci.hazir = lisans.Sonuc(durum, 0, koltuk=3 if anahtarli else 0), cevap, True
                w = LisansPenceresi(denetci, pencere, ornek if anahtarli else "")
                if sonuc:
                    w._sonuc(sonuc, cevap)
                goster(w)
                cek(w, f"lisans_{ad}", dil, tema)
                w.close()
                w.deleteLater()
        finally:
            denetci.depo.yaz(LisansDosyasi())
            denetci.son, denetci.son_cevap, denetci.hazir = onceki
            isle()

    def pro_goruntulerini_cek(pencere, dil, tema):
        """Pro without a licence: the File menu with its locked commands at every scale; at 100 % also the note of a
        locked command and the Pro page. The menu and the note are pop-ups: shown, Qt would move the menu onto the
        visible screen and both would take the keyboard and the mouse, so they are drawn without being shown (by
        the same platform style and palette as on screen). The Pro page is an ordinary window and is shown."""
        from passcrop.arayuz.pro_kapisi import Balon
        from passcrop.arayuz.pro_penceresi import ProPenceresi
        from passcrop.ceviri import D
        from passcrop.ozellikler import YARDIM_KONUSU, Ozellik

        dosya = pencere.menuBar().actions()[0].menu()
        dosya.ensurePolished()
        dosya.resize(dosya.sizeHint())
        dosya.setActiveAction(pencere._pro.al("yerlesim"))  # the highlight of a locked row, as with the keyboard
        cek(dosya, "kilitli_menu", dil, tema)
        dosya.setActiveAction(None)
        if olcek != 100:
            return
        balon = Balon(D("ozellik.sayfa_yerlesimi.ad"), D("ozellik.sayfa_yerlesimi.fayda"),
                      YARDIM_KONUSU[Ozellik.SAYFA_YERLESIMI], pencere)
        balon.adjustSize()
        cek(balon, "pro_balon", dil, tema)
        balon.deleteLater()
        sayfa = ProPenceresi(pencere)
        goster(sayfa)
        cek(sayfa, "pro_sayfasi", dil, tema)
        sayfa.close()

    for dil in ("tr", "en"):
        yukle(dil)
        QLocale.setDefault(QLocale(dil))
        cevirmen = qt_ceviri_yukle(app, dil)
        for tema in ("acik", "koyu"):
            tema_uygula(tema)
            isle()
            ayarlar_dosyasi.unlink(missing_ok=True)  # every window starts as on a first run
            ayarlar.yukle()
            pencere = AnaPencere(denetci)
            goster(pencere)
            cek(pencere, "bos", dil, tema)
            pencere.ac(FOTO)
            is_bitsin(pencere)
            cek(pencere, "calisma", dil, tema)
            pencere._sablon.setCurrentIndex(pencere._sablon.findData("ca_pasaport"))
            pencere._onayla.click()
            cek(pencere, "uyari", dil, tema)
            if olcek == 100:
                onay_penceresini_cek(pencere, dil, tema)
                yerlesim_penceresini_cek(pencere, dil, tema)
                ozel_olcu_penceresini_cek(pencere, dil, tema)
                lisans_pencerelerini_cek(pencere, dil, tema)
                pencere._sablon.setCurrentIndex(pencere._sablon.findData("ca_pasaport"))  # the layout picture changed it
            pro_goruntulerini_cek(pencere, dil, tema)
            toplu_islemi_cek(pencere, dil, tema)
            pencere.close()
            uzak = Path(veri.name) / "uzak.jpg"
            uzak_foto(uzak)
            pencere = AnaPencere(denetci)
            goster(pencere)
            pencere.ac(uzak)
            is_bitsin(pencere)
            if pencere._oturum is None or pencere._oturum.yuz is not None:
                raise RuntimeError("yuz_yok goruntusu: fotograf acilmadi ya da yuz bulundu")
            cek(pencere, "yuz_yok", dil, tema)
            pencere.close()
            if olcek == 100:
                for ad, olustur in (("ayarlar", AyarlarPenceresi), ("hakkinda", HakkindaPenceresi), ("yardim", YardimPenceresi)):
                    yan = olustur()
                    goster(yan)
                    cek(yan, ad, dil, tema)
                    yan.close()
        if cevirmen is not None:
            app.removeTranslator(cevirmen)
    if olcek == 100:
        # right-to-left layout with the English texts (there is no right-to-left language yet): it must mirror
        # without breaking
        yukle("en")
        tema_uygula("acik")
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        ayarlar_dosyasi.unlink(missing_ok=True)
        ayarlar.yukle()
        pencere = AnaPencere(denetci)
        goster(pencere)
        pencere.ac(FOTO)
        is_bitsin(pencere)
        cek(pencere, "sagdan_sola", "en", "acik")
        pencere.close()
        app.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    tema_uygula("sistem")
    isle()
    return 1 if kesik_sayisi else 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cikti = Path(sys.argv[1]).resolve()
    cikti.mkdir(parents=True, exist_ok=True)
    if "--tek" in sys.argv:
        return tek_olcek(cikti)
    sonuc = 0
    for olcek in OLCEKLER:
        ortam = dict(os.environ, QT_SCALE_FACTOR=olcek)
        sonuc |= subprocess.run([sys.executable, __file__, str(cikti), "--tek"], env=ortam, cwd=KOK).returncode
    print(f"bitti: {len(list(cikti.glob('*.png')))} dosya, cikis {sonuc}")
    return sonuc


if __name__ == "__main__":
    sys.exit(main())
