"""The PDF sheet, measured with a reader that is not ours: Qt's PDF module draws the page and the picture is measured.

Qt's PDF module is used by the tests only; the program itself writes the PDF by hand and never imports it."""
import re

import numpy as np
import pytest

from passcrop.cekirdek import baski
from passcrop.cekirdek.birim import mm_px
from passcrop.cekirdek.pdf import NOKTA, jpeg_boyutu, sayfa_pdf
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import GoruntuHatasi

RENKLER = [(40, 40, 220), (220, 60, 40), (40, 200, 60)]  # BGR: red, blue, green photos


def duz(en_mm, boy_mm, dpi, renk):
    return np.full((mm_px(boy_mm, dpi), mm_px(en_mm, dpi), 3), renk, np.uint8)


def ciz(veri: bytes, dpi: int) -> tuple[np.ndarray, tuple[float, float]]:
    """The first page drawn at `dpi` as an RGB array, and the page size in points."""
    from PySide6.QtCore import QBuffer, QByteArray, QSize
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocument

    tampon = QBuffer()
    tampon.setData(QByteArray(veri))
    tampon.open(QBuffer.OpenModeFlag.ReadOnly)
    belge = QPdfDocument()
    belge.load(tampon)
    assert belge.pageCount() == 1, f"okuyucu belgeyi acamadi: {belge.error()}"
    nokta = belge.pagePointSize(0)
    en, boy = round(nokta.width() / 72 * dpi), round(nokta.height() / 72 * dpi)
    zemin = QImage(en, boy, QImage.Format.Format_RGB888)
    zemin.fill(0xFFFFFF)
    sayfa = belge.render(0, QSize(en, boy)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    from PySide6.QtGui import QPainter

    boyaci = QPainter(zemin)
    boyaci.drawImage(0, 0, sayfa)  # the reader draws on a transparent page: put it on white paper
    boyaci.end()
    dizi = np.frombuffer(zemin.constBits(), np.uint8).reshape(boy, zemin.bytesPerLine())[:, :en * 3].reshape(boy, en, 3)
    return dizi.copy(), (nokta.width(), nokta.height())


def kutu(dizi: np.ndarray, bgr) -> tuple[int, int, int, int]:
    """Bounding box (x, y, width, height) of the pixels close to the colour."""
    hedef = np.array(bgr[::-1], np.int16)
    yakin = (np.abs(dizi.astype(np.int16) - hedef).max(axis=2) < 40)
    ys, xs = np.flatnonzero(yakin.any(axis=1)), np.flatnonzero(yakin.any(axis=0))
    return int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)


@pytest.fixture
def a4_ornegi():
    ogeler = [baski.Oge(35, 45, 1), baski.Oge(50, 60, 1), baski.Oge(51, 51, 1)]
    sayfa = baski.karisik_yerlesim(ogeler, baski.KAGITLAR["a4"])
    fotolar = [duz(o.genislik_mm, o.yukseklik_mm, 300, renk) for o, renk in zip(ogeler, RENKLER)]
    jpegler = [goruntu.jpg_kodla(f, 300) for f in fotolar]
    return sayfa, fotolar, jpegler, sayfa_pdf(sayfa, jpegler)


def test_pdf_sayfa_kutusu_kagit_olcusunde(uygulama, a4_ornegi):
    sayfa, _, _, veri = a4_ornegi
    _, (en_pt, boy_pt) = ciz(veri, 72)
    assert abs(en_pt / NOKTA - 210) <= 0.1 and abs(boy_pt / NOKTA - 297) <= 0.1, "P2: sayfa kutusu kagit mm'sine esit"
    kutu_metni = re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", veri)
    assert float(kutu_metni.group(1)) == pytest.approx(210 * 72 / 25.4, abs=1e-3)


def pdf_coz(veri: bytes) -> dict:
    """The geometry a PDF states about itself, read from its bytes. Written apart from the writer on purpose (it
    calls none of its functions): a check that reuses the writer's code would only confirm itself."""
    en, boy = (float(v) for v in re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", veri).groups())
    akis = re.search(rb"<< /Length (\d+) >>\nstream\n", veri)
    icerik = veri[akis.end():akis.end() + int(akis.group(1))].decode("ascii")
    sayi = r"(-?[\d.]+)"
    goruntuler = [(ad, *map(float, (x, y, w, h))) for w, h, x, y, ad in
                  re.findall(rf"q {sayi} 0 0 {sayi} {sayi} {sayi} cm /(F\d+) Do Q", icerik)]
    cizgiler = [tuple(map(float, c)) for c in re.findall(rf"{sayi} {sayi} m {sayi} {sayi} l S", icerik)]
    cerceveler = [tuple(map(float, c)) for c in re.findall(rf"{sayi} {sayi} {sayi} {sayi} re S", icerik)]
    return {"sayfa": (en, boy), "goruntuler": goruntuler, "cizgiler": cizgiler, "cerceveler": cerceveler, "icerik": icerik}


MM = 25.4 / 72  # millimetres per PDF point, stated here independently of the writer's constant


@pytest.mark.parametrize("kagit", sorted(baski.KAGITLAR))
def test_pdf_kendi_sayilariyla_geometri(kagit):
    # P2b (written before measuring, 2026-10-12): page box, every image placement and the lines, read from the file
    # in points, differ from the layout's millimetres by at most 0.01 mm each
    ogeler = [baski.Oge(35, 45, 3), baski.Oge(50, 60, 1), baski.Oge(51, 51, 1)]
    if kagit == "10x15":
        ogeler = [baski.Oge(35, 45, 1), baski.Oge(50, 60, 1)]  # what fits on the smallest paper
    sayfa = baski.karisik_yerlesim(ogeler, baski.KAGITLAR[kagit])
    jpegler = [goruntu.jpg_kodla(duz(o.genislik_mm, o.yukseklik_mm, 300, r), 300) for o, r in zip(ogeler, RENKLER)]
    okunan = pdf_coz(sayfa_pdf(sayfa, jpegler))
    farklar = [okunan["sayfa"][0] * MM - sayfa.genislik_mm, okunan["sayfa"][1] * MM - sayfa.yukseklik_mm]
    assert len(okunan["goruntuler"]) == len(sayfa.kutular) == len(okunan["cerceveler"])
    for (ad, x, y, w, h), (x_mm, y_mm, w_mm, h_mm), sira in zip(okunan["goruntuler"], sayfa.kutular, sayfa.icerik):
        assert ad == f"F{sira}", "kutu, yerlesimin soyledigi fotografi gosterir"
        ust_mm = sayfa.yukseklik_mm - (y + h) * MM  # the file measures up from the bottom edge
        farklar += [x * MM - x_mm, ust_mm - y_mm, w * MM - w_mm, h * MM - h_mm]
    cx, cy, cboy = sayfa.cetvel
    yatay = [c for c in okunan["cizgiler"] if c[1] == c[3]]
    dikey = sorted(c[0] for c in okunan["cizgiler"] if c[0] == c[2])
    assert len(yatay) == 1 and len(dikey) == 2, "bir olcek cizgisi ve iki ucunda birer centik"
    x0, y0, x1, _ = yatay[0]
    kalinlik = float(re.search(r"0 G ([\d.]+) w", okunan["icerik"]).group(1))
    farklar += [x0 * MM - cx, (x1 - x0) * MM - cboy, sayfa.yukseklik_mm - y0 * MM - cy,
                # outer edges of the two ticks: their centre lines plus half the pen width on each side
                (dikey[1] - dikey[0] + kalinlik) * MM - cboy]
    assert max(abs(f) for f in farklar) <= 0.01, f"{kagit}: en buyuk sapma {max(abs(f) for f in farklar):.5f} mm"


def test_pdf_yapisi_siki_okuyucu_icin_dogru(a4_ornegi):
    # a hand-written PDF risks a strict reader saying "the file was repaired" more than it risks wrong geometry
    _, fotolar, jpegler, veri = a4_ornegi
    assert veri.startswith(b"%PDF-1.4\n") and veri.endswith(b"%%EOF\n")
    xref = int(re.search(rb"startxref\n(\d+)\n%%EOF\n$", veri).group(1))
    assert veri[xref:xref + 5] == b"xref\n", "startxref capraz basvuru tablosunu gosterir"
    baslik = re.match(rb"xref\n0 (\d+)\n", veri[xref:])
    adet = int(baslik.group(1))
    kayitlar = veri[xref + baslik.end():].split(b"\n")[:adet]
    assert kayitlar[0] == b"0000000000 65535 f " and all(len(k) == 19 for k in kayitlar), "her kayit 20 bayt (satir sonuyla)"
    for no, kayit in enumerate(kayitlar[1:], 1):
        konum = int(kayit[:10])
        assert veri[konum:konum + len(b"%d 0 obj\n" % no)] == b"%d 0 obj\n" % no, f"nesne {no} xref'in gosterdigi yerde"
    assert re.search(rb"trailer\n<< /Size %d /Root 1 0 R >>" % adet, veri)
    sozlukler = re.findall(rb"<< /Type /XObject /Subtype /Image /Width (\d+) /Height (\d+) /ColorSpace /DeviceRGB "
                           rb"/BitsPerComponent 8 /Filter /DCTDecode /Length (\d+) >>", veri)
    assert len(sozlukler) == len(jpegler)
    for (en, boy, uzunluk), foto, jpeg in zip(sozlukler, fotolar, jpegler):
        assert (int(en), int(boy)) == (foto.shape[1], foto.shape[0]) == jpeg_boyutu(jpeg) and int(uzunluk) == len(jpeg)
    akis = re.search(rb"<< /Length (\d+) >>\nstream\n", veri)
    assert veri[akis.end() + int(akis.group(1)):].startswith(b"\nendstream"), "icerik akisinin uzunlugu dogru"


def test_pdf_fotograflar_ve_olcek_cizgisi_yerinde(uygulama):
    # OBSERVED BOUND, written after measuring (not an acceptance criterion; the criterion "+-1 px at 300 dpi" failed
    # and stays recorded as failed): the reader snaps the edges of an image to device pixels. Measured in
    # deney/d10_sonuc.md, the box is off by up to 2 device pixels at 300, 600 and 1200 dpi alike, so the error in
    # millimetres shrinks with the resolution. This test only guards against that getting worse.
    ogeler = [baski.Oge(35, 45, 1), baski.Oge(50, 60, 1)]
    sayfa = baski.karisik_yerlesim(ogeler, baski.KAGITLAR["10x15"])
    veri = sayfa_pdf(sayfa, [goruntu.jpg_kodla(duz(o.genislik_mm, o.yukseklik_mm, 300, r), 300) for o, r in zip(ogeler, RENKLER)])

    def en_buyuk_sapma(dpi):
        dizi, _ = ciz(veri, dpi)
        farklar = [abs(olculen - hedef * dpi / 25.4)
                   for sira, hedefler in enumerate(sayfa.kutular)
                   for olculen, hedef in zip(kutu(dizi, RENKLER[sayfa.icerik[sira]]), hedefler)]
        return dizi, max(farklar)

    dizi, piksel = en_buyuk_sapma(300)
    assert np.array_equal(dizi, ciz(veri, 300)[0]), "olcum araci tekrarlanabilir: ayni PDF iki kez ayni cizilir"
    assert dizi.shape[:2] == (mm_px(sayfa.yukseklik_mm, 300), mm_px(sayfa.genislik_mm, 300))
    assert piksel <= 2, f"300 dpi'de okuyucunun yuvarlamasi 2 pikseli gecmez: {piksel:.2f}"
    assert en_buyuk_sapma(900)[1] * 25.4 / 900 <= 0.1, "fotograflarin yeri ve boyutu 0,1 mm icinde"
    cx, cy, cboy = sayfa.cetvel
    satir = dizi[round(cy * 300 / 25.4)]
    koyu = np.flatnonzero((satir[:round((cx + cboy) * 300 / 25.4) + 3] < 110).all(axis=1))
    assert abs((koyu.max() - koyu.min() + 1) - cboy * 300 / 25.4) <= 1, "50 mm olcek cizgisi 300 dpi'de 591 piksel (+-1)"


def test_pdf_fotografi_yeniden_sikistirmaz_ve_ustveri_tasimaz(a4_ornegi):
    _, fotolar, jpegler, veri = a4_ornegi
    assert veri.startswith(b"%PDF-1.4") and veri.rstrip().endswith(b"%%EOF")
    for foto, jpeg in zip(fotolar, jpegler):
        assert veri.count(jpeg) == 1, "her fotograf tek fotograf ciktisinin baytlariyla, bir kez gomulu"
        assert jpeg_boyutu(jpeg) == (foto.shape[1], foto.shape[0]), "gomulu goruntunun piksel boyutu basliktan okunur"
    for iz in (b"/Author", b"/CreationDate", b"/ModDate", b"/Producer", b"/Title", b"Users"):
        assert iz not in veri, f"ustveri yok: {iz!r}"


def test_pdf_ayni_fotograf_bir_kez_gomulur():
    sayfa = baski.karisik_yerlesim([baski.Oge(35, 45, 8)], baski.KAGITLAR["a4"])
    jpeg = goruntu.jpg_kodla(duz(35, 45, 300, RENKLER[0]), 300)
    veri = sayfa_pdf(sayfa, [jpeg])
    assert veri.count(jpeg) == 1 and veri.count(b"/F0 Do") == 8, "sekiz kutu ayni goruntuye basvurur"
    tek = sayfa_pdf(baski.yerlesim(35, 45), [jpeg])
    assert tek.count(b"/F0 Do") == 4, "ucretsiz 10x15 yerlesimi de (icerik bos) cizilir"
    with pytest.raises(ValueError, match="karsilik"):
        sayfa_pdf(baski.karisik_yerlesim([baski.Oge(35, 45, 1), baski.Oge(50, 60, 1)], baski.KAGITLAR["a4"]), [jpeg])


def test_pdf_dosyaya_yazma(tmp_path, pro_acik):
    sayfa = baski.karisik_yerlesim([baski.Oge(35, 45, 2)], baski.KAGITLAR["13x18"])
    hedef = tmp_path / "Baskı sayfası ğüş.pdf"
    goruntu.pdf_yaz([duz(35, 45, 300, RENKLER[1])], sayfa, hedef, 300)
    assert hedef.read_bytes().startswith(b"%PDF-1.4")
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.pdf_yaz([duz(35, 45, 300, RENKLER[1])], sayfa, tmp_path / "sayfa.jpg", 300)
    assert hata.value.kod == "uzanti_pdf"
