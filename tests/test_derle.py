"""The build line (araclar/derle.py) without building: what it refuses, what it hands to Nuitka, how the package is
compared with the allow list, how the packaged files are searched for telemetry, and how a crash log is read.
The build itself, the smoke test and the signature of a real exe are run by the script (tasks/todo.md, Faz 5)."""
import hashlib
import sys
from pathlib import Path

import pytest

from passcrop import SURUM
from passcrop.lisans_istemcisi import urun_ayari

KOK = Path(__file__).parent.parent
sys.path.insert(0, str(KOK / "araclar"))
import ag_taramasi  # noqa: E402
import derle  # noqa: E402
import imzala  # noqa: E402

ORTAK_DERLEME_ANAHTARI_1 = "a0ee8cbfdfa3cec579c4efd57648fcdab58af1a25e182578a5bbbed37cdca0d4"  # public half; urun_ayari.py


# --- what the script refuses ---

@pytest.mark.parametrize("degisken", ["PASSCROP_YAYIN_GIBI", "PASSCROP_UCRETSIZ"])
@pytest.mark.parametrize("deger", ["1", "0", ""])
def test_ortam_anahtari_ayarliyken_derleme_reddedilir(degisken, deger):
    # manager's condition (2026-10-12): the build is refused while either switch is set, whatever its value
    with pytest.raises(SystemExit) as cikis:
        derle.ortam_denetimi({"PATH": "x", degisken: deger})
    assert degisken in str(cikis.value)
    derle.ortam_denetimi({"PATH": "x", "PASSCROP": "1", "LOCALAPPDATA": "y"})  # nothing forbidden: goes on


def test_ana_akis_ortami_her_iki_kipte_ilk_is_olarak_denetler():
    kaynak = (KOK / "araclar" / "derle.py").read_text(encoding="utf-8")
    govde = kaynak[kaynak.index("def main()"):]
    assert govde.index("ortam_denetimi()") < govde.index("if not args.deneme:") < govde.index("on_kontrol()") < govde.index("derle(temiz=True)")


def test_yayin_on_kontrolu_surum_ve_acik_anahtarlar(monkeypatch, tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    pem = tmp_path / "anahtar.pem"
    pem.write_bytes(Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                               serialization.NoEncryption()))
    tam = {"URUN": bytes(32), "ETKINLESTIRME": {1: bytes(32)}, "DERLEME": {1: imzala.acik_anahtar(pem)}}

    simge = tmp_path / "simge.ico"
    simge.write_bytes(b"ico")

    def kur(surum="1.0.0", anahtar=pem, simge=simge, **degisen):
        monkeypatch.setattr(derle, "SURUM", surum)
        monkeypatch.setattr(derle, "SIMGE", simge)
        monkeypatch.setattr(imzala, "VARSAYILAN_ANAHTAR", anahtar)
        for ad, deger in (tam | degisen).items():
            monkeypatch.setattr(urun_ayari, ad, deger)

    kur()
    derle.on_kontrol()  # everything in place: no refusal
    for beklenen, ayar in (("1.0.0", dict(surum="0.9.9")), ("URUN", dict(URUN=None)), ("ETKINLESTIRME", dict(ETKINLESTIRME={})),
                           ("DERLEME", dict(DERLEME={})), ("yok", dict(anahtar=tmp_path / "yok.pem")),
                           ("eslesmiyor", dict(DERLEME={1: bytes(32)})), ("eslesmiyor", dict(DERLEME={2: imzala.acik_anahtar(pem)})),
                           ("simgesi yok", dict(simge=tmp_path / "yok.ico"))):
        kur(**ayar)
        with pytest.raises(SystemExit) as cikis:
            derle.on_kontrol()
        assert beklenen in str(cikis.value), (beklenen, cikis.value)
        assert str(tmp_path) not in str(cikis.value), "red cumlesinde anahtar dosyasinin yolu yok"


def test_kaynak_yayin_icin_tam_surum_ve_acik_anahtarlar_yerinde():
    # Since 2026-10-13 the repository can make a release: version 1.0.0 or later and the public keys of the server
    # record. The values are pinned: a key changed by mistake would make every licence sold invalid. (Whether the
    # build key file of this machine matches is the pre-check's own question when derle.py runs; no test depends on
    # the machine.)
    assert int(SURUM.split(".")[0]) >= 1
    assert urun_ayari.URUN == bytes.fromhex("b9253dc11f9ec6d2d2f51b062cdbf6fbcbb957ffa579c8ecbf3208ae6bee26d3")
    assert urun_ayari.ETKINLESTIRME == {1: bytes.fromhex("afdc44fa132f97c760d08251d082a5d4a6a10b623108806cd5a3eb8af9437ecf")}
    assert (urun_ayari.SITE_KODU, urun_ayari.URUN_KODU, urun_ayari.ON_EK, urun_ayari.KABUL_EDILEN_HAT) == ("passcrop", 11, "PC", 1)


def test_deneme_anahtari_kaynaga_gecici_girer_ve_bayt_bayt_geri_konur(tmp_path):
    dosya = tmp_path / "urun_ayari.py"
    asil = (KOK / "passcrop" / "lisans_istemcisi" / "urun_ayari.py").read_bytes()
    dosya.write_bytes(asil)
    pem = derle.deneme_anahtari(tmp_path)
    acik = imzala.acik_anahtar(pem)
    with pytest.raises(RuntimeError, match="derleme yarida kesildi"), derle.gecici_derleme_anahtari(acik, dosya):
        icerik = dosya.read_text(encoding="utf-8")
        assert acik.hex() in icerik and "# DENEME" in icerik and ORTAK_DERLEME_ANAHTARI_1 not in icerik
        raise RuntimeError("derleme yarida kesildi")
    assert dosya.read_bytes() == asil, "hata olsa da dosya eski baytlarina doner"
    assert pem.parent == tmp_path and imzala.VARSAYILAN_ANAHTAR != pem, "atilacak anahtar gecici klasorde; ortak anahtara dokunulmaz"


def test_duman_testi_lisans_penceresi_adimini_zorunlu_kilar():
    # the smoke test starts the real exe, which a unit test cannot do: only that the condition that stops the build is
    # still written in the function that judges the exe's self-check (the step itself is tested in test_oz_denetim)
    kaynak = (KOK / "araclar" / "derle.py").read_text(encoding="utf-8")
    govde = kaynak[kaynak.index("def duman_testi"):kaynak.index("KURCALAMA_YERLERI")]
    assert 'sonuc.get("lisans_penceresi", {}).get("tamam")' in govde and "paketlenmedi" in govde


def test_kaynakta_deneme_anahtari_kalmamis():
    # a trial build killed half-way would leave its throw-away key in the source: the program carries shared key 1
    assert urun_ayari.DERLEME == {1: bytes.fromhex(ORTAK_DERLEME_ANAHTARI_1)}
    assert "# DENEME" not in (KOK / "passcrop" / "lisans_istemcisi" / "urun_ayari.py").read_text(encoding="utf-8")


# --- what is handed to Nuitka ---

def test_derleme_komutu_veri_ceviri_surum_bilgisi_ve_dislananlar():
    komut = derle.nuitka_komutu()
    metin = " ".join(komut)
    assert komut[:4] == [sys.executable, "-m", "nuitka", "--standalone"] and komut[-1] == str(KOK / "giris.py")
    assert "--onefile" not in metin and "--enable-plugin=pyside6" in komut and "--windows-console-mode=disable" in komut
    for veri in ("passcrop/diller", "passcrop/yardim", "passcrop/modeller", "passcrop/arayuz/gelkansoft_tema/simgeler",
                 "passcrop/cekirdek/olculer.json", "passcrop/arayuz/simge.svg", "PySide6/translations/qtbase_tr.qm",
                 "PySide6/translations/qtbase_en.qm"):
        assert f"={veri}" in metin, veri
    # every data file of the package is covered by the command (a new kind of data file must be added on purpose)
    klasorler = [Path(k.split("=")[1]) for k in komut if k.startswith("--include-data-dir=")]
    tek_tek = {Path(k.split("=")[1]) for k in komut if k.startswith("--include-data-files=")}
    for dosya in (p for p in (KOK / "passcrop").rglob("*") if p.is_file() and p.suffix not in (".py", ".pyc")):
        assert dosya in tek_tek or any(klasor in dosya.parents for klasor in klasorler), dosya.relative_to(KOK).as_posix()
    for alan in ("--company-name=Gelkansoft", "--product-name=PassCrop", f"--file-version={SURUM}", f"--product-version={SURUM}",
                 "--copyright=Copyright (C) Gelkansoft"):
        assert alan in komut, alan  # 8.1 [M]: no empty version field
    assert any(k.startswith("--file-description=PassCrop - ") for k in komut)
    assert "--noinclude-qt-plugins=tls" in komut and "--noinclude-dlls=*qt6pdf.dll" in komut and "--noinclude-dlls=*qjpeg.dll" in komut
    assert "--noinclude-dlls=cv2/opencv_videoio_ffmpeg*.dll" in komut
    assert "--nofollow-import-to=pytest,araclar,tests,deney,cryptography" in komut
    assert any("win32api" in k and k.startswith("--nofollow-import-to=") for k in komut)
    ortam = derle.nuitka_ortami()
    onbellek = str(KOK / "build" / "nk")
    assert ortam["NUITKA_CACHE_DIR"] == onbellek and ortam["ZIG_GLOBAL_CACHE_DIR"].startswith(onbellek) \
        and ortam["ZIG_LOCAL_CACHE_DIR"].startswith(onbellek), "8.2 [M]: urune ozel onbellek"


def test_giris_dosyasi_paket_adini_tasimaz_ve_pyinstaller_kalintisi_yok():
    assert derle.GIRIS.name == "giris.py" and derle.GIRIS.is_file() and not (KOK / "passcrop.py").exists() and not (KOK / "PassCrop.py").exists()
    for dosya in [*(KOK / "passcrop").rglob("*.py"), KOK / "giris.py", *(KOK / "araclar").glob("*.py")]:
        metin = dosya.read_text(encoding="utf-8")
        for kalinti in ("sys.frozen", "_MEIPASS", "PYINSTALLER", "getattr(sys, \"frozen\""):
            assert kalinti not in metin, f"{dosya.name}: {kalinti}"


# --- the package against the allow list ---

LISTE = """# trial list
PassCrop.exe
python312.dll
PySide6/
cv2/
passcrop/
[her dosya]
PySide6/QtCore.pyd
PySide6/qt-plugins/platforms/qwindows.dll
cv2/cv2.pyd
[sha256]
passcrop/modeller/model.tflite {ozet}
"""


def sahte_dist(kok: Path) -> tuple[Path, str]:
    dist = kok / "PassCrop.dist"
    for ad in ("PassCrop.exe", "python312.dll", "PySide6/QtCore.pyd", "PySide6/qt-plugins/platforms/qwindows.dll", "cv2/cv2.pyd",
               "passcrop/modeller/model.tflite", "passcrop/diller/tr.json", "passcrop/yardim/tr/baslarken.md"):
        (dist / ad).parent.mkdir(parents=True, exist_ok=True)
        (dist / ad).write_bytes(ad.encode())
    return dist, LISTE.format(ozet=hashlib.sha256(b"passcrop/modeller/model.tflite").hexdigest())


def test_paket_izin_listesiyle_ayniysa_sorun_yok(tmp_path):
    dist, liste = sahte_dist(tmp_path)
    assert derle.paket_sorunlari(dist, liste) == []
    assert derle.paket_sorunlari(dist, liste.upper()) == [], "buyuk-kucuk harf yok sayilir"


@pytest.mark.parametrize("ne, ekle, sil, beklenen", [
    ("ust duzeyde fazla", "numpy/core.pyd", None, "listede olmayan ust duzey giris: numpy/"),
    ("ust duzeyde fazla dosya", "win32api.pyd", None, "listede olmayan ust duzey giris: win32api.pyd"),
    ("ust duzeyde eksik", None, "python312.dll", "listede olup pakette olmayan ust duzey giris: python312.dll"),
    ("eklenti sizdi", "PySide6/qt-plugins/tls/qschannelbackend.dll", None, "listede olmayan dosya: pyside6/qt-plugins/tls/qschannelbackend.dll"),
    ("ucuncu taraf klasorunde fazla", "cv2/opencv_videoio_ffmpeg500_64.dll", None, "dislanmasi gereken dosya: cv2/opencv_videoio_ffmpeg500_64.dll"),
    ("gereken eklenti yok", None, "PySide6/qt-plugins/platforms/qwindows.dll", "listede olup pakette olmayan dosya: pyside6/qt-plugins/platforms/qwindows.dll"),
    ("model yok", None, "passcrop/modeller/model.tflite", "ozeti listede olan dosya pakette yok: passcrop/modeller/model.tflite"),
    ("kaynak kod sizdi", "passcrop/main.py", None, "program klasorunde beklenmeyen dosya: passcrop/main.py"),
    ("test sizdi", "passcrop/tests/veri.json", None, "program klasorunde beklenmeyen dosya: passcrop/tests/veri.json"),
    ("MSIX ayrilmis ad", "passcrop/AppxManifest.xml", None, "MSIX'in ayrilmis dosya adi: passcrop/appxmanifest.xml"),
])
def test_paket_listeden_farkliysa_adiyla_soylenir(tmp_path, ne, ekle, sil, beklenen):
    dist, liste = sahte_dist(tmp_path)
    if ekle:
        (dist / ekle).parent.mkdir(parents=True, exist_ok=True)
        (dist / ekle).write_bytes(b"x")
    if sil:
        (dist / sil).unlink()
    assert beklenen in derle.paket_sorunlari(dist, liste), ne


def test_degismis_model_ozetiyle_yakalanir_ve_bilinmeyen_bolum_reddedilir(tmp_path):
    dist, liste = sahte_dist(tmp_path)
    (dist / "passcrop/modeller/model.tflite").write_bytes(b"baska agirliklar")
    assert derle.paket_sorunlari(dist, liste) == ["ozeti listedekinden farkli: passcrop/modeller/model.tflite"]
    with pytest.raises(ValueError, match="bilinmeyen bolum"):
        derle.paket_sorunlari(dist, liste + "[baska]\nx\n")


def test_urunun_paket_listesi_okunur_ve_modellerin_ozeti_lisans_tablosuyla_ayni():
    from passcrop.sistem import algilama

    ust, dosyalar, ozetler = derle.liste_oku(derle.PAKET_LISTESI.read_text(encoding="utf-8"))
    assert "passcrop.exe" in ust and "passcrop/" in ust and "pyside6/" in ust and "cv2/" in ust and "numpy/" in ust
    assert not {ad for ad in ust if ad.startswith(("win32", "pywintypes", "pythoncom", "pytest", "cryptography", "_cffi", "nuitka"))}
    assert ozetler == {f"passcrop/modeller/{ad.lower()}": ozet for ad, ozet in algilama.MODEL_OZETLERI.items()}
    eklentiler = sorted(d.removeprefix("pyside6/qt-plugins/") for d in dosyalar if d.startswith("pyside6/qt-plugins/"))
    assert eklentiler == ["iconengines/qsvgicon.dll", "imageformats/qsvg.dll", "platforms/qwindows.dll", "styles/qmodernwindowsstyle.dll"]
    assert not [d for d in dosyalar if "ffmpeg" in d or "qt6pdf" in d or "/tls/" in d]
    assert {d.split("/")[0] + "/" for d in dosyalar} <= ust, "dosya dosya listelenen her klasor ust duzeyde de var"


# --- the static network scan ---

def test_ag_taramasi_bilinen_ucu_ve_yeni_terimi_yakalar_bilineni_gecer(tmp_path):
    dist = tmp_path / "dist"
    (dist / "cv2").mkdir(parents=True)
    (dist / "temiz.dll").write_bytes(b"\x00\x01 hello world, see https://www.qt.io/licensing and https://gelkansoft.com/passcrop/ \x00")
    (dist / "_ssl.pyd").write_bytes(b"\x00TLS_RSA_WITH_ARIA_128_GCM_SHA256\x00")
    sonuc = ag_taramasi.tara(dist)
    assert ag_taramasi.temiz(sonuc) and sonuc["dosya"] == 2 and sonuc["bilinen"] == {"_ssl.pyd: aria": 1}
    assert sonuc["alan_adlari"] == {"gelkansoft.com": 1, "www.qt.io": 1}

    # a term nobody has looked at stops the build by itself, without any known endpoint in the package
    (dist / "yeni.dll").write_bytes(b"\x00\x00send_telemetry_event(payload)\x00")
    yalniz_terim = ag_taramasi.tara(dist)
    assert yalniz_terim["uclar"] == {} and set(yalniz_terim["yeni"]) == {"yeni.dll"} and not ag_taramasi.temiz(yalniz_terim)
    assert ag_taramasi.main([str(dist)]) == 1

    (dist / "cv2" / "gozcu.pyd").write_bytes(b"\x00POST https://play.googleapis.com/log/batch\x00clearcut_client\x00")
    (dist / "_ssl.pyd").write_bytes(b"\x00TLS_RSA_WITH_ARIA_128_GCM_SHA256\x00 sentry_dsn=abc \x00")
    (dist / "vcruntime140.dll").write_bytes(b"\x00__telemetry_main_invoke_trigger\x00__telemetry_main_return_trigger\x00upload_telemetry_now\x00")
    sonuc = ag_taramasi.tara(dist)
    assert not ag_taramasi.temiz(sonuc)
    assert sonuc["uclar"] == {"cv2/gozcu.pyd": ["https://play.googleapis.com/log/batch"]}
    assert set(sonuc["yeni"]) == {"cv2/gozcu.pyd", "yeni.dll", "_ssl.pyd", "vcruntime140.dll"}
    assert sonuc["yeni"]["yeni.dll"] == {"telemetry": ["send_telemetry_event(payload)"]}
    assert set(sonuc["yeni"]["_ssl.pyd"]) == {"sentry"}, "bilinen eslesme baska bir terimi ortmez"
    assert sonuc["yeni"]["vcruntime140.dll"]["telemetry"][0] == "(bilinen 2, bulunan 3)", \
        "bilinen bir dosyada bir eslesme fazlasi yeni bulgudur"
    assert sonuc["bilinen"] == {"_ssl.pyd: aria": 1}
    assert ag_taramasi.main([str(dist)]) == 1 and ag_taramasi.main([str(tmp_path / "bos")]) == 0


def test_ag_taramasinda_her_bilinen_eslesmenin_gerekcesi_var():
    assert all(isinstance(adet, int) and adet > 0 and isinstance(gerekce, str) and len(gerekce) > 15
               for adet, gerekce in ag_taramasi.BILINEN.values())
    assert all(terim in ag_taramasi.TERIMLER and ad == ad.lower() for ad, terim in ag_taramasi.BILINEN)
    assert not [1 for ad, _terim in ag_taramasi.BILINEN if "*" in ad], "joker yok: her dosya adiyla"


# --- reading the crash log ---

def test_olumcul_kayit_siniflamasi():
    metin = ("Windows fatal exception: code 0x80010108\n\nThread 0x00001a2c (most recent call first):\n"
             "Windows fatal exception: access violation\n"
             "Fatal Python error: Segmentation fault\n"
             "Windows fatal exception: code 0xc0000374\n")
    assert derle.olumcul_kayitlar(metin) == ["Windows fatal exception: access violation", "Fatal Python error: Segmentation fault",
                                             "Windows fatal exception: code 0xc0000374"]
    assert derle.olumcul_kayitlar("Windows fatal exception: code 0x8001010d\n") == [], "hata bitli islenmis istisna not, olumcul degil"
    assert derle.olumcul_kayitlar("") == []
