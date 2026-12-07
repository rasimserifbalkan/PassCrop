"""Face and landmark detection with the FaceLandmarker models run by cv2.dnn; no mediapipe, no onnxruntime (both
ship telemetry, see deney/d3_mediapipe_telemetri.md).

The pre- and post-processing follows the MediaPipe graph and was measured against it (deney/d1b_sonuc.md):
  detector (BlazeFace short-range): 128x128 letterbox, [-1, 1], 896 SSD anchors, score threshold 0.5, weighted
  NMS (IoU 0.3); region of interest: box centre, long side x 1.5, rotated to the eye line;
  landmark model: 256x256, [0, 1], 478 points, presence threshold 0.5.

Three OpenCV 5.0.0 traps are handled here and kept by tests (tests/test_algilama.py):
  1. the new engine returns only the last output of a TFLite model: the classic engine is needed;
  2. loading from memory ignores the `engine` argument: the model is loaded from a file;
  3. a model path with non-ASCII characters (a user name with Turkish letters in the install folder) fails:
     the file is opened by its bare name from inside its folder.
"""
from __future__ import annotations

import logging
import math
import os
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MODELLER = Path(__file__).resolve().parent.parent / "modeller"
BULUCU, NOKTA = "face_detector.tflite", "face_landmarks_detector.tflite"
# SHA-256 of the two files whose licence was read (proje.md, model table): the self-test of the compiled program
# compares what was packaged with these; tests/test_algilama.py keeps them equal to the table
MODEL_OZETLERI = {
    BULUCU: "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f",
    NOKTA: "c7d54204ce0448474c7f3fa9af494787c0965cbdd6f20fc72867e43046bd43d5",
}
SAG_IRIS, SOL_IRIS, CENE, ALIN = 468, 473, 152, 10
NOKTA_SAYISI = 478

_SKOR_ESIGI = 0.5
_NMS_ESIGI = 0.3
_yukleme_kilidi = threading.Lock()
_log = logging.getLogger(__name__)


def _tflite_yukle(yol: Path):
    # the working directory is process-wide: changed only under the lock and put back at once. Each model is
    # loaded once per process (the detector keeps its networks), so this happens at most twice.
    with _yukleme_kilidi:
        onceki = os.getcwd()
        os.chdir(yol.parent)
        try:
            return cv2.dnn.readNetFromTFLite(yol.name, engine=cv2.dnn.ENGINE_CLASSIC)
        finally:
            try:
                os.chdir(onceki)
            except OSError as hata:
                # never carry on in the wrong directory: detection stops here
                _log.error("calisma dizini geri alinamadi: %s", type(hata).__name__)
                raise RuntimeError("calisma dizini geri alinamadi") from None


def _capalar() -> np.ndarray:
    # SsdAnchorsCalculator: strides 8,16,16,16; layers with the same stride merge -> 2 and 6 anchors per cell
    c = []
    for adim, adet in ((8, 2), (16, 6)):
        n = 128 // adim
        for y in range(n):
            for x in range(n):
                c += [((x + 0.5) / n, (y + 0.5) / n)] * adet
    return np.array(c, np.float32)


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, np.float64), -100.0, 100.0)))


@dataclass(frozen=True)
class Yuz:
    """One detected face. Coordinates are pixels of the image given to `algila`."""

    noktalar: np.ndarray  # (478, 2)
    skor: float
    yuz_sayisi: int       # faces the detector saw; landmarks belong to the highest-scoring one

    @property
    def gozler(self) -> np.ndarray:
        return self.noktalar[[SAG_IRIS, SOL_IRIS]]

    @property
    def cene(self) -> np.ndarray:
        return self.noktalar[CENE]

    @property
    def alin(self) -> np.ndarray:
        return self.noktalar[ALIN]


class YuzAlgilayici:
    def __init__(self, model_klasoru: Path = MODELLER):
        self._bulucu = _tflite_yukle(Path(model_klasoru) / BULUCU)
        self._nokta = _tflite_yukle(Path(model_klasoru) / NOKTA)
        self._capalar = _capalar()

    def _yuzler(self, bgr):
        """Detected faces, best first: list of (box x0,y0,x1,y1 px, 6 key points px, score)."""
        h, w = bgr.shape[:2]
        s = 128.0 / max(h, w)
        dolgu = np.array([(128 - w * s) / 2, (128 - h * s) / 2])
        M = np.float32([[s, 0, dolgu[0]], [0, s, dolgu[1]]])
        kucuk = cv2.warpAffine(bgr, M, (128, 128), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        self._bulucu.setInput(cv2.dnn.blobFromImage(kucuk, 1 / 127.5, mean=(127.5, 127.5, 127.5), swapRB=True))
        reg, sinif = self._bulucu.forward(["regressors", "classificators"])
        skor = _sigmoid(sinif.reshape(-1))
        sec = skor >= _SKOR_ESIGI
        r, a, sk = reg.reshape(-1, 16)[sec] / 128.0, self._capalar[sec], skor[sec]
        merkez, boyut = r[:, 0:2] + a, r[:, 2:4]
        kutu = np.c_[merkez - boyut / 2, merkez + boyut / 2]
        nokta = r[:, 4:].reshape(-1, 6, 2) + a[:, None, :]
        alan = np.prod(kutu[:, 2:] - kutu[:, :2], axis=1)

        yuzler, kalan = [], np.ones(len(sk), bool)
        while kalan.any():
            # weighted NMS: score-weighted mean of the candidates that overlap the best remaining one
            i = int(np.flatnonzero(kalan)[np.argmax(sk[kalan])])
            ic0, ic1 = np.maximum(kutu[:, :2], kutu[i, :2]), np.minimum(kutu[:, 2:], kutu[i, 2:])
            kesisim = np.prod(np.clip(ic1 - ic0, 0, None), axis=1)
            grup = kalan & (kesisim / (alan + alan[i] - kesisim) > _NMS_ESIGI)
            grup[i] = True
            agirlik = sk[grup] / sk[grup].sum()
            kutu_n = (kutu[grup] * agirlik[:, None]).sum(axis=0).reshape(2, 2)
            nokta_n = (nokta[grup] * agirlik[:, None, None]).sum(axis=0)
            yuzler.append((((kutu_n * 128 - dolgu) / s).reshape(4), (nokta_n * 128 - dolgu) / s, float(sk[i])))
            kalan &= ~grup
        return yuzler

    def algila(self, bgr) -> Yuz | None:
        """Landmarks of the highest-scoring face, or None when no face is found."""
        yuzler = self._yuzler(bgr)
        if not yuzler:
            return None
        kutu, anahtar, skor = yuzler[0]
        merkez = np.array([(kutu[0] + kutu[2]) / 2, (kutu[1] + kutu[3]) / 2])
        kenar = 1.5 * max(kutu[2] - kutu[0], kutu[3] - kutu[1])
        # rotation: the line from key point 0 (the eye on the left of the image) to key point 1 becomes horizontal
        aci = -math.atan2(-(anahtar[1][1] - anahtar[0][1]), anahtar[1][0] - anahtar[0][0])
        aci -= 2 * math.pi * math.floor((aci + math.pi) / (2 * math.pi))
        R = np.array([[math.cos(aci), -math.sin(aci)], [math.sin(aci), math.cos(aci)]])
        y = kenar / 2
        kose = np.array([[-y, -y], [y, -y], [-y, y]]) @ R.T + merkez  # top left, top right, bottom left
        M = cv2.getAffineTransform(kose.astype(np.float32), np.float32([[0, 0], [256, 0], [0, 256]]))
        kirp = cv2.warpAffine(bgr, M, (256, 256), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        self._nokta.setInput(cv2.dnn.blobFromImage(kirp, 1 / 255.0, swapRB=True))
        ham, varlik = self._nokta.forward(["Identity", "Identity_1"])
        if _sigmoid(varlik.reshape(-1))[0] < _SKOR_ESIGI:
            return None
        noktalar = ((ham.reshape(NOKTA_SAYISI, 3)[:, :2] / 256.0 - 0.5) * kenar) @ R.T + merkez
        return Yuz(noktalar=noktalar, skor=skor, yuz_sayisi=len(yuzler))
