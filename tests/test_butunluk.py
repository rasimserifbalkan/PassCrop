"""Exe integrity signature (Katman 2, koruma/butunluk-imzasi.md): the verifier in the product
(cekirdek/butunluk.py), the build tool that signs (araclar/imzala.py) and what the compiled program does with the
answer (sistem/derleme.py -> the licence decision). The "exe" is the smallest PE the verifier reads; the key is made
for each test and thrown away. The shared build key is never opened here."""
import ast
import ctypes
import logging
import struct
import sys
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from passcrop.cekirdek import butunluk
from passcrop.lisans_istemcisi import lisans, urun_ayari
from passcrop.sistem import derleme, lisans_deposu
from tests.test_lisans import GUN, T0, anahtar as vektor_anahtari, belge, dosya_yaz, ortam  # noqa: F401 - ortam is a fixture

KOK = Path(__file__).parent.parent
sys.path.insert(0, str(KOK / "araclar"))
import imzala  # noqa: E402

OPT = 0x98  # where the optional header starts in the small PE below


def pe() -> bytearray:
    """The smallest PE32+ the verifier reads: MZ, e_lfanew, the PE signature, an optional header with data directories."""
    veri = bytearray(0x400)
    veri[:2] = b"MZ"
    struct.pack_into("<I", veri, 0x3C, 0x80)
    veri[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", veri, OPT, 0x20B)
    veri[0x300:0x320] = b"program code and data " + bytes(10)
    return veri


@pytest.fixture
def anahtar(tmp_path):
    """(path of a throw-away private key, {1: its public half})."""
    ozel = Ed25519PrivateKey.generate()
    yol = tmp_path / "test_anahtari.pem"
    yol.write_bytes(ozel.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return yol, {1: imzala.acik_anahtar(yol)}


@pytest.fixture
def imzali(tmp_path, anahtar):
    exe = tmp_path / "PassCrop.exe"
    exe.write_bytes(bytes(pe()))
    imzala.imzala(exe, anahtar[0])
    return exe


@pytest.fixture
def sifirdan(monkeypatch):
    """The check has not run yet in this process."""
    monkeypatch.setattr(derleme, "_sonuc", None)


def gunluk(caplog) -> str:
    return "\n".join(k.getMessage() for k in caplog.records)


def test_imzali_gecer_imzasiz_baska_urun_ve_baska_anahtar_gecmez(imzali, anahtar):
    veri = imzali.read_bytes()
    assert len(veri) == len(pe()) + butunluk.BLOK and veri.endswith(butunluk.SIHIR)
    assert butunluk.dogrula(veri, urun_ayari.SITE_KODU, anahtar[1])
    assert not butunluk.dogrula(veri, "csvdrill", anahtar[1]), "baska urun adina atilmis imza gecmez"
    assert not butunluk.dogrula(bytes(pe()), urun_ayari.SITE_KODU, anahtar[1]), "blok yok"
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, {1: bytes(32)}), "baska derleme anahtari"
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, {2: anahtar[1][1]}), "bloktaki anahtar numarasi taninmiyor"
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, {}), "acik anahtar yok"


@pytest.mark.parametrize("yer", [0x02, 0x84, 0x100, 0x130, 0x305, 0x3FF, "imza", "k"])
def test_tek_bayt_degisince_gecmez(imzali, anahtar, yer):
    # F4: each of the three stretches the digest is made of (before the CheckSum, between it and the Security entry,
    # after that entry up to the block), the last byte before the block, the signature and the key number
    veri = bytearray(imzali.read_bytes())
    veri[{"imza": len(pe()) + 10, "k": len(pe()) + 64}.get(yer, yer)] ^= 0x01
    assert not butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1])


def test_checksum_ve_sonradan_authenticode_imzayi_bozmaz(imzali, anahtar):
    veri = bytearray(imzali.read_bytes())
    struct.pack_into("<I", veri, OPT + 64, 0xDEADBEEF)  # signing tools rewrite the CheckSum
    assert butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1])
    dolgu = (-len(veri)) % 8
    sertifika = len(veri) + dolgu
    veri += bytes(dolgu) + b"\x30" * 64  # an Authenticode table appended after our block
    struct.pack_into("<II", veri, OPT + 112 + 32, sertifika, 64)
    assert butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1])
    veri[0x305] ^= 0x01
    assert not butunluk.dogrula(bytes(veri), urun_ayari.SITE_KODU, anahtar[1]), "Authenticode eklendikten sonra da kurcalama gorulur"


@pytest.mark.parametrize("veri", [
    b"", b"MZ", b"not a program at all" * 10, bytes(4096),
    b"MZ" + bytes(0x3A) + b"\xff\xff\xff\x7f" + bytes(64),                             # the PE header "is" far beyond the file
    b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40) + b"PE\0\0",                         # cut off right after the PE signature
    b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40) + b"PE\0\0" + bytes(20) + b"\x0b\x02" + bytes(40),  # cut off inside the optional header
    b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40) + b"PE\0\0" + bytes(20) + b"\x99\x99" + bytes(300),  # unknown optional header
])
def test_bozuk_dosya_cokertmez(veri, anahtar):
    assert not butunluk.dogrula(veri, urun_ayari.SITE_KODU, anahtar[1])


def test_iki_kez_ve_authenticode_sonrasi_imzalanmaz(imzali, anahtar, tmp_path):
    onceki = imzali.read_bytes()
    with pytest.raises(imzala.ImzaHatasi):
        imzala.imzala(imzali, anahtar[0])
    assert imzali.read_bytes() == onceki
    veri = pe()
    struct.pack_into("<II", veri, OPT + 112 + 32, len(veri), 64)
    veri += b"\x30" * 64
    exe = tmp_path / "authenticode.exe"
    exe.write_bytes(bytes(veri))
    with pytest.raises(imzala.ImzaHatasi):
        imzala.imzala(exe, anahtar[0])


def test_imzala_komut_satiri_anahtari_yazdirmaz_ve_uretmez(imzali, anahtar, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    assert imzala.main(["--dogrula", str(imzali)]) == 0
    imzasiz = tmp_path / "imzasiz.exe"
    imzasiz.write_bytes(bytes(pe()))
    assert imzala.main(["--dogrula", str(imzasiz)]) == 1
    assert imzala.main([str(imzasiz), "--anahtar", str(anahtar[0])]) == 0 and imzala.main(["--dogrula", str(imzasiz)]) == 0
    cikti = capsys.readouterr()
    pem = anahtar[0].read_text()
    assert cikti.out.split() == ["gecerli", "GECERSIZ", "imzalandi:", "imzasiz.exe", "gecerli"]
    assert pem.splitlines()[1][:20] not in cikti.out + cikti.err
    kaynak = (KOK / "araclar" / "imzala.py").read_text(encoding="utf-8")
    assert "generate" not in kaynak and "anahtar-uret" not in kaynak and "write_bytes(veri + imza" in kaynak, \
        "imzala.py anahtar uretmez; yazdigi tek sey exe'nin sonundaki blok"


def test_derleme_anahtari_numarasi_ve_acik_yari_urun_ayarinda():
    # the product carries the public half of shared build key number 1; the private half is never read by a test
    assert imzala.ANAHTAR_NO == 1 and list(urun_ayari.DERLEME) == [1] and len(urun_ayari.DERLEME[1]) == 32
    assert imzala.VARSAYILAN_ANAHTAR.name == "derleme_anahtari.pem" and imzala.VARSAYILAN_ANAHTAR.parent.name == ".gelkansoft"


def test_urun_kodu_cryptography_ice_aktarmaz():
    # manager's condition 2026-10-13: cryptography is a build tool; nothing under passcrop/ imports it
    for dosya in (KOK / "passcrop").rglob("*.py"):
        for dugum in ast.walk(ast.parse(dosya.read_text(encoding="utf-8"))):
            adlar = [a.name for a in dugum.names] if isinstance(dugum, ast.Import) else [dugum.module or ""] if isinstance(dugum, ast.ImportFrom) else []
            assert not [ad for ad in adlar if ad.split(".")[0] in ("cryptography", "cffi", "nuitka")], dosya.name
    derleme_gereksinimi = (KOK / "requirements-derleme.txt").read_text(encoding="utf-8")
    assert "cryptography==" in derleme_gereksinimi
    assert "cryptography" not in (KOK / "requirements.txt").read_text(encoding="utf-8")
    assert "cryptography" not in (KOK / "requirements-dev.txt").read_text(encoding="utf-8")


def test_exe_yolu_bu_surec():
    # asked a second way (QueryFullProcessImageNameW). Not compared with sys.executable: in a virtual environment
    # that is the launcher in .venv\Scripts, while the process that runs is the interpreter it started (and in a
    # Nuitka standalone folder it names a python.exe that does not exist).
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
    boy = ctypes.c_uint32(32768)
    tampon = ctypes.create_unicode_buffer(boy.value)
    assert k32.QueryFullProcessImageNameW(k32.GetCurrentProcess(), 0, tampon, ctypes.byref(boy))
    yol = derleme.exe_yolu()
    assert yol.is_file() and yol.resolve() == Path(tampon.value).resolve()
    assert yol.resolve() in {Path(sys.executable).resolve(), Path(sys._base_executable).resolve()}


def test_kaynaktan_denetim_yok_ve_baslatma_is_parcacigi_acmaz(sifirdan, monkeypatch):
    acilan = []
    monkeypatch.setattr(derleme.threading, "Thread", lambda *a, **k: acilan.append(1))
    derleme.butunlugu_baslat()
    assert acilan == [] and not derleme.derlenmis()
    assert derleme.butunluk_tamam() is True and lisans_deposu.butunluk_tamam() is True


def test_denetim_qt_acilmadan_once_baslatilir():
    # the exe is read and verified while Qt starts, so the first licence decision does not wait for it
    kaynak = (KOK / "passcrop" / "main.py").read_text(encoding="utf-8")
    assert 0 < kaynak.index("derleme.butunlugu_baslat()") < kaynak.index("QApplication(sys.argv)")
    assert kaynak.index('"--oz-denetim" in sys.argv') < kaynak.index("derleme.butunlugu_baslat()"), \
        "oz denetim penceresiz calisir; butunlugu lisans karari sorunca denetler"


def test_arka_plan_denetimi_bir_kez_ve_ayni_sonuc(sifirdan, imzali, anahtar, monkeypatch, caplog):
    # the check starts in the background at start-up; the licence decision waits for the same answer; the exe is
    # read once per process
    sayac, gercek = [], butunluk.dogrula
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    monkeypatch.setattr(derleme, "exe_yolu", lambda: imzali)
    monkeypatch.setattr(butunluk, "dogrula", lambda *a: (sayac.append(1), gercek(*a))[1])
    caplog.set_level(logging.INFO, logger="passcrop")
    monkeypatch.setattr(logging.getLogger("passcrop"), "propagate", True)  # the program's own logger keeps to its file
    derleme.butunlugu_baslat()
    son = time.monotonic() + 10
    while not derleme.butunluk_biliniyor():
        assert time.monotonic() < son
        time.sleep(0.01)
    assert derleme.butunluk_tamam() is True and derleme.butunluk_tamam() is True and lisans_deposu.butunluk_tamam() is True
    assert sayac == [1]
    assert "butunluk denetimi ms=" in gunluk(caplog) and "tamam=True" in gunluk(caplog)
    assert str(imzali) not in gunluk(caplog), "gunlukte exe yolu yok (kullanici adini tasiyabilir)"


def test_okunamayan_exe_yalniz_pro_kapatir_cokertmez(sifirdan, anahtar, tmp_path, monkeypatch):
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    monkeypatch.setattr(derleme, "exe_yolu", lambda: tmp_path / "yok.exe")
    assert derleme.butunluk_tamam() is False


def test_derlenmis_programda_imzali_exe_ve_lisans_pro_acar_bozuk_exe_yalniz_pro_kapatir(ortam, sifirdan, anahtar, tmp_path,  # noqa: F811
                                                                                        monkeypatch):
    # the last link of Faz 5: the compiled program (the real path, not the "like a release" switch) + a signed exe
    # + this machine's valid certificate -> PRO; the same licence with one byte of the exe changed -> BUTUNLUK_BOZUK
    monkeypatch.delenv("PASSCROP_YAYIN_GIBI")
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(urun_ayari, "DERLEME", anahtar[1])
    exe = tmp_path / "vektor_urunu.exe"  # `ortam` turned the product into the vectors' ("deneme"): signed in that name
    exe.write_bytes(bytes(pe()))
    imzala.imzala(exe, anahtar[0], site_kodu=urun_ayari.SITE_KODU)
    monkeypatch.setattr(derleme, "exe_yolu", lambda: exe)
    depo = lisans_deposu.LisansDeposu()
    dosya_yaz(depo, anahtar=vektor_anahtari("gecerli"), belge=belge("gecerli"))
    assert depo.hizli_durum() is None, "exe denetimi ve imza bilinmeden arayuz karar vermez (karar iscide)"
    assert depo.durum(simdi=T0 + GUN).durum is lisans.Durum.PRO
    assert lisans_deposu.pro_acik(depo.durum(simdi=T0 + GUN))

    monkeypatch.setattr(derleme, "_sonuc", None)
    bozuk = tmp_path / "bozuk.exe"
    veri = bytearray(exe.read_bytes())
    veri[0x305] ^= 0x01
    bozuk.write_bytes(bytes(veri))
    monkeypatch.setattr(derleme, "exe_yolu", lambda: bozuk)
    sonuc = depo.durum(simdi=T0 + GUN)
    assert sonuc.durum is lisans.Durum.BUTUNLUK_BOZUK and not lisans_deposu.pro_acik(sonuc)
    assert depo.oku().anahtar and depo.oku().belge, "lisans dosyasina dokunulmaz: yalniz Pro kapanir"


def test_derlenmis_programda_yayin_gibi_degiskeni_butunlugu_atlatmaz(ortam, sifirdan, tmp_path, monkeypatch):  # noqa: F811
    # PASSCROP_YAYIN_GIBI is not what makes a compiled program compiled: an unsigned exe, a valid licence and the
    # switch together still leave Pro off (and with the switch set to anything else, too)
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    imzasiz = tmp_path / "imzasiz.exe"
    imzasiz.write_bytes(bytes(pe()))
    monkeypatch.setattr(derleme, "exe_yolu", lambda: imzasiz)
    depo = lisans_deposu.LisansDeposu()
    dosya_yaz(depo, anahtar=vektor_anahtari("gecerli"), belge=belge("gecerli"))
    for deger in ("1", "0", None):
        monkeypatch.delenv("PASSCROP_YAYIN_GIBI", raising=False)
        if deger is not None:
            monkeypatch.setenv("PASSCROP_YAYIN_GIBI", deger)
        assert depo.durum(simdi=T0 + GUN).durum is lisans.Durum.BUTUNLUK_BOZUK, deger
