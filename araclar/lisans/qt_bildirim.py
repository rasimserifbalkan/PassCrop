"""Qt ucuncu taraf bildirim dosyasi ureticisi (gelistirici araci, ag ister; urun derlemesi CALISTIRMAZ).

Qt DLL'lerinin icine derlenmis ucuncu taraf kod (FreeType, HarfBuzz, PCRE2, zlib, libpng, Public Suffix List ...)
ikili dagitimda bildirim ister; PySide6 wheel'i bunlari dist-info'da bildirmiyor. Liste elle yazilmaz: Qt'nin kendi
qt_attribution.json kayitlarindan (qtbase + qtsvg, surum etiketi) uretilir ve qt-<surum>-third-party.txt olarak bu
klasore yazilir; ucuncu_taraf.uret() Qt dagitimi gordugunde kurulu PySide6 surumunun dosyasini ekler. Ek Qt
modulu (or. Qt Multimedia + FFmpeg) ayri dosyadir: qt-<surum>-<depo>-third-party.txt, urun uret(qt_ek=[...]) ile ister.

    python koruma/kurulum/lisans/qt_bildirim.py 6.11.2                 # qtbase + qtsvg (her Qt urunu)
    python koruma/kurulum/lisans/qt_bildirim.py 6.11.2 qtmultimedia    # yalniz o depo

Disarida birakilanlar: baska platformlarin (Android, macOS, Wayland/X11, WebAssembly, Unix forkfd) ve urunlerde
gonderilmeyen modullerin (Qt SQL, Qt D-Bus, Qt Test, derleme betikleri) kayitlari. Fazladan bildirim zararsiz, eksik
bildirim lisans ihlali: suphede kayit icerde kalir.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

BURASI = Path(__file__).resolve().parent
DEPOLAR = ("qtbase", "qtsvg")
_DISLA = re.compile(r"^(cmake/|util/(?!gradientgen/)|src/3rdparty/(android|gradle|wasm|wayland|xcb|forkfd|sqlite)/"
                    r"|src/testlib/|src/testinternal/|src/dbus/|src/plugins/platforms/cocoa/)")
_DISLA_ID = {"qeventdispatcher_cf"}  # src/corelib/kernel: yalniz macOS olay dongusu
# Standart metin sirasi: kaydin deposunun LICENSES/ klasoru, sonra qtbase LICENSES/, sonra SPDX resmi metni (sabit etiket;
# qtmultimedia FFmpeg kaydi ISC, BSD-Source-Code gibi Qt depolarinda olmayan kimlikler bildiriyor)
SPDX = "https://raw.githubusercontent.com/spdx/license-list-data/v3.27.0/text"


def _al(adres: str) -> bytes:
    with urllib.request.urlopen(adres, timeout=60) as yanit:
        return yanit.read()


def _ham(depo: str, surum: str, yol: str) -> str:
    return _al(f"https://raw.githubusercontent.com/qt/{depo}/v{surum}/{yol}").decode("utf-8")


def _kimlikler(ifade: str) -> list[str]:
    """SPDX ifadesindeki lisans kimlikleri ("FTL OR GPL-2.0-only" -> ["FTL", "GPL-2.0-only"])."""
    return [k for k in re.split(r"[\s()]+", ifade) if k and k not in ("AND", "OR", "WITH")]


def _agac(depo: str, surum: str) -> set:
    agac = json.loads(_al(f"https://api.github.com/repos/qt/{depo}/git/trees/v{surum}?recursive=1"))
    if agac.get("truncated") or "tree" not in agac:
        raise SystemExit(f"{depo} v{surum}: dosya agaci alinamadi")
    return {t["path"] for t in agac["tree"]}


def _standart_metin(kimlik: str, depo: str, yollar: set, qtbase: set, surum: str) -> tuple[str, str]:
    """(metin, kaynak): once kaydin deposu, sonra qtbase, sonra SPDX resmi metni."""
    lyol = f"LICENSES/{kimlik}.txt"
    if lyol in yollar:
        return _ham(depo, surum, lyol), f"{depo}/{lyol}"
    if lyol in qtbase:
        return _ham("qtbase", surum, lyol), f"qtbase/{lyol}"
    try:
        return _al(f"{SPDX}/{kimlik}.txt").decode("utf-8"), f"SPDX license-list-data v3.27.0 text/{kimlik}.txt"
    except OSError as e:
        raise SystemExit(f"{kimlik}: lisans metni Qt depolarinda ve SPDX'te yok ({e})") from e


def uret(surum: str, depolar: tuple = DEPOLAR) -> Path:
    bilesenler, standart = [], {}
    qtbase = _agac("qtbase", surum)
    for depo in depolar:
        yollar = qtbase if depo == "qtbase" else _agac(depo, surum)
        for yol in sorted(y for y in yollar if y.endswith("qt_attribution.json") and not _DISLA.match(y)):
            kayitlar = json.loads(_ham(depo, surum, yol), strict=False)  # bazi kayitlarda metin icinde sekme var
            for k in kayitlar if isinstance(kayitlar, list) else [kayitlar]:
                if k.get("Id") in _DISLA_ID:
                    continue
                klasor = yol.rsplit("/", 1)[0]
                dosyalar = k.get("LicenseFiles") or ([k["LicenseFile"]] if k.get("LicenseFile") else [])
                metinler = [_ham(depo, surum, f"{klasor}/{f}".replace("/./", "/")) for f in dosyalar]
                kimlikler = _kimlikler(k.get("LicenseId", ""))
                if not metinler:  # bilesene ozel dosya yok: SPDX standart metni (LICENSES/<kimlik>.txt) ekte
                    for kimlik in kimlikler:
                        if kimlik not in standart:
                            standart[kimlik] = _standart_metin(kimlik, depo, yollar, qtbase, surum)
                bilesenler.append((k, depo, klasor, metinler))
    satirlar = [f"Qt {surum}: third-party components compiled into the Qt libraries shipped with this program",
                "",
                f"Generated from the qt_attribution.json files of {', '.join(depolar)} at tag v{surum}",
                f"(https://github.com/qt/{depolar[0]}/tree/v{surum}). Components used only on other platforms (Android, macOS,",
                "Linux/Wayland/X11, WebAssembly) or only in Qt modules this program does not ship (Qt SQL, Qt D-Bus,",
                "Qt Test) are omitted.", ""]
    for k, depo, klasor, metinler in bilesenler:
        satirlar += ["=" * 78, f"{k.get('Name')}" + (f" {k['Version']}" if k.get("Version") else ""),
                     f"License: {k.get('LicenseId', '')}"]
        for alan, etiket in (("QtUsage", "Used in Qt"), ("Homepage", "Homepage")):
            if k.get(alan):
                satirlar.append(f"{etiket}: {' '.join(str(k[alan]).split())}")
        telif = k.get("Copyright")
        if telif:
            satirlar += ["Copyright:", *(("  " + s.strip()) for s in
                                        (telif if isinstance(telif, list) else str(telif).splitlines()) if s.strip())]
        satirlar.append(f"Source: {depo}/{klasor}")
        for metin in metinler:
            satirlar += ["", metin.rstrip()]
        if not metinler:
            satirlar += ["", "License text: see " + ", ".join(_kimlikler(k.get("LicenseId", ""))) + " below."]
        satirlar.append("")
    satirlar += ["=" * 78, "Standard license texts referenced above", ""]
    for kimlik in sorted(standart):
        metin, kaynak = standart[kimlik]
        satirlar += ["-" * 78, f"{kimlik} (source: {kaynak})", "", metin.rstrip(), ""]
    cikti = BURASI / (f"qt-{surum}-third-party.txt" if depolar == DEPOLAR else f"qt-{surum}-{'-'.join(depolar)}-third-party.txt")
    cikti.write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(bilesenler)} bilesen, {len(standart)} standart metin -> {cikti.name} ({cikti.stat().st_size} bayt)")
    return cikti


if __name__ == "__main__":
    if len(sys.argv) < 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        raise SystemExit("kullanim: python qt_bildirim.py <qt surumu, or. 6.11.2> [ek depo, or. qtmultimedia]")
    uret(sys.argv[1], tuple(sys.argv[2:]) or DEPOLAR)
