"""The whole workflow through the real window (in-process, window off screen, no real mouse): open -> size ->
guide line -> checklist -> export, with what is measured from the written files."""
import hashlib
import json
import logging
import os
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QLocale, QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from passcrop.cekirdek import denetim
from passcrop.cekirdek.birim import mm_px, px_mm

KOK = Path(__file__).parent.parent
VERI = Path(__file__).parent / "veri"


def bekle(uygulama, kosul, sure=40.0):
    son = time.monotonic() + sure
    while not kosul():
        assert time.monotonic() < son, "zaman asimi"
        uygulama.processEvents()
        time.sleep(0.002)


def dosyalar(*klasorler, haric: Path) -> set[str]:
    """Files under the folders, without the folder the test itself writes to (pytest keeps it under TEMP)."""
    haric = haric.resolve()
    return {str(p) for k in klasorler for p in Path(k).resolve().rglob("*") if p.is_file() and haric not in p.parents}


def jfif_dpi(veri: bytes):
    assert veri[:4] == b"\xff\xd8\xff\xe0" and veri[6:11] == b"JFIF\x00"
    return veri[13], *struct.unpack(">HH", veri[14:18])


def coz(yol: Path) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(yol), np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture
def pencere(uygulama, tr, tmp_path, monkeypatch):
    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere

    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    p = AnaPencere()
    p.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    p.move(-4000, -4000)
    p.show()
    yield p
    p.close()


@pytest.fixture
def foto(tmp_path):
    klasor = tmp_path / "Fotoğraflar ğüşıöç"
    klasor.mkdir()
    yol = klasor / "gizli_çocuğum.jpg"
    yol.write_bytes((VERI / "sentetik_1.jpg").read_bytes())
    return yol


@pytest.fixture
def genis_foto(tmp_path):
    """The synthetic face with room around it: the frame stays inside the photo and has pixels enough."""
    yuz = cv2.resize(coz(VERI / "sentetik_1.jpg"), (1024, 1024), interpolation=cv2.INTER_CUBIC)
    tam = np.full((2200, 1800, 3), 235, np.uint8)
    tam[500:1524, 388:1412] = yuz
    yol = tmp_path / "genis.jpg"
    yol.write_bytes(cv2.imencode(".jpg", tam)[1].tobytes())
    return yol


@pytest.fixture
def onay_kutusu(monkeypatch):
    """Stands in for the user at the question asked before saving: `sec[0]` is the button pressed (0 save anyway,
    1 go back); every box shown is recorded as (text, details, checkbox, buttons, default, escape)."""
    gorulen, sec = [], [0]

    def sahte_exec(kutu):
        gorulen.append((kutu.text(), kutu.informativeText(), kutu.checkBox(), [d.text() for d in kutu.buttons()],
                        kutu.defaultButton().text(), kutu.escapeButton().text()))
        kutu.buttons()[sec[0]].click()

    monkeypatch.setattr(QMessageBox, "exec", sahte_exec)
    # the background check is not what these tests are about; the pasted face would trip it
    monkeypatch.setattr("passcrop.sistem.goruntu.fon_sapmasi", lambda _foto: 0.0)
    return gorulen, sec


def ac(uygulama, pencere, yol):
    pencere.ac(yol)
    bekle(uygulama, lambda: pencere._is is None)


def sablon_sec(uygulama, pencere, kod):
    pencere._sablon.setCurrentIndex(pencere._sablon.findData(kod))
    uygulama.processEvents()


def satir(pencere, parca):
    """(state, sentence) of the checklist row that contains the given words."""
    return next((d, m) for d, m in pencere._denetim.satirlar() if parca in m)


def fare(tuval, tur, nokta, basili=Qt.MouseButton.LeftButton):
    """A synthetic mouse event sent straight to the widget: the real cursor is never moved."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    olay = QMouseEvent(tur, QPointF(nokta), QPointF(tuval.mapToGlobal(nokta)), Qt.MouseButton.LeftButton, basili,
                       Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(tuval, olay)


def surukle(tuval, baslangic, bitis):
    from PySide6.QtCore import QEvent

    fare(tuval, QEvent.Type.MouseButtonPress, baslangic)
    fare(tuval, QEvent.Type.MouseMove, bitis)
    fare(tuval, QEvent.Type.MouseButtonRelease, bitis, basili=Qt.MouseButton.NoButton)


def test_uctan_uca_arayuzle(uygulama, pencere, foto, tmp_path, caplog):
    sys.path.insert(0, str(KOK / "deney"))
    from d3_ag_gozlem import uzak_uclar

    onceki = dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path)
    uclar, dur = set(), threading.Event()

    def ag_yokla():
        while not dur.is_set():
            uclar.update(uzak_uclar(os.getpid()))
            time.sleep(0.02)

    ag = threading.Thread(target=ag_yokla, daemon=True)
    ag.start()
    kok = logging.getLogger("passcrop")
    onceki_yayilma, kok.propagate = kok.propagate, True
    tik = [0]
    sayac = QTimer()
    sayac.timeout.connect(lambda: tik.__setitem__(0, tik[0] + 1))
    sayac.start(2)
    try:
        with caplog.at_level(logging.DEBUG, logger="passcrop"):
            # open: decoding and detection run in the worker while the interface keeps handling events
            ac(uygulama, pencere, foto)
            sayac.stop()
            o = pencere._oturum
            assert o is not None and o.yuz_var and o.yuz_sayisi == 1
            assert pencere._son_is_parcacigi != threading.get_ident(), "acma isi arayuz is parcaciginda calismamali"
            assert tik[0] >= 3, f"acma sirasinda arayuz olay dongusu islemeli (tik={tik[0]})"
            assert pencere._sayfalar.currentIndex() == 1

            # size, guide line, checklist
            sablon_sec(uygulama, pencere, "gb_pasaport")
            durum, metin = satir(pencere, "tahmini")
            assert durum == denetim.BILGI and "29" in metin and "34" in metin, "onaydan once hukum yok"
            assert pencere._onayla.isEnabled()
            pencere._onayla.click()
            uygulama.processEvents()
            durum, metin = satir(pencere, "aralıkta")
            assert durum == denetim.ARALIKTA and "31,5" in metin, "sayi arayuz diliyle (ondalik virgul) yazilir"
            assert not pencere._onayla.isEnabled()

            # export
            tek, sayfa = tmp_path / "çıktı.jpg", tmp_path / "baskı sayfası.jpg"
            pencere.fotograf_yaz(tek)
            pencere.sayfa_yaz(sayfa)
    finally:
        kok.propagate = onceki_yayilma
        dur.set()
        ag.join(2)
        sys.path.remove(str(KOK / "deney"))

    # the single photo, measured from the file
    assert jfif_dpi(tek.read_bytes()) == (1, 300, 300)
    cikti = coz(tek)
    assert cikti.shape[:2] == (mm_px(45, 300), mm_px(35, 300)) == (531, 413)
    assert abs(px_mm(413, 300) - 35) <= 0.05 and abs(px_mm(531, 300) - 45) <= 0.05

    # head height in the output: the confirmed line is where the frame put it, the chin is detected again
    yuz = pencere._algilayici.algila(cikti)
    assert yuz is not None
    cizgi_mm = o.cerceve().cerceveye(o.cizgi)[1]
    bas_mm = px_mm(yuz.cene[1], 300) - cizgi_mm
    assert abs(bas_mm - 31.5) <= 1.0, f"ciktida yeniden olculen bas yuksekligi {bas_mm:.2f} mm"

    # the print sheet, measured from the file: 35 x 45 fits four times on an upright 10 x 15 sheet
    assert jfif_dpi(sayfa.read_bytes()) == (1, 300, 300)
    tuval = coz(sayfa)
    assert tuval.shape[:2] == (1772, 1181)
    from passcrop.cekirdek import baski

    yerlesim = baski.yerlesim(35, 45)
    assert len(yerlesim.kutular) == 4
    for x_mm, y_mm, _, _ in yerlesim.kutular:
        x, y = mm_px(x_mm, 300), mm_px(y_mm, 300)
        fark = np.abs(tuval[y:y + 531, x:x + 413].astype(np.int16) - cikti.astype(np.int16)).mean()
        assert fark < 4, f"sayfadaki kutu tek fotografla ayni olmali (ortalama fark {fark:.1f})"
    x0, y0 = mm_px(yerlesim.cetvel[0], 300), mm_px(yerlesim.cetvel[1], 300)
    koyu = np.flatnonzero((tuval[y0, :x0 + 600] < 110).all(axis=1))
    assert abs((koyu.max() - koyu.min() + 1) - 591) <= 1, "50 mm olcek cizgisi 591 piksel"

    # personal data: nothing left behind, nothing about the file in the log, no connection
    sonraki = dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path)
    assert sonraki == onceki, "veri ve gecici klasorde yeni dosya yok"
    gunluk = caplog.text
    assert "fotograf acildi: 512x512, yuz=1" in gunluk and "kaydedildi" not in gunluk
    for sizinti in ("gizli", "çocuğum", "Fotoğraflar", str(tmp_path), "\\Users\\"):
        assert sizinti not in gunluk, f"gunlukte kullanici icerigi: {sizinti}"
    assert not uclar, f"geri dongu disi baglanti: {uclar}"


def test_kullanim_notu_uc_yerde_gorunur(uygulama, pencere, genis_foto, tmp_path, monkeypatch, onay_kutusu):
    gorulen, sec = onay_kutusu
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "ca_pasaport")
    cumle = "We don’t accept photos printed at home or on heavyweight paper."

    ozet = "Özet: fotoğraf ticari bir fotoğrafçıda ya da stüdyoda çekilmeli"
    panel = pencere._kullanim.text()
    assert pencere._kullanim.isVisible() and cumle in panel, "1) olcu secildiginde, kaynagin sozuyle"
    assert 0 < panel.index(ozet) < panel.index(cumle), "arayuz dilindeki ozet kaynagin sozunun ustunde"
    assert not pencere._sartlar.isVisible(), "uyari duzeyindeki sart katlanamaz"
    sart = [m for d, m in pencere._denetim.satirlar() if d == denetim.UYARI and "Kaynağın kullanım şartı" in m]
    assert len(sart) == 1 and ozet in sart[0] and cumle not in sart[0], "2) denetim listesinde, yalniz ozet"
    assert pencere._denetim.uyarilar() == sart, "on kosul: fotografin kendisinde uyari yok"
    aciklama = "PassCrop fotoğrafı yalnız kırpar"
    assert "arka plan değişikliği yapmaz" in panel and aciklama not in pencere._sablon_bilgi.text()
    assert panel.index("Uyarı: kaynağın kullanım şartı") < panel.index(ozet) < panel.index(cumle) < panel.index(aciklama), \
        "sira: baslik, ozet, kaynagin sozu, en sonda programin ne yaptigi (sozunu ettigi sarttan sonra)"

    hedef = tmp_path / "kanada.jpg"
    monkeypatch.setattr(pencere, "_hedef_sor", lambda *_: hedef)
    sec[0] = 1  # "Geri don"
    pencere.sayfa_kaydet()
    assert not hedef.exists() and len(gorulen) == 1, "geri donunce kaydedilmez"
    sec[0] = 0  # "Yine de kaydet"
    pencere.sayfa_kaydet()
    assert hedef.exists() and len(gorulen) == 2, "3) kaydederken; geri donulmusse yeniden sorulur"
    _metin, ayrinti, kutucuk, dugmeler, varsayilan, kacis = gorulen[-1]
    assert cumle in ayrinti and "Bu ölçünün kaynağındaki şart" in ayrinti and "Bu fotoğrafta" not in ayrinti
    assert ayrinti.index(ozet) < ayrinti.index(cumle), "onay penceresinde de once ozet, altinda kaynagin sozu"
    assert kutucuk is None, "bir daha gosterme kutusu yok"
    assert dugmeler == ["Yine de kaydet", "Geri dön"] and varsayilan == kacis == "Geri dön"

    # Only the source's condition: asked once for this photo and this size. The same box at every save would teach
    # clicking through it; the condition itself stays in the panel.
    pencere.fotograf_kaydet()
    pencere.sayfa_kaydet()
    assert len(gorulen) == 2 and pencere._kullanim.isVisible()
    sablon_sec(uygulama, pencere, "us_pasaport")
    pencere.fotograf_kaydet()
    assert len(gorulen) == 3, "baska olcu: yeniden sorar"
    sablon_sec(uygulama, pencere, "ca_pasaport")
    pencere.fotograf_kaydet()
    assert len(gorulen) == 4, "olcu degisip geri gelince yeniden sorar"
    ac(uygulama, pencere, genis_foto)
    pencere.fotograf_kaydet()
    assert len(gorulen) == 5, "yeni fotograf: yeniden sorar"

    # information-level conditions are folded behind a button and ask nothing; a size without conditions has neither
    sablon_sec(uygulama, pencere, "au_pasaport")
    pencere.fotograf_kaydet()
    assert len(gorulen) == 5
    assert pencere._sartlar.isVisible() and not pencere._kullanim.isVisible()
    pencere._sartlar.click()
    assert pencere._kullanim.isVisible() and "“" in pencere._kullanim.text() and "Özet" not in pencere._kullanim.text()
    sablon_sec(uygulama, pencere, "schengen_vize")
    assert pencere._sartlar.isVisible() and not pencere._kullanim.isVisible(), "her olcu katlanmis gelir"
    sablon_sec(uygulama, pencere, "icao_genel")
    assert not pencere._sartlar.isVisible() and not pencere._kullanim.isVisible()

    # Türkiye (a warning since 2026-10-13): the registry's own sentence, our summary above it, and after it what the
    # program cannot know - without saying what "reproduced on a computer" covers
    sablon_sec(uygulama, pencere, "tr_biyometrik")
    panel = pencere._kullanim.text()
    nvi = "Fotokopi, bilgisayarda çoğaltılan veya biyometrik olmayan fotoğraflar kabul edilmez."
    tr_ozet, tr_aciklama = "Özet: fotokopi, bilgisayarda çoğaltılan ya da biyometrik olmayan fotoğraf kabul edilmez", "başvuracağınız kuruma sorun"
    assert pencere._kullanim.isVisible() and not pencere._sartlar.isVisible()
    assert panel.index("Uyarı: kaynağın kullanım şartı") < panel.index(tr_ozet) < panel.index(nvi) < panel.index(tr_aciklama)
    assert "PassCrop fotoğrafı yalnız kırpar" not in panel, "degisiklik yasagi aciklamasi bu olcunun degil"
    for yorum in ("evde", "yazıcı", "kapsar"):
        assert yorum not in panel, f"sartin kapsami yorumlanmaz: {yorum}"
    pencere.fotograf_kaydet()
    assert len(gorulen) == 6 and nvi in gorulen[-1][1], "Türkiye olcusunde de kaydetmeden once sorulur"


def test_fotograftaki_uyari_her_kayitta_sorulur(uygulama, pencere, genis_foto, tmp_path, monkeypatch, onay_kutusu):
    # A frame that leaves the photo is filled with repeated edge pixels. It used to be saved without a word (the
    # checklist row was below the fold as well).
    gorulen, sec = onay_kutusu
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")  # a size whose source has no usage condition
    hedef = tmp_path / "cikti.jpg"
    monkeypatch.setattr(pencere, "_hedef_sor", lambda *_: hedef)
    assert pencere._denetim.uyarilar() == []
    pencere.fotograf_kaydet()
    assert hedef.exists() and gorulen == [], "uyari yokken soru yok"
    hedef.unlink()

    pencere._ayarla("kaydir", 60.0, 0.0)
    assert any("dışına taşıyor" in m for m in pencere._denetim.uyarilar())
    sec[0] = 1
    pencere.fotograf_kaydet()
    assert not hedef.exists() and len(gorulen) == 1, "onaysiz dosya yazilmaz"
    sec[0] = 0
    pencere.fotograf_kaydet()
    pencere.sayfa_kaydet()
    assert hedef.exists() and len(gorulen) == 3, "fotografa ait uyari her kayitta sorulur"
    ayrinti = gorulen[-1][1]
    assert "Bu fotoğrafta" in ayrinti and "kenardaki piksellerin tekrarıyla" in ayrinti and "yakınlaştırın" in ayrinti
    assert "kaynağındaki şart" not in ayrinti

    # with a size whose source has a condition both parts are listed, the photo first, and still at every save
    sablon_sec(uygulama, pencere, "ca_pasaport")
    pencere.fotograf_kaydet()
    pencere.fotograf_kaydet()
    assert len(gorulen) == 5
    ayrinti = gorulen[-1][1]
    assert 0 <= ayrinti.index("Bu fotoğrafta") < ayrinti.index("Bu ölçünün kaynağındaki şart")
    assert "We don’t accept photos printed at home" in ayrinti

    # a head measured out of range counts as well, once the line is confirmed
    pencere._ayarla("otomatige_don")
    sablon_sec(uygulama, pencere, "icao_genel")
    pencere._cizgiyi_onayla()
    pencere._ayarla("yakinlastir", 1.3)
    assert any("aralık dışında" in m for m in pencere._denetim.uyarilar())
    pencere.fotograf_kaydet()
    assert len(gorulen) == 6 and "aralık dışında" in gorulen[-1][1]


def test_fon_satiri_bilgidir_kaydetme_sorusu_acmaz(uygulama, pencere, genis_foto, tmp_path, monkeypatch):
    # The background row is an estimate that a head cover or voluminous hair can mislead (deney/d13_sonuc.md), not
    # yet confirmed on photos it was not tuned on: it is listed as information and never stops a save. No stand-in
    # for the question box here: conftest fails the test if one opens.
    from passcrop.arayuz.denetim_paneli import UYARI_DURUMLARI

    monkeypatch.setattr("passcrop.sistem.goruntu.fon_sapmasi", lambda _foto: 40.0)
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")  # a size whose source has no usage condition
    durum, metin = satir(pencere, "Arka plan")
    assert durum == denetim.BILGI and "tekdüze görünmüyor olabilir" in metin
    assert pencere._denetim.uyarilar() == [] and not [b for b in pencere._bulgular if b.durum in UYARI_DURUMLARI]
    hedef = tmp_path / "cikti.jpg"
    monkeypatch.setattr(pencere, "_hedef_sor", lambda *_: hedef)
    pencere.fotograf_kaydet()
    assert hedef.exists(), "fon bilgisi kaydi kesmez"
    hedef.unlink()
    pencere.sayfa_kaydet()
    assert hedef.exists()


def test_sablon_bilgisi_kaynagi_ve_notu_gosterir(uygulama, pencere, foto):
    ac(uygulama, pencere, foto)
    sablon_sec(uygulama, pencere, "tr_biyometrik")
    bilgi = pencere._sablon_bilgi.text()
    assert "50 × 60 mm" in bilgi and "www.nvi.gov.tr" in bilgi and "12 Ekim 2026" in bilgi
    assert "Kuveyt Büyükelçiliği" in bilgi and "2016" in bilgi, "TR bas olcusunun kaynagi ve yili gorunur"
    assert "saçın başladığı" in pencere._kilavuz.text()
    QLocale.setDefault(QLocale("en"))  # the tr fixture puts the locale back
    pencere._sablonu_goster()
    assert "12 October 2026" in pencere._sablon_bilgi.text(), "kontrol tarihi her dilde tek anlamli (ay adiyla)"
    QLocale.setDefault(QLocale("tr"))
    sablon_sec(uygulama, pencere, "gb_pasaport")
    assert "from the crown of your head to your chin" in pencere._kilavuz.text(), "belirtilmemis sinifta kaynagin sozu"
    sablon_sec(uygulama, pencere, "fr_kimlik")
    assert "saç hariç" in pencere._kilavuz.text()
    sablon_sec(uygulama, pencere, "genel_45x60")
    assert "Resmî bir belge şablonu değildir; yaygın kullanılan ölçü." in pencere._sablon_bilgi.text()
    assert any("kuralı yok" in m for _, m in pencere._denetim.satirlar())


def test_bozuk_dosya_anlasilir_mesaj(uygulama, pencere, tmp_path, monkeypatch):
    from passcrop.ceviri import D

    mesajlar = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _ust, _baslik, metin: mesajlar.append(metin))
    for ad, icerik, kod in (("bos.jpg", b"", "bos"), ("yazi.jpg", b"fotograf degil", "bozuk"), ("telefon.heic", b"x", "heic")):
        yol = tmp_path / ad
        yol.write_bytes(icerik)
        ac(uygulama, pencere, yol)
        assert mesajlar[-1] == D(f"goruntu.hata.{kod}")
    assert pencere._oturum is None and pencere._sayfalar.currentIndex() == 0
    assert not pencere._fotograf_eylemi.isEnabled() and pencere._ac_eylemi.isEnabled()
    for mesaj in mesajlar:
        assert not any(kelime in mesaj.lower() for kelime in ("hata", "başarısız", "geçersiz")), mesaj


def test_ozgun_dosyanin_ustune_kaydedilmez(uygulama, pencere, foto, monkeypatch, onay_kutusu):
    from passcrop.ceviri import D

    ac(uygulama, pencere, foto)  # the frame leaves this narrow photo: saving asks first, the stand-in says "save anyway"
    sablon_sec(uygulama, pencere, "gb_pasaport")
    onceki = hashlib.sha256(foto.read_bytes()).hexdigest()
    mesajlar = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _ust, _baslik, metin: mesajlar.append(metin))
    monkeypatch.setattr(pencere, "_hedef_sor", lambda *_: foto)
    pencere.fotograf_kaydet()
    pencere.sayfa_kaydet()
    assert mesajlar == [D("goruntu.hata.ozgun_dosya")] * 2
    assert hashlib.sha256(foto.read_bytes()).hexdigest() == onceki


def test_yuz_bulunamayinca_elle_calisilir(uygulama, pencere, tmp_path):
    rng = np.random.default_rng(5)
    tamam, tampon = cv2.imencode(".png", rng.integers(0, 255, (600, 500, 3), dtype=np.uint8))
    yol = tmp_path / "manzara.png"
    yol.write_bytes(tampon.tobytes())
    ac(uygulama, pencere, yol)
    o = pencere._oturum
    assert o is not None and not o.yuz_var
    assert not pencere._onayla.isEnabled() and "kullanılamıyor" in pencere._kilavuz_durumu.text()
    assert any(d == denetim.UYARI and "yüz bulunamadı" in m for d, m in pencere._denetim.satirlar())
    hedef = tmp_path / "elle.jpg"
    pencere.fotograf_yaz(hedef)
    assert coz(hedef).shape[:2] == (mm_px(o.olcu.yukseklik_mm, 300), mm_px(o.olcu.genislik_mm, 300))


def test_tuval_klavye_ve_fare(uygulama, pencere, foto):
    from passcrop.cekirdek.kirpma import Ayar

    ac(uygulama, pencere, foto)
    sablon_sec(uygulama, pencere, "gb_pasaport")
    o, tuval = pencere._oturum, pencere._tuval
    QTest.keyClick(tuval, Qt.Key.Key_Right)
    QTest.keyClick(tuval, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(tuval, Qt.Key.Key_Plus)
    QTest.keyClick(tuval, Qt.Key.Key_PageDown)
    assert o.ayar == Ayar(kaydir_x_mm=0.5, kaydir_y_mm=2.0, yakinlik=pytest.approx(1.05), donme_derece=0.5)
    pencere._ayarla("otomatige_don")
    assert o.ayar == Ayar()

    # dragging the frame moves it; dragging the guide line sets and confirms it (synthetic events, no real cursor)
    cerceve = o.cerceve()
    orta = tuval.ekran_noktasi(cerceve.goruntuye(cerceve.genislik_mm / 2, cerceve.yukseklik_mm * 0.8)).toPoint()
    surukle(tuval, orta, orta + QPoint(12, 0))
    assert o.ayar.kaydir_x_mm > 0 and o.ayar.kaydir_y_mm == pytest.approx(0, abs=0.05)

    assert not o.cizgi_onayli
    a, b = tuval.cizgi_uclari()
    tut = ((a + b) / 2).toPoint()
    onceki = o.cizgi
    surukle(tuval, tut, tut + QPoint(0, 15))
    assert o.cizgi_elle and o.cizgi_onayli and o.cizgi[1] > onceki[1], "cizgi asagi suruklendi ve onaylandi"
    assert satir(pencere, "Baş yüksekliği")[0] in (denetim.ARALIKTA, denetim.ARALIK_DISI)

    # the guide line without a mouse: Ctrl+Up on the photo, or the buttons of the panel
    yer, ayar = o.cizgi, o.ayar
    QTest.keyClick(tuval, Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
    assert o.cizgi[1] < yer[1] and o.ayar == ayar, "cizgi yukari gider, cerceve ayari degismez"
    pencere._cizgi_dugmeleri[1].click()
    assert o.cizgi == pytest.approx(yer, abs=0.5), "asagi dugmesi ayni adimla geri getirir"


def test_komutlar_fotograf_acilinca_etkinlesir_ve_f1_konusu(uygulama, pencere, foto, monkeypatch):
    import passcrop.arayuz.yardim_penceresi as yardim

    acilan = []
    monkeypatch.setattr(yardim, "yardim_ac", lambda konu, ust=None: acilan.append(konu))
    pencere._kilavuz_ac()
    assert not pencere._fotograf_eylemi.isEnabled() and not pencere._sayfa_eylemi.isEnabled()
    ac(uygulama, pencere, foto)
    pencere._kilavuz_ac()
    assert pencere._fotograf_eylemi.isEnabled() and pencere._sayfa_eylemi.isEnabled()
    assert acilan == ["baslarken", "fotograf"], "F1 acik gorunumun konusunu acar"
    assert pencere._durum.text() == "Hazır"


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_yan_sutun_kesilmez_kaydet_hep_gorunur(uygulama, foto, tmp_path, monkeypatch, dil):
    # seen on the screenshots, not by a text check: in English the side column needed a horizontal scroll bar, and
    # at the default size the save buttons were below the fold
    from PySide6.QtWidgets import QComboBox, QLabel

    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere
    from passcrop.arayuz.gelkansoft_tema import BirincilDugme
    from passcrop.ceviri import yukle

    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    yukle(dil)
    p = AnaPencere()
    try:
        p.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        p.move(-4000, -4000)
        p.show()
        uygulama.processEvents()
        assert [d for d in p.findChildren(BirincilDugme) if d.isVisible()] == [p._ac_dugmesi]
        ac(uygulama, p, foto)
        varsayilan, alan = p.size(), p._denetim_alani

        def otur():
            for _ in range(6):
                uygulama.processEvents()

        # the checklist is what the program is for: at the default size every row of it is in view, whatever the
        # size chosen (it used to sit below the fold of the side column)
        for o in p._olculer:
            p._sablon.setCurrentIndex(p._sablon.findData(o.kod))
            otur()
            assert len(p._denetim.satirlar()) >= 3
            assert not alan.verticalScrollBar().isVisible() and alan.liste.height() <= alan.viewport().height(), o.kod
            satirlar = [alan.liste.layout().itemAt(i).widget() for i in range(alan.liste.layout().count())]
            for metin in (s.findChildren(QLabel)[-1] for s in satirlar):  # the text of each row, not its container
                assert metin.visibleRegion().boundingRect() == metin.rect(), f"{o.kod}: {metin.text()[:40]}"
            assert p._tuval.height() >= p._tuval.minimumHeight(), o.kod
        from passcrop.cekirdek.olculer import yukle as olculeri_yukle

        # the longest conditions, whichever size carries them (it was Canada until Türkiye got its three sentences)
        en_uzun = max(olculeri_yukle(), key=lambda o: sum(map(len, o.kullanim_notu)))
        assert en_uzun.kullanim_durumu == "uyari"
        p._sablon.setCurrentIndex(p._sablon.findData(en_uzun.kod))
        for boyut in (varsayilan, p.minimumSize()):
            p.resize(boyut)
            otur()
            assert not p._kaydirma.horizontalScrollBar().isVisible()
            assert p._kaydirma.widget().width() <= p._kaydirma.viewport().width(), "panel gorunur alandan genis degil"
            for kutu in p.findChildren(QComboBox):
                assert kutu.sizeHint().width() <= kutu.width(), "acilir kutudaki ad kesilmez"
            for dugme in (p._ozet, p._fotograf_dugmesi, p._sayfa_dugmesi):
                assert dugme.visibleRegion().boundingRect() == dugme.rect(), "ozet ve kaydetme dugmeleri hep gorunur"
            assert [d for d in p.findChildren(BirincilDugme) if d.isVisible()] == [p._fotograf_dugmesi], \
                "gorunen tek birincil dugme"
            assert alan.height() >= 48 and p._tuval.height() >= p._tuval.minimumHeight()
        # at the smallest size the list may scroll inside its box; the summary says what is in it and leads to it
        assert any(k.isdigit() and int(k) >= 1 for k in p._ozet.text().replace(",", " ").split()), p._ozet.text()
        alan.verticalScrollBar().setValue(alan.verticalScrollBar().maximum())
        p._ozet.click()
        otur()
        assert p.focusWidget() is alan
        ilk = alan.liste.ilk_uyari_satiri()
        assert ilk is not None and ilk.visibleRegion().boundingRect().height() > 0, "ilk uyari gorunur alana gelir"
    finally:
        p.close()
        yukle("en")


def test_pencere_yeri_hatirlanir(uygulama, tr, tmp_path, monkeypatch):
    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere

    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    ekran = uygulama.primaryScreen().availableGeometry()
    p = AnaPencere()
    p.setGeometry(ekran.x() + 40, ekran.y() + 60, 900, 640)
    p._sablon.setCurrentIndex(p._sablon.findData("fr_kimlik"))
    p.close()
    ayarlar.yukle()
    assert ayarlar.al("pencere") == [ekran.x() + 40, ekran.y() + 60, 900, 640] and ayarlar.al("sablon") == "fr_kimlik"
    kayit = (tmp_path / "ayarlar.json").read_text(encoding="utf-8")
    assert "jpg" not in kayit and "\\\\" not in kayit, "ayarlarda dosya adi ya da yol saklanmaz"

    p2 = AnaPencere()
    assert p2.geometry().getRect() == (ekran.x() + 40, ekran.y() + 60, 900, 640) and p2._sablon.currentData() == "fr_kimlik"
    p2.close()

    ayarlar.ata("pencere", [90000, 90000, 900, 640])  # a screen that is no longer connected
    p3 = AnaPencere()
    assert p3.geometry().x() < 50000, "ekran disinda kalan kayit kullanilmaz"
    p3.close()


def test_ikinci_ornek_cikis_sebebini_haber_vermeden_once_yazar(monkeypatch, caplog):
    # Two processes share the log file: written after the hand-over, the exit line met the first instance's own
    # line at the same moment and was lost (real two-process run, 2026-10-12).
    from passcrop import main

    kok = logging.getLogger("passcrop")
    monkeypatch.setattr(kok, "propagate", True)  # caplog listens on the root logger
    haber_aninda, mesajlar = [], []
    for iletildi in (True, False):
        caplog.clear()
        monkeypatch.setattr(main, "_ilk_ornege_haber_ver",
                            lambda ad, mesaj: (mesajlar.append(mesaj),
                                               haber_aninda.append("cikis sebep=tek_ornek" in caplog.text))[0] or iletildi)
        with caplog.at_level(logging.INFO, logger="passcrop"):
            main._ikinci_ornek_cikisi("kanal", kok)
        assert ("iletim basarisiz" in caplog.text) == (not iletildi)
    assert haber_aninda == [True, True], "cikis satiri, ilk ornege haber verilmeden once gunlukte"
    assert mesajlar == [b"goster", b"goster"], "bag yoksa yalniz 'pencereni goster'"


def test_tek_ornek_parcalari(uygulama, pencere, tmp_path):
    from PySide6.QtCore import QLockFile
    from PySide6.QtNetwork import QLocalServer

    from passcrop import main

    assert main._kanal_adi(tmp_path) == main._kanal_adi(tmp_path) != main._kanal_adi(tmp_path / "baska")
    kilit, ikinci = QLockFile(str(tmp_path / "calisiyor.lock")), QLockFile(str(tmp_path / "calisiyor.lock"))
    try:
        assert kilit.tryLock(100) and not ikinci.tryLock(100), "ikinci ornek kilidi alamaz"
    finally:
        kilit.unlock()

    ad = main._kanal_adi(tmp_path)
    assert not main._ilk_ornege_haber_ver(ad), "dinleyen yokken iletim basarisiz"
    one_geldi = []
    pencere.one_getir = lambda: one_geldi.append(True)
    kanal = QLocalServer(uygulama)
    QLocalServer.removeServer(ad)
    assert kanal.listen(ad)
    kanal.newConnection.connect(pencere.one_getir_istegi)
    # The second start is another process, as in real use. A client thread in this process holds the GIL while it
    # waits for the write and starves the window (measured: one processEvents call took 2 s).
    komut = "import sys; from passcrop import main; sys.exit(0 if main._ilk_ornege_haber_ver(sys.argv[1]) else 1)"
    ikinci_surec = subprocess.Popen([sys.executable, "-c", komut, ad], cwd=KOK)
    try:
        bekle(uygulama, lambda: bool(one_geldi) and ikinci_surec.poll() is not None, sure=30)
    finally:
        if ikinci_surec.poll() is None:
            ikinci_surec.kill()
        kanal.close()
    assert ikinci_surec.returncode == 0 and one_geldi == [True], "ikinci ornegin haberi ilk pencereyi one getirir"


# --- Pro: sheet layout and PDF ---

@pytest.fixture
def pro(monkeypatch):
    """Pro switched on the way the licence will do it: through the one question in ozellikler."""
    from passcrop import ozellikler

    monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: True)


def test_pro_kapaliyken_yerlesim_gorunur_ama_pasif_ucretsizler_calisir(uygulama, pencere, genis_foto, tmp_path, onay_kutusu):
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")
    assert not pencere._pro.kilitli_mi("yerlesim") and pencere._pro.al("yerlesim").isVisible(), \
        "Acik kaynak surumde tum ozellikler aciktir"
    assert pencere._fotograf_eylemi.isEnabled() and pencere._sayfa_eylemi.isEnabled()
    pencere.fotograf_yaz(tmp_path / "tek.jpg")
    pencere.sayfa_yaz(tmp_path / "sayfa.jpg")
    assert coz(tmp_path / "sayfa.jpg").shape[:2] == (1772, 1181), "ucretsiz 10x15 sayfasi lisanssiz calisir"


def test_sayfa_yerlesimi_birden_cok_kisi_jpg_ve_pdf(uygulama, pro, pencere, genis_foto, tmp_path, onay_kutusu):
    from passcrop.arayuz.sayfa_penceresi import SayfaPenceresi
    from passcrop.sistem import goruntu
    from passcrop.sistem.goruntu import GoruntuHatasi

    onceki = dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path)
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")
    assert not pencere._pro.kilitli_mi("yerlesim") and pencere._pro.al("yerlesim").isEnabled()
    tek = tmp_path / "tek.jpg"
    pencere.fotograf_yaz(tek)
    beklenen = goruntu.fotograf(pencere._bgr, pencere._oturum.cerceve(), 300)
    pencere.sepete_ekle()
    sablon_sec(uygulama, pencere, "tr_biyometrik")  # a second "person": another size from the same test photo
    pencere.sepete_ekle()
    assert np.array_equal(pencere._sepet[0].fotolar[300], beklenen), "sepetteki piksel, fotografi kaydet'in yazacagiyla ayni"

    p = SayfaPenceresi(pencere._sepet, 300, pencere.sepete_ekle, pencere)
    try:
        p.kagit_sec("a4")
        p.adet_ata(0, 4)
        p.adet_ata(1, 2)
        sayfa = p.yerlesim()
        assert len(sayfa.kutular) == 6 and sayfa.icerik == (0, 0, 0, 0, 1, 1)
        assert (sayfa.genislik_mm, sayfa.yukseklik_mm) == (210.0, 297.0) and p._jpg.isEnabled() and p._pdf.isEnabled()
        assert (p._en.value(), p._boy.value()) == (210.0, 297.0) and not p._en.isEnabled(), \
            "olcu alanlari secili kagidi gosterir (salt okunur), baska kagidin degerini degil"

        hedef = tmp_path / "Sayfa ğüş.jpg"
        p.jpg_yaz(hedef)
        dizi = coz(hedef)
        assert dizi.shape[:2] == (3508, 2480) and jfif_dpi(hedef.read_bytes()) == (1, 300, 300), "A4 @300 dpi"
        x, y = mm_px(sayfa.kutular[0][0], 300), mm_px(sayfa.kutular[0][1], 300)
        fark = np.abs(dizi[y:y + 531, x:x + 413].astype(np.int16) - coz(tek).astype(np.int16)).mean()
        assert fark < 4, f"sayfadaki kutu tek fotograf dosyasiyla ayni (ortalama fark {fark:.1f})"

        pdf = tmp_path / "sayfa.pdf"
        p.pdf_yaz(pdf)
        veri = pdf.read_bytes()
        assert veri.startswith(b"%PDF-1.4") and b"/MediaBox [0 0 595.2756 841.8898]" in veri, "A4 punto olarak"
        for oge in pencere._sepet:
            assert veri.count(goruntu.jpg_kodla(oge.fotolar[300], 300)) == 1, "PDF'te fotograf, kendi JPG ciktisinin baytlari"

        p._dpi.setCurrentIndex(p._dpi.findData(600))
        p.jpg_yaz(tmp_path / "s600.jpg")
        assert coz(tmp_path / "s600.jpg").shape[:2] == (7016, 4961) and jfif_dpi((tmp_path / "s600.jpg").read_bytes())[1] == 600

        p.kagit_sec("10x15")  # four and two do not fit on the small paper together
        assert p.yerlesim() is None and not p._jpg.isEnabled() and not p._pdf.isEnabled() and "sığmıyor" in p._durum.text()
        p.kagit_sec("ozel", 200.0, 250.0)
        assert p.yerlesim() is not None and sorted(p.kagit()) == [200.0, 250.0] and p._en.isEnabled()
        p.kagit_sec("letter")
        assert (p._en.value(), p._boy.value()) == (215.9, 279.4) and not p._boy.isEnabled()
        p.kagit_sec("ozel")
        assert (p._en.value(), p._boy.value()) == (200.0, 250.0), "ozel kagida donunce yazilan olcu geri gelir"

        with pytest.raises(GoruntuHatasi) as hata:
            p.jpg_yaz(genis_foto)
        assert hata.value.kod == "ozgun_dosya", "sayfa, acilan fotografin uzerine yazilmaz"

        p.kaldir(1)
        assert len(pencere._sepet) == 1
        p.bosalt()
        assert pencere._sepet == [] and not p._jpg.isEnabled() and not p._bosalt.isEnabled()
    finally:
        p.close()

    pencere.sepete_ekle()
    assert len(pencere._sepet) == 1
    sonraki = dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path)
    assert sonraki == onceki, "sepet yalniz bellekte: veri ve gecici klasorde yeni dosya yok"
    pencere.close()
    assert pencere._sepet == [], "sepet pencereyle birlikte silinir"


def test_ozel_olcu_eklenir_saklanir_pro_kapaninca_silinmez(uygulama, pro, pencere, genis_foto, tmp_path, monkeypatch, onay_kutusu):
    # P3: the user's own size: chosen, shown as what it is, saved to the settings, back after a restart; without Pro
    # it is still listed (passive), never deleted
    from passcrop import ayarlar, ozellikler
    from passcrop.arayuz.ana_pencere import AnaPencere
    from passcrop.arayuz.ozel_olcu_penceresi import OzelOlcuPenceresi

    assert not pencere._pro.kilitli_mi("ozel_ekle") and pencere._pro.al("ozel_ekle").isEnabled()
    assert not pencere._ozel_sil_eylemi.isEnabled()
    form = OzelOlcuPenceresi(pencere)
    form.dene()
    assert not form.result() and "ad verin" in form._sorun.text(), "eksik bilgi: pencere acik kalir, ne duzeltilecegini soyler"
    form._ad.setText("Öğrenci kartı")
    form._en.setValue(30.0)
    form._boy.setValue(40.0)
    assert not form._bas_var.isChecked() and not form._alt.isEnabled(), "aralik kutusu onceden isaretli degil"
    form._bas_var.setChecked(True)
    form._alt.setValue(24.0)
    form._ust.setValue(28.0)
    form.dene()
    assert form.result() == OzelOlcuPenceresi.DialogCode.Accepted
    pencere.ozel_olcu_ekle(form.kayit())
    pencere.ozel_olcu_ekle({"ad": "Aralıksız", "genislik_mm": 40, "yukseklik_mm": 50})
    assert [o.kod for o in pencere._ozel_olculer] == ["ozel_1", "ozel_2"] and pencere._sablon.currentData() == "ozel_2"
    assert pencere._ozel_sil_eylemi.isEnabled()

    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "ozel_1")
    assert pencere._sablon.currentText() == "Öğrenci kartı"
    bilgi = pencere._sablon_bilgi.text()
    assert "30 × 40 mm" in bilgi and "Resmî kaynağı yok; sizin girdiğiniz ölçü." in bilgi and "Kaynak:" not in bilgi
    assert "tahmini: 26,0 mm (ölçü aralığı 24–28 mm)" in satir(pencere, "Baş yüksekliği")[1]
    pencere._cizgiyi_onayla()
    assert satir(pencere, "Baş yüksekliği")[0] == denetim.ARALIKTA
    gorunen = " ".join([bilgi, pencere._kilavuz.text(), *(m for _, m in pencere._denetim.satirlar())])
    assert "kural" not in gorunen.lower(), "kaynaksiz olcude kural sozu gecmez"
    hedef = tmp_path / "ozel.jpg"
    pencere.fotograf_yaz(hedef)
    assert coz(hedef).shape[:2] == (mm_px(40, 300), mm_px(30, 300))
    sablon_sec(uygulama, pencere, "ozel_2")
    assert "baş aralığı girilmedi" in satir(pencere, "baş aralığı")[1] and "girilmedi" in pencere._kilavuz.text()

    kayitli = json.loads((tmp_path / "ayarlar.json").read_text(encoding="utf-8"))["ozel_olculer"]
    assert [k["ad"] for k in kayitli] == ["Öğrenci kartı", "Aralıksız"] and kayitli[0]["bas_mm"] == [24.0, 28.0]

    ayarlar.yukle()
    yeniden = AnaPencere()
    try:
        assert [o.ad for o in yeniden._ozel_olculer] == ["Öğrenci kartı", "Aralıksız"], "yeniden acilista ayni"
        assert yeniden._secili_olcu().tur == "ozel", "son secilen ozel olcu secili gelir"
    finally:
        yeniden.close()

    monkeypatch.setattr(ozellikler, "_pro_sorgula", None)  # no licence key: still unlocked in MIT release
    ayarlar.yukle()
    lisanssiz = AnaPencere()
    try:
        sira = lisanssiz._sablon.findData("ozel_1")
        assert sira >= 0 and lisanssiz._sablon.model().item(sira).isEnabled(), "lisanssiz da ozel olcu aciktir"
        assert lisanssiz._secili_olcu().tur == "ozel"
        assert not lisanssiz._pro.kilitli_mi("ozel_ekle") and lisanssiz._ozel_sil_eylemi.isEnabled()
    finally:
        lisanssiz.close()
    assert len(json.loads((tmp_path / "ayarlar.json").read_text(encoding="utf-8"))["ozel_olculer"]) == 2, "veri silinmedi"

    sablon_sec(uygulama, pencere, "ozel_1")
    pencere.ozel_olcu_sil()
    assert [o.kod for o in pencere._ozel_olculer] == ["ozel_2"] and pencere._secili_olcu().tur != "ozel"
    pencere.ozel_olcu_ekle({"ad": "Yeni", "genislik_mm": 35, "yukseklik_mm": 45})
    assert pencere._ozel_olculer[-1].kod == "ozel_3", "yeni olcunun kodu duranlarla cakismaz"


def test_sayfa_kaydederken_uyarilar_kisi_kisi_sorulur(uygulama, pro, pencere, genis_foto, tmp_path, monkeypatch, onay_kutusu):
    from passcrop.arayuz.sayfa_penceresi import SayfaPenceresi

    gorulen, sec = onay_kutusu
    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")
    pencere.sepete_ekle()                          # person 1: nothing to look at
    sablon_sec(uygulama, pencere, "ca_pasaport")
    pencere._ayarla("kaydir", 60.0, 0.0)
    pencere.sepete_ekle()                          # person 2: frame outside the photo, and a source with a condition
    p = SayfaPenceresi(pencere._sepet, 300, None, pencere)
    try:
        p.kagit_sec("a4")
        monkeypatch.setattr(p, "_hedef_sor", lambda uzanti: tmp_path / f"sayfa.{uzanti}")
        sec[0] = 1
        p.jpg_kaydet()
        assert not (tmp_path / "sayfa.jpg").exists() and len(gorulen) == 1, "onaysiz dosya yazilmaz"
        ayrinti, dugmeler, varsayilan = gorulen[-1][1], gorulen[-1][3], gorulen[-1][4]
        assert "2. fotoğraf, Kanada" in ayrinti and "dışına taşıyor" in ayrinti and "1. fotoğraf" not in ayrinti
        assert ayrinti.index("2. fotoğraf") < ayrinti.index("kaynağındaki şart") < ayrinti.index("Özet:") < ayrinti.index("printed at home")
        assert dugmeler == ["Yine de kaydet", "Geri dön"] and varsayilan == "Geri dön"
        sec[0] = 0
        p.jpg_kaydet()
        p.pdf_kaydet()
        assert (tmp_path / "sayfa.jpg").exists() and (tmp_path / "sayfa.pdf").exists() and len(gorulen) == 3, \
            "fotografa ait uyari her kayitta sorulur"

        p.kaldir(1)
        p.jpg_kaydet()
        assert len(gorulen) == 3, "uyarisiz ve sartsiz sayfa soru sormaz"

        pencere._ayarla("otomatige_don")           # the same person framed properly: only the source's condition left
        pencere.sepete_ekle()
        p._satirlari_kur()
        assert pencere._sepet[1].uyarilar[300] == [] and pencere._sepet[1].sart
        p.jpg_kaydet()
        p.jpg_kaydet()
        assert len(gorulen) == 4 and "fotoğraf, " not in gorulen[-1][1], "yalniz kaynak sarti: bu sepet icin bir kez"
    finally:
        p.close()


# --- Pro: batch work ---

@pytest.fixture
def ozet_kutusu(monkeypatch):
    """Stands in for the user at the question asked before a queue is written: `sec[0]` is the button pressed (in
    the order shown; -1 is the last one, going back). Every window shown is recorded as (introduction, list, button
    texts, default button)."""
    from passcrop.arayuz.toplu import IlerlemePenceresi, OzetPenceresi

    gorulen, sec = [], [0]

    def sahte_exec(p):
        gorulen.append((p._giris.text(), p._liste.toPlainText(), [d.text() for d in p._dugmeler],
                        [d.text() for d in p._dugmeler if d.isDefault()]))
        p._dugmeler[sec[0]].click()

    def sessiz_ac(p):
        p.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)  # the progress window is real: it must not take
        asil_ac(p)                                                   # the keyboard from whoever runs the tests

    asil_ac = IlerlemePenceresi.open
    monkeypatch.setattr(IlerlemePenceresi, "open", sessiz_ac)
    monkeypatch.setattr(OzetPenceresi, "exec", sahte_exec)
    # the background check is not what these tests are about; the pasted face would trip it
    monkeypatch.setattr("passcrop.sistem.goruntu.fon_sapmasi", lambda _foto: 0.0)
    return gorulen, sec


def kopyalar(foto: Path, klasor: Path, adlar) -> list[Path]:
    klasor.mkdir()
    yollar = [klasor / ad for ad in adlar]
    for yol in yollar:
        yol.write_bytes(foto.read_bytes())
    return yollar


def kuyruk_bekle(uygulama, pencere):
    bekle(uygulama, lambda: pencere._is is None and pencere._toplu_is is None, sure=120.0)


def bas_durumu(hazir) -> str:
    return next(b.durum for b in hazir.bulgular if b.kod == "bas")


def test_pro_kapaliyken_toplu_islem_gorunur_ama_pasif(uygulama, pencere, genis_foto, tmp_path):
    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    for kod in ("coklu_ac", "hepsini_kaydet"):
        assert not pencere._pro.kilitli_mi(kod) and pencere._pro.al(kod).isVisible(), "Acik kaynak surumde acik"
    ac(uygulama, pencere, yollar[0])
    assert pencere._oturum is not None and not pencere._kuyruk_cubugu.isVisible(), "tek fotograf acilir"


def test_toplu_islem_her_fotografin_isi_ayri_uyarililar_sayilarak_sorulur(uygulama, pro, pencere, genis_foto, tmp_path,
                                                                          monkeypatch, ozet_kutusu, caplog):
    from passcrop.ceviri import D

    gorulen, sec = ozet_kutusu
    onceki = dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path)
    ayse, baris, cagla = yollar = kopyalar(genis_foto, tmp_path / "Müşteriler ğüş", ["Ayşe.jpg", "Barış.jpg", "Çağla.jpg"])
    ozgun = {y: hashlib.sha256(y.read_bytes()).hexdigest() for y in yollar}
    cikti = tmp_path / "çıktı"
    cikti.mkdir()
    monkeypatch.setattr(pencere, "_klasor_sor", lambda: cikti)
    hazirlananlar, asil_sor = [], pencere._toplu_sor
    monkeypatch.setattr(pencere, "_toplu_sor", lambda hazirlar, olcu: (hazirlananlar.append(hazirlar), asil_sor(hazirlar, olcu))[1])
    assert not pencere._pro.kilitli_mi("coklu_ac") and pencere._pro.al("coklu_ac").isEnabled()
    assert not pencere._pro.al("hepsini_kaydet").isEnabled(), "kuyruk yokken kaydedilecek bir sey yok"

    # the queue: every photo keeps its own guide line and corrections
    pencere.kuyruk_ac(yollar)
    kuyruk_bekle(uygulama, pencere)
    sablon_sec(uygulama, pencere, "icao_genel")
    assert pencere._kuyruk_cubugu.isVisible() and pencere._kuyruk_etiketi.text() == "Fotoğraf 1 / 3"
    assert not pencere._onceki.isEnabled() and pencere._sonraki.isEnabled() and pencere._pro.al("hepsini_kaydet").isEnabled()
    pencere._cizgiyi_onayla()                      # photo 1: line confirmed, nothing to look at
    assert pencere._denetim.uyarilar() == []
    birinci_bulgular = list(pencere._bulgular)
    pencere._sonraki.click()
    kuyruk_bekle(uygulama, pencere)
    assert pencere._oturum.yol == baris and not pencere._oturum.cizgi_onayli, "onay fotograftan fotografa tasinmaz"
    pencere._ayarla("kaydir", 60.0, 0.0)           # photo 2: frame outside the photo, line not confirmed
    assert any("dışına taşıyor" in m for m in pencere._denetim.uyarilar())
    pencere._sonraki.click()                       # photo 3: left as the program placed it
    kuyruk_bekle(uygulama, pencere)
    assert pencere._kuyruk_etiketi.text() == "Fotoğraf 3 / 3" and not pencere._sonraki.isEnabled()
    pencere._onceki.click()
    kuyruk_bekle(uygulama, pencere)
    assert pencere._oturum.yol == baris and pencere._oturum.ayar.kaydir_x_mm == 60.0, "duzeltme fotografiyla saklanir"
    assert any("dışına taşıyor" in m for m in pencere._denetim.uyarilar())
    pencere._onceki.click()
    kuyruk_bekle(uygulama, pencere)
    assert pencere._oturum.yol == ayse and pencere._oturum.cizgi_onayli and pencere._bulgular == birinci_bulgular
    assert (pencere._onceki.shortcut().toString(), pencere._sonraki.shortcut().toString()) == ("Ctrl+PgUp", "Ctrl+PgDown")
    QTest.keyClick(pencere._tuval, Qt.Key.Key_PageUp, Qt.KeyboardModifier.ControlModifier)
    assert pencere._oturum.ayar.donme_derece == 0.0, "kuyrugun basinda Ctrl+PgUp cerceveyi dondurmez"
    tek = tmp_path / "tek.jpg"
    pencere.fotograf_yaz(tek)

    kok = logging.getLogger("passcrop")
    onceki_yayilma, kok.propagate = kok.propagate, True
    tik = [0]
    sayac = QTimer()
    sayac.timeout.connect(lambda: tik.__setitem__(0, tik[0] + 1))
    try:
        with caplog.at_level(logging.DEBUG, logger="passcrop"):
            # going back writes nothing; the preparation ran off the interface thread
            sec[0] = -1
            sayac.start(2)
            pencere.hepsini_kaydet()
            assert pencere._ilerleme.isVisible() and pencere._ilerleme.isModal()
            kuyruk_bekle(uygulama, pencere)
            sayac.stop()
            assert pencere._son_is_parcacigi != threading.get_ident(), "hazirlama arayuz is parcaciginda calismamali"
            assert tik[0] >= 3, f"hazirlama sirasinda arayuz olay dongusu islemeli (tik={tik[0]})"
            assert pencere._ilerleme is None and list(cikti.iterdir()) == []
            giris, liste, dugmeler, varsayilan = gorulen[-1]
            assert giris == "Kuyrukta 3 fotoğraf var. Kaydetmeden önce şunlara bakın."
            assert "Uyarısı olan fotoğraflar (1)\n2. Barış.jpg\n    • " in liste and "dışına taşıyor" in liste
            assert "denetlenmeyen fotoğraflar (2)\n2. Barış.jpg\n3. Çağla.jpg" in liste and "Ayşe" not in liste
            assert dugmeler == ["Hepsini kaydet: 3 (1 uyarılı)", "Yalnız uyarısızları kaydet: 2", "Geri dön"]
            assert varsayilan == ["Geri dön"], "varsayilan dugme kaydetmez"

            # the head is judged only where the user confirmed the line; the findings are the window's own
            hazirlar = hazirlananlar[-1]
            assert bas_durumu(hazirlar[0]) == denetim.ARALIKTA and hazirlar[0].bulgular == birinci_bulgular
            assert [bas_durumu(h) for h in hazirlar[1:]] == [denetim.BILGI] * 2 and [h.onaysiz for h in hazirlar] == [False, True, True]
            assert hazirlar[0].jpeg == tek.read_bytes(), "kuyruktan yazilan dosya 'fotografi kaydet'in yazdigiyla ayni"

            # only the ones without warnings
            sec[0] = 1
            pencere.hepsini_kaydet()
            kuyruk_bekle(uygulama, pencere)
            assert sorted(p.name for p in cikti.iterdir()) == ["Ayşe-passcrop-icao_genel.jpg", "Çağla-passcrop-icao_genel.jpg"]
            assert (cikti / "Ayşe-passcrop-icao_genel.jpg").read_bytes() == tek.read_bytes()
            assert pencere._durum.text() == D("toplu.kaydedildi", adet="2")

            # all of them, into the folder the photos are in: new names, nothing replaced
            sec[0] = 0
            monkeypatch.setattr(pencere, "_klasor_sor", lambda: ayse.parent)
            pencere.hepsini_kaydet()
            pencere.hepsini_kaydet()  # a second request while the first is running is ignored
            kuyruk_bekle(uygulama, pencere)
            pencere.hepsini_kaydet()
            kuyruk_bekle(uygulama, pencere)
    finally:
        sayac.stop()
        kok.propagate = onceki_yayilma
    assert len(gorulen) == 4, "fotografa ait uyari her kayitta sorulur"
    assert sorted(p.name for p in ayse.parent.iterdir()) == sorted(
        [y.name for y in yollar] + [f"{y.stem}-passcrop-icao_genel{ek}.jpg" for y in yollar for ek in ("", " (2)")])
    assert {y: hashlib.sha256(y.read_bytes()).hexdigest() for y in yollar} == ozgun, "ozgun dosyalara dokunulmaz"
    assert jfif_dpi((ayse.parent / "Barış-passcrop-icao_genel.jpg").read_bytes()) == (1, 300, 300)

    # personal data: nothing left behind, no name in the log
    assert dosyalar(os.environ["LOCALAPPDATA"], os.environ["TEMP"], haric=tmp_path) == onceki, "gecici dosya yok"
    gunluk = caplog.text
    assert gunluk.count("toplu hazirlama: 3 / 3 fotograf") == 4 and "toplu yazma: 2 / 2 dosya" in gunluk
    assert gunluk.count("toplu yazma: 3 / 3 dosya") == 2
    for sizinti in ("Ayşe", "Barış", "Çağla", "Müşteriler", "çıktı", str(tmp_path), "\\Users\\"):
        assert sizinti not in gunluk, f"gunlukte kullanici icerigi: {sizinti}"

    # opening one photo ends batch work
    ac(uygulama, pencere, genis_foto)
    assert pencere._kuyruk == [] and not pencere._kuyruk_cubugu.isVisible() and not pencere._pro.al("hepsini_kaydet").isEnabled()


def test_toplu_hazirlama_iptal_edilir_hicbir_sey_yazilmaz(uygulama, pro, pencere, genis_foto, tmp_path, monkeypatch,
                                                         ozet_kutusu, caplog):
    import re

    from PySide6.QtWidgets import QPushButton

    from passcrop.arayuz.toplu import IlerlemePenceresi
    from passcrop.ceviri import D

    gorulen, _sec = ozet_kutusu
    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", [f"{i}.jpg" for i in range(8)])
    monkeypatch.setattr(pencere, "_klasor_sor", lambda: pytest.fail("iptalden sonra klasor sorulmaz"))
    asil_ilerle = IlerlemePenceresi.ilerle

    def ilerle_ve_iptal(p, yapilan, toplam):
        asil_ilerle(p, yapilan, toplam)
        if yapilan == 1:
            p.findChild(QPushButton).click()  # the Cancel button, after the first photo

    monkeypatch.setattr(IlerlemePenceresi, "ilerle", ilerle_ve_iptal)
    pencere.kuyruk_ac(yollar)
    kuyruk_bekle(uygulama, pencere)
    kok = logging.getLogger("passcrop")
    onceki_yayilma, kok.propagate = kok.propagate, True
    try:
        with caplog.at_level(logging.INFO, logger="passcrop"):
            pencere.hepsini_kaydet()
            kuyruk_bekle(uygulama, pencere)
    finally:
        kok.propagate = onceki_yayilma
    hazirlanan = int(re.search(r"toplu hazirlama: (\d+) / 8 fotograf", caplog.text).group(1))
    assert 1 <= hazirlanan < 8, "iptal kalan fotograflari hazirlamadan durdurur"
    assert gorulen == [] and pencere._durum.text() == D("toplu.iptal_edildi") and pencere._ilerleme is None
    assert sorted(p.name for p in (tmp_path / "kuyruk").iterdir()) == sorted(y.name for y in yollar)
    assert pencere._kuyruk_etiketi.text() == "Fotoğraf 1 / 8", "kuyruk yerinde: iptalden sonra calismaya devam edilir"


def test_kuyrukta_acilamayan_fotograf_adiyla_bildirilir_digerleri_surer(uygulama, pro, pencere, genis_foto, tmp_path,
                                                                        monkeypatch, ozet_kutusu):
    from passcrop.ceviri import D

    gorulen, sec = ozet_kutusu
    mesajlar = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _ust, _baslik, metin: mesajlar.append(metin))
    bir, iki = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    bozuk, bos = bir.with_name("bozuk.jpg"), bir.with_name("boş.jpg")
    bozuk.write_bytes(b"fotograf degil")
    bos.write_bytes(b"")

    pencere.kuyruk_ac([bozuk, bir, bos, iki, bir])  # the same file twice: it is in the queue once
    kuyruk_bekle(uygulama, pencere)
    sablon_sec(uygulama, pencere, "icao_genel")
    assert mesajlar == [D("toplu.acilamadi", ad="bozuk.jpg", neden=D("goruntu.hata.bozuk"))]
    assert pencere._oturum.yol == bir and pencere._kuyruk_etiketi.text() == "Fotoğraf 1 / 3", "kuyruk siradaki fotografa gecer"
    pencere._cizgiyi_onayla()
    pencere._sonraki.click()
    kuyruk_bekle(uygulama, pencere)
    assert mesajlar[1:] == [D("toplu.acilamadi", ad="boş.jpg", neden=D("goruntu.hata.bos"))]
    assert pencere._oturum.yol == bir and pencere._oturum.cizgi_onayli and pencere._kuyruk_etiketi.text() == "Fotoğraf 1 / 2", \
        "acilamayan fotograf listeden cikar, pencere gosterdigi fotografta ve onun isinde kalir"
    pencere._sonraki.click()
    kuyruk_bekle(uygulama, pencere)
    assert pencere._oturum.yol == iki and pencere._kuyruk_etiketi.text() == "Fotoğraf 2 / 2" and not pencere._sonraki.isEnabled()
    assert pencere._kuyruk[0].durum["cizgi_onayli"], "ilk fotografin isi saklandi"

    # a photo that went bad after it was looked at: named in the summary, not written, the others are
    bir.write_bytes(b"")
    cikti = tmp_path / "cikti"
    cikti.mkdir()
    monkeypatch.setattr(pencere, "_klasor_sor", lambda: cikti)
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    _giris, liste, dugmeler, _varsayilan = gorulen[-1]
    assert f"kaydedilmeyecek fotoğraflar (1)\n1. bir.jpg: {D('goruntu.hata.bos')}" in liste
    assert "denetlenmeyen fotoğraflar (1)\n2. iki.jpg" in liste and dugmeler == ["Kaydet: 1", "Geri dön"]
    assert [p.name for p in cikti.iterdir()] == ["iki-passcrop-icao_genel.jpg"]
    assert len(mesajlar) == 2

    # a queue with nothing that opens: batch work ends, the window keeps what it shows
    pencere.kuyruk_ac([bozuk, bos])
    kuyruk_bekle(uygulama, pencere)
    assert len(mesajlar) == 4 and pencere._kuyruk == [] and not pencere._kuyruk_cubugu.isVisible()
    assert pencere._oturum.yol == iki and not pencere._pro.al("hepsini_kaydet").isEnabled()


def test_toplu_islemde_kaynak_sarti_kuyruk_icin_bir_kez_sorulur(uygulama, pro, pencere, genis_foto, tmp_path, monkeypatch,
                                                               ozet_kutusu):
    gorulen, sec = ozet_kutusu
    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    cikti = tmp_path / "cikti"
    cikti.mkdir()
    monkeypatch.setattr(pencere, "_klasor_sor", lambda: cikti)

    def kuyrugu_ac_cizgileri_onayla():
        pencere.kuyruk_ac(yollar)
        kuyruk_bekle(uygulama, pencere)
        sablon_sec(uygulama, pencere, "ca_pasaport")   # a size whose source has a condition
        pencere._cizgiyi_onayla()
        assert [b for b in pencere._bulgular if b.kod != "kullanim" and b.durum in (denetim.UYARI, denetim.ARALIK_DISI)] == []
        pencere._sonraki.click()
        kuyruk_bekle(uygulama, pencere)
        pencere._cizgiyi_onayla()

    kuyrugu_ac_cizgileri_onayla()
    sec[0] = -1
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    _giris, liste, dugmeler, _varsayilan = gorulen[-1]
    assert liste.startswith("Bu ölçünün kaynağındaki şart:") and "We don’t accept photos printed at home" in liste
    assert dugmeler == ["Kaydet: 2", "Geri dön"] and list(cikti.iterdir()) == []
    sec[0] = 0
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    assert len(gorulen) == 2 and len(list(cikti.iterdir())) == 2, "geri donmek sarti kabul etmek degildir"
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    assert len(gorulen) == 2 and len(list(cikti.iterdir())) == 4, "yalniz kaynak sarti: bu kuyruk icin bir kez"
    kuyrugu_ac_cizgileri_onayla()                  # a new queue asks again
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    assert len(gorulen) == 3 and gorulen[-1][1].startswith("Bu ölçünün kaynağındaki şart:")


# --- Pro: locked commands, the note of a locked feature, the Pro page ---

PRO_KOMUTLARI = {  # entry point: (feature, language key of the menu text, shortcut)
    "coklu_ac": ("toplu_islem", "menu.dosya.coklu_ac", "Ctrl+Shift+O"),
    "yerlesim": ("sayfa_yerlesimi", "menu.dosya.yerlesim", "Ctrl+L"),
    "hepsini_kaydet": ("toplu_islem", "menu.dosya.hepsini_kaydet", "Ctrl+Alt+S"),
    "ozel_ekle": ("ozel_olcu", "menu.araclar.ozel_ekle", ""),
}


@pytest.fixture
def balonlar(monkeypatch):
    """The note of a locked feature is a pop-up: while open it takes the keyboard and the mouse of whoever runs the
    tests, so it is never shown here. Every note that would have been shown is recorded instead."""
    from passcrop.arayuz.pro_kapisi import Balon

    gosterilen = []
    monkeypatch.setattr(Balon, "goster", lambda balon, _nokta: gosterilen.append(balon))
    return gosterilen


@pytest.fixture
def acilan_adresler(monkeypatch):
    import webbrowser

    adresler = []
    monkeypatch.setattr(webbrowser, "open", lambda adres: adresler.append(adres))
    return adresler


@pytest.fixture
def acilan_konular(monkeypatch):
    konular = []
    monkeypatch.setattr("passcrop.arayuz.yardim_penceresi.yardim_ac", lambda konu, _ust=None: konular.append(konu))
    return konular


def menu_sirasi(pencere) -> list[list[str]]:
    return [[e.text() for e in a.menu().actions()] for a in pencere.menuBar().actions()]


def test_pro_kapaliyken_her_pro_komutu_kilitli_rozetli_ve_yalniz_not_acar(uygulama, pencere, genis_foto, tmp_path, monkeypatch,
                                                                         onay_kutusu, balonlar, acilan_adresler,
                                                                         acilan_konular):
    from PySide6.QtGui import QAction

    from passcrop.arayuz.gelkansoft_tema import ProRozeti
    from passcrop.arayuz.pro_penceresi import ProPenceresi
    from passcrop.ceviri import D

    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")
    monkeypatch.setattr(pencere, "_hedef_sor", lambda *_a: tmp_path / "cikti.jpg")
    pencere.fotograf_kaydet()
    pencere.sayfa_kaydet()
    assert (tmp_path / "cikti.jpg").exists() and balonlar == [] and pencere.findChildren(ProPenceresi) == []
    assert pencere._pro.balon is None
    assert pencere.findChildren(ProRozeti) == []

    for kod, (_ozellik, anahtar, kisayol) in PRO_KOMUTLARI.items():
        eylem = pencere._pro.al(kod)
        assert type(eylem) is QAction and eylem.isVisible(), f"{kod}: acik kaynak surumde dogrudan QAction"
        assert eylem.text() == D(anahtar) and eylem.shortcut().toString() == kisayol


def test_pro_durumu_calisirken_degisince_komutlar_yerinde_yenilenir_kuyruk_ve_olculer_silinmez(
        uygulama, pencere, genis_foto, tmp_path, monkeypatch, balonlar, ozet_kutusu):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtGui import QAction

    from passcrop import ozellikler
    from passcrop.arayuz.gelkansoft_tema import ProRozeti
    from passcrop.ceviri import D

    def gecis(pro: bool):
        monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: pro)
        pencere.pro_durumu_degisti()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    acik_sira = menu_sirasi(pencere)
    for kod, (_ozellik, anahtar, kisayol) in PRO_KOMUTLARI.items():
        eylem = pencere._pro.al(kod)
        assert type(eylem) is QAction and eylem.text() == D(anahtar) and eylem.shortcut().toString() == kisayol
    assert pencere.findChildren(ProRozeti) == [] and not pencere._pro_al_eylemi.isVisible()
    assert pencere._pro.al("coklu_ac").isEnabled() and not pencere._pro.al("yerlesim").isEnabled()

    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    pencere.kuyruk_ac(yollar)
    kuyruk_bekle(uygulama, pencere)
    sablon_sec(uygulama, pencere, "icao_genel")
    pencere._cizgiyi_onayla()
    pencere._sonraki.click()
    kuyruk_bekle(uygulama, pencere)
    pencere.ozel_olcu_ekle({"ad": "Kart", "genislik_mm": 30, "yukseklik_mm": 40})
    assert pencere._secili_olcu().tur == "ozel" and pencere._pro.al("yerlesim").isEnabled()

    gecis(False)
    assert menu_sirasi(pencere) == acik_sira and all(type(pencere._pro.al(k)) is QAction for k in PRO_KOMUTLARI)
    assert pencere.findChildren(ProRozeti) == [] and not pencere._pro_al_eylemi.isVisible()
    assert [k.yol for k in pencere._kuyruk] == yollar and pencere._kuyruk[0].durum["cizgi_onayli"], "kuyruk silinmez"
    assert pencere._sablon.model().item(pencere._sablon.findData("ozel_1")).isEnabled()
    assert pencere._onceki.isEnabled() and pencere._hepsini_dugmesi.isEnabled() and pencere._pro.al("hepsini_kaydet").isEnabled()
    sablon_sec(uygulama, pencere, "icao_genel")
    pencere._onceki.click()
    kuyruk_bekle(uygulama, pencere)
    assert pencere._oturum.yol == yollar[0] and pencere._oturum.cizgi_onayli, "ilk fotografin isi yerinde"


def test_pro_sayfasi_karsilastirma_fiyat_ve_anahtar_kancasi(uygulama, pencere, monkeypatch, acilan_adresler, acilan_konular):
    from PySide6.QtCore import QUrl
    from PySide6.QtWidgets import QCheckBox, QLineEdit, QPushButton

    from passcrop.arayuz import pro_penceresi
    from passcrop.arayuz.gelkansoft_tema import BirincilDugme
    from passcrop.arayuz.pro_penceresi import ProPenceresi
    from passcrop.ceviri import D, yukle
    from passcrop.ozellikler import PRO_GEREKIR, YARDIM_KONUSU, Ozellik

    # Help > "Get Pro" opens the page; the licence window does not exist yet, so the page gets nothing to open
    acilan = []
    monkeypatch.setattr(ProPenceresi, "exec", lambda p: acilan.append(p))
    assert not pencere._pro_al_eylemi.isVisible() and pencere._pro_al_eylemi.text() == "&Pro'yu al"
    pencere._pro_al_eylemi.trigger()
    (p,) = acilan
    assert p.windowTitle() == "PassCrop Pro" and p.deger.text() == D("pro_sayfa.deger")
    assert p.anahtarim_var is None and all("anahtar" not in d.text() for d in p.findChildren(QPushButton)), \
        "lisans penceresi yokken 'Zaten anahtarim var' gosterilmez"

    # the comparison comes from ozellikler.py: every feature once, the free ones in both columns
    satirlar = pro_penceresi.karsilastirma_html().split("<tr>")[2:]
    assert len(satirlar) == len(Ozellik)
    for ozellik, satir_ in zip(Ozellik, satirlar):
        hucreler = [h.split("<")[0] for h in satir_.split("'center'>")[1:]]
        assert D(f"ozellik.{ozellik.value}.ad") in satir_
        assert hucreler == (["Yok", "Var"] if PRO_GEREKIR[ozellik] else ["Var", "Var"]), ozellik
        if PRO_GEREKIR[ozellik]:
            assert D(f"ozellik.{ozellik.value}.fayda") in satir_ and f"yardim:{YARDIM_KONUSU[ozellik]}" in satir_
    metin = p.tablo.toPlainText()
    assert metin.count(D("pro.nasil_calisir")) == 4 and "Toplu işlem" in metin and "10 × 15 cm baskı sayfası" in metin

    # price, "one-time" and the number of computers in one sentence; the refund sentence; one primary button
    assert p.fiyat.text() == "9,00 USD — tek seferlik · 3 bilgisayar · bütün 1.x güncellemeleri dahil"
    assert p.iade.text().startswith("14 gün içinde, sebep sorulmadan iade.") and "program ödeme almaz" in p.iade.text()
    assert p.findChildren(BirincilDugme) == [p.pro_al] and p.pro_al.text() == "&Pro'yu al"
    assert p.findChildren(QLineEdit) == [] and p.findChildren(QCheckBox) == [], "odeme alani ve isaretli kutu yok"
    p.pro_al.click()
    assert acilan_adresler == ["https://gelkansoft.com/tr/passcrop/#surumler"]
    p._bag(QUrl("yardim:baski"))
    assert acilan_konular == ["baski"], "'Nasil calisir?' yerlesik yardimi acar"
    gorunen = " ".join([p.deger.text(), metin, p.fiyat.text(), p.iade.text()]).lower()
    for yasak in ("kabul edilir", "onaylı", "garanti", "son gün", "yalnız bugün", "indirim"):
        assert yasak not in gorunen, f"Pro sayfasinda yasakli soz: {yasak}"

    # with a licence window to open, the link is there and opens it (not a second sale)
    cagrilar = []
    anahtarli = ProPenceresi(pencere, lisans_ac=lambda: cagrilar.append("lisans"))
    assert anahtarli.anahtarim_var.text() == D("pro_sayfa.anahtarim_var") == "Zaten &anahtarım var"
    anahtarli.anahtarim_var.click()
    assert cagrilar == ["lisans"] and anahtarli.result() == ProPenceresi.DialogCode.Accepted

    # numbers follow the interface language
    yukle("en")
    QLocale.setDefault(QLocale("en"))
    assert pro_penceresi.fiyat_satiri() == "9.00 USD — one-time · 3 computers · all 1.x updates included"
    assert ProPenceresi(pencere).iade.text().startswith("Refund within 14 days, no questions asked.")


@pytest.mark.parametrize("tema", ["acik", "koyu"])
def test_kilitli_komut_metni_okunur_kalir(uygulama, pencere, monkeypatch, tema):
    # 5.16.9: the text of a locked command is muted but stays readable, at least 3:1 against the menu
    from PySide6.QtGui import QPalette

    from passcrop import ozellikler
    from passcrop.arayuz import pro_kapisi
    from passcrop.arayuz.ayarlar_penceresi import tema_uygula

    monkeypatch.setattr(ozellikler, "acik_mi", lambda _o: False)
    monkeypatch.setattr(ozellikler, "pro_mu", lambda: False)
    monkeypatch.setattr(pro_kapisi, "acik_mi", lambda _o: False)
    pencere.pro_durumu_degisti()

    def parlaklik(renk) -> float:
        def kanal(deger):
            return deger / 12.92 if deger <= 0.03928 else ((deger + 0.055) / 1.055) ** 2.4

        return 0.2126 * kanal(renk.redF()) + 0.7152 * kanal(renk.greenF()) + 0.0722 * kanal(renk.blueF())

    def karsitlik(a, b) -> float:
        acik_, koyu_ = sorted((parlaklik(a), parlaklik(b)), reverse=True)
        return (acik_ + 0.05) / (koyu_ + 0.05)

    tema_uygula(tema)
    try:
        uygulama.processEvents()
        (satir_,) = pencere._pro.al("yerlesim").createdWidgets()
        metin = satir_.etiket.palette().color(QPalette.ColorRole.PlaceholderText)
        menu = satir_.parentWidget()
        for rol in (QPalette.ColorRole.Window, QPalette.ColorRole.Base):
            oran = karsitlik(metin, menu.palette().color(rol))
            assert oran >= 3.0, f"{tema}: kilitli metin / menu zemini ({rol.name}) karsitligi {oran:.2f}"
    finally:
        tema_uygula("sistem")


def birakma_olayi(tur, yollar):
    from PySide6.QtCore import QMimeData, QPointF, QUrl

    veri = QMimeData()
    veri.setUrls([QUrl.fromLocalFile(str(y)) for y in yollar])
    olay = tur(QPointF(10, 10) if tur.__name__ == "QDropEvent" else QPoint(10, 10), Qt.DropAction.CopyAction, veri,
               Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    olay.veri = veri  # the event does not keep the data alive
    return olay


def test_birden_cok_dosya_birakmak_pro_ile_kuyruk_acar_pro_yokken_yalniz_bilgi_verir(uygulama, pencere, genis_foto, tmp_path,
                                                                                    monkeypatch, balonlar):
    from PySide6.QtGui import QDragEnterEvent, QDropEvent

    from passcrop import ozellikler
    from passcrop.ceviri import D

    bilgiler = []
    monkeypatch.setattr(QMessageBox, "information", lambda _ust, _baslik, metin: bilgiler.append(metin))
    bir, iki = yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    yazi = tmp_path / "not.txt"
    yazi.write_text("fotograf degil", encoding="utf-8")

    def kabul(*dosyalar_) -> bool:
        olay = birakma_olayi(QDragEnterEvent, dosyalar_)
        pencere.dragEnterEvent(olay)
        return olay.isAccepted()

    assert kabul(bir) and kabul(bir, iki) and kabul(bir, yazi) and not kabul(yazi) and not kabul(yazi, yazi)

    # one photo opens as single photo
    pencere.dropEvent(birakma_olayi(QDropEvent, [bir]))
    bekle(uygulama, lambda: pencere._is is None)
    assert pencere._oturum.yol == bir and pencere._kuyruk == []

    # multiple photos open the queue directly
    pencere.dropEvent(birakma_olayi(QDropEvent, yollar))
    kuyruk_bekle(uygulama, pencere)
    assert [k.yol for k in pencere._kuyruk] == yollar and pencere._kuyruk_etiketi.text() == "Fotoğraf 1 / 2"
    assert bilgiler == []
