"""The static half of the network rule (Faz 5, F6a): nothing in the product can open a connection except the shared
licence client. No module that talks to a network is imported anywhere else; of QtNetwork only the two classes of
the local single-instance channel (a named pipe on this computer) are used.

The other half, on the built program (the scan of every packaged file and the measurement while it runs), belongs
to the build line (araclar/derle.py, deney/d17)."""
from pathlib import Path

from tests.test_katman import ice_aktarilanlar

KOK = Path(__file__).parent.parent
PAKET = KOK / "passcrop"
AG_MODULLERI = {"urllib", "urllib3", "http", "socket", "ssl", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "poplib",
                "imaplib", "telnetlib", "xmlrpc", "socketserver", "asyncio", "websockets", "select", "selectors"}
YEREL_KANAL = {"PySide6.QtNetwork.QLocalServer", "PySide6.QtNetwork.QLocalSocket"}
SAF_ALT_MODULLER = ("urllib.parse",)  # takes an address apart as text (the activation link); opens nothing
LISANS_ISTEMCISI = "lisans_istemcisi"


def ag_ice_aktarmalari(klasor: Path, kok: Path = KOK) -> list[str]:
    """Every import that could reach a network, as "file: name"."""
    bulunan = []
    for dosya in sorted(klasor.rglob("*.py")):
        if LISANS_ISTEMCISI in dosya.relative_to(klasor).parts:
            continue
        for ad in sorted(ice_aktarilanlar(dosya, kok)):
            if ad.startswith(SAF_ALT_MODULLER):
                continue
            qt_agi = ad.startswith(("PySide6.QtNetwork", "PySide6.QtWebEngine", "PySide6.QtWebSockets", "PySide6.QtWebChannel"))
            if ad.split(".")[0] in AG_MODULLERI or (qt_agi and ad not in YEREL_KANAL and ad != "PySide6.QtNetwork"):
                bulunan.append(f"{dosya.relative_to(kok).as_posix()}: {ad}")
            if ad == "PySide6.QtNetwork" and not ice_aktarilanlar(dosya, kok) & YEREL_KANAL:
                bulunan.append(f"{dosya.relative_to(kok).as_posix()}: {ad} (butun modul)")
    return bulunan


def test_urun_kodunda_ag_modulu_yok_tek_istisna_lisans_istemcisi():
    assert ag_ice_aktarmalari(PAKET) == []
    # the exception really is where the connection is made, and it is the only place
    istemci = {p.name: ice_aktarilanlar(p) for p in (PAKET / LISANS_ISTEMCISI).glob("*.py")}
    acanlar = sorted(ad for ad, adlar in istemci.items()
                     if any(a.split(".")[0] in AG_MODULLERI and not a.startswith(SAF_ALT_MODULLER) for a in adlar))
    assert acanlar == ["etkinlestirme.py"], "ag yalniz ortak istemcinin etkinlestirme dosyasinda"
    # the local channel is used, by name, where the single instance is kept
    yerel = sorted({p.relative_to(PAKET).as_posix() for p in PAKET.rglob("*.py") if ice_aktarilanlar(p) & YEREL_KANAL})
    assert yerel == ["main.py"], yerel


def test_tarama_ag_modulunu_yakalar(tmp_path):
    # the scanner itself: without this the test above passes on an empty folder and proves nothing
    klasor = tmp_path / "passcrop"
    (klasor / "arayuz").mkdir(parents=True)
    (klasor / LISANS_ISTEMCISI).mkdir()
    (klasor / "arayuz" / "kotu.py").write_text(
        "import socket\n"
        "import json\n"
        "import urllib\n"
        "from urllib.parse import urlsplit\n"
        "from urllib.request import urlopen\n"
        "import http.client\n"
        "from PySide6.QtNetwork import QTcpSocket, QLocalSocket\n"
        "from PySide6.QtWebEngineWidgets import QWebEngineView\n"
        "from PySide6.QtCore import Qt\n",
        encoding="utf-8")
    (klasor / "arayuz" / "butun.py").write_text("import PySide6.QtNetwork\n", encoding="utf-8")
    (klasor / "arayuz" / "iyi.py").write_text("from PySide6.QtNetwork import QLocalServer, QLocalSocket\nimport os\n", encoding="utf-8")
    (klasor / LISANS_ISTEMCISI / "etkinlestirme.py").write_text("import urllib.request\n", encoding="utf-8")
    metin = "\n".join(ag_ice_aktarmalari(klasor, kok=tmp_path))
    for beklenen in ("kotu.py: socket", "kotu.py: urllib\n", "kotu.py: urllib.request", "kotu.py: http.client",
                     "kotu.py: PySide6.QtNetwork.QTcpSocket", "kotu.py: PySide6.QtWebEngineWidgets",
                     "butun.py: PySide6.QtNetwork (butun modul)"):
        assert beklenen in metin + "\n", f"{beklenen} yakalanmadi:\n{metin}"
    assert "json" not in metin and "QtCore" not in metin and "iyi.py" not in metin and "etkinlestirme.py" not in metin
    assert "urllib.parse" not in metin, "adresi metin olarak ayiran alt modul ag sayilmaz"
    assert "QLocalSocket" not in metin, "yerel kanal sinifi ag sayilmaz"
