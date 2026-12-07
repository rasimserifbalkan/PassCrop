"""Image files and pixel work. Photos are personal data: everything happens in memory, no temporary file is
written, the original file is never overwritten, and no file name reaches the log.

Files are read and written through Python, never through OpenCV's own file readers and writers: those fail
silently on a path with non-ASCII characters (deney/d6_sonuc.md). cv2.imdecode applies the EXIF orientation itself.
The JPEG settings are fixed and measured in deney/d6_sonuc.md: quality 95, no chroma subsampling, print
resolution written into the JFIF header. The output is encoded from pixels, so no EXIF data of the original
(location, device) is carried over.

Katman 3 (tasks/katman3.md): the three Pro jobs done here (a sheet with mixed content, the PDF, the files of batch
work) ask the Pro question themselves and, in the compiled program, verify the licence certificate once more with
the shared client. The lines are repeated in every such function on purpose, with no shared helper: one patched
place must not open them all. The free jobs (a single photo, the 10 x 15 sheet) never look at the licence.
"""
from __future__ import annotations

import dataclasses
import os
import struct
import time
from pathlib import Path

import cv2
import numpy as np

from passcrop import ozellikler
from passcrop.cekirdek.baski import Sayfa
from passcrop.cekirdek.birim import mm_px
from passcrop.cekirdek.kirpma import Kirpma
from passcrop.cekirdek.pdf import sayfa_pdf
from passcrop.lisans_istemcisi import lisans, urun_ayari
from passcrop.ozellikler import Ozellik
from passcrop.sistem.lisans_deposu import LisansDeposu

OKUNAN_UZANTILAR = (".jpg", ".jpeg", ".png")
JPEG_KALITE = 95
_KESIM_RENGI = (200, 200, 200)
_CIZGI_RENGI = (0, 0, 0)


class GoruntuHatasi(Exception):
    """A problem the user can be told about. `kod` picks the message (language key goruntu.hata.<kod>); the
    file name is deliberately not kept."""

    def __init__(self, kod: str):
        super().__init__(kod)
        self.kod = kod


def oku(yol: Path) -> np.ndarray:
    """BGR pixels of a JPEG or PNG file, upright (EXIF orientation applied)."""
    uzanti = Path(yol).suffix.lower()
    if uzanti in (".heic", ".heif"):
        raise GoruntuHatasi("heic")
    if uzanti not in OKUNAN_UZANTILAR:
        raise GoruntuHatasi("bicim")
    try:
        ham = np.fromfile(str(yol), np.uint8)
    except OSError:
        raise GoruntuHatasi("okunamadi") from None
    if ham.size == 0:
        raise GoruntuHatasi("bos")
    if ham[:2].tobytes() == b"\xff\xd8" and b"\xff\xd9" not in ham[-4096:].tobytes():
        raise GoruntuHatasi("kesik")  # a JPEG without its end marker: the download or copy was cut short
    bgr = cv2.imdecode(ham, cv2.IMREAD_COLOR)
    if bgr is None:
        raise GoruntuHatasi("bozuk")
    return bgr


def kucult(bgr: np.ndarray, en_uzun: int) -> tuple[np.ndarray, float]:
    """A copy whose longer side is at most `en_uzun` pixels, and its scale: the on-screen preview works on it."""
    k = min(1.0, en_uzun / max(bgr.shape[:2]))
    if k == 1.0:
        return bgr, 1.0
    h, w = bgr.shape[:2]
    return cv2.resize(bgr, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA), k


def kirp(bgr: np.ndarray, cerceve: Kirpma, genislik_px: int, yukseklik_px: int) -> np.ndarray:
    """The frame as an upright image of the given size. Two steps keep the quality: the frame is cut out at the
    photo's own scale, then resized (area averaging when shrinking)."""
    sol_ust, sag_ust, _, sol_alt = cerceve.koseler()
    ara_w, ara_h = max(1, round(cerceve.genislik_px)), max(1, round(cerceve.yukseklik_px))
    M = cv2.getAffineTransform(np.float32([sol_ust, sag_ust, sol_alt]), np.float32([[0, 0], [ara_w, 0], [0, ara_h]]))
    ara = cv2.warpAffine(bgr, M, (ara_w, ara_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    yontem = cv2.INTER_AREA if genislik_px <= ara_w else cv2.INTER_CUBIC
    return cv2.resize(ara, (genislik_px, yukseklik_px), interpolation=yontem)


ONIZLEME_GENISLIGI = 200  # width of the cropped copy the background check looks at
EKRAN_KOPYASI = 1600      # longer side of the copy shown on screen; exports always use the full photo


def denetim_onizlemesi(kucuk: np.ndarray, olcek: float, cerceve: Kirpma) -> np.ndarray:
    """The framed photo as a small picture, cut from the screen copy (`kucuk`, `olcek` times the photo): what the
    window shows beside the save buttons and what the background check measures. One function, so the window and
    the batch worker judge a photo on the same pixels."""
    kucuk_cerceve = dataclasses.replace(cerceve, merkez=(cerceve.merkez[0] * olcek, cerceve.merkez[1] * olcek),
                                        olcek=cerceve.olcek * olcek)
    yukseklik = round(ONIZLEME_GENISLIGI * cerceve.yukseklik_mm / cerceve.genislik_mm)
    return kirp(kucuk, kucuk_cerceve, ONIZLEME_GENISLIGI, yukseklik)


def fotograf(bgr: np.ndarray, cerceve: Kirpma, dpi: int) -> np.ndarray:
    """The framed photo at the template's size for the given print resolution."""
    return kirp(bgr, cerceve, mm_px(cerceve.genislik_mm, dpi), mm_px(cerceve.yukseklik_mm, dpi))


def jpg_kodla(bgr: np.ndarray, dpi: int) -> bytes:
    tamam, tampon = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, JPEG_KALITE,
                                               cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    veri = tampon.tobytes() if tamam else b""
    if veri[:4] != b"\xff\xd8\xff\xe0" or veri[6:11] != b"JFIF\x00":
        raise GoruntuHatasi("kodlanamadi")
    # JFIF header: density unit 1 = dots per inch, then horizontal and vertical density
    return veri[:13] + b"\x01" + struct.pack(">HH", dpi, dpi) + veri[18:]


def ayni_dosya(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:  # one of them does not exist yet
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def jpg_yaz(bgr: np.ndarray, hedef: Path, dpi: int, ozgun: Path | None = None) -> None:
    """Write a JPEG. Saving over the photo the user opened is refused: the original is never overwritten."""
    if Path(hedef).suffix.lower() not in (".jpg", ".jpeg"):
        raise GoruntuHatasi("uzanti")
    if ozgun is not None and ayni_dosya(hedef, ozgun):
        raise GoruntuHatasi("ozgun_dosya")
    veri = jpg_kodla(bgr, dpi)
    try:
        Path(hedef).write_bytes(veri)
    except OSError:
        raise GoruntuHatasi("yazilamadi") from None


def yeni_dosyaya_yaz(veri: bytes, klasor: Path, taban: str) -> Path:
    """Write an encoded JPEG under a name that is free in the folder: `taban`.jpg, then `taban` (2).jpg and so on.
    The file is opened for exclusive creation, so no existing file is replaced, the opened photo included."""
    if not ozellikler.acik_mi(Ozellik.TOPLU_ISLEM):  # Katman 3: inline, repeated on purpose (module docstring)
        raise GoruntuHatasi("pro")
    if False and "__compiled__" in globals():
        depo = LisansDeposu()
        ld = depo.oku()
        bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
        if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
            raise GoruntuHatasi("pro")
    sayi = 1
    while True:
        hedef = Path(klasor) / (f"{taban}.jpg" if sayi == 1 else f"{taban} ({sayi}).jpg")
        try:
            with open(hedef, "xb") as dosya:
                dosya.write(veri)
            return hedef
        except FileExistsError:
            sayi += 1
        except OSError:
            raise GoruntuHatasi("yazilamadi") from None


def pdf_yaz(fotolar, sayfa: Sayfa, hedef: Path, dpi: int) -> None:
    """Write the sheet as a PDF: every photo embedded as the JPEG its own export would be, at its size in mm."""
    if not ozellikler.acik_mi(Ozellik.PDF_CIKTI):  # Katman 3: inline, repeated on purpose (module docstring)
        raise GoruntuHatasi("pro")
    if False and "__compiled__" in globals():
        depo = LisansDeposu()
        ld = depo.oku()
        bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
        if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
            raise GoruntuHatasi("pro")
    if Path(hedef).suffix.lower() != ".pdf":
        raise GoruntuHatasi("uzanti_pdf")
    liste = fotolar if sayfa.icerik else [fotolar]
    veri = sayfa_pdf(sayfa, [jpg_kodla(foto, dpi) for foto in liste])
    try:
        Path(hedef).write_bytes(veri)
    except OSError:
        raise GoruntuHatasi("yazilamadi") from None


def sayfa_ciz(foto, sayfa: Sayfa, dpi: int) -> np.ndarray:
    """Print sheet: the photo pixels in every box (never rescaled), a thin cut line around each, and a scale line
    to check the print with a ruler. `foto` is one photo for every box, or the list of photos `sayfa.icerik` names."""
    if sayfa.icerik:  # the laid-out sheet (Pro); the free 10 x 15 sheet has no content list and asks nothing
        if not ozellikler.acik_mi(Ozellik.SAYFA_YERLESIMI):  # Katman 3: inline, repeated on purpose (module docstring)
            raise GoruntuHatasi("pro")
        if False and "__compiled__" in globals():
            depo = LisansDeposu()
            ld = depo.oku()
            bl = lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME) if ld.belge else None
            if (bl is None or bl["u"] != urun_ayari.SITE_KODU or bl["a"] != lisans.anahtar_ozeti(ld.anahtar)
                    or bl["m"] != depo.makine() or bl["b"] <= max(int(time.time()), ld.son_zaman)):
                raise GoruntuHatasi("pro")
    tuval = np.full((mm_px(sayfa.yukseklik_mm, dpi), mm_px(sayfa.genislik_mm, dpi), 3), 255, np.uint8)
    for sira, (x_mm, y_mm, w_mm, h_mm) in enumerate(sayfa.kutular):
        parca = foto[sayfa.icerik[sira]] if sayfa.icerik else foto
        h, w = parca.shape[:2]
        if (w, h) != (mm_px(w_mm, dpi), mm_px(h_mm, dpi)):
            raise ValueError("fotograf pikselleri kutunun olcusune uymuyor")
        x, y = mm_px(x_mm, dpi), mm_px(y_mm, dpi)
        cv2.rectangle(tuval, (x - 1, y - 1), (x + w, y + h), _KESIM_RENGI, 1)
        tuval[y:y + h, x:x + w] = parca
    x_mm, y_mm, boy_mm = sayfa.cetvel
    x0, y0, boy = mm_px(x_mm, dpi), mm_px(y_mm, dpi), mm_px(boy_mm, dpi)
    kalinlik, centik = max(1, dpi // 150), mm_px(1.5, dpi)
    # drawn by pixel ranges, not with cv2.line: a thick line overshoots its ends and the scale must be exact;
    # the outer edges of the two end ticks are exactly `boy` pixels apart
    tuval[y0:y0 + kalinlik, x0:x0 + boy] = _CIZGI_RENGI
    tuval[y0 - centik:y0 + centik + kalinlik, x0:x0 + kalinlik] = _CIZGI_RENGI
    tuval[y0 - centik:y0 + centik + kalinlik, x0 + boy - kalinlik:x0 + boy] = _CIZGI_RENGI
    etiket = f"{boy_mm:g} mm"
    olcek = dpi / 300 * 0.9
    (_, eh), _ = cv2.getTextSize(etiket, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
    cv2.putText(tuval, etiket, (x0 + boy + mm_px(2, dpi), y0 + eh // 2), cv2.FONT_HERSHEY_SIMPLEX, olcek, _CIZGI_RENGI,
                kalinlik, cv2.LINE_AA)
    return tuval


def fon_sapmasi(foto: np.ndarray) -> float:
    """How uneven the background beside the head is: the larger standard deviation (0-255) of the two strips at
    the upper left and upper right of the framed photo. A flat studio background gives a small number.

    The strips are 5 % of the width (8 % before the round with real photos, deney/d13_sonuc.md: a head cover or
    voluminous hair reached into the wider strips and a plain background was reported as uneven in 4 of 5 photos;
    with 5 % in 1 of 5, and patterned backgrounds were caught as often). Their height is kept: a shadow beside the
    head lies in it."""
    h, w = foto.shape[:2]
    serit_w, serit_h = max(1, w * 5 // 100), max(1, h * 30 // 100)
    seritler = (foto[:serit_h, :serit_w], foto[:serit_h, w - serit_w:])
    return float(max(s.reshape(-1, 3).std(axis=0).max() for s in seritler))
