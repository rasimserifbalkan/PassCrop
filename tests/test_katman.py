"""Layer rule (proje-baslama-talimatlari.md 3.1): cekirdek -> sistem -> arayuz; a lower layer never imports an
upper one. cekirdek is numbers and data classes only: no Qt, no network, no registry, no cv2, no numpy."""

import ast
from pathlib import Path

KOK = Path(__file__).parent.parent
PAKET = KOK / "passcrop"

CEKIRDEK_YASAK_MODUL = {"PySide6", "cv2", "numpy", "winreg", "socket", "ssl", "urllib", "http", "ftplib",
                        "smtplib", "requests", "httpx", "ctypes"}


def ice_aktarilanlar(dosya: Path, kok: Path = KOK) -> set[str]:
    """Full dotted names of everything a source file imports; relative imports are resolved."""
    agac = ast.parse(dosya.read_text(encoding="utf-8"))
    paket = ".".join(dosya.relative_to(kok).with_suffix("").parts[:-1])
    adlar = set()
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.Import):
            adlar.update(a.name for a in dugum.names)
        elif isinstance(dugum, ast.ImportFrom):
            taban = dugum.module or ""
            if dugum.level:
                ust = paket.split(".")[:len(paket.split(".")) - dugum.level + 1]
                taban = ".".join([*ust, taban] if taban else ust)
            adlar.add(taban)
            adlar.update(f"{taban}.{a.name}" for a in dugum.names)
    return adlar


def ihlaller(klasor: Path, yasak_modul: set[str], yasak_katman: tuple[str, ...], kok: Path = KOK) -> list[str]:
    bulunan = []
    for dosya in sorted(klasor.rglob("*.py")):
        for ad in sorted(ice_aktarilanlar(dosya, kok)):
            if ad.split(".")[0] in yasak_modul or any(ad == k or ad.startswith(k + ".") for k in yasak_katman):
                bulunan.append(f"{dosya.relative_to(kok)}: {ad}")
    return bulunan


def test_cekirdek_saf():
    assert not ihlaller(PAKET / "cekirdek", CEKIRDEK_YASAK_MODUL, ("passcrop.sistem", "passcrop.arayuz"))


def test_sistem_arayuzu_ice_aktarmaz():
    assert not ihlaller(PAKET / "sistem", set(), ("passcrop.arayuz",))


def test_tarama_ihlali_yakalar(tmp_path):
    # the scanner itself: without this the two tests above pass on empty folders and prove nothing
    klasor = tmp_path / "passcrop" / "cekirdek"
    klasor.mkdir(parents=True)
    (klasor / "kotu.py").write_text(
        "import cv2\n"
        "import numpy as np\n"
        "from PySide6.QtCore import Qt\n"
        "from urllib.request import urlopen\n"
        "from ..arayuz import ana_pencere\n"
        "from passcrop.sistem.goruntu import oku\n"
        "from . import olculer\n"
        "import json\n",
        encoding="utf-8",
    )
    bulunan = ihlaller(klasor, CEKIRDEK_YASAK_MODUL, ("passcrop.sistem", "passcrop.arayuz"), kok=tmp_path)
    metin = "\n".join(bulunan)
    for beklenen in ("cv2", "numpy", "PySide6.QtCore", "urllib.request", "passcrop.arayuz", "passcrop.sistem.goruntu"):
        assert beklenen in metin, f"{beklenen} yakalanmadi:\n{metin}"
    assert "json" not in metin and "olculer" not in metin, "izinli ice aktarma ihlal sayildi"
