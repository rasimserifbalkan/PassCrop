"""Installer tests (proje-baslama-talimatlari.md 8.3.6) on this machine, under the [M] safety rule of section 18:
the machine's own PassCrop state (an installed copy, the data folder %LOCALAPPDATA%\\PassCrop,
HKCU\\Software\\Gelkansoft\\PassCrop, the activation link scheme, shortcuts) is recorded first, backed up, put back
at the end, and the final state is compared with the first one.

Pattern taken from CsvDrill (araclar/kurulum_testi.py, read 2026-10-13); this file is PassCrop's own.

    python araclar/kurulum_testi.py [--deneme]      # with the installer in build/ (derle.py; --deneme: ...-DENEME.exe)

Per-user silent installs only (no administrator, no clicks, the mouse is never touched). From the program folder and
licence text of the same derle.py run it builds an older (0.0.9) and a newer (patch + 1) installer with ISCC. If a
PassCrop is installed or running, it stops without changing anything: tests that replace or remove someone's copy
need that person's word. Last part: an install into a folder with non-ASCII characters, with a non-ASCII data folder,
where the program checks itself and must find the face (the models are loaded from the install folder).
By hand only (not visible to an automatic test): the "delete the data too?" question of an interactive uninstall.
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
from ctypes import wintypes
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import derle  # noqa: E402

AD = derle.AD
APPID = "{E9081872-8CFD-45F9-8034-514F0E1FD426}"   # araclar/kurulum.iss (permanent)
KALDIRMA = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APPID}_is1"
SEMA = r"Software\Classes\gelkansoft-passcrop"
AYAR_KAYDI = rf"Software\Gelkansoft\{AD}"
VERI = Path(os.environ["LOCALAPPDATA"]) / AD
UYGULAMA = Path(os.environ["LOCALAPPDATA"]) / "Programs" / AD
GUNLUK = VERI / "log" / "passcrop.log"
KISAYOL_YERLERI = [Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs", Path(os.environ["USERPROFILE"]) / "Desktop"]
u32 = ctypes.WinDLL("user32")
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
sonuclar = []
olculemeyenler = []
KALDIRMA_SURESI = 120  # seconds for the uninstaller's copy of itself to finish after the first process has returned


def _degisen_anahtarlar(once: bytes, sonra: bytes):
    """NAMES of the settings that changed (not their values)."""
    try:
        a, b = (json.loads(x) if x else {} for x in (once, sonra))
    except ValueError:
        return "okunamadi"
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def kontrol(ad: str, tamam, ayrinti: str = "") -> None:
    sonuclar.append((ad, bool(tamam)))
    print(f"[{'TAMAM' if tamam else 'HATA'}] {ad}{(' — ' + ayrinti) if ayrinti else ''}", flush=True)


def olculemedi(ad: str, neden: str) -> None:
    """A check this run cannot make: neither passed nor failed, and the run does not end "all passed"."""
    olculemeyenler.append(ad)
    print(f"[OLCULEMEDI] {ad} — {neden}", flush=True)


class _RmSurec(ctypes.Structure):
    _fields_ = [("dwProcessId", wintypes.DWORD), ("ProcessStartTime", wintypes.FILETIME)]


class _RmSurecBilgisi(ctypes.Structure):
    _fields_ = [("Process", _RmSurec), ("strAppName", ctypes.c_wchar * 256), ("strServiceShortName", ctypes.c_wchar * 64),
                ("ApplicationType", ctypes.c_int), ("AppStatus", wintypes.ULONG), ("TSSessionId", wintypes.DWORD), ("bRestartable", wintypes.BOOL)]


def kullananlar(yol: Path) -> list[str]:
    """Names of the programs and services that have the file open or mapped right now, asked from the Restart Manager
    (what an installer asks before it replaces a file). Read-only."""
    rm = ctypes.WinDLL("rstrtmgr")
    oturum, anahtar = wintypes.DWORD(), ctypes.create_unicode_buffer(33)
    if rm.RmStartSession(ctypes.byref(oturum), 0, anahtar):
        return ["okunamadi"]
    try:
        if rm.RmRegisterResources(oturum, 1, (wintypes.LPCWSTR * 1)(str(yol)), 0, None, 0, None):
            return ["okunamadi"]
        gereken, adet, neden = wintypes.UINT(0), wintypes.UINT(0), wintypes.DWORD(0)
        rm.RmGetList(oturum, ctypes.byref(gereken), ctypes.byref(adet), None, ctypes.byref(neden))
        if not gereken.value:
            return []
        dizi, adet = (_RmSurecBilgisi * gereken.value)(), wintypes.UINT(gereken.value)
        if rm.RmGetList(oturum, ctypes.byref(gereken), ctypes.byref(adet), dizi, ctypes.byref(neden)):
            return ["okunamadi"]
        return sorted({d.strServiceShortName or d.strAppName for d in dizi[:adet.value]})
    finally:
        rm.RmEndSession(oturum)


def baskasi_birakana_dek(exe: Path, en_az: float = 3.0, sakin: float = 1.5, en_cok: float = 30.0) -> None:
    """Called right after the program has exited, before an uninstall: waits until no other process has had the exe
    open for `sakin` seconds, and prints who had it and when. Measured 2026-10-13: 0.4-1.1 s after an INSTALLED program
    exits, Windows' own "Connected User Experiences and Telemetry" service (DiagTrack) maps its exe for a moment; an
    uninstall that deletes in that moment leaves the exe behind (Inno Setup does not retry a file: "it may be in use
    (5)", "Removed all? No", exit code 0). That is a limit of the installer, reported as one; this test checks the
    uninstaller when nobody else holds the file, and says so instead of racing."""
    bas, son_gorulme, gorulen, ilk = time.monotonic(), None, set(), None
    while time.monotonic() - bas < en_cok:
        an = time.monotonic() - bas
        tutan = kullananlar(exe) if exe.exists() else []
        if tutan:
            ilk, son_gorulme = an if ilk is None else ilk, an
            gorulen.update(tutan)
        elif an >= en_az and (son_gorulme is None or an - son_gorulme >= sakin):
            break
        time.sleep(0.05)
    if gorulen:
        print(f"[BILGI] kapanistan {ilk:.1f}-{son_gorulme:.1f} sn sonra {exe.name} baska surecte acikti: {sorted(gorulen)}; "
              f"kaldirma o birakana dek bekletildi", flush=True)


def yukseltilmis() -> bool:
    """Does this very process hold an administrator token? An installer started from it inherits the token, so no
    elevation prompt could show whatever the installer asks for."""
    return bool(ctypes.WinDLL("shell32").IsUserAnAdmin())


def anahtar_var(yol: str, kok=winreg.HKEY_CURRENT_USER) -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(kok, yol))
        return True
    except FileNotFoundError:
        return False


def deger(yol: str, ad: str):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, yol) as k:
            return winreg.QueryValueEx(k, ad)[0]
    except FileNotFoundError:
        return None


def agac_ozeti(kok: Path) -> dict:
    """{relative path: sha256}: the data folder before and after."""
    if not kok.exists():
        return {}
    return {str(p.relative_to(kok)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(kok.rglob("*")) if p.is_file()}


def kisayollar() -> list[str]:
    return sorted(str(p.relative_to(yer)) for yer in KISAYOL_YERLERI if yer.is_dir() for p in yer.rglob("*.lnk") if AD.lower() in p.name.lower())


def durum() -> dict:
    return {"kurulu": anahtar_var(KALDIRMA), "kurulu_makine": anahtar_var(KALDIRMA, winreg.HKEY_LOCAL_MACHINE),
            "surum": deger(KALDIRMA, "DisplayVersion"), "uygulama_klasoru": UYGULAMA.exists(), "sema": anahtar_var(SEMA),
            "ayar_kaydi": anahtar_var(AYAR_KAYDI), "veri_klasoru": VERI.exists(), "veri_dosya_sayisi": len(agac_ozeti(VERI)),
            "kisayollar": kisayollar()}


def calisan_kopyalar() -> list[str]:
    cikti = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"@(Get-Process -Name {AD} -ErrorAction SilentlyContinue | ForEach-Object {{ $_.Path }})"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    return [s for s in cikti.splitlines() if s.strip()]


def yabanci_kopyalar(klasor: Path) -> list[str]:
    """Running PassCrop.exe copies that are NOT under the given folder."""
    on = str(klasor).lower().rstrip("\\") + "\\"
    return [yol for yol in calisan_kopyalar() if not yol.lower().startswith(on)]


def test_kopyalarini_kapat(klasor: Path = UYGULAMA) -> bool:
    """Closes copies started from the test's install folder: WM_CLOSE first, then stops them (the test's own copies,
    found by their path, never by name alone). True when no PassCrop is running."""
    for _ in range(5):
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Get-Process -Name {AD} -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{klasor}*' }} | "
                        "ForEach-Object { $_.CloseMainWindow() | Out-Null }"], stdin=subprocess.DEVNULL)
        time.sleep(2)
        if not calisan_kopyalar():
            return True
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-Process -Name {AD} -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{klasor}*' }} | "
                    "Stop-Process -Force"], stdin=subprocess.DEVNULL)
    time.sleep(2)
    return not calisan_kopyalar()


def veriyi_geri_koy(yedek_veri: Path, beklenen: dict) -> bool:
    """Puts the data folder back from the backup without ever losing it, and says whether it is byte for byte what it
    was. The present folder is first RENAMED aside (if it is locked it cannot be renamed, and then nothing is deleted),
    the backup is copied and COMPARED; only then does the folder set aside go. On any failure nothing is deleted: the
    folder set aside and the backup both stay and their places are printed."""
    if not test_kopyalarini_kapat():
        print(f"bir {AD} kopyasi hala calisiyor; veri klasoru GERI KONMADI, yedek duruyor: {yedek_veri.parent}", flush=True)
        return False
    kenar = VERI.with_name(f"{AD}.test-{int(time.time())}")
    try:
        if VERI.exists():
            VERI.rename(kenar)
        if yedek_veri.exists():
            shutil.copytree(yedek_veri, VERI)
    except OSError as hata:
        print(f"veri klasoru geri konamadi ({type(hata).__name__}); yedek duruyor: {yedek_veri.parent}; "
              f"kenara alinan: {kenar if kenar.exists() else 'yok'}", flush=True)
        return False
    if agac_ozeti(VERI) != beklenen:
        print(f"geri konan veri klasoru yedekle ayni degil; yedek duruyor: {yedek_veri.parent}; kenara alinan: {kenar}", flush=True)
        return False
    shutil.rmtree(kenar, ignore_errors=True)  # what the test's own installs wrote; the original is back and compared
    return True


def kalan_kurulumu_kaldir(gunlukler: Path) -> None:
    """If a test broke off after an install, that install is still on the machine: it is removed through its own
    uninstaller (found from the uninstall entry of this product's AppId, never by guessing a folder)."""
    klasor = deger(KALDIRMA, "InstallLocation")
    if klasor and (Path(klasor) / "unins000.exe").is_file():
        print(f"testten kalan kurulum kaldiriliyor: {klasor}", flush=True)
        kaldir(Path(klasor), gunlukler / "temizlik_kaldir.log")


def pencereleri_kapat(pid: int, sure: int = 20) -> bool:
    son = time.monotonic() + sure
    while time.monotonic() < son:
        bulunan = []

        def geri(hwnd, _):
            p = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid and u32.IsWindowVisible(hwnd):
                bulunan.append(hwnd)
            return True

        u32.EnumWindows(ENUM(geri), 0)
        if not bulunan and not calisan_kopyalar():
            return True
        for hwnd in bulunan:
            u32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE; the mouse pointer is not touched
        time.sleep(1)
    return False


def gunluk_satirlari(once: int) -> str:
    return (GUNLUK.read_text(encoding="utf-8", errors="replace") if GUNLUK.exists() else "")[once:]


def _metin(yol: Path) -> str:
    """An Inno Setup log as text (UTF-16 with BOM or UTF-8, depending on the version)."""
    veri = yol.read_bytes() if yol.exists() else b""
    return veri.decode("utf-16") if veri[:2] == b"\xff\xfe" else veri.decode("utf-8", "replace")


def kur(kurulum: Path, gunluk_dosyasi: Path, *ek: str) -> int:
    return subprocess.run([str(kurulum), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={gunluk_dosyasi}", *ek],
                          stdin=subprocess.DEVNULL, timeout=600).returncode


def kaldir(klasor: Path, gunluk_dosyasi: Path) -> tuple[int, float]:
    """(exit code, seconds until the folder and the uninstall entry were gone). The uninstaller finishes from a copy
    of itself after the process started here has returned, so its end is waited for, not assumed."""
    yabanci = yabanci_kopyalar(klasor)
    if yabanci:
        # the shared template's silent uninstall closes every PassCrop.exe BY NAME (taskkill /IM): a copy that is not
        # ours (the user's, a build's smoke test) would be shut down with it. Nothing is started; the install stays.
        print(f"[BILGI] kaldirma BASLATILMADI: baska bir {AD} calisiyor ({yabanci[:2]}); kurulum duruyor: {klasor}", flush=True)
        return -1, 0.0
    bas = time.monotonic()
    kod = subprocess.run([str(klasor / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={gunluk_dosyasi}"],
                         stdin=subprocess.DEVNULL, timeout=600).returncode
    while time.monotonic() - bas < KALDIRMA_SURESI and (klasor.exists() or anahtar_var(KALDIRMA)):
        time.sleep(0.5)
    return kod, time.monotonic() - bas


def kalanlar(klasor: Path) -> str:
    """What an uninstall left behind, for the line of a failed check: names of program files, never user content."""
    dosyalar = sorted(p.relative_to(klasor).as_posix() for p in klasor.rglob("*") if p.is_file()) if klasor.exists() else []
    return f"kalan dosya {len(dosyalar)} {dosyalar[:5]}, kaldirma girdisi {'duruyor' if anahtar_var(KALDIRMA) else 'yok'}"


def ac_ve_kapat(ad: str) -> None:
    """Starts the installed program, waits for "hazir" and the licence decision in the log, closes it with WM_CLOSE."""
    once = len(GUNLUK.read_text(encoding="utf-8", errors="replace")) if GUNLUK.exists() else 0
    surec = subprocess.Popen([str(UYGULAMA / f"{AD}.exe")], stdin=subprocess.DEVNULL)
    son = time.monotonic() + 60
    while time.monotonic() < son and not ("hazir surum=" in gunluk_satirlari(once) and "lisans durumu=" in gunluk_satirlari(once)):
        time.sleep(0.5)
    yeni = gunluk_satirlari(once)
    kapandi = pencereleri_kapat(surec.pid)
    satirlar = [s.split(": ", 1)[-1] for s in yeni.splitlines()
                if any(k in s for k in ("lisans durumu=", "butunluk denetimi", "hazir surum=", "CRITICAL"))]
    kontrol(ad, "lisans durumu=" in yeni and "CRITICAL" not in yeni and "Traceback" not in yeni and kapandi
            and "cikis sebep=pencere_menusu" in gunluk_satirlari(once), "; ".join(satirlar))


def surum_kurulumu(klasor: Path, surum: str) -> Path:
    """An installer of another version from the same program folder (the same AppId)."""
    ad = f"{AD}-Setup-{surum}-TEST"
    komut = [derle.iscc(), "/Qp", f"/DSurum={surum}", f"/DKaynak={derle.DIST}", f"/DCiktiAdi={ad}",
             f"/DLisanslar={derle.CIKTI / 'THIRD-PARTY-LICENSES.md'}"]
    if derle.SIMGE.is_file():
        komut.append(f"/DSimge={derle.SIMGE}")
    subprocess.run([*komut, f"/O{klasor}", str(derle.KURULUM_BETIGI)], check=True, stdin=subprocess.DEVNULL)
    return klasor / f"{ad}.exe"


def ascii_disi_kurulum(kurulum: Path, gunlukler: Path) -> None:
    """F11: installed into a folder whose path has Turkish letters, run with a data folder that has them too: the
    program's own check passes and finds the face (the models are loaded by their bare name from inside the install
    folder, sistem/algilama.py)."""
    with tempfile.TemporaryDirectory(prefix="passcrop-kurulum-") as t:
        hedef = Path(t) / "Gökçe Şahin ğüşıöç" / AD
        try:
            kod = kur(kurulum, gunlukler / "ascii_disi.log", f"/DIR={hedef}")
            exe = hedef / f"{AD}.exe"
            kontrol("ASCII disi klasore sessiz kurulum", kod == 0 and exe.is_file(), f"cikis {kod}")
            veri, cikti = Path(t) / "Yerel Veri İıŞş", Path(t) / "Öz denetim çıktısı"
            veri.mkdir()
            cikti.mkdir()
            shutil.copy2(KOK / "tests" / "veri" / "sentetik_1.jpg", cikti / "yuz.jpg")
            oz_kod = subprocess.run([str(exe), "--oz-denetim", str(cikti)], env={**os.environ, "LOCALAPPDATA": str(veri)},
                                    stdin=subprocess.DEVNULL, timeout=300, cwd=t).returncode if exe.is_file() else None
            dosya = cikti / "oz_denetim.json"
            oz = json.loads(dosya.read_text(encoding="utf-8")) if dosya.is_file() else {}
            kontrol("ASCII disi kurulum ve veri klasorunde oz denetim tamam, modeller yuklendi, yuz bulundu",
                    oz_kod == 0 and oz.get("tamam") and oz.get("model", {}).get("tamam") and oz.get("yuz_sayisi") == 1
                    and oz.get("paket_eksik") == [], f"cikis {oz_kod}; yuz {oz.get('yuz_sayisi')}; lisans {oz.get('lisans')}")
            baskasi_birakana_dek(exe)
            kod, sure = kaldir(hedef, gunlukler / "ascii_disi_kaldir.log") if (hedef / "unins000.exe").is_file() else (None, 0.0)
            kontrol("ASCII disi klasorden sessiz kaldirma", kod == 0 and not hedef.exists() and not anahtar_var(KALDIRMA),
                    f"cikis {kod}; {sure:.0f} sn; {kalanlar(hedef)}")
        finally:
            # the temporary folder goes when this block ends: an install still registered then would lose its
            # uninstaller, so whatever happened above it is removed here through that uninstaller
            if anahtar_var(KALDIRMA) and (hedef / "unins000.exe").is_file():
                kaldir(hedef, gunlukler / "ascii_disi_temizlik.log")


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true")
    args = a.parse_args()
    kurulum = derle.CIKTI / (f"{AD}-Setup-{derle.SURUM}" + ("-DENEME" if args.deneme else "") + ".exe")
    baslangic = durum()
    print("onceki makine durumu:", json.dumps(baslangic), flush=True)
    if kurulum.is_file():
        print(f"kurulum dosyasi: {kurulum.name} {kurulum.stat().st_size} bayt SHA256 {hashlib.sha256(kurulum.read_bytes()).hexdigest()}", flush=True)
    if baslangic["kurulu"] or baslangic["kurulu_makine"] or baslangic["uygulama_klasoru"] or calisan_kopyalar():
        sys.exit(f"kurulu ya da calisan bir {AD} var: onu degistiren/kaldiran testler once sahibinin iznini ister "
                 "(talimat 18) — durdu, hicbir sey degismedi")
    if not kurulum.is_file():
        sys.exit(f"kurulum dosyasi yok: {kurulum.name} (once derle.py)")
    veri_ozeti = agac_ozeti(VERI)
    yedek = Path(tempfile.mkdtemp(prefix="passcrop_yedek_"))
    if VERI.exists():
        shutil.copytree(VERI, yedek / "veri")
    kayit_yedegi = yedek / "ayar_kaydi.reg"
    if baslangic["ayar_kaydi"]:
        subprocess.run(["reg", "export", "HKCU\\" + AYAR_KAYDI, str(kayit_yedegi), "/y"], check=True, capture_output=True, stdin=subprocess.DEVNULL)
    print(f"yedek: {len(veri_ozeti)} dosya, kayit defteri anahtari {'kaydedildi' if baslangic['ayar_kaydi'] else 'yok'}", flush=True)
    gunlukler = Path(tempfile.mkdtemp(prefix="passcrop_kurulum_gunlugu_"))
    exe = str(UYGULAMA / f"{AD}.exe")
    try:
        kod = kur(kurulum, gunlukler / "kur.log")
        kayit = _metin(gunlukler / "kur.log")
        kontrol("sessiz kullaniciya kurulum", kod == 0 and Path(exe).exists(), f"cikis {kod}")
        # Inno Setup writes its log in English whatever the language of Windows: these lines are its own words
        kip = [s.split("   ")[-1].strip() for s in kayit.splitlines() if "Administrative install mode:" in s or "Install mode root key:" in s]
        kontrol("kurulum yonetici kipinde degil: %LOCALAPPDATA%\\Programs altinda, kayit HKCU'da",
                UYGULAMA.exists() and anahtar_var(KALDIRMA) and not anahtar_var(KALDIRMA, winreg.HKEY_LOCAL_MACHINE)
                and kip == ["Administrative install mode: No", "Install mode root key: HKEY_CURRENT_USER"], "; ".join(kip))
        yetki = next((s.split("   ")[-1].strip() for s in kayit.splitlines() if "User privileges:" in s), "satir yok")
        if yukseltilmis():
            olculemedi("yonetici istemi cikmadi", f"bu oturum yonetici belirteciyle calisiyor ({yetki}): istem zaten cikmazdi; "
                                                   "yukseltilmemis bir oturumda yeniden kosulmali")
        else:
            kontrol("yonetici istemi cikmadi: yukseltilmemis oturumda sessiz kurulum bitti", "Administrative" not in yetki, yetki)
        kontrol("ucuncu taraf lisanslari kuruldu", (UYGULAMA / "THIRD-PARTY-LICENSES.md").exists())
        komut = deger(SEMA + r"\shell\open\command", "")
        kontrol("etkinlestirme bagi semasi tek argumanla kaydedildi", komut == f'"{exe}" "%1"', str(komut))
        kontrol("baslat menusu kisayolu kuruldu", bool(set(kisayollar()) - set(baslangic["kisayollar"])), str(kisayollar()))
        ac_ve_kapat("kurulu program acilir ve kapanir (cikis satiri yazildi)")

        with tempfile.TemporaryDirectory() as t:
            eski = surum_kurulumu(Path(t), "0.0.9")
            yeni_surum = ".".join(derle.SURUM.split(".")[:2] + [str(int(derle.SURUM.split(".")[2]) + 1)])
            yeni = surum_kurulumu(Path(t), yeni_surum)  # always newer than the version under test
            ayar = (VERI / "ayarlar.json").read_bytes() if (VERI / "ayarlar.json").exists() else b""
            kod = kur(eski, gunlukler / "eski.log")
            kontrol("eski surum yeninin ustune kurulamaz", kod != 0 and deger(KALDIRMA, "DisplayVersion") == derle.SURUM, f"cikis {kod}")
            surec = subprocess.Popen([exe], stdin=subprocess.DEVNULL)
            time.sleep(8)
            kod = kur(yeni, gunlukler / "yeni.log")
            kayit = _metin(gunlukler / "yeni.log")
            try:
                kapandi = surec.wait(timeout=60) is not None
            except subprocess.TimeoutExpired:
                kapandi = False
            bulundu = [s for s in kayit.splitlines() if "application" in s.lower() and "restart" not in s.lower()]
            kontrol("calisirken kurulum: calisan kopya bulunur ve kapatilir (sessiz kip kapatir)", kapandi and bool(bulundu),
                    " | ".join(s.split("   ")[-1].strip() for s in bulundu[:3]))
            surum_kayitli = deger(KALDIRMA, "DisplayVersion")
            sonra = (VERI / "ayarlar.json").read_bytes() if (VERI / "ayarlar.json").exists() else b""
            # the running copy the installer closed saves its own window geometry on the way out ("pencere"); every
            # other setting must come through the update unchanged
            degisen = _degisen_anahtarlar(ayar, sonra)
            kontrol("yeni surum eskinin ustune kurulur ve ayarlari korur",
                    kod == 0 and surum_kayitli == yeni_surum and bool(sonra) and degisen in ([], ["pencere"]),
                    f"cikis {kod}; surum {surum_kayitli!r} (beklenen {yeni_surum}); degisen ayar anahtarlari {degisen}")
            ac_ve_kapat("guncellenen program acilir ve kapanir")

        baskasi_birakana_dek(Path(exe))
        kod, sure = kaldir(UYGULAMA, gunlukler / "kaldir.log")
        kalan = durum()
        kontrol("sessiz kaldirma programi, baglanti semasini, kisayollari ve kaldirma girdisini siler",
                kod == 0 and not UYGULAMA.exists() and not kalan["sema"] and not kalan["kurulu"]
                and kalan["kisayollar"] == baslangic["kisayollar"],
                f"cikis {kod}; {sure:.0f} sn; kisayollar {kalan['kisayollar']}; {kalanlar(UYGULAMA)}")
        kontrol("sessiz kaldirma kullanicinin verisini korur (klasor ve kayit defteri)", VERI.exists() and anahtar_var(AYAR_KAYDI))
        ascii_disi_kurulum(kurulum, gunlukler)
    finally:
        # every step below runs whatever the one before it did: an install left behind is removed, the data folder is
        # put back and compared, the registry key is put back, and the backup is deleted only when the comparison held
        for yol in calisan_kopyalar():
            print("testlerden sonra hala calisiyor:", yol, flush=True)
        geri = False
        try:
            kalan_kurulumu_kaldir(gunlukler)
        finally:
            try:
                geri = veriyi_geri_koy(yedek / "veri", veri_ozeti)
            finally:
                try:
                    if kayit_yedegi.exists():
                        subprocess.run(["reg", "import", str(kayit_yedegi)], check=True, capture_output=True, stdin=subprocess.DEVNULL)
                    elif anahtar_var(AYAR_KAYDI):  # not there before the test: the clock copy the test's installs made must not stay
                        subprocess.run(["reg", "delete", "HKCU\\" + AYAR_KAYDI, "/f"], capture_output=True, stdin=subprocess.DEVNULL)
                finally:
                    son = durum()
                    print("sonraki makine durumu:", json.dumps(son), flush=True)
                    kontrol("makine testlerden onceki durumuna dondu", son == baslangic)
                    kontrol("veri klasoru bayt bayt geri kondu", geri, f"{len(veri_ozeti)} dosya karsilastirildi")
                    if geri:
                        shutil.rmtree(yedek, ignore_errors=True)
                    else:
                        print(f"yedek SILINMEDI: {yedek}", flush=True)
                    print(f"kurulum gunlukleri: {gunlukler}")
    return cikis_kodu()


def cikis_kodu() -> int:
    """0 only when every check passed and none had to be left unmeasured (1: a check failed, 2: unmeasured only)."""
    basarisiz = [ad for ad, tamam in sonuclar if not tamam]
    print(f"{len(sonuclar) - len(basarisiz)}/{len(sonuclar)} gecti, {len(olculemeyenler)} olculemedi")
    return 1 if basarisiz else 2 if olculemeyenler else 0


if __name__ == "__main__":
    sys.exit(main())
