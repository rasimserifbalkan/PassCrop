"""What PassCrop hands to the shared third-party licence generator (araclar/lisans/, an unchanged copy of
koruma/kurulum/lisans/ 1.3.0): which distributions are in the compiled program and which extra licence texts go
with it. Same form as the other products' araclar/ucuncu_taraf.py (pattern: CsvDrill, read 2026-10-13).

    python araclar/ucuncu_taraf.py [output]     # default: build/THIRD-PARTY-LICENSES.md

The Nuitka 4.x runtime enters the program under the "Nuitka Runtime Library Exception 1.0" (an added permission to
the AGPL-3.0; its text comes from the distribution's own licence files). OpenSSL (Python's ssl/hashlib) and the
third-party code compiled into the Qt DLLs come from the shared generator (python=True, a Qt distribution); because
the package folder is given, a qt6pdf/qpdf left in the package stops the generation. OpenCV's and NumPy's own licence
files carry the notices of what they bundle. The two face models are Apache-2.0 (proje.md, model table): their
notice and the text of that licence are added here.
"""
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from araclar.lisans.ucuncu_taraf import OPENSSL_LISANS, uret as ortak_uret  # noqa: E402
from passcrop import AD, SURUM  # noqa: E402

TABLO = KOK / "site-bilgileri" / "yasal" / "third-party-en.md"
FLUENT = KOK / "passcrop" / "arayuz" / "gelkansoft_tema" / "simgeler" / "LICENSE-fluentui.txt"
MODEL_BILDIRIMI = KOK / "araclar" / "lisans_ek" / "mediapipe-modelleri" / "BILDIRIM.txt"
PAKET = KOK / "build" / f"{AD}.dist"  # derle.py's program folder

# Distributions whose code is in the compiled program (the same list as the table). PySide6_Addons is not used (the
# Qt modules the program needs are in Essentials); cryptography is a build tool and is not in the package.
DAGITIMLAR = ["PySide6", "PySide6_Essentials", "shiboken6", "opencv-python-headless", "numpy", "Nuitka"]


def uret(cikti, paket=PAKET):
    return ortak_uret(urun=AD, surum=SURUM, tablo=TABLO, dagitimlar=DAGITIMLAR, cikti=Path(cikti),
                      ek_metinler={"Fluent UI System Icons (MIT)": FLUENT,
                                   "MediaPipe face models (BlazeFace short range, Face Mesh V2) — notice": MODEL_BILDIRIMI,
                                   # the shared folder's OpenSSL licence file is the Apache License 2.0, word for word
                                   "Apache License 2.0 (the license of the MediaPipe face models)": OPENSSL_LISANS},
                      lgpl=True, python=True, paket=paket)


if __name__ == "__main__":
    yol = uret(Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "build" / "THIRD-PARTY-LICENSES.md")
    print(f"{yol} ({yol.stat().st_size // 1024} KB)")
