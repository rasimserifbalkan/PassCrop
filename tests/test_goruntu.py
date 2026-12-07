import hashlib
import struct
from pathlib import Path

import cv2
import numpy as np
import pytest

from passcrop.cekirdek import baski, kirpma
from passcrop.cekirdek.birim import mm_px
from passcrop.cekirdek.kirpma import YuzNoktalari
from passcrop.cekirdek.olculer import yukle
from passcrop.sistem import goruntu
from passcrop.sistem.goruntu import GoruntuHatasi

VERI = Path(__file__).parent / "veri"
OLCULER = {o.kod: o for o in yukle()}


def jfif(veri: bytes):
    assert veri[:4] == b"\xff\xd8\xff\xe0" and veri[6:11] == b"JFIF\x00"
    return veri[13], *struct.unpack(">HH", veri[14:18])


def bolumler(veri: bytes) -> list[int]:
    """Marker bytes of the JPEG segments before the image data."""
    i, bulunan = 2, []
    while i + 4 <= len(veri) and veri[i] == 0xFF and veri[i + 1] != 0xDA:
        bulunan.append(veri[i + 1])
        i += 2 + struct.unpack(">H", veri[i + 2:i + 4])[0]
    return bulunan


def exif_yonlu_jpeg(bgr: np.ndarray, yon: int) -> bytes:
    """A JPEG with a minimal EXIF block that only says "orientation = yon" (built by hand: no extra library)."""
    tamam, tampon = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
    assert tamam
    tiff = b"II*\x00\x08\x00\x00\x00" + struct.pack("<H", 1) + struct.pack("<HHIHH", 0x0112, 3, 1, yon, 0) + b"\x00\x00\x00\x00"
    exif = b"Exif\x00\x00" + tiff
    veri = tampon.tobytes()
    return veri[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + veri[2:]


@pytest.fixture
def ornek():
    return cv2.imdecode(np.fromfile(str(VERI / "sentetik_1.jpg"), np.uint8), cv2.IMREAD_COLOR)


# --- reading ---

def test_turkce_karakterli_yoldan_okur_ve_yazar(tmp_path, ornek):
    klasor = tmp_path / "Fotoğraflar ğüşıöç ĞÜŞİÖÇ"
    klasor.mkdir()
    kaynak = klasor / "vesikalık_çocuğum.jpg"
    kaynak.write_bytes((VERI / "sentetik_1.jpg").read_bytes())
    assert goruntu.oku(kaynak).shape == (512, 512, 3)
    hedef = klasor / "çıktı_şablon.jpg"
    goruntu.jpg_yaz(ornek, hedef, 300, ozgun=kaynak)
    assert goruntu.oku(hedef).shape == ornek.shape


def test_png_okur(tmp_path, ornek):
    tamam, tampon = cv2.imencode(".png", ornek[:100, :80])
    yol = tmp_path / "ornek.png"
    yol.write_bytes(tampon.tobytes())
    assert goruntu.oku(yol).shape == (100, 80, 3)


def test_exif_yonu_uygulanir(tmp_path, ornek):
    genis = cv2.resize(ornek, (300, 200), interpolation=cv2.INTER_AREA)
    yol = tmp_path / "yan_cekilmis.jpg"
    yol.write_bytes(exif_yonlu_jpeg(genis, 6))
    okunan = goruntu.oku(yol)
    assert okunan.shape[:2] == (300, 200), "yon 6: goruntu saat yonunde 90 derece dondurulur"
    beklenen = cv2.rotate(genis, cv2.ROTATE_90_CLOCKWISE).astype(np.float64)
    assert np.abs(okunan.astype(np.float64) - beklenen).mean() < 6


@pytest.mark.parametrize("ad,icerik,kod", [
    ("bos.jpg", b"", "bos"),
    ("yazi.jpg", b"bu bir fotograf degil", "bozuk"),
    ("yazi.png", b"\x89PNG bozuk", "bozuk"),
    ("telefon.heic", b"....ftypheic", "heic"),
    ("belge.pdf", b"%PDF-1.4", "bicim"),
])
def test_bozuk_dosya_cokertmez(tmp_path, ad, icerik, kod):
    yol = tmp_path / ad
    yol.write_bytes(icerik)
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.oku(yol)
    assert hata.value.kod == kod
    assert ad not in str(hata.value), "hata dosya adini tasimaz"


def test_kesik_jpeg_ve_olmayan_dosya(tmp_path):
    tam = (VERI / "sentetik_1.jpg").read_bytes()
    kesik = tmp_path / "kesik.jpg"
    kesik.write_bytes(tam[:len(tam) // 2])
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.oku(kesik)
    assert hata.value.kod == "kesik"
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.oku(tmp_path / "yok.jpg")
    assert hata.value.kod == "okunamadi"


# --- writing ---

@pytest.mark.parametrize("dpi", [300, 600])
def test_jpeg_dpi_ornekleme_ve_exif(ornek, dpi):
    veri = goruntu.jpg_kodla(ornek, dpi)
    assert jfif(veri) == (1, dpi, dpi), "JFIF yogunlugu: birim inc, yatay ve dikey dpi"
    isaretler = bolumler(veri)
    assert 0xE1 not in isaretler, "ciktida EXIF bolumu yok"
    sof = veri.index(b"\xff\xc0")
    assert veri[sof + 11] == 0x11, "ilk bilesen 1x1 ornekleme: renk alt orneklemesi yok (4:4:4)"
    geri = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_COLOR)
    assert geri.shape == ornek.shape
    assert goruntu.JPEG_KALITE == 95


def test_ozgun_fotograftaki_exif_ciktiya_gecmez(tmp_path, ornek):
    kaynak = tmp_path / "konumlu.jpg"
    kaynak.write_bytes(exif_yonlu_jpeg(ornek, 1))
    assert 0xE1 in bolumler(kaynak.read_bytes())
    hedef = tmp_path / "cikti.jpg"
    goruntu.jpg_yaz(goruntu.oku(kaynak), hedef, 300, ozgun=kaynak)
    assert 0xE1 not in bolumler(hedef.read_bytes())


def test_ozgun_dosyanin_ustune_yazilmaz(tmp_path, ornek):
    kaynak = tmp_path / "Özgün Fotoğraf.jpg"
    kaynak.write_bytes((VERI / "sentetik_2.jpg").read_bytes())
    onceki = hashlib.sha256(kaynak.read_bytes()).hexdigest()
    for hedef in (kaynak, tmp_path / "özgün fotoğraf.JPG", tmp_path / "." / "Özgün Fotoğraf.jpg"):
        with pytest.raises(GoruntuHatasi) as hata:
            goruntu.jpg_yaz(ornek, hedef, 300, ozgun=kaynak)
        assert hata.value.kod == "ozgun_dosya"
    assert hashlib.sha256(kaynak.read_bytes()).hexdigest() == onceki
    assert [p.name for p in tmp_path.iterdir()] == ["Özgün Fotoğraf.jpg"]


def test_yeni_dosyaya_yazma_var_olanin_ustune_yazmaz(tmp_path, pro_acik):
    # batch saving: the name comes from the photo's own name, so the folder may be the one the photos are in
    ozgun = tmp_path / "Ayşe-passcrop-tr_biyometrik.jpg"
    ozgun.write_bytes(b"kullanicinin dosyasi")
    yazilan = [goruntu.yeni_dosyaya_yaz(veri, tmp_path, "Ayşe-passcrop-tr_biyometrik") for veri in (b"bir", b"iki")]
    assert [p.name for p in yazilan] == ["Ayşe-passcrop-tr_biyometrik (2).jpg", "Ayşe-passcrop-tr_biyometrik (3).jpg"]
    assert ozgun.read_bytes() == b"kullanicinin dosyasi" and [p.read_bytes() for p in yazilan] == [b"bir", b"iki"]
    assert goruntu.yeni_dosyaya_yaz(b"uc", tmp_path, "Barış").name == "Barış.jpg"
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.yeni_dosyaya_yaz(b"x", tmp_path / "olmayan_klasor", "Barış")
    assert hata.value.kod == "yazilamadi"
    assert len(list(tmp_path.iterdir())) == 4


def test_yazma_sorunlari_anlasilir_hata_verir(tmp_path, ornek):
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.jpg_yaz(ornek, tmp_path / "cikti.png", 300)
    assert hata.value.kod == "uzanti"
    with pytest.raises(GoruntuHatasi) as hata:
        goruntu.jpg_yaz(ornek, tmp_path / "olmayan_klasor" / "cikti.jpg", 300)
    assert hata.value.kod == "yazilamadi"


# --- pixel work ---

def test_fotograf_sablon_boyutunda(ornek):
    yuz = YuzNoktalari((200.0, 220.0), (310.0, 220.0), (255.0, 400.0), (255.0, 130.0))
    for kod, dpi in (("tr_biyometrik", 300), ("gb_pasaport", 600), ("us_pasaport", 300)):
        olcu = OLCULER[kod]
        cerceve = kirpma.yerlestir(yuz, olcu, kirpma.baslangic_cizgisi(yuz, olcu.bas_tanimi))
        foto = goruntu.fotograf(ornek, cerceve, dpi)
        assert foto.shape == (mm_px(olcu.yukseklik_mm, dpi), mm_px(olcu.genislik_mm, dpi), 3)


def test_kirpma_dogru_bolgeyi_alir():
    # a 400 x 300 image whose quadrants have four flat colours; the frame is the right half, upright
    resim = np.zeros((300, 400, 3), np.uint8)
    resim[:150, :200], resim[:150, 200:], resim[150:, :200], resim[150:, 200:] = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)
    cerceve = kirpma.Kirpma(merkez=(300.0, 150.0), olcek=10.0, yukari=(0.0, -1.0), genislik_mm=20.0, yukseklik_mm=30.0)
    cikti = goruntu.kirp(resim, cerceve, 100, 150)
    assert cikti.shape == (150, 100, 3)
    assert tuple(cikti[20, 50]) == (0, 255, 0) and tuple(cikti[130, 50]) == (255, 255, 0)
    ters = kirpma.Kirpma(merkez=(300.0, 150.0), olcek=10.0, yukari=(0.0, 1.0), genislik_mm=20.0, yukseklik_mm=30.0)
    donmus = goruntu.kirp(resim, ters, 100, 150)
    assert tuple(donmus[20, 50]) == (255, 255, 0), "cerceve bas asagi: alt renk ustte"


def test_baski_sayfasi_olculeri(ornek):
    olcu = OLCULER["tr_biyometrik"]
    foto = cv2.resize(ornek, (mm_px(50, 300), mm_px(60, 300)))
    sayfa = baski.yerlesim(olcu.genislik_mm, olcu.yukseklik_mm)
    tuval = goruntu.sayfa_ciz(foto, sayfa, 300)
    assert tuval.shape == (1181, 1772, 3), "10x15 cm @300 dpi"
    for x_mm, y_mm, _, _ in sayfa.kutular:
        x, y = mm_px(x_mm, 300), mm_px(y_mm, 300)
        assert np.array_equal(tuval[y:y + 709, x:x + 591], foto), "sayfadaki fotograf tek fotografla piksel piksel ayni"
    y0 = mm_px(sayfa.cetvel[1], 300)
    x0 = mm_px(sayfa.cetvel[0], 300)
    koyu = np.flatnonzero((tuval[y0, :x0 + mm_px(50, 300) + 2] < 80).all(axis=1))
    assert abs((koyu.max() - koyu.min() + 1) - 591) <= 1, "50 mm olcek cizgisi 591 piksel (+-1)"
    assert (tuval[5, 5] == 255).all(), "sayfa zemini beyaz"


def renkli(en_mm: float, boy_mm: float, dpi: int, renk: tuple[int, int, int]) -> np.ndarray:
    """A flat photo of one colour at the pixel size of the given millimetres: easy to find again in a sheet."""
    return np.full((mm_px(boy_mm, dpi), mm_px(en_mm, dpi), 3), renk, np.uint8)


@pytest.mark.parametrize("dpi", [300, 600])
def test_karisik_baski_sayfasi_piksel_olculeri(dpi, pro_acik):
    # P1: paper pixels, every box identical to its photo, the 50 mm line
    ogeler = [baski.Oge(35, 45, 6), baski.Oge(50, 60, 2), baski.Oge(51, 51, 1)]
    fotolar = [renkli(35, 45, dpi, (40, 40, 220)), renkli(50, 60, dpi, (220, 60, 40)), renkli(51, 51, dpi, (40, 200, 60))]
    sayfa = baski.karisik_yerlesim(ogeler, baski.KAGITLAR["a4"])
    tuval = goruntu.sayfa_ciz(fotolar, sayfa, dpi)
    assert tuval.shape == (mm_px(297, dpi), mm_px(210, dpi), 3)
    if dpi == 300:
        assert tuval.shape[:2] == (3508, 2480), "A4 @300 dpi"
    for sira, (x_mm, y_mm, _, _) in enumerate(sayfa.kutular):
        foto = fotolar[sayfa.icerik[sira]]
        x, y = mm_px(x_mm, dpi), mm_px(y_mm, dpi)
        assert np.array_equal(tuval[y:y + foto.shape[0], x:x + foto.shape[1]], foto), f"kutu {sira}"
    # nothing of a photo outside its box: every coloured pixel belongs to a box
    renkli_piksel = int((tuval.max(axis=2) - tuval.min(axis=2) > 60).sum())
    assert renkli_piksel == sum(fotolar[i].shape[0] * fotolar[i].shape[1] for i in sayfa.icerik)
    x0, y0 = mm_px(sayfa.cetvel[0], dpi), mm_px(sayfa.cetvel[1], dpi)
    koyu = np.flatnonzero((tuval[y0, :x0 + mm_px(50, dpi) + 2] < 80).all(axis=1))
    assert abs((koyu.max() - koyu.min() + 1) - mm_px(50, dpi)) <= 1, "50 mm olcek cizgisi"
    with pytest.raises(ValueError, match="uymuyor"):
        goruntu.sayfa_ciz([fotolar[1], fotolar[1], fotolar[2]], sayfa, dpi)


def test_fon_sapmasi(ornek):
    duz = np.full((709, 591, 3), 240, np.uint8)
    assert goruntu.fon_sapmasi(duz) == 0
    rng = np.random.default_rng(3)
    desenli = rng.integers(0, 255, (709, 591, 3), dtype=np.uint8)
    assert goruntu.fon_sapmasi(desenli) > 50
    yarim = duz.copy()
    yarim[:200, 565:] = 40  # a shadow or object in the upper right corner only
    assert goruntu.fon_sapmasi(yarim) > 12
    # the strips are the outer 5 % of the width and the upper 30 % of the height: a head cover or hair that comes
    # closer to the edge than the old 8 % but stays out of the 5 % is not background (deney/d13_sonuc.md)
    w, h = 591, 709
    ortulu = duz.copy()
    ortulu[:, w * 5 // 100:w - w * 5 // 100] = 30
    assert goruntu.fon_sapmasi(ortulu) == 0, "seridin disindaki ortu ya da sac fon sayilmaz"
    for sutunlar in (slice(w * 5 // 100 - 1, w * 5 // 100), slice(w - w * 5 // 100, w - w * 5 // 100 + 1)):
        kenarda = duz.copy()
        kenarda[:h * 30 // 100 // 2, sutunlar] = 30  # one column of the strip, upper half of its height
        assert goruntu.fon_sapmasi(kenarda) > 12, "seridin en ic sutunu da olculur (sol ve sag)"
    asagida = duz.copy()
    asagida[h * 30 // 100:, :] = 30
    assert goruntu.fon_sapmasi(asagida) == 0, "seridin altindaki omuzlar fon sayilmaz"


def test_fon_esiginin_anlami():
    # what the (uncalibrated) threshold means: sensor noise stays below it, a smooth shadow of 60 levels warns,
    # one of 20 levels does not
    from passcrop.cekirdek.denetim import FON_ESIGI

    rng = np.random.default_rng(4)
    gurultulu = np.clip(rng.normal(235, 4, (709, 591, 3)), 0, 255).astype(np.uint8)
    assert goruntu.fon_sapmasi(gurultulu) < FON_ESIGI / 2

    def golgeli(fark: int) -> np.ndarray:
        rampa = np.linspace(235, 235 - fark, 709 * 30 // 100)
        foto = np.full((709, 591, 3), 235.0)
        foto[:len(rampa)] = rampa[:, None, None]
        return foto.astype(np.uint8)

    assert goruntu.fon_sapmasi(golgeli(20)) < FON_ESIGI < goruntu.fon_sapmasi(golgeli(60))
