"""The shared pieces copied into this product are the shared pieces: byte for byte, never patched here
(proje-baslama-talimatlari.md 8.3.5, koruma/kurulum/README.md). The originals are compared when they are on this
machine; otherwise the test says that it could not compare. The installer file of the product only defines macros."""
import hashlib
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).parent.parent
ARACLAR = KOK / "araclar"
ORTAK_KURULUM = Path(r"C:\pp\gelkansoft.com\koruma\kurulum")
KOPYALAR = ["gelkansoft.iss", *(f"lisans/{ad}" for ad in ("__init__.py", "ucuncu_taraf.py", "qt_bildirim.py", "python-3.12.8-license.rst", "python-3.12.8-hacl-header.txt",
                                                         "python-3.12.8-xz-5.2.5-COPYING.txt", "python-3.12.8-blake2-header.txt", "LGPL-3.0.txt", "GPL-3.0.txt",
                                                         "LGPL-2.1.txt", "OpenSSL-3-LICENSE.txt", "qt-6.11.2-third-party.txt",
                                                         "qt-6.11.2-qtmultimedia-third-party.txt"))]


def ozet(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def test_kurulum_sablonu_ve_lisans_ureticisi_asil_kopyayla_bayt_bayt_ayni():
    assert all((ARACLAR / ad).is_file() for ad in KOPYALAR)
    assert sorted(p.name for p in (ARACLAR / "lisans").iterdir() if p.is_file()) == sorted(Path(ad).name for ad in KOPYALAR[1:]), \
        "araclar/lisans'ta ortak klasordekinden baska dosya yok"
    if not ORTAK_KURULUM.is_dir():
        pytest.skip("asil kopya bu makinede yok: karsilastirma yapilamadi")
    farkli = [ad for ad in KOPYALAR if ozet(ARACLAR / ad) != ozet(ORTAK_KURULUM / ad)]
    assert farkli == [], f"ortak dosya yerelde degismis ya da asil kopya yenilenmis: {farkli}"
    assert sorted(p.name for p in (ORTAK_KURULUM / "lisans").iterdir() if p.is_file()) == sorted(Path(ad).name for ad in KOPYALAR[1:])


def test_kurulum_dosyasi_yalniz_makro_tanimlar_kalici_kimlikle():
    metin = (ARACLAR / "kurulum.iss").read_text(encoding="utf-8")
    satirlar = [s for s in metin.splitlines() if s.strip() and not s.lstrip().startswith(";")]
    makrolar = dict(re.findall(r'^#define (\w+)(?: "([^"]*)")?$', "\n".join(satirlar), re.M))
    assert makrolar == {"UrunAdi": "PassCrop", "UrunExe": "PassCrop.exe", "AppId": "{{E9081872-8CFD-45F9-8034-514F0E1FD426}",
                        "SiteKodu": "passcrop", "KurulumTuru": "kullanici", "Baslangic": "yok", "EtkinlestirmeBagi": ""}
    assert satirlar[-1] == '#include "gelkansoft.iss"' and len(satirlar) == len(makrolar) + 1, \
        "makrolar ve sablonun ice aktarilmasi disinda satir yok: davranisin tamami ortak sablonda"
    # [M] the AppId is the one written once in proje.md, and the site code is the product's
    assert "{E9081872-8CFD-45F9-8034-514F0E1FD426}" in (KOK / "proje.md").read_text(encoding="utf-8")
    from passcrop.lisans_istemcisi import urun_ayari

    assert makrolar["SiteKodu"] == urun_ayari.SITE_KODU
    sablon = (ARACLAR / "gelkansoft.iss").read_text(encoding="utf-8", errors="replace")
    assert 'GelkansoftKurulumSurumu "1.2.0"' in sablon and "EtkinlestirmeBagi" in sablon and "PrivilegesRequired" in sablon


def test_kurulum_testi_ayni_kimlikle_ve_yalniz_kendi_kayitlariyla_calisir():
    # the installer test installs and removes on the machine it runs on: it must look for exactly this product's
    # install (the AppId of kurulum.iss) and touch no other product's keys
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    assert "{" + kurulum_testi.APPID in (ARACLAR / "kurulum.iss").read_text(encoding="utf-8")
    assert kurulum_testi.KALDIRMA.endswith(kurulum_testi.APPID + "_is1")
    assert kurulum_testi.SEMA.endswith(r"\gelkansoft-passcrop") and kurulum_testi.AYAR_KAYDI.endswith(r"\Gelkansoft\PassCrop")
    assert kurulum_testi.VERI.name == "PassCrop" and kurulum_testi.UYGULAMA.parts[-2:] == ("Programs", "PassCrop")
    kaynak = (ARACLAR / "kurulum_testi.py").read_text(encoding="utf-8")
    assert "HKLM\\" not in kaynak and "/ALLUSERS" not in kaynak and "runas" not in kaynak.lower(), "yonetici isteyen hicbir sey yok"


TEMIZ_MAKINE = {"kurulu": False, "kurulu_makine": False, "surum": None, "uygulama_klasoru": False, "sema": False, "ayar_kaydi": False,
                "veri_klasoru": False, "veri_dosya_sayisi": 0, "kisayollar": []}


@pytest.mark.parametrize("bulunan", ["kurulu", "kurulu_makine", "uygulama_klasoru", "calisan"])
def test_kurulum_testi_kurulu_ya_da_calisan_kopya_varsa_hicbir_sey_degistirmeden_durur(bulunan, monkeypatch):
    # the state of the machine is given to the tool here, so the test does not depend on what is installed on it
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    def dokunma(*a, **k):
        raise AssertionError("kurulu ya da calisan kopya varken bir sey calistirildi ya da yazildi")

    monkeypatch.setattr(kurulum_testi, "durum", lambda: {**TEMIZ_MAKINE, **({bulunan: True} if bulunan != "calisan" else {})})
    monkeypatch.setattr(kurulum_testi, "calisan_kopyalar", lambda: [r"C:\baska\PassCrop.exe"] if bulunan == "calisan" else [])
    for ad in ("kur", "kaldir", "veriyi_geri_koy", "test_kopyalarini_kapat", "surum_kurulumu", "ascii_disi_kurulum", "agac_ozeti"):
        monkeypatch.setattr(kurulum_testi, ad, dokunma)
    for modul, ad in ((kurulum_testi.subprocess, "run"), (kurulum_testi.subprocess, "Popen"), (kurulum_testi.shutil, "copytree"),
                      (kurulum_testi.shutil, "rmtree"), (kurulum_testi.tempfile, "mkdtemp")):
        monkeypatch.setattr(modul, ad, dokunma)
    monkeypatch.setattr(sys, "argv", ["kurulum_testi.py", "--deneme"])
    with pytest.raises(SystemExit) as cikis:
        kurulum_testi.main()
    assert "kurulu ya da calisan bir PassCrop var" in str(cikis.value) and "hicbir sey degismedi" in str(cikis.value)


def test_kurulum_testi_olculemeyen_madde_varken_hepsi_gecti_demez(monkeypatch):
    # in an elevated session no elevation prompt can show: that check is left unmeasured, and the run must not end
    # like a run in which everything passed
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    for sonuclar, olculemeyenler, beklenen in (([("a", True)], [], 0), ([("a", True)], ["istem"], 2), ([("a", False)], ["istem"], 1),
                                               ([("a", True), ("b", False)], [], 1)):
        monkeypatch.setattr(kurulum_testi, "sonuclar", sonuclar)
        monkeypatch.setattr(kurulum_testi, "olculemeyenler", olculemeyenler)
        assert kurulum_testi.cikis_kodu() == beklenen
    kaynak = (ARACLAR / "kurulum_testi.py").read_text(encoding="utf-8")
    assert "Administrative install mode: No" in kaynak and "Install mode root key: HKEY_CURRENT_USER" in kaynak, \
        "kurulumun kipi kurulum gunlugunden okunur, oturumun belirtecinden degil"


def test_kurulum_testi_kaldirmadan_once_exeyi_tutan_baska_sureci_bekler_ve_yazar(tmp_path, monkeypatch, capsys):
    # measured 2026-10-13: about a second after an installed program exits a Windows service maps its exe, and an
    # uninstall in that moment leaves the exe behind. The test waits for the other process, and says that it did.
    from types import SimpleNamespace

    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    saat = [0.0]
    monkeypatch.setattr(kurulum_testi, "time", SimpleNamespace(monotonic=lambda: saat[0], sleep=lambda sn: saat.__setitem__(0, saat[0] + sn)))
    exe = tmp_path / "PassCrop.exe"
    exe.write_bytes(b"x")

    monkeypatch.setattr(kurulum_testi, "kullananlar", lambda yol: ["DiagTrack"] if 2.6 <= saat[0] <= 3.2 else [])
    kurulum_testi.baskasi_birakana_dek(exe)
    assert 4.6 <= saat[0] <= 4.9, "son gorulmeden sonra 1,5 sn sakin kalana dek bekler"
    cikti = capsys.readouterr().out
    assert "[BILGI]" in cikti and "DiagTrack" in cikti and "PassCrop.exe" in cikti

    saat[0] = 0.0
    monkeypatch.setattr(kurulum_testi, "kullananlar", lambda yol: [])
    kurulum_testi.baskasi_birakana_dek(exe)
    assert 2.95 <= saat[0] <= 3.2 and capsys.readouterr().out == "", "kimse tutmuyorsa en az sure kadar bakar, bir sey yazmaz"

    saat[0] = 0.0
    monkeypatch.setattr(kurulum_testi, "kullananlar", lambda yol: ["baska"])
    kurulum_testi.baskasi_birakana_dek(exe)
    assert 29.9 <= saat[0] <= 30.2, "hic birakilmazsa sonsuza dek beklemez: kaldirma denetimi kalani yazar"


def test_kurulum_testi_veriyi_dogrulamadan_hicbir_seyi_silmez(tmp_path, monkeypatch, capsys):
    # [M] the user's data folder: put back from the backup, compared, and only then is anything deleted. If the copy
    # does not match or the folder cannot be moved, the folder set aside and the backup both stay.
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    veri, yedek = tmp_path / "PassCrop", tmp_path / "yedek" / "veri"
    monkeypatch.setattr(kurulum_testi, "VERI", veri)
    monkeypatch.setattr(kurulum_testi, "test_kopyalarini_kapat", lambda *a: True)

    def kur_durum(asil=b"asil", simdi=b"testin yazdigi"):
        for k in (veri, yedek.parent, *tmp_path.glob("PassCrop.test-*")):
            if k.exists():
                kurulum_testi.shutil.rmtree(k)
        veri.mkdir()
        yedek.mkdir(parents=True)
        (veri / "ayarlar.json").write_bytes(simdi)
        (yedek / "ayarlar.json").write_bytes(asil)
        return kurulum_testi.agac_ozeti(yedek)

    beklenen = kur_durum()
    assert kurulum_testi.veriyi_geri_koy(yedek, beklenen) is True
    assert (veri / "ayarlar.json").read_bytes() == b"asil" and not list(tmp_path.glob("PassCrop.test-*")), "geri kondu, kenardaki gitti"
    assert yedek.is_dir(), "yedegi silmek cagiranin isi: yalniz dogrulama tuttuysa"

    kur_durum()
    assert kurulum_testi.veriyi_geri_koy(yedek, {"ayarlar.json": "baska ozet"}) is False
    assert len(list(tmp_path.glob("PassCrop.test-*"))) == 1 and yedek.is_dir(), "ayni degilse kenardaki de yedek de durur"
    assert "yedek duruyor" in capsys.readouterr().out

    # a copy still running: nothing is moved or copied (checked before the lock case, with renaming still possible,
    # so that only the running copy can be the reason)
    beklenen = kur_durum()
    monkeypatch.setattr(kurulum_testi, "test_kopyalarini_kapat", lambda *a: False)
    assert kurulum_testi.veriyi_geri_koy(yedek, beklenen) is False
    assert (veri / "ayarlar.json").read_bytes() == b"testin yazdigi" and not list(tmp_path.glob("PassCrop.test-*")), \
        "calisan kopya varken klasor yerinde kalir"
    monkeypatch.setattr(kurulum_testi, "test_kopyalarini_kapat", lambda *a: True)

    beklenen = kur_durum()
    monkeypatch.setattr(kurulum_testi.Path, "rename", lambda *a: (_ for _ in ()).throw(PermissionError("kilitli")))
    assert kurulum_testi.veriyi_geri_koy(yedek, beklenen) is False
    assert (veri / "ayarlar.json").read_bytes() == b"testin yazdigi" and yedek.is_dir(), "kilitliyse hicbir sey silinmez, tasinmaz"


def test_kurulum_testi_yarida_kesilirse_kalani_kaldirir_ve_veriyi_geri_koyar(tmp_path, monkeypatch):
    # an exception after the first install: the install left behind is removed through its uninstaller, the data
    # folder is put back and the registry state restored - in that order, each step even if the one before it failed
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    (tmp_path / "PassCrop-Setup-9.9.9.exe").write_bytes(b"x")
    monkeypatch.setattr(kurulum_testi.derle, "CIKTI", tmp_path)
    monkeypatch.setattr(kurulum_testi.derle, "SURUM", "9.9.9")
    monkeypatch.setattr(kurulum_testi, "VERI", tmp_path / "yok" / "PassCrop")
    monkeypatch.setattr(kurulum_testi, "durum", lambda: dict(TEMIZ_MAKINE))
    monkeypatch.setattr(kurulum_testi, "calisan_kopyalar", lambda: [])
    monkeypatch.setattr(kurulum_testi, "anahtar_var", lambda *a, **k: False)
    monkeypatch.setattr(sys, "argv", ["kurulum_testi.py"])
    sira = []

    def kur_patlar(*a, **k):
        sira.append("kur")
        raise RuntimeError("kurulum yarida kaldi")

    def kalani_kaldir(gunlukler):
        sira.append("kalani kaldir")
        raise OSError("kaldirici calismadi")

    monkeypatch.setattr(kurulum_testi, "kur", kur_patlar)
    monkeypatch.setattr(kurulum_testi, "kalan_kurulumu_kaldir", kalani_kaldir)
    monkeypatch.setattr(kurulum_testi, "veriyi_geri_koy", lambda yedek, beklenen: sira.append("veriyi geri koy") or True)
    monkeypatch.setattr(kurulum_testi, "sonuclar", [])
    monkeypatch.setattr(kurulum_testi, "olculemeyenler", [])
    with pytest.raises((RuntimeError, OSError)):
        kurulum_testi.main()
    assert sira == ["kur", "kalani kaldir", "veriyi geri koy"], "kaldirici hata verse de veri geri konur"
    assert ("makine testlerden onceki durumuna dondu", True) in kurulum_testi.sonuclar
    assert ("veri klasoru bayt bayt geri kondu", True) in kurulum_testi.sonuclar


def test_bozma_araci_yalniz_depo_icindeki_goreli_hedefi_kabul_eder(tmp_path, monkeypatch, capsys):
    # an absolute target would win over the copy's folder and the mutation would be written into the source tree
    sys.path.insert(0, str(ARACLAR))
    import boz_kopyada

    hedef = ARACLAR / "boz_kopyada.py"
    once = ozet(hedef)
    liste = tmp_path / "bozmalar.json"
    liste.write_text('[["x", "import json", "import jsonx"]]', encoding="utf-8")
    monkeypatch.setattr(boz_kopyada.shutil, "copytree", lambda *a, **k: (_ for _ in ()).throw(AssertionError("kopyalamaya gecildi")))
    for yol in (str(hedef), r"..\idphoto\araclar\boz_kopyada.py", "araclar/olmayan.py"):
        monkeypatch.setattr(sys, "argv", ["boz_kopyada.py", yol, "tests/test_msix.py", str(liste)])
        assert boz_kopyada.main() == 2, yol
    assert "goreli" in capsys.readouterr().out and ozet(hedef) == once


def test_kurulum_testi_baska_passcrop_calisirken_kaldirmayi_baslatmaz(tmp_path, monkeypatch, capsys):
    # the shared uninstaller closes every PassCrop.exe by name; a copy outside the folder being removed (the user's, a
    # build's smoke test) must never be shut down with it
    sys.path.insert(0, str(ARACLAR))
    import kurulum_testi

    hedef = tmp_path / "PassCrop"
    hedef.mkdir()
    (hedef / "unins000.exe").write_bytes(b"x")
    calistirilan = []
    monkeypatch.setattr(kurulum_testi.subprocess, "run", lambda *a, **k: calistirilan.append(a) or type("S", (), {"returncode": 0})())
    monkeypatch.setattr(kurulum_testi, "calisan_kopyalar", lambda: [str(hedef / "PassCrop.exe"), r"C:\baska\yer\PassCrop.exe"])
    assert kurulum_testi.kaldir(hedef, tmp_path / "k.log") == (-1, 0.0)
    assert calistirilan == [] and "BASLATILMADI" in capsys.readouterr().out
    monkeypatch.setattr(kurulum_testi, "calisan_kopyalar", lambda: [str(hedef / "PassCrop.exe")])  # only ours: allowed
    assert kurulum_testi.yabanci_kopyalar(hedef) == []
    assert kurulum_testi.yabanci_kopyalar(tmp_path / "Pass") == [str(hedef / "PassCrop.exe")], "klasor adi on ek degil, yol ayrimi"


def test_ucuncu_taraf_lisans_metni_uretilir_ve_gerekenleri_tasir(tmp_path):
    sys.path.insert(0, str(ARACLAR))
    import derle
    import ucuncu_taraf

    cikti = ucuncu_taraf.uret(tmp_path / "THIRD-PARTY-LICENSES.md", paket=None)
    metin = cikti.read_text(encoding="utf-8")
    assert metin.startswith("# Third-party licenses — PassCrop ")
    for parca in derle.LISANS_METNINDE_OLMALI:
        assert parca in metin, parca
    assert "LicenseRef-Qt-Commercial" not in metin and "No commercial Qt license applies" in metin
    assert "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f" in metin, "model bildirimi ozetleriyle"
    # the table lists what the generator is given, and nothing that is only a build tool
    tablo_yolu = KOK / "site-bilgileri" / "yasal" / "third-party-en.md"
    if not tablo_yolu.exists():
        return
    tablo = tablo_yolu.read_text(encoding="utf-8")
    for ad in ("PySide6", "shiboken6", "OpenCV", "NumPy", "Nuitka", "MediaPipe", "Fluent UI System Icons", "OpenSSL", "Python"):
        assert ad in tablo, ad
    assert "cryptography" not in tablo and "cryptography" not in ucuncu_taraf.DAGITIMLAR and "pytest" not in tablo
    import importlib.metadata as md

    for ad, surum in (("opencv-python-headless", "5.0.0.93"), ("numpy", "2.5.4"), ("PySide6", "6.11.2"), ("Nuitka", "4.2.2")):
        assert md.version(ad) == surum and surum in tablo, f"tablodaki surum kurulu olanla ayni: {ad}"
