"""Microsoft Store package (MSIX) from the program folder derle.py signed, verified and smoke-tested.

Pattern taken from CsvDrill (araclar/msix.py, read 2026-10-13); this file is PassCrop's own.

    python araclar/msix.py [--deneme]             packs build/PassCrop-<surum>[-DENEME].msix
    python araclar/msix.py [--deneme] --denetim   (does not touch the Store package) registers the layout locally under the TEST identity + starts and
                                                  closes the program from inside the package + proof that nothing is written
                                                  outside the package (the real %LOCALAPPDATA%\\PassCrop and the HKCU key are
                                                  the same before and after) + removal
    python araclar/msix.py [--deneme] --wack      also runs the Windows App Certification Kit on a test-identity package
    python araclar/msix.py --kaldir               removes the locally registered test package

The only input is the program folder of the last derle.py run: the exe must be the one of build/derleme_ozeti.json
(same SHA256), of this version, signed, tamper-tested and smoke-tested; a trial build is packed only with --deneme
and the package is named -DENEME (never uploaded). The Store signs the package after certification; the files inside
(the exe and its own integrity signature) do not change.

A local registration never uses the Store identity (it would collide with the Store version installed later): the
layout is registered as "GelkanSoft.PassCrop.Yerel". It needs Developer Mode; this tool never turns it on, and never
asks for administrator rights. Inside a package Windows redirects the program's new %LOCALAPPDATA% folders and its
HKCU writes to the package's own area (removed with the package).
"""
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import winreg
import xml.etree.ElementTree as ET
from ctypes import wintypes
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import derle  # noqa: E402
from passcrop.cekirdek import butunluk  # noqa: E402
from passcrop.lisans_istemcisi import urun_ayari  # noqa: E402

AD, SURUM, CIKTI, EXE = derle.AD, derle.SURUM, derle.CIKTI, derle.EXE
SABLON = KOK / "araclar" / "msix" / "AppxManifest.xml"
DUZEN = CIKTI / "msix" / AD                       # the unpacked package layout
PAKET_ADI = "GelkanSoft.PassCrop"                 # Identity/Name = the reservation in Partner Center (never changes)
YEREL_ADI = PAKET_ADI + ".Yerel"                  # local registrations and WACK only
SIMGE = KOK / "passcrop" / "arayuz" / "simge.svg"
VARLIKLAR = {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}  # scale 100
VERI = Path(os.environ["LOCALAPPDATA"]) / AD
AYAR_KAYDI = rf"Software\Gelkansoft\{AD}"
PROTOKOL = r"Software\Classes\gelkansoft-" + urun_ayari.SITE_KODU
WACK = Path(r"C:\Program Files (x86)\Windows Kits\10\App Certification Kit\appcert.exe")


def paket_surumu() -> str:
    """A Store version has four parts; the last one belongs to the Store and stays 0."""
    parca = SURUM.split(".")
    if len(parca) != 3 or not all(p.isdigit() for p in parca):
        sys.exit(f"SURUM {SURUM!r} major.minor.patch degil")
    return SURUM + ".0"


def sdk_araci(ad: str) -> Path:
    kok = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
    adaylar = sorted(kok.glob("10.*/x64/" + ad), key=lambda p: [int(x) for x in p.parent.parent.name.split(".")])
    if not adaylar:
        sys.exit(f"{ad} {kok} altinda yok: Windows SDK gerekli")
    return adaylar[-1]


def powershell(komut: str, zaman_asimi: int = 300):
    return subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          timeout=zaman_asimi)


def girdi_sorunlari(ozet: dict, exe_ozeti: str, exe_surumu: str, imza_var: bool, imza_gecerli: bool, deneme: bool) -> list[str]:
    """Why this program folder may not be packed; empty = it is the folder the build line passed."""
    sorunlar = []
    if ozet.get("exe_sha256") != exe_ozeti:
        sorunlar.append("exe, build/derleme_ozeti.json'daki derlemenin exe'si degil (SHA256 farkli): once derle.py")
    if ozet.get("surum") != SURUM or exe_surumu != paket_surumu():
        sorunlar.append(f"surum uyusmuyor: kaynak {SURUM}, ozet {ozet.get('surum')}, exe {exe_surumu}")
    if ozet.get("kurcalama") != "reddedildi" or ozet.get("duman", {}).get("imzali", {}).get("lisans") != "ucretsiz":
        sorunlar.append("derleme ozeti kurcalama testini ve imzali duman testini gecmis gostermiyor")
    if not imza_var:
        sorunlar.append("exe'de butunluk imzasi yok")
    if bool(ozet.get("deneme")) != deneme:
        sorunlar.append("deneme derlemesi yalniz --deneme ile paketlenir, yayin derlemesi --deneme ile paketlenmez "
                        f"(ozet deneme={ozet.get('deneme')})")
    if not deneme and not imza_gecerli:  # a trial build is signed with a key that was thrown away: its proof is the summary
        sorunlar.append("imza bu kaynagin DERLEME anahtarlariyla dogrulanmiyor")
    return sorunlar


def girdiyi_dogrula(deneme: bool) -> None:
    ozet_dosyasi = CIKTI / "derleme_ozeti.json"
    if not EXE.is_file() or not ozet_dosyasi.is_file():
        sys.exit("program klasoru ya da build/derleme_ozeti.json yok: once python araclar/derle.py")
    veri = EXE.read_bytes()
    sorunlar = girdi_sorunlari(json.loads(ozet_dosyasi.read_text(encoding="utf-8")), hashlib.sha256(veri).hexdigest(),
                               derle.surum_bilgisi(EXE)["FileVersion"], butunluk.blok_bul(veri) is not None,
                               butunluk.dogrula(veri, urun_ayari.SITE_KODU, urun_ayari.DERLEME), deneme)
    if sorunlar:
        sys.exit("paketlenmedi:\n  " + "\n  ".join(sorunlar))


def bildirim(ad: str = PAKET_ADI) -> str:
    """The manifest with the version filled in; for a local trial under the test name."""
    metin = SABLON.read_text(encoding="utf-8")
    kimlik = f'<Identity Name="{PAKET_ADI}"'
    if metin.count(kimlik) != 1 or metin.count("{SURUM}") != 1:
        sys.exit("bildirim sablonunda kimlik ya da surum yer tutucusu bir tane degil")
    return metin.replace("{SURUM}", paket_surumu()).replace(kimlik, f'<Identity Name="{ad}"')


def varliklari_ciz(klasor: Path) -> None:
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    _ = QGuiApplication.instance() or QGuiApplication(["msix"])
    cizici = QSvgRenderer(str(SIMGE))
    if not cizici.isValid():
        sys.exit(f"simge okunamadi: {SIMGE.name}")
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, boyut in VARLIKLAR.items():
        resim = QImage(boyut, boyut, QImage.Format.Format_ARGB32)
        resim.fill(Qt.GlobalColor.transparent)
        boyaci = QPainter(resim)
        boyaci.setRenderHint(QPainter.RenderHint.Antialiasing)
        cizici.render(boyaci, QRectF(0, 0, boyut, boyut))
        boyaci.end()
        if not resim.save(str(klasor / ad)):
            sys.exit(f"{ad} yazilamadi")


def _ozet(kok: Path):
    if not kok.exists():
        return None
    return {p.relative_to(kok).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(kok.rglob("*")) if p.is_file()}


def duzen_sorunlari(duzen: dict, program: dict) -> list[str]:
    """The layout must be the checked program folder plus the manifest and the three logos, and nothing else."""
    ekler = {"AppxManifest.xml", *(f"Assets/{ad}" for ad in VARLIKLAR)}
    sorunlar = [f"duzende fazla dosya: {ad}" for ad in sorted(set(duzen) - set(program) - ekler)]
    sorunlar += [f"duzende eksik dosya: {ad}" for ad in sorted((set(program) | ekler) - set(duzen))]
    sorunlar += [f"duzende degismis dosya: {ad}" for ad in sorted(set(program) & set(duzen)) if duzen[ad] != program[ad]]
    return sorunlar


def duzen_kur() -> None:
    if DUZEN.exists():  # this tool's own earlier layout under build/
        shutil.rmtree(DUZEN)
    shutil.copytree(EXE.parent, DUZEN)
    (DUZEN / "AppxManifest.xml").write_text(bildirim(), encoding="utf-8")
    varliklari_ciz(DUZEN / "Assets")
    sorunlar = duzen_sorunlari(_ozet(DUZEN), _ozet(EXE.parent))
    if sorunlar:
        sys.exit("paket duzeni program klasoruyle ayni degil:\n  " + "\n  ".join(sorunlar))


def paketle(deneme: bool, ad: str = PAKET_ADI) -> Path:
    """Packs the layout; under another name than the Store's the manifest is swapped for the packing only."""
    cikti = CIKTI / (f"{AD}-{SURUM}" + ("-DENEME" if deneme else "") + ("-yerel" if ad != PAKET_ADI else "") + ".msix")
    if ad == PAKET_ADI and cikti.exists():
        sys.exit(f"{cikti.name} var: bir Store paketinin uzerine yazilmaz (once kaldirilir ya da yeni surum); durdu")
    (DUZEN / "AppxManifest.xml").write_text(bildirim(ad), encoding="utf-8")
    try:
        subprocess.run([str(sdk_araci("makeappx.exe")), "pack", "/o", "/d", str(DUZEN), "/p", str(cikti)], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    finally:
        (DUZEN / "AppxManifest.xml").write_text(bildirim(), encoding="utf-8")
    print(f"{cikti} ({cikti.stat().st_size / 1e6:.1f} MB)\nSHA256 {hashlib.sha256(cikti.read_bytes()).hexdigest()}", flush=True)
    return cikti


def gelistirici_modu() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock") as a:
            return winreg.QueryValueEx(a, "AllowDevelopmentWithoutDevLicense")[0] == 1
    except OSError:
        return False


def kayitli_paketler() -> list[str]:
    """Full names of every PassCrop package registered for this user (Store or local)."""
    return powershell(f"@(Get-AppxPackage -Name '{PAKET_ADI}*' | ForEach-Object {{ $_.PackageFullName }})").stdout.split()


def kaydet() -> None:
    """Local trial only: registers the unpacked layout for this user under the test name (no certificate, no
    administrator). Needs Developer Mode; this tool never turns it on."""
    if not gelistirici_modu():
        sys.exit("Gelistirici Modu kapali (Ayarlar > Gelistiriciler icin): yerlesim kaydedilemez")
    (DUZEN / "AppxManifest.xml").write_text(bildirim(YEREL_ADI), encoding="utf-8")
    s = powershell(f"Add-AppxPackage -Register '{DUZEN / 'AppxManifest.xml'}'")
    if s.returncode:
        (DUZEN / "AppxManifest.xml").write_text(bildirim(), encoding="utf-8")
        sys.exit(f"Add-AppxPackage basarisiz: {s.stderr.strip()[:600]}")
    print(f"kaydedildi: {YEREL_ADI}", flush=True)


def _protokol(alt: str = "") -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, PROTOKOL + alt))
        return True
    except FileNotFoundError:
        return False


def _bos_protokol_kalintisi() -> bool:
    """When a registered layout is removed Windows leaves an empty protocol key in HKCU (only "URL:..." and "URL
    Protocol"; measured by the other products). True if the key is that empty shell; the key of an Inno Setup install
    has a shell\\open\\command subkey and is never touched."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PROTOKOL) as a:
            return winreg.QueryInfoKey(a)[0] == 0
    except FileNotFoundError:
        return False


def kaldir() -> None:
    s = powershell(f"Get-AppxPackage -Name '{YEREL_ADI}' | Remove-AppxPackage")
    if s.returncode:
        sys.exit(f"Remove-AppxPackage basarisiz: {s.stderr.strip()[:600]}")
    print(f"kaldirildi: {YEREL_ADI}", flush=True)
    if DUZEN.is_dir():
        (DUZEN / "AppxManifest.xml").write_text(bildirim(), encoding="utf-8")


def _veriyi_kenara_al():
    """A real data folder (of the installed version) is RENAMED aside before the trial: Windows lets a packaged
    program write in place into a %LOCALAPPDATA% folder that already exists and redirects only what is newly made
    (measured by the other products). "Nothing outside the package" is therefore proven from a clean state. If the
    folder is locked (a running PassCrop) the trial does not start; nothing is deleted."""
    if not VERI.exists():
        return None
    kenar = VERI.with_name(f"{AD}.msix-test-{int(time.time())}")
    try:
        VERI.rename(kenar)
    except OSError as hata:
        sys.exit(f"gercek veri klasoru kenara alinamadi (calisan bir {AD}?): {hata.strerror} -- hicbir sey degismedi")
    print(f"gercek veri klasoru deneme boyunca kenarda: {kenar}", flush=True)
    return kenar


def _veriyi_geri_koy(kenar) -> None:
    """The folder set aside is renamed back. If the package did write to the real path, that folder is not deleted:
    it is set aside too and its path printed (the check is red anyway)."""
    if VERI.exists():
        yazilan = VERI.with_name(f"{AD}.msix-yazdi-{int(time.time())}")
        VERI.rename(yazilan)
        print(f"paketin gercek yola yazdigi klasor kenarda: {yazilan}", flush=True)
    if kenar is not None:
        kenar.rename(VERI)


def _kayit_disari():
    """HKCU\\Software\\Gelkansoft\\PassCrop as exported text, None if the key does not exist."""
    with tempfile.TemporaryDirectory() as t:
        yol = Path(t) / "k.reg"
        s = subprocess.run(["reg", "export", "HKCU\\" + AYAR_KAYDI, str(yol), "/y"], capture_output=True, stdin=subprocess.DEVNULL)
        return yol.read_bytes() if s.returncode == 0 else None


def _pencereleri_kapat(sure: int = 20) -> bool:
    """WM_CLOSE to the windows of the PassCrop started from the layout (found by its path; no mouse); True once the
    process has ended."""
    u32 = ctypes.WinDLL("user32")
    tip = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    son = time.monotonic() + sure
    while time.monotonic() < son:
        pidler = [int(x) for x in powershell(f"@(Get-Process -Name {AD} -ErrorAction SilentlyContinue | Where-Object "
                                             f"{{ $_.Path -like '{DUZEN}*' }} | ForEach-Object {{ $_.Id }})").stdout.split()]
        if not pidler:
            return True
        bulunan = []

        def geri(hwnd, _):
            p = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value in pidler and u32.IsWindowVisible(hwnd):
                bulunan.append(hwnd)
            return True

        u32.EnumWindows(tip(geri), 0)
        for hwnd in bulunan:
            u32.PostMessageW(hwnd, 0x0010, 0, 0)
        time.sleep(1)
    return False


def denetim() -> None:
    """Local MSIX proof: real data folder aside -> registration under the test name -> start from inside the package
    (shell:AppsFolder) -> the log is in the package's own area -> WM_CLOSE -> removal -> no real data folder was made
    (nothing written outside the package), the HKCU key and the protocol key are as before -> the folder is put back."""
    if kayitli_paketler():
        sys.exit(f"kayitli bir {AD} paketi var ({kayitli_paketler()}): durdu, hicbir sey degismedi")
    if _protokol(r"\shell\open\command"):
        sys.exit(f"kurulu bir {AD} (site surumu) var: yerel paket onun baglanti semasini golgeler -- durdu, hicbir sey degismedi")
    once_veri, once_kayit, once_protokol = _ozet(VERI), _kayit_disari(), _protokol()
    kenar = _veriyi_kenara_al()
    try:
        kaydet()
    except BaseException:
        _veriyi_geri_koy(kenar)
        raise
    sonuc, paket_alani = {}, None
    try:
        pfn = powershell(f"(Get-AppxPackage -Name '{YEREL_ADI}').PackageFamilyName").stdout.strip()
        if not pfn:
            sys.exit("kayitli paket bulunamadi")
        sonuc["paket_ailesi"] = pfn
        paket_alani = Path(os.environ["LOCALAPPDATA"]) / "Packages" / pfn
        gunluk = paket_alani / "LocalCache" / "Local" / AD / "log" / "passcrop.log"
        sonuc["protokol_kaydedildi"] = _protokol()
        subprocess.run(["explorer.exe", f"shell:AppsFolder\\{pfn}!{AD}"], stdin=subprocess.DEVNULL)
        son, metin = time.monotonic() + 90, ""
        while time.monotonic() < son and not ("hazir surum=" in metin and "lisans durumu=" in metin):
            time.sleep(1)
            metin = gunluk.read_text(encoding="utf-8", errors="replace") if gunluk.exists() else ""
        sonuc["acildi"] = "hazir surum=" in metin and "lisans durumu=" in metin
        sonuc["lisans"] = [s.split("lisans durumu=")[-1].split()[0] for s in metin.splitlines() if "lisans durumu=" in s][-1:]
        sonuc["lisans_ucretsiz"] = sonuc["lisans"] == ["ucretsiz"]
        sonuc["kapandi"] = _pencereleri_kapat()
        time.sleep(2)
        metin = gunluk.read_text(encoding="utf-8", errors="replace") if gunluk.exists() else ""
        sonuc["cikis_satiri"] = "cikis sebep=pencere_menusu" in metin
        sonuc["gunluk_paket_alaninda"] = gunluk.exists()
    finally:
        try:
            _pencereleri_kapat(5)
        finally:
            try:
                kaldir()
            finally:  # the folder set aside is put back whatever the two steps above did
                sonuc["gercek_veri_klasoru_olusmadi"] = not VERI.exists()
                _veriyi_geri_koy(kenar)
    sonuc["gercek_veri_klasoru_geri_kondu"] = _ozet(VERI) == once_veri
    sonuc["gercek_hkcu_anahtari_ayni"] = _kayit_disari() == once_kayit
    if not once_protokol and _bos_protokol_kalintisi():
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, PROTOKOL)
        sonuc["windows_bos_protokol_anahtari_silindi"] = True
    sonuc["protokol_onceki_gibi"] = _protokol() == once_protokol
    sonuc["paket_kaldirildi"] = kayitli_paketler() == []
    # the privacy text says Windows removes the app's data with the app: measured here, not assumed
    for _ in range(20):
        if paket_alani is None or not paket_alani.exists():
            break
        time.sleep(0.5)
    sonuc["paket_verisi_uygulamayla_kaldirildi"] = paket_alani is not None and not paket_alani.exists()
    print(json.dumps(sonuc, ensure_ascii=False), flush=True)
    bilgi = ("lisans", "paket_ailesi", "windows_bos_protokol_anahtari_silindi")
    if not all(v for k, v in sonuc.items() if k not in bilgi):
        sys.exit("MSIX yerel denetimi basarisiz")


def wack(paket: Path) -> None:
    """Windows App Certification Kit on the test-identity package; every test that did not pass is printed. The kit
    is only run if it is installed (installing software is the user's decision)."""
    if not WACK.is_file():
        print("WACK kurulu degil: calistirilmadi")
        return
    rapor = CIKTI / "wack.xml"
    rapor.unlink(missing_ok=True)
    try:
        s = subprocess.run([str(WACK), "test", "-appxpackagepath", str(paket), "-reportoutputpath", str(rapor)], capture_output=True,
                           text=True, stdin=subprocess.DEVNULL, timeout=3600)
    except OSError as hata:  # e.g. the kit asks for elevation: this tool never runs anything as administrator
        print(f"WACK baslatilamadi: {hata}")
        return
    if not rapor.exists():
        print(f"WACK raporu yok (cikis {s.returncode}): {(s.stdout + s.stderr)[-800:]}")
        return
    kok = ET.parse(rapor).getroot()
    print(f"WACK genel sonuc: {kok.get('OVERALL_RESULT')}")
    for t in kok.iter("TEST"):
        sonuc = t.find("RESULT")
        if sonuc is not None and sonuc.text and sonuc.text.strip().upper() != "PASS":
            print(f"  {sonuc.text.strip()}: {t.get('NAME')} ({t.get('OPTIONAL')})")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true", help="deneme derlemesini paketle (paket -DENEME adini alir, yuklenmez)")
    a.add_argument("--denetim", action="store_true", help="test kimligiyle yerel kayit + paket disina yazmama kaniti + kaldirma")
    a.add_argument("--wack", action="store_true", help="test kimlikli paketi WACK ile dene (kuruluysa)")
    a.add_argument("--kaldir", action="store_true", help="yerel test paketini kaldir")
    a.add_argument("--yalniz-wack", action="store_true",
                   help="Store paketine DOKUNMADAN yalniz test kimlikli paketi uretip WACK'ta dene (donmus paketin ozeti degismez)")
    args = a.parse_args()
    if args.kaldir:
        kaldir()
        return
    girdiyi_dogrula(args.deneme)
    duzen_kur()
    if args.yalniz_wack:
        wack(paketle(args.deneme, YEREL_ADI))
        return
    if not (args.denetim or args.wack):
        paketle(args.deneme)  # the Store package is made only by a plain run; the checks never touch it
    if args.denetim:
        denetim()
    if args.wack:
        wack(paketle(args.deneme, YEREL_ADI))


if __name__ == "__main__":
    main()
