"""Build line of PassCrop (proje-baslama-talimatlari.md 8.2, koruma/butunluk-imzasi.md 5).

Pattern taken from CsvDrill (araclar/derle.py, read 2026-10-13; itself adapted from Proofshot's and CloakPaste's);
this file is PassCrop's own.

    python araclar/derle.py --deneme   # trial build with a throw-away build key; never released
    python araclar/derle.py            # release: REFUSES without the public keys, the shared build key or version >= 1.0.0

Order, nothing skipped: environment and pre-check -> Nuitka (--standalone folder) -> package check against the allow
list (araclar/paket_listesi.txt) -> static network scan of every packaged file (araclar/ag_taramasi.py) -> smoke test
of the unsigned exe -> integrity signature -> verification with the product's own code -> tamper test -> smoke test
of the signed exe -> SHA256 -> build/derleme_ozeti.json. An exe that does not start, is unsigned or does not verify is
never packaged (exit code != 0).

Smoke test: 5 normal starts (each with its own empty data folder and with PASSCROP_YAYIN_GIBI=1 handed over on
purpose: the compiled exe must ignore it; the licence state is read from the log), closing without force (WM_CLOSE),
and `PassCrop.exe --oz-denetim <folder>` (passcrop/oz_denetim.py: package data, both models and a face found in a
synthetic photo, the free jobs, the six Pro entry points against the licence and the second proof of Katman 3 in the
exe). Under high machine load the smoke test waits; if the load stays, the build stops.

Then the installer: the third-party licence text (araclar/ucuncu_taraf.py -> the shared generator) and Inno Setup with
the shared template (araclar/gelkansoft.iss, unchanged; araclar/kurulum.iss only defines the macros).

Output: build/PassCrop.dist/PassCrop.exe, build/PassCrop-Setup-<version>.exe (trial: ...-DENEME.exe; its exe does not
pass the real build key: Pro is off for everyone) and build/derleme_ozeti.json (sizes, times, SHA256).
"""
import argparse
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QLibraryInfo

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import ag_taramasi  # noqa: E402
import imzala  # noqa: E402

from passcrop import AD, SURUM  # noqa: E402
from passcrop.cekirdek import butunluk  # noqa: E402
from passcrop.lisans_istemcisi import urun_ayari  # noqa: E402
from passcrop.lisans_istemcisi.urun_ayari import SITE_KODU  # noqa: E402

CIKTI = KOK / "build"
DIST = CIKTI / f"{AD}.dist"
EXE = DIST / f"{AD}.exe"
GIRIS = KOK / "giris.py"
PAKET = KOK / "passcrop"
ANAHTAR_DOSYASI = PAKET / "lisans_istemcisi" / "urun_ayari.py"
PAKET_LISTESI = KOK / "araclar" / "paket_listesi.txt"
SIMGE = KOK / "araclar" / "simge.ico"  # araclar/simge.py makes it; a trial build may go without, a release may not
# Qt's own texts (Yes/No, OK, Cancel) in every language of the program: Nuitka does not copy PySide6's .qm files by
# itself (Proofshot 2026-09-30: "Yes" in a Turkish question of the installed program)
DILLER = sorted(p.stem for p in (PAKET / "diller").glob("*.json"))
QT_CEVIRILERI = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
OZET = {"surum": SURUM}
# what never reaches the build: either switch in the environment would be compiled into nothing, but a build made
# while one is set was started from a shell prepared for something else (manager's condition, 2026-10-12)
ORTAM_YASAKLARI = ("PASSCROP_YAYIN_GIBI", "PASSCROP_UCRETSIZ")


def ortam_denetimi(ortam=None) -> None:
    ayarli = [ad for ad in ORTAM_YASAKLARI if ad in (os.environ if ortam is None else ortam)]
    if ayarli:
        sys.exit(f"ortamda {', '.join(ayarli)} ayarli: bu kabukta derleme yapilmaz (degiskeni kaldirin)")


def on_kontrol() -> None:
    """The gate of a release: version, every public key in place, and the build key on this machine is the one whose
    public half the program carries."""
    if int(SURUM.split(".")[0]) < 1:  # Pro covers all of 1.x: nothing below 1.0.0 is released
        sys.exit(f"yayin surumu >= 1.0.0 olmali (SURUM = {SURUM}); deneme icin --deneme")
    eksik = [ad for ad, deger in (("URUN", urun_ayari.URUN), ("ETKINLESTIRME", urun_ayari.ETKINLESTIRME),
                                  ("DERLEME", urun_ayari.DERLEME)) if not deger]
    if eksik:
        sys.exit(f"urun_ayari.py'de acik anahtar eksik: {', '.join(eksik)} (deneme icin --deneme)")
    if not imzala.VARSAYILAN_ANAHTAR.exists():
        sys.exit("derleme anahtari bu makinede yok (ortak anahtar asla yeniden uretilmez)")
    if urun_ayari.DERLEME.get(imzala.ANAHTAR_NO) != imzala.acik_anahtar(imzala.VARSAYILAN_ANAHTAR):
        sys.exit("bu makinedeki derleme anahtari urun_ayari.py DERLEME ile eslesmiyor")
    if not SIMGE.is_file():
        sys.exit("uygulama simgesi yok (araclar/simge.ico): yayin simgesiz derlenmez")


def deneme_anahtari(klasor: Path) -> Path:
    """A throw-away key pair for a trial build: its public half is in the program only while it is compiled (the
    source file is put back byte for byte afterwards). The shared build key is not opened."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    pem = klasor / "deneme_derleme.pem"
    pem.write_bytes(Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return pem


@contextlib.contextmanager
def gecici_derleme_anahtari(acik: bytes, dosya: Path = ANAHTAR_DOSYASI):
    """While inside: urun_ayari.py carries the trial key. Afterwards the file is its old bytes again, whatever
    happened (a hard kill is caught by tests/test_derle.py: DERLEME must be the shared key)."""
    asil = dosya.read_bytes()
    metin = asil.decode("utf-8")
    satirlar = re.findall(r"^DERLEME = [^\r\n]*", metin, re.M)
    if len(satirlar) != 1:
        sys.exit("deneme derlemesi urun_ayari.py'de tek bir 'DERLEME = ...' satiri bekler")
    try:
        dosya.write_bytes(metin.replace(satirlar[0], f"DERLEME = {{{imzala.ANAHTAR_NO}: bytes.fromhex({acik.hex()!r})}}  # DENEME").encode("utf-8"))
        yield
    finally:
        dosya.write_bytes(asil)


# 8.2 [M]: this product's own Nuitka cache (module cache, zig and its caches, downloads). The machine-wide cache under
# %LOCALAPPDATA%\Nuitka is shared by every product built here and once produced an exe that died at start
# (CloakPaste, "init_fs_encoding"). The path is short on purpose (MAX_PATH).
NUITKA_ONBELLEGI = KOK / "build" / "nk"
MODUL_ONBELLEGI = NUITKA_ONBELLEGI / "module-cache"


def nuitka_ortami() -> dict:
    return {**os.environ, "NUITKA_CACHE_DIR": str(NUITKA_ONBELLEGI), "ZIG_GLOBAL_CACHE_DIR": str(NUITKA_ONBELLEGI / "zig-global"),
            "ZIG_LOCAL_CACHE_DIR": str(NUITKA_ONBELLEGI / "zig-local")}


def onbellegi_temizle() -> None:
    """A release starts from an empty module cache (a damaged entry made new exes die at start now and then,
    talimat 18). This is the reproducible Nuitka cache in this product's build folder, not user data."""
    if MODUL_ONBELLEGI.exists():
        shutil.rmtree(MODUL_ONBELLEGI)
        print(f"silindi: {MODUL_ONBELLEGI}")


# Qt pieces: the program decodes photos with OpenCV and draws its icons from SVG (theme icons, the product icon ->
# iconengines/qsvgicon); QtNetwork is used only for the local single-instance channel, no TLS; the platform is
# qwindows only. Measured in deney/d16_sonuc.md: with these flags the package holds exactly the four plug-ins needed.
GEREKSIZ_QT = ["qgif", "qicns", "qico", "qjpeg", "qpdf", "qtga", "qtiff", "qwbmp", "qwebp", "qminimal", "qoffscreen", "qdirect2d", "qt6pdf"]


def nuitka_komutu() -> list[str]:
    return [
        sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads", "--enable-plugin=pyside6",
        "--windows-console-mode=disable",  # a window program; --oz-denetim writes its result to a file
        f"--output-dir={CIKTI}", f"--output-filename={AD}.exe",
        "--include-package=passcrop",
        f"--include-data-dir={PAKET / 'diller'}=passcrop/diller",
        f"--include-data-dir={PAKET / 'yardim'}=passcrop/yardim",
        f"--include-data-dir={PAKET / 'modeller'}=passcrop/modeller",
        f"--include-data-dir={PAKET / 'arayuz' / 'gelkansoft_tema' / 'simgeler'}=passcrop/arayuz/gelkansoft_tema/simgeler",
        f"--include-data-files={PAKET / 'cekirdek' / 'olculer.json'}=passcrop/cekirdek/olculer.json",
        *(f"--include-data-files={svg}=passcrop/arayuz/{svg.name}" for svg in sorted((PAKET / "arayuz").glob("*.svg"))),
        "--include-qt-plugins=platforms,styles,iconengines,imageformats",
        "--noinclude-qt-plugins=tls",  # Nuitka adds tls by itself when it sees QtNetwork
        *(f"--noinclude-dlls=*{ad}.dll" for ad in GEREKSIZ_QT),
        # no video in this product: 30.9 MB less and no LGPL obligation for FFmpeg (deney/d3_sonuc.md, d16_sonuc.md)
        "--noinclude-dlls=cv2/opencv_videoio_ffmpeg*.dll",
        *(f"--include-data-files={QT_CEVIRILERI / f'qtbase_{dil}.qm'}=PySide6/translations/qtbase_{dil}.qm" for dil in DILLER),
        *([f"--windows-icon-from-ico={SIMGE}"] if SIMGE.is_file() else []),
        "--nofollow-import-to=pytest,araclar,tests,deney,cryptography",
        # pywin32: an import in logging.handlers that only runs when NTEventLogHandler is instantiated made Nuitka
        # package it in other products (WACK report, 2026-10-08); not used here, not in the third-party list
        "--nofollow-import-to=win32evtlogutil,win32evtlog,win32api,win32con,pywintypes,pythoncom,win32com",
        # 8.1 [M]: full version information (empty fields on an unsigned exe are one of the "Wacatac!ml" signals)
        "--company-name=Gelkansoft", f"--product-name={AD}", f"--file-version={SURUM}", f"--product-version={SURUM}",
        f"--file-description={AD} - crops ID photos to the size of a document and lays out print sheets, offline",
        "--copyright=Copyright (C) Gelkansoft",
        str(GIRIS),
    ]


def derle(temiz: bool = False) -> None:
    if temiz:
        onbellegi_temizle()
    komut = nuitka_komutu()
    print(" ".join(komut))
    for eski in (CIKTI / f"{GIRIS.stem}.dist", DIST):  # a locked old folder must fail BEFORE the long compilation
        if eski.exists():
            try:
                shutil.rmtree(eski)
            except OSError as hata:
                sys.exit(f"{eski} silinemedi ({type(hata).__name__}); oradan baslatilan kopyayi kapatin")
    bas = time.monotonic()
    subprocess.run(komut, check=True, cwd=KOK, env=nuitka_ortami(), stdin=subprocess.DEVNULL)
    (CIKTI / f"{GIRIS.stem}.dist").rename(DIST)  # Nuitka names the folder after the entry file
    OZET["derleme_sn"] = round(time.monotonic() - bas)
    print(f"derlendi: {OZET['derleme_sn']} sn")


# --- package check (8.5: an allow list; what is not on it stops the build, and so does what is missing) ---

AYRILMIS_ADLAR = ("[content_types].xml", "appxmanifest.xml", "appxblockmap.xml", "appxsignature.p7x")  # MSIX's own
KENDI_KLASORU = "passcrop/"  # our own data: not listed file by file, checked by kind (and by --oz-denetim in the exe)
KENDI_UZANTILARI = (".json", ".md", ".svg", ".txt", ".tflite")


def liste_oku(metin: str) -> tuple[set[str], set[str], dict[str, str]]:
    """(top-level entries, every file of the third-party folders, {file: sha256}); lower case. Lines before the
    first [section] are the top level, in the format of the other products' lists (folders end with "/")."""
    bolumler = {"ust": set(), "her dosya": set(), "sha256": {}}
    bolum = "ust"
    for satir in metin.splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#"):
            continue
        if satir.startswith("[") and satir.endswith("]"):
            bolum = satir[1:-1].strip().lower()
            if bolum not in bolumler:
                raise ValueError(f"paket listesinde bilinmeyen bolum: {satir}")
        elif bolum == "sha256":
            ad, ozet = satir.rsplit(None, 1)
            bolumler[bolum][ad.lower()] = ozet.lower()
        else:
            bolumler[bolum].add(satir.lower())
    return bolumler["ust"], bolumler["her dosya"], bolumler["sha256"]


def dist_dokumu(dist: Path) -> tuple[set[str], set[str]]:
    """(top-level entries, every file as a relative path); lower case, folders with "/"."""
    ust = {p.name.lower() + ("/" if p.is_dir() else "") for p in dist.iterdir()}
    dosyalar = {p.relative_to(dist).as_posix().lower() for p in dist.rglob("*") if p.is_file()}
    return ust, dosyalar


def paket_sorunlari(dist: Path, liste_metni: str) -> list[str]:
    """Everything that differs between the package and the allow list, as sentences; empty = the package is the list."""
    ust_beklenen, dosya_beklenen, ozetler = liste_oku(liste_metni)
    ust, dosyalar = dist_dokumu(dist)
    sorunlar = [f"listede olmayan ust duzey giris: {ad}" for ad in sorted(ust - ust_beklenen)]
    sorunlar += [f"listede olup pakette olmayan ust duzey giris: {ad}" for ad in sorted(ust_beklenen - ust)]
    ucuncu = {d for d in dosyalar if "/" in d and not d.startswith(KENDI_KLASORU)}
    sorunlar += [f"listede olmayan dosya: {ad}" for ad in sorted(ucuncu - dosya_beklenen)]
    sorunlar += [f"listede olup pakette olmayan dosya: {ad}" for ad in sorted(dosya_beklenen - ucuncu)]
    for ad in sorted(d for d in dosyalar if d.startswith(KENDI_KLASORU)):
        if not ad.endswith(KENDI_UZANTILARI) or any(parca in ("tests", "deney", "araclar", "__pycache__") for parca in ad.split("/")):
            sorunlar.append(f"program klasorunde beklenmeyen dosya: {ad}")
    for ad, beklenen in sorted(ozetler.items()):
        yol = dist / ad
        if not yol.is_file():
            sorunlar.append(f"ozeti listede olan dosya pakette yok: {ad}")
        elif hashlib.sha256(yol.read_bytes()).hexdigest() != beklenen:
            sorunlar.append(f"ozeti listedekinden farkli: {ad}")
    sorunlar += [f"MSIX'in ayrilmis dosya adi: {ad}" for ad in sorted(d for d in dosyalar if d.rsplit("/", 1)[-1] in AYRILMIS_ADLAR)]
    sorunlar += [f"dislanmasi gereken dosya: {ad}" for ad in sorted(d for d in dosyalar if fnmatch.fnmatch(d, "cv2/opencv_videoio_ffmpeg*.dll"))]
    return sorunlar


def surum_bilgisi(exe: Path) -> dict:
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"(Get-Item -LiteralPath '{exe}').VersionInfo | Select-Object CompanyName,ProductName,"
                            "FileDescription,LegalCopyright,FileVersion,ProductVersion | ConvertTo-Json"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, check=True).stdout
    return json.loads(cikti)


def paket_denetimi() -> None:
    sorunlar = paket_sorunlari(DIST, PAKET_LISTESI.read_text(encoding="utf-8"))
    if sorunlar:
        sys.exit("paket izin listesiyle ayni degil (araclar/paket_listesi.txt): paketlenmedi\n  " + "\n  ".join(sorunlar))
    alanlar = surum_bilgisi(EXE)
    bos = [ad for ad, deger in alanlar.items() if not str(deger or "").strip()]
    if bos:
        sys.exit(f"bos surum bilgisi alanlari {bos}: paketlenmedi (8.1)")
    dosyalar = [p for p in DIST.rglob("*") if p.is_file()]
    boyut = sum(p.stat().st_size for p in dosyalar)
    OZET.update(surum_bilgisi=alanlar, dosya_sayisi=len(dosyalar), program_klasoru_mb=round(boyut / 1e6, 1),
                exe_mb=round(EXE.stat().st_size / 1e6, 1))  # MB = 10^6 bytes, as everywhere in this repository
    print(f"paket = izin listesi ({len(dosyalar)} dosya); surum bilgisi tam; klasor {boyut / 1e6:.1f} MB, exe {EXE.stat().st_size / 1e6:.1f} MB")


def ag_denetimi() -> None:
    """F6b: no known telemetry endpoint in any packaged file, and no term match that nobody has looked at."""
    sonuc = ag_taramasi.tara(DIST)
    OZET["ag_taramasi"] = {"dosya": sonuc["dosya"], "bilinen_uc": sonuc["uclar"], "yeni_eslesme": sonuc["yeni"],
                           "bilinen_eslesme": sonuc["bilinen"], "alan_adlari": sonuc["alan_adlari"]}
    if not ag_taramasi.temiz(sonuc):
        sys.exit(f"ag taramasi: bilinen uc {sonuc['uclar']}, gerekcesi yazilmamis eslesme {sonuc['yeni']}: paketlenmedi")
    print(f"ag taramasi: {sonuc['dosya']} dosya, bilinen telemetri ucu 0, yeni eslesme 0, gerekcesi yazili eslesme {len(sonuc['bilinen'])}")


# --- smoke test ---

YUK_SINIRI = 85       # percent: above it the smoke test waits
YUK_BEKLEME = 180     # seconds: if the load has not dropped by then, the build stops
DUMAN_SURE = 60       # at most this long for one start to be "ready" with its licence decision
DUMAN_ACILIS = 5      # starts per smoke test: a crash that happens now and then must show here
OZ_DENETIM_SURE = 300
KAPANIS_SURE = 20


def makine_yuku() -> float:
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()
    try:
        return float(cikti.replace(",", "."))
    except ValueError:
        return 0.0


def yuk_kapisi() -> float:
    """Under load the smoke test gives wrong results and leaves the clean-up half done (manager's note, 2026-10-07)."""
    son = time.monotonic() + YUK_BEKLEME
    while True:
        yuk = makine_yuku()
        if yuk <= YUK_SINIRI:
            return yuk
        if time.monotonic() > son:
            sys.exit(f"makine yuku %{yuk:.0f} ({YUK_BEKLEME} sn boyunca > %{YUK_SINIRI}): duman testi guvenilmez, sonra tekrar deneyin")
        print(f"makine yuku %{yuk:.0f}: bekleniyor...")
        time.sleep(10)


def olumcul_kayitlar(metin: str) -> list[str]:
    """The fatal records of cokme.log. On Windows faulthandler also writes handled exceptions with the error bit
    (0x8...): those are notes. Fatal = "Fatal Python error" or a "Windows fatal exception" not starting with 0x8."""
    return [s for s in metin.splitlines()
            if s.startswith("Fatal Python error")
            or (s.startswith("Windows fatal exception:") and not s.startswith("Windows fatal exception: code 0x8"))]


def _gunluk(kok: Path) -> str:
    klasor = kok / AD / "log"
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(klasor.glob("*.log"))) if klasor.is_dir() else ""


def _temiz_kapanis(kod: int, kok: Path, ne: str) -> None:
    """Exit code 0, an exit line in the log, no fatal record in cokme.log."""
    cokme = kok / AD / "cokme.log"
    olumcul = olumcul_kayitlar(cokme.read_text(encoding="utf-8", errors="replace")) if cokme.exists() else []
    cikis = "cikis sebep=" in _gunluk(kok)
    if kod != 0 or olumcul or not cikis:
        sys.exit(f"duman testi: {ne} cikis kodu {kod & 0xFFFFFFFF:#x}, cokme.log olumcul {olumcul}, cikis satiri {cikis}: paketlenmedi")


def _wm_close_qwindow(pid: int) -> bool:
    import ctypes, ctypes.wintypes
    u32 = ctypes.windll.user32
    hedefler = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    def _cb(hwnd, _):
        p = ctypes.wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid:
            cls = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(hwnd, cls, 256)
            if "QWindow" in cls.value:
                hedefler.append(hwnd)
        return True
    u32.EnumWindows(_cb, 0)
    for h in hedefler:
        u32.PostMessageW(h, 0x0010, 0, 0)
    return bool(hedefler)


def _zorlamasiz_kapat(surec, kok: Path, ne: str) -> None:
    """[M] talimat 8.2 item 3: the program is closed the way a user closes it (WM_CLOSE), and
    ends by itself. kill() only after the time is up, and then the build stops. Only this process, by its id."""
    if not _wm_close_qwindow(surec.pid):
        subprocess.run(["taskkill", "/PID", str(surec.pid)], capture_output=True, stdin=subprocess.DEVNULL)
    try:
        kod = surec.wait(KAPANIS_SURE)
    except subprocess.TimeoutExpired:
        surec.kill()
        surec.wait()
        sys.exit(f"duman testi: {ne} WM_CLOSE'dan {KAPANIS_SURE} sn sonra bitmedi, olduruldu: paketlenmedi")
    _temiz_kapanis(kod, kok, ne)


def _ortam(kok: Path) -> dict:
    """An empty data folder + PASSCROP_YAYIN_GIBI=1: the compiled exe must not read the switch (a licence state of
    "gelistirici" stops the build)."""
    return {**os.environ, "LOCALAPPDATA": str(kok), "PASSCROP_YAYIN_GIBI": "1"}


def duman_testi(imzali: bool) -> None:
    """The exe is really started and closed (5 times) and checks itself. Every start uses its own empty data folder:
    never the user's settings, licence or log. Before the signature the integrity is broken, after it intact."""
    OZET.setdefault("duman", {})
    yuk = yuk_kapisi()
    lisanslar, sureler, acilislar = [], [], []
    with tempfile.TemporaryDirectory(prefix="passcrop-duman-") as t:
        for n in range(1, DUMAN_ACILIS + 1):
            kok = Path(t) / f"acilis{n}"
            kok.mkdir()
            bas = time.monotonic()
            surec = subprocess.Popen([str(EXE)], env=_ortam(kok), stdin=subprocess.DEVNULL, cwd=kok)
            try:
                son, metin = time.monotonic() + DUMAN_SURE, ""
                while time.monotonic() < son and surec.poll() is None and not ("hazir surum=" in metin and "lisans durumu=" in metin):
                    time.sleep(0.25)
                    metin = _gunluk(kok)
                if surec.poll() is not None:
                    sys.exit(f"duman testi: acilis {n}/{DUMAN_ACILIS} cikis kodu {surec.returncode} ile bitti: paketlenmedi")
                if "hazir surum=" not in metin or "lisans durumu=" not in metin:
                    sys.exit(f"duman testi: acilis {n}/{DUMAN_ACILIS} {DUMAN_SURE} sn'de hazir olmadi: paketlenmedi")
                acilislar.append(round(time.monotonic() - bas, 1))
                lisanslar += re.findall(r"lisans durumu=(\w+)", metin)[-1:]
                sureler += [int(x) for x in re.findall(r"butunluk denetimi ms=(\d+)", metin)[-1:]]
                _zorlamasiz_kapat(surec, kok, f"acilis {n}/{DUMAN_ACILIS}")
            finally:
                if surec.poll() is None:  # only when a check above has already stopped the build
                    surec.kill()
                    surec.wait()

        kok, cikti = Path(t) / "oz", Path(t) / "oz_cikti"
        kok.mkdir()
        cikti.mkdir()
        shutil.copy2(KOK / "tests" / "veri" / "sentetik_1.jpg", cikti / "yuz.jpg")       # a synthetic face to find
        shutil.copy2(KOK / "tests" / "veri" / "vektorler.json", cikti / "vektorler.json")  # to time the second proof
        bas = time.monotonic()
        kod = subprocess.run([str(EXE), "--oz-denetim", str(cikti)], env=_ortam(kok), stdin=subprocess.DEVNULL,
                             timeout=OZ_DENETIM_SURE, cwd=kok).returncode
        dosya = cikti / "oz_denetim.json"
        sonuc = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
        # the katman3 step runs only in the compiled exe: without it the second proof was not checked there (U-KOR-03)
        if (not sonuc.get("tamam") or not sonuc.get("derlenmis") or "katman3" not in sonuc or sonuc.get("yuz_sayisi") != 1
                or not sonuc.get("lisans_penceresi", {}).get("tamam")):
            sys.exit(f"duman testi: oz denetim basarisiz (cikis {kod}, {sonuc}): paketlenmedi")
        _temiz_kapanis(kod, kok, "oz denetim")
        oz_sure = time.monotonic() - bas

    # With an empty data folder the expectation is exact: unsigned = integrity broken, signed = plain free. Anything
    # else stops the build, above all "gelistirici" (the exe believes it runs from source and opens Pro for everyone).
    beklenen = "ucretsiz" if imzali else "butunluk_bozuk"
    if lisanslar != [beklenen] * DUMAN_ACILIS or sonuc.get("lisans") != beklenen:
        sys.exit(f"duman testi ({'imzali' if imzali else 'imzasiz'}): lisans {lisanslar}, oz denetim {sonuc.get('lisans')}, "
                 f"beklenen {beklenen}: paketlenmedi")
    ad = "imzali" if imzali else "imzasiz"
    OZET["duman"][ad] = {"acilis": DUMAN_ACILIS, "lisans": beklenen, "hazir_sn": acilislar, "butunluk_ms": sureler,
                         "oz_denetim_sn": round(oz_sure, 1), "makine_yuku": yuk,
                         "oz_denetim": {k: v for k, v in sonuc.items() if k != "surum"}}
    print(f"duman testi ({ad}): {DUMAN_ACILIS}/{DUMAN_ACILIS} acildi (hazir {acilislar} sn), lisans {beklenen}, butunluk denetimi "
          f"{sureler} ms; oz denetim tamam, {oz_sure:.0f} sn; katman3 {sonuc.get('katman3_reddedilen')}; ikinci kanit "
          f"{sonuc.get('kanit_ms')} ms")


KURCALAMA_YERLERI = (1 / 3, 1 / 2, 0.9)  # where in the file one bit is flipped: three places, each must be noticed


def imzala_ve_dogrula(anahtar: Path, derleme_anahtarlari: dict) -> None:
    duman_testi(imzali=False)  # an exe that does not start is not signed
    imzala.imzala(EXE, anahtar)
    veri = EXE.read_bytes()
    if not butunluk.dogrula(veri, SITE_KODU, derleme_anahtarlari):
        sys.exit("imza urunun kendi koduyla dogrulanmiyor: paketlenmedi")
    for oran in KURCALAMA_YERLERI:
        bozuk = bytearray(veri)
        bozuk[int(len(bozuk) * oran)] ^= 0x01
        if butunluk.dogrula(bytes(bozuk), SITE_KODU, derleme_anahtarlari):
            sys.exit(f"kurcalanmis kopya (dosyanin %{oran * 100:.0f} noktasi) hala dogrulaniyor: paketlenmedi")
    print("imza dogrulandi; kurcalanmis uc kopya reddedildi")
    OZET["kurcalama"] = "reddedildi"
    duman_testi(imzali=True)


def sha256(yol: Path) -> str:
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


# --- installer (8.3): the shared template, macros only in araclar/kurulum.iss ---

KURULUM_BETIGI = KOK / "araclar" / "kurulum.iss"
LISANS_METNINDE_OLMALI = (
    "Nuitka Runtime Library Exception",          # what lets the compiled program be distributed on our own terms
    "GNU LESSER GENERAL PUBLIC LICENSE",         # Qt
    "LICENSE-3RD-PARTY.txt",                     # what OpenCV bundles
    "MediaPipe face models",                     # the two models' notice
    "Apache License",                            # their licence (and OpenCV's, OpenSSL's)
    "Fluent UI System Icons",
    "OpenBLAS",                                  # what NumPy bundles
)


def iscc() -> str:
    """The Inno Setup compiler (7 or 6): the ISCC environment variable, else the per-user and machine install folders."""
    adaylar = [os.environ.get("ISCC", "")]
    for kok in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
        for surum in ("7", "6"):
            adaylar += [str(Path(kok) / "Programs" / f"Inno Setup {surum}" / "ISCC.exe"), str(Path(kok) / f"Inno Setup {surum}" / "ISCC.exe")]
    for aday in adaylar:
        if aday and Path(aday).is_file():
            return aday
    sys.exit("Inno Setup bulunamadi (ISCC degiskenini ISCC.exe'ye ayarlayin): kurulum uretilmedi")


def kurulum(deneme: bool) -> None:
    """The installer, only from a signed, verified, smoke-tested program folder (after imzala_ve_dogrula)."""
    import ucuncu_taraf

    ad = f"{AD}-Setup-{SURUM}" + ("-DENEME" if deneme else "")
    # each distribution's own texts (8.3.2); OpenSSL and the third-party code inside the Qt DLLs from the shared generator
    lisanslar = ucuncu_taraf.uret(CIKTI / "THIRD-PARTY-LICENSES.md", paket=DIST)
    metin = lisanslar.read_text(encoding="utf-8")
    eksik = [parca for parca in LISANS_METNINDE_OLMALI if parca not in metin]
    if eksik:
        sys.exit(f"THIRD-PARTY-LICENSES.md'de eksik: {eksik}: kurulum uretilmedi")
    OZET["lisans_metni"] = {"kb": lisanslar.stat().st_size // 1024}
    komut = [iscc(), "/Qp", f"/DSurum={SURUM}", f"/DKaynak={DIST}", f"/DCiktiAdi={ad}", f"/DLisanslar={lisanslar}"]
    if SIMGE.is_file():
        komut.append(f"/DSimge={SIMGE}")
    subprocess.run([*komut, f"/O{CIKTI}", str(KURULUM_BETIGI)], check=True, stdin=subprocess.DEVNULL)
    cikti = CIKTI / f"{ad}.exe"
    OZET["kurulum"] = {"dosya": cikti.name, "mb": round(cikti.stat().st_size / 1e6, 1), "sha256": sha256(cikti)}
    print(f"{cikti} ({cikti.stat().st_size / 1e6:.1f} MB)\nSHA256 {OZET['kurulum']['sha256']}")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true", help="deneme derlemesi, yayinlanmaz")
    a.add_argument("--temiz", action="store_true", help="deneme derlemesi bos Nuitka module-cache'ten")
    args = a.parse_args()
    OZET["deneme"] = args.deneme
    ortam_denetimi()
    if not args.deneme:
        on_kontrol()
        derle(temiz=True)
        paket_denetimi()
        ag_denetimi()
        imzala_ve_dogrula(imzala.VARSAYILAN_ANAHTAR, urun_ayari.DERLEME)
    else:
        with tempfile.TemporaryDirectory(prefix="passcrop-deneme-") as t:
            pem = deneme_anahtari(Path(t))
            acik = imzala.acik_anahtar(pem)
            with gecici_derleme_anahtari(acik):
                derle(temiz=args.temiz)
            paket_denetimi()
            ag_denetimi()
            imzala_ve_dogrula(pem, {imzala.ANAHTAR_NO: acik})
        print("DENEME DERLEMESI: atilacak derleme anahtari, yayinlanmaz")
    OZET["exe_sha256"] = sha256(EXE)
    print(f"{EXE}\nSHA256 {OZET['exe_sha256']}")
    kurulum(args.deneme)
    (CIKTI / "derleme_ozeti.json").write_text(json.dumps(OZET, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
