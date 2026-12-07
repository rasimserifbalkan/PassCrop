import hashlib
import re
import shutil
from pathlib import Path

import cv2
import numpy as np
import pytest

KOK = Path(__file__).parent.parent
VERI = Path(__file__).parent / "veri"
MODELLER = KOK / "passcrop" / "modeller"
SHA256 = {
    "face_detector.tflite": "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f",
    "face_landmarks_detector.tflite": "c7d54204ce0448474c7f3fa9af494787c0965cbdd6f20fc72867e43046bd43d5",
}


def oku(ad: str) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(VERI / ad), np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture(scope="module")
def algilayici():
    from passcrop.sistem.algilama import YuzAlgilayici

    return YuzAlgilayici()


def test_modeller_lisans_tablosundakiyle_ayni():
    # the weights are the files whose licence was read (proje.md table); a swapped file fails here
    from passcrop.sistem import algilama

    tablo = (KOK / "proje.md").read_text(encoding="utf-8")
    assert algilama.MODEL_OZETLERI == SHA256, "programin oz denetimde kullandigi ozetler de ayni"
    assert {p.name for p in MODELLER.iterdir()} == set(SHA256), "modeller klasorunde yalniz iki model bulunur"
    for ad, beklenen in SHA256.items():
        assert hashlib.sha256((MODELLER / ad).read_bytes()).hexdigest() == beklenen, ad
        assert beklenen in tablo, f"{ad} ozeti proje.md lisans tablosunda yok"


def test_test_goruntuleri_kaynak_notundakiyle_ayni():
    not_metni = (VERI / "KAYNAK.md").read_text(encoding="utf-8")
    goruntuler = sorted(VERI.glob("*.jpg"))
    assert len(goruntuler) == 3
    for g in goruntuler:
        assert hashlib.sha256(g.read_bytes()).hexdigest() in not_metni, g.name
    assert "MIT" in not_metni and "sentetik" in not_metni


@pytest.mark.parametrize("ad", ["sentetik_1.jpg", "sentetik_2.jpg", "sentetik_3.jpg"])
def test_yuz_ve_478_nokta(algilayici, ad):
    from passcrop.sistem.algilama import NOKTA_SAYISI

    bgr = oku(ad)
    yuz = algilayici.algila(bgr)
    assert yuz is not None and yuz.yuz_sayisi == 1 and yuz.skor >= 0.5
    assert yuz.noktalar.shape == (NOKTA_SAYISI, 2)
    h, w = bgr.shape[:2]
    sag, sol = yuz.gozler
    assert 0 < sag[0] < sol[0] < w, "goruntude soldaki goz once gelir"
    assert 0 < yuz.alin[1] < sag[1] < yuz.cene[1] < h + 20, "alin gozlerin, gozler cenenin ustunde"
    assert abs(sag[1] - sol[1]) < 0.15 * (sol[0] - sag[0]), "sentetik yuzler dik: goz cizgisi yataya yakin"


def test_dondurulmus_yuzde_noktalar_birlikte_doner(algilayici):
    bgr = oku("sentetik_1.jpg")
    h, w = bgr.shape[:2]
    temel = algilayici.algila(bgr)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 20, 1.0)
    donuk = algilayici.algila(cv2.warpAffine(bgr, M, (w, h), borderMode=cv2.BORDER_REPLICATE))
    assert donuk is not None
    geri = np.c_[donuk.gozler, np.ones(2)] @ cv2.invertAffineTransform(M).T
    goz_arasi = np.linalg.norm(temel.gozler[0] - temel.gozler[1])
    assert np.linalg.norm(geri - temel.gozler, axis=1).max() < 0.05 * goz_arasi


def test_yuz_yoksa_none(algilayici):
    rastgele = np.random.default_rng(1).integers(0, 255, (400, 300, 3), dtype=np.uint8)
    assert algilayici.algila(rastgele) is None
    assert algilayici.algila(np.full((300, 300, 3), 200, np.uint8)) is None


@pytest.mark.parametrize("ad", ["sentetik_1.jpg", "sentetik_2.jpg", "sentetik_3.jpg"])
def test_fotografta_kucuk_yuz_bulunamaz_yardim_siniri_soyler(algilayici, ad):
    # deney/d19_sonuc.md: the limit is a share of the longer side of the photo (found down to 3.9-4.8 %, never below
    # 3.6 %), whatever the size in pixels. The help says "about 5 %": well below it no face, well above it a face.
    # If this fails after a model or OpenCV change, measure again (deney/d19_yuz_alt_siniri.py) and correct the help.
    bgr = oku(ad)
    goz_arasi = float(np.linalg.norm(np.subtract(*algilayici.algila(bgr).gozler)))
    kenar = np.concatenate([bgr[:4].reshape(-1, 3), bgr[-4:].reshape(-1, 3)])

    def tuvalde(oran: float) -> np.ndarray:
        tuval = np.full((1800, 1200, 3), np.median(kenar, axis=0), np.uint8)
        boy = round(bgr.shape[0] * oran * 1800 / goz_arasi)
        y0, x0 = (1800 - boy) // 2, (1200 - boy) // 2
        tuval[y0:y0 + boy, x0:x0 + boy] = cv2.resize(bgr, (boy, boy), interpolation=cv2.INTER_AREA)
        return tuval

    assert algilayici.algila(tuvalde(0.030)) is None, "goz arasi uzun kenarin %3'u: bulunamaz"
    assert algilayici.algila(tuvalde(0.065)) is not None, "goz arasi uzun kenarin %6,5'i: bulunur"
    assert "%5" in (KOK / "passcrop" / "yardim" / "tr" / "sorun_giderme.md").read_text(encoding="utf-8")
    assert "5 %" in (KOK / "passcrop" / "yardim" / "en" / "sorun_giderme.md").read_text(encoding="utf-8")


def test_birden_cok_yuz_bildirilir(algilayici):
    yan_yana = np.hstack([oku("sentetik_1.jpg"), oku("sentetik_2.jpg")])
    yuz = algilayici.algila(yan_yana)
    assert yuz is not None and yuz.yuz_sayisi == 2


# --- OpenCV traps (deney/d1b_sonuc.md, deney/d7_sonuc.md); a version bump is allowed only while these pass ---

def test_opencv_surumu_sabit():
    gereksinim = (KOK / "requirements.txt").read_text(encoding="utf-8")
    assert re.search(r"^opencv-python-headless==5\.0\.0\.93$", gereksinim, re.M)
    assert re.search(r"^numpy==2\.5\.4$", gereksinim, re.M)
    assert cv2.__version__.startswith("5.0.0")


def test_bulucu_iki_cikisi_da_verir(algilayici):
    # trap 1: the new engine hands back only the last output; the loader must have picked the classic engine
    algilayici._bulucu.setInput(np.zeros((1, 3, 128, 128), np.float32))
    reg, sinif = algilayici._bulucu.forward(["regressors", "classificators"])
    assert reg.shape == (1, 896, 16) and sinif.shape == (1, 896, 1)


@pytest.mark.parametrize("klasor_adi", ["Jörg Çöl", "Gökçe Şahin İğdır", "Жук Олександр", "写真 太郎"])
def test_ascii_disi_kurulum_yolunda_calisir(tmp_path, klasor_adi):
    # trap 3: per-user install puts the program under the user's name
    import os

    from passcrop.sistem.algilama import YuzAlgilayici

    klasor = tmp_path / klasor_adi / "PassCrop" / "modeller"
    klasor.mkdir(parents=True)
    for ad in SHA256:
        shutil.copy2(MODELLER / ad, klasor / ad)
    onceki = os.getcwd()
    yuz = YuzAlgilayici(klasor).algila(oku("sentetik_1.jpg"))
    assert yuz is not None and yuz.yuz_sayisi == 1
    assert os.getcwd() == onceki, "yukleme calisma dizinini eski haline birakir"


@pytest.mark.xfail(strict=True, reason="OpenCV 5.0.0: bellekten yukleme 'engine' parametresini yok sayar (tuzak 2)")
def test_tuzak_bellekten_yukleme_motoru_secebiliyor():
    # canary: when a new OpenCV honours the argument this starts passing, the strict xfail fails, and the
    # file-based loader can be reconsidered
    tampon = np.frombuffer((MODELLER / "face_detector.tflite").read_bytes(), np.uint8)
    net = cv2.dnn.readNetFromTFLite(tampon, cv2.dnn.ENGINE_CLASSIC)
    net.setInput(np.zeros((1, 3, 128, 128), np.float32))
    assert len(net.forward(["regressors", "classificators"])) == 2


@pytest.mark.xfail(strict=True, reason="OpenCV 5.0.0: ASCII disi tam yoldan model yuklenemiyor (tuzak 3)")
def test_tuzak_ascii_disi_tam_yol_calisiyor(tmp_path):
    klasor = tmp_path / "Gökçe Şahin"
    klasor.mkdir()
    shutil.copy2(MODELLER / "face_detector.tflite", klasor / "face_detector.tflite")
    cv2.dnn.readNetFromTFLite(str(klasor / "face_detector.tflite"), engine=cv2.dnn.ENGINE_CLASSIC)


def test_kaynakta_cv2_dosya_islevi_yok():
    # cv2.imread / cv2.imwrite fail silently on non-ASCII paths (deney/d6_sonuc.md): never used in the product
    hatalar = []
    for dosya in (KOK / "passcrop").rglob("*.py"):
        if re.search(r"\bcv2\.(imread|imwrite|imreadmulti|VideoCapture)\b", dosya.read_text(encoding="utf-8")):
            hatalar.append(str(dosya.relative_to(KOK)))
    assert not hatalar, f"cv2 dosya islevi kullanan kaynak: {hatalar}"
