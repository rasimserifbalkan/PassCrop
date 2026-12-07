"""A print sheet as a one-page PDF, written by hand: no library, nothing compressed a second time.

Each photo goes in as the JPEG it would be saved as (the very bytes of the single-photo export), placed at its size
in millimetres. The cut lines and the scale line are vector, so the 50 mm line is exact at any printer resolution.
No metadata is written: no dates, no user or file names.
"""
from __future__ import annotations

from collections.abc import Sequence

from passcrop.cekirdek.baski import Sayfa

NOKTA = 72 / 25.4      # PDF points per millimetre
_KESIM_GRISI = 0.78    # the cut line, about the grey of the image sheet
_CIZGI_PT = 0.25
_CETVEL_PT = 0.6
_CENTIK_MM = 1.5
_YAZI_PT = 8


def _sayi(deger: float) -> str:
    return f"{deger:.4f}".rstrip("0").rstrip(".")


def jpeg_boyutu(veri: bytes) -> tuple[int, int]:
    """Width and height from the frame header of a JPEG."""
    if veri[:2] != b"\xff\xd8":
        raise ValueError("JPEG degil")
    konum = 2
    while konum + 9 < len(veri):
        if veri[konum] != 0xFF:
            raise ValueError("JPEG bolumu bozuk")
        isaret = veri[konum + 1]
        uzunluk = int.from_bytes(veri[konum + 2:konum + 4], "big")
        if 0xC0 <= isaret <= 0xCF and isaret not in (0xC4, 0xC8, 0xCC):  # a start-of-frame segment
            return int.from_bytes(veri[konum + 7:konum + 9], "big"), int.from_bytes(veri[konum + 5:konum + 7], "big")
        konum += 2 + uzunluk
    raise ValueError("JPEG cerceve basligi yok")


def sayfa_pdf(sayfa: Sayfa, jpegler: Sequence[bytes]) -> bytes:
    """The sheet as PDF bytes. `jpegler` holds one JPEG when every box shows the same photo, otherwise the photos
    that `sayfa.icerik` names."""
    if not jpegler or (sayfa.icerik and max(sayfa.icerik) >= len(jpegler)):
        raise ValueError("kutulara karsilik fotograf yok")
    k, yukseklik = NOKTA, sayfa.yukseklik_mm
    cizim = [f"{_KESIM_GRISI} G {_CIZGI_PT} w"]
    for sira, (x, y, w, h) in enumerate(sayfa.kutular):
        foto = sayfa.icerik[sira] if sayfa.icerik else 0
        sol, alt, en, boy = x * k, (yukseklik - y - h) * k, w * k, h * k  # PDF measures up from the bottom edge
        yari = _CIZGI_PT / 2
        cizim.append(f"{_sayi(sol - yari)} {_sayi(alt - yari)} {_sayi(en + _CIZGI_PT)} {_sayi(boy + _CIZGI_PT)} re S")
        cizim.append(f"q {_sayi(en)} 0 0 {_sayi(boy)} {_sayi(sol)} {_sayi(alt)} cm /F{foto} Do Q")
    cx, cy, cboy = sayfa.cetvel
    x0, x1, yc, centik = cx * k, (cx + cboy) * k, (yukseklik - cy) * k, _CENTIK_MM * k
    # the two ticks are drawn inside the ends, so their outer edges are exactly the stated length apart
    yari = _CETVEL_PT / 2
    cizim += [f"0 G {_CETVEL_PT} w",
              f"{_sayi(x0)} {_sayi(yc)} m {_sayi(x1)} {_sayi(yc)} l S",
              f"{_sayi(x0 + yari)} {_sayi(yc - centik)} m {_sayi(x0 + yari)} {_sayi(yc + centik)} l S",
              f"{_sayi(x1 - yari)} {_sayi(yc - centik)} m {_sayi(x1 - yari)} {_sayi(yc + centik)} l S",
              f"BT /Y {_YAZI_PT} Tf {_sayi(x1 + 2 * k)} {_sayi(yc - _YAZI_PT * 0.35)} Td ({cboy:g} mm) Tj ET"]
    icerik = "\n".join(cizim).encode("ascii")

    fotolar = "".join(f"/F{n} {6 + n} 0 R " for n in range(len(jpegler)))
    nesneler = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_sayi(sayfa.genislik_mm * k)} {_sayi(yukseklik * k)}] "
         f"/Contents 4 0 R /Resources << /Font << /Y 5 0 R >> /XObject << {fotolar}>> >> >>").encode("ascii"),
        b"<< /Length %d >>\nstream\n" % len(icerik) + icerik + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for jpeg in jpegler:
        en, boy = jpeg_boyutu(jpeg)
        baslik = (f"<< /Type /XObject /Subtype /Image /Width {en} /Height {boy} /ColorSpace /DeviceRGB "
                  f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpeg)} >>\nstream\n").encode("ascii")
        nesneler.append(baslik + jpeg + b"\nendstream")

    cikti = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    konumlar = []
    for no, govde in enumerate(nesneler, 1):
        konumlar.append(len(cikti))
        cikti += b"%d 0 obj\n" % no + govde + b"\nendobj\n"
    xref = len(cikti)
    cikti += b"xref\n0 %d\n0000000000 65535 f \n" % (len(nesneler) + 1)
    cikti += b"".join(b"%010d 00000 n \n" % konum for konum in konumlar)
    cikti += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(nesneler) + 1, xref)
    return bytes(cikti)
