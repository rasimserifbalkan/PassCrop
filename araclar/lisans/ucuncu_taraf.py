"""Gelkansoft ortak ucuncu taraf lisans dosyasi ureticisi v1.3.1 -- DEGISTIRME (koruma/kurulum/lisans/).

Kurulumla giden THIRD-PARTY-LICENSES.md (proje-baslama-talimatlari.md 8.3.2): urunun bilesen tablosu + TAM lisans
metinleri. Metinler elle yazilmaz: her dagitimin kendi paket bilgisinden (dist-info) alinir; LGPL-3.0, GPL-3.0'in eki
oldugu icin ikisinin resmi metni (gnu.org) bu klasorde durur. Metni bulunamayan dagitim varsa uretim DURUR (yarim
lisans dosyasiyla yayin yok). Kaynak: PasteGuard'in araclar/ucuncu_taraf.py'sinden genellestirildi, 2026-09-29.

v1.2.0 (2026-10-09): python=True Python'un tasidigi OpenSSL'i (libssl-3/libcrypto-3, Apache-2.0) da ekler; Python'un
LICENSE.txt'si onu kapsamiyor (CsvDrill buldu). Qt dagitimi varsa Qt DLL'lerine derlenmis ucuncu taraf kodun bildirimi
(qt-<surum>-third-party.txt, qt_bildirim.py uretir) eklenir; ek Qt modulu qt_ek ile (or. ["qtmultimedia"]: FFmpeg).
paket verilirse bildirimi olmayan qt6pdf.dll (PDFium) pakette ise uretim durur (talimat 8.5: kullanilmayani cikar).

v1.3.0 (2026-10-14): python=True, Python'un kendi belgesindeki "History and License" kaynagini da ekler
(python-<x.y.z>-license.rst = cpython etiketindeki Doc/license.rst, kelimesi kelimesine). Sebep: Windows kurulumundaki
LICENSE.txt Python'a derlenmis kodun yalniz bir kismini bildiriyor (bzip2, libffi, Microsoft dagitilabilir kodu);
_decimal.pyd'deki libmpdec, python DLL'indeki dtoa/strtod, SipHash, zlib ve otekilerin bildirimi yalniz belgede
(PassCrop paket denetimi buldu). Derleyen Python'un TAM surumu icin dosya yoksa uretim durur.

v1.3.1 (2026-10-14): Python belgesinin de anmadigi, Python'a derlenmis uc parca icin kaynagin kendi metni eklenir
(PYTHON_EKLERI, surume gore): HACL* (hashlib'in SHA-2/SHA-3'u; Modules/_hacl dosyalarinin MIT baslik yorumu), xz/liblzma
(_lzma; Windows derlemesinin kullandigi xz surumunun COPYING dosyasi), BLAKE2 (_blake2; blake2.h baslik yorumu, CC0).
PassCrop'un 140 dosyalik bildirim eslemesi buldu. Surumun eki tanimli degilse uretim durur.

Urun kullanimi (derle.py icinden, kurulum adimindan once):
    from lisans.ucuncu_taraf import uret        # klasor urunun araclar/ altina kopyalanir
    uret(urun="BlockFocus", surum=SURUM, tablo=Path(".../third-party-en.md"),
         dagitimlar=["PySide6", "shiboken6", "psutil", "Nuitka"], ek_metinler={"Fluent UI System Icons (MIT)": fluent},
         lgpl=True, cikti=Path("build/THIRD-PARTY-LICENSES.md"), paket=Path("build/BlockFocus.dist"))
LGPL-2.1 bilesen (or. FFmpeg DLL'leri) varsa: ek_metinler={"GNU LGPL v2.1 (FFmpeg)": LGPL_2_1}.
Sonra ISCC'ye /DLisanslar=build/THIRD-PARTY-LICENSES.md verilir (ortak kurulum sablonu v1.0.1'de zorunlu).
"""
import importlib.metadata as md
import re
import ssl
import sys
from pathlib import Path

SURUM = "1.3.1"
BURASI = Path(__file__).resolve().parent
# LGPL-2.1 resmi metni (gnu.org old-licenses); LGPL-3.0/GPL-3.0 gibi otomatik eklenmez, gereken urun ek_metinler ile verir
LGPL_2_1 = BURASI / "LGPL-2.1.txt"
# Qt for Python wheel'lari dist-info'da YALNIZ ticari Qt lisans metnini bildiriyor. Biz Qt'yi LGPL-3.0 ile kullaniyoruz;
# ticari metin dosyaya girerse okuyan ticari Qt lisansimiz var sanar (CloakPaste buldu, 2026-09-30). Bu dosya dislanir,
# yerine LGPL notu yazilir (LGPL-3.0/GPL-3.0 tam metni lgpl=True ile zaten dosyada).
_DISLANAN_ONEKLER = ("LicenseRef-Qt-Commercial",)
_QT_DAGITIMLARI = {"pyside6", "pyside6_essentials", "pyside6_addons", "shiboken6"}
# OpenSSL 3.x lisans metni (openssl-3.5.7 etiketindeki LICENSE.txt = Apache-2.0; NOTICE dosyasi yok)
OPENSSL_LISANS = BURASI / "OpenSSL-3-LICENSE.txt"
# Python'a derlenmis olup Python belgesinin (license.rst) anmadigi parcalar: (baslik, bu klasordeki dosya). Metinler
# cpython v<surum> etiketinden ve Windows derlemesinin kullandigi kaynak deposundan (PCbuild/get_externals.bat'taki
# surum) degistirilmeden alinir; baslik yorumlari dosyanin ilk yorum blogudur. SHA256'lari testte.
PYTHON_EKLERI = {
    "3.12.8": (
        ("HACL* (SHA-2 and SHA-3 in Python's hashlib) — MIT License, header of Modules/_hacl/Hacl_Hash_SHA3.c",
         "python-3.12.8-hacl-header.txt"),
        ("XZ Utils 5.2.5 / liblzma (Python's lzma module on Windows) — COPYING",
         "python-3.12.8-xz-5.2.5-COPYING.txt"),
        ("BLAKE2 reference implementation (Python's hashlib) — header of Modules/_blake2/impl/blake2.h",
         "python-3.12.8-blake2-header.txt"),
    ),
}
# Pakette olup bildirimi uretilmeyen DLL: urun cikarir (bildirmek PDFium'un onlarca bilesenini ister)
_BILDIRIMSIZ = ("qt6pdf.dll", "PySide6/qt-plugins/imageformats/qpdf.dll")


class LisansEksik(SystemExit):
    """Bir dagitimin lisans metni bulunamadi: yayin derlemesi durmali."""


def _lisans_dosyalari(dagitim: str):
    """Dagitimin bildirdigi lisans dosyalari (dist-info/licenses ya da License-File)."""
    d = md.distribution(dagitim)
    adlar = set(d.metadata.get_all("License-File") or [])
    dosyalar = []
    for f in d.files or []:
        yol = str(f).replace("\\", "/")
        if ".dist-info/licenses/" in yol or (".dist-info/" in yol and Path(yol).name in adlar):
            dosyalar.append(f)
    return d, dosyalar


def _blok(baslik: str, metin: str) -> list[str]:
    return ["", f"## {baslik}", "", "```", metin.rstrip(), "```"]


def openssl_surumu(metin: str | None = None) -> str:
    """Python'un bagli oldugu OpenSSL surumu, ssl.OPENSSL_VERSION METNINDEN ("OpenSSL 3.5.7 9 Jun 2026" -> "3.5.7").
    OPENSSL_VERSION_INFO'ya bakilmaz: OpenSSL 3'te yama dorduncu alanda, (3, 5, 0, 7, ...) 3.5.0 sanilir."""
    m = re.match(r"OpenSSL (\d+)\.(\d+)\.(\d+)\b", metin if metin is not None else ssl.OPENSSL_VERSION)
    if not m:
        raise LisansEksik(f"OpenSSL surumu okunamadi: {metin if metin is not None else ssl.OPENSSL_VERSION!r}")
    if int(m.group(1)) < 3:
        raise LisansEksik(f"OpenSSL {m.group(0)[8:]}: 3.x oncesinin lisansi farkli, OpenSSL-3-LICENSE.txt uymaz")
    return ".".join(m.groups())


def _python_surumu() -> str:
    """Derleyen Python'un tam surumu ("3.12.8"); pakete giren python DLL'i ve .pyd dosyalari bu surumundur."""
    return ".".join(str(n) for n in sys.version_info[:3])


def python_bildirimi(surum: str | None = None) -> Path:
    """Python belgesinin "History and License" kaynagi (Doc/license.rst): Python'a derlenmis ucuncu taraf kodun
    bildirimleri. Tam surumun dosyasi yoksa uretim durur; dosya cpython deposunun v<surum> etiketinden, degistirilmeden
    alinir ve SHA256'si teste yazilir."""
    surum = surum or _python_surumu()
    yol = BURASI / f"python-{surum}-license.rst"
    if not yol.is_file():
        raise LisansEksik(f"{yol.name} yok: https://raw.githubusercontent.com/python/cpython/v{surum}/Doc/license.rst "
                          "dosyasi degistirilmeden koruma/kurulum/lisans/'a eklenmeli (SHA256'si teste)")
    return yol


def python_ekleri(surum: str | None = None) -> list[tuple[str, Path]]:
    """Python belgesinin anmadigi parcalarin (HACL*, xz, BLAKE2) bildirimleri; surum tanimli degilse ya da dosyasi
    eksikse uretim durur (yeni Python surumunde bu uc parcanin kaynagi yeniden okunmali)."""
    surum = surum or _python_surumu()
    if surum not in PYTHON_EKLERI:
        raise LisansEksik(f"Python {surum} icin PYTHON_EKLERI tanimli degil: HACL*, xz ve BLAKE2 bildirimleri cpython "
                          f"v{surum} etiketinden okunup koruma/kurulum/lisans/'a eklenmeli")
    ekler = [(baslik, BURASI / ad) for baslik, ad in PYTHON_EKLERI[surum]]
    eksik = [yol.name for _, yol in ekler if not yol.is_file()]
    if eksik:
        raise LisansEksik(f"Python {surum} ek bildirim dosyasi yok: {', '.join(eksik)}")
    return ekler


def qt_bildirimi(surum: str, depo: str | None = None) -> Path:
    """Qt ucuncu taraf bildirim dosyasi; yoksa uretim durur (python qt_bildirim.py <surum> [depo])."""
    yol = BURASI / (f"qt-{surum}-third-party.txt" if depo is None else f"qt-{surum}-{depo}-third-party.txt")
    if not yol.is_file():
        raise LisansEksik(f"{yol.name} yok: once 'python qt_bildirim.py {surum}{' ' + depo if depo else ''}' "
                          "calistirilip dosya koruma/kurulum/lisans/'a eklenmeli")
    return yol


def uret(urun: str, surum: str, tablo: Path, dagitimlar: list[str], cikti: Path,
         ek_metinler: dict[str, Path] | None = None, lgpl: bool = True, python: bool = True,
         qt_ek: list[str] | None = None, paket: Path | None = None) -> Path:
    """tablo: bilesen tablosunu iceren Markdown ("| Component |" satirindan itibaren alinir). paket: derlenmis
    program klasoru (verilirse bildirimsiz DLL ve Python'suz OpenSSL denetlenir)."""
    if paket is not None:
        bulunan = [ad for ad in _BILDIRIMSIZ if (Path(paket) / ad).exists()]
        if bulunan:
            raise LisansEksik(f"pakette bildirimi olmayan dosya: {', '.join(bulunan)} -- kullanilmiyorsa derlemeden "
                              "cikarin (talimat 8.5)")
        if not python and any((Path(paket) / ad).exists() for ad in ("libssl-3.dll", "libcrypto-3.dll")):
            raise LisansEksik("pakette OpenSSL var ama python=False: OpenSSL bildirimi eklenmez")
    metin = tablo.read_text(encoding="utf-8")
    if "| Component |" not in metin:
        raise LisansEksik(f"{tablo}: '| Component |' ile baslayan bilesen tablosu yok")
    parcalar = [f"# Third-party licenses — {urun} {surum}", "",
                f"{urun} uses the open-source components below. The full license texts follow the table.", "",
                metin[metin.index("| Component |"):].rstrip(), "", "# License texts"]
    if lgpl:
        parcalar += _blok("GNU Lesser General Public License v3", (BURASI / "LGPL-3.0.txt").read_text(encoding="utf-8"))
        parcalar += _blok("GNU General Public License v3 (incorporated by the LGPL v3)",
                          (BURASI / "GPL-3.0.txt").read_text(encoding="utf-8"))
    if python:
        parcalar += _blok("Python (PSF License)",
                          (Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf-8", errors="replace"))
        parcalar += _blok(f"Python {_python_surumu()} documentation — History and License, with the licenses and "
                          "acknowledgements for incorporated software (Doc/license.rst)",
                          python_bildirimi().read_text(encoding="utf-8"))
        for baslik, yol in python_ekleri():
            parcalar += _blok(baslik, yol.read_text(encoding="utf-8"))
        parcalar += _blok(f"OpenSSL {openssl_surumu()} (bundled with Python: ssl, hashlib) — Apache License 2.0",
                          OPENSSL_LISANS.read_text(encoding="utf-8"))
    for baslik, yol in (ek_metinler or {}).items():
        parcalar += _blok(baslik, Path(yol).read_text(encoding="utf-8"))
    eksik = []
    qt_surumleri = set()
    for ad in dagitimlar:
        try:
            d, dosyalar = _lisans_dosyalari(ad)
        except md.PackageNotFoundError:
            eksik.append(f"{ad} (kurulu degil)")
            continue
        dosyalar = [f for f in dosyalar if not Path(str(f)).name.startswith(_DISLANAN_ONEKLER)]
        ad_norm = d.metadata["Name"].lower().replace("-", "_")
        if ad_norm in _QT_DAGITIMLARI and ad_norm != "shiboken6":
            qt_surumleri.add(d.version)
        if not dosyalar and ad_norm in _QT_DAGITIMLARI and lgpl:
            parcalar += ["", f"## {d.metadata['Name']} {d.version}", "",
                         "Used under the GNU Lesser General Public License v3 (full text above). "
                         "No commercial Qt license applies to this product."]
            continue
        if not dosyalar:
            eksik.append(f"{ad} (lisans dosyasi bildirmiyor)")
            continue
        for f in dosyalar:
            parcalar += _blok(f"{d.metadata['Name']} {d.version} — {Path(str(f)).name}",
                              Path(f.locate()).read_text(encoding="utf-8", errors="replace"))
    if eksik:
        raise LisansEksik("lisans metni bulunamadi: " + ", ".join(eksik) + " -- yayindan once ekleyin")
    if len(qt_surumleri) > 1:
        raise LisansEksik(f"farkli Qt surumleri bir arada: {sorted(qt_surumleri)}")
    if qt_ek and not qt_surumleri:
        raise LisansEksik(f"qt_ek={qt_ek} verildi ama dagitimlarda Qt yok")
    for qs in qt_surumleri:
        parcalar += _blok(f"Qt {qs} third-party components", qt_bildirimi(qs).read_text(encoding="utf-8"))
        for depo in qt_ek or []:
            parcalar += _blok(f"Qt {qs} {depo} third-party components",
                              qt_bildirimi(qs, depo).read_text(encoding="utf-8"))
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text("\n".join(parcalar) + "\n", encoding="utf-8")
    return cikti
