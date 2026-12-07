import compileall
import re
import tomllib
from pathlib import Path

KOK = Path(__file__).parent.parent
PAKET = KOK / "passcrop"


def test_compileall():
    assert compileall.compile_dir(str(PAKET), quiet=2, force=True), "compileall basarisiz"


def test_surum_tanimli():
    from passcrop import AD, SURUM

    assert AD == "PassCrop"
    assert re.fullmatch(r"\d+\.\d+\.\d+", SURUM), f"surum bicimi hatali: {SURUM}"


def test_surum_tek_kaynak():
    proje = tomllib.loads((KOK / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in proje["project"], "surum pyproject'e yazilmaz"
    assert proje["project"]["dynamic"] == ["version"]
    assert proje["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "passcrop.SURUM"}
    baska = [p.name for p in PAKET.rglob("*.py")
             if "gelkansoft_tema" not in p.parts and p.name != "__init__.py"
             and re.search(r"^SURUM\s*=", p.read_text(encoding="utf-8"), re.M)]
    assert not baska, f"SURUM baska dosyada da tanimli: {baska}"


def test_yollar_tanimli():
    from passcrop.yollar import ayarlar_dosyasi, cokme_dosyasi, gunluk_dizini, lisans_dosyasi, veri_dizini

    assert veri_dizini.name == "PassCrop"
    assert gunluk_dizini == veri_dizini / "log"
    assert cokme_dosyasi == veri_dizini / "cokme.log"
    assert lisans_dosyasi == veri_dizini / "lisans.json"
    assert ayarlar_dosyasi == veri_dizini / "ayarlar.json"


def test_ceviri_yuklenebilir():
    from passcrop.ceviri import D, etkin_dil, yukle

    yukle("tr")
    assert etkin_dil() == "tr" and D("uygulama.ad") == "PassCrop"
    assert D("hakkinda.surum", surum="1.2.3") == "Sürüm 1.2.3"
    yukle("en")
    assert D("hakkinda.surum", surum="1.2.3") == "Version 1.2.3"
    yukle("xx")
    assert etkin_dil() == "en", "bilinmeyen dil Ingilizceye duser"


def test_hakkinda_url_sabitleri():
    from passcrop.baglantilar import destek_postasi, gizlilik_url, lisanslar_url, sss_url
    from passcrop.ceviri import yukle

    yukle("tr")
    assert gizlilik_url() == "https://gelkansoft.com/tr/passcrop/gizlilik.html"
    assert lisanslar_url() == "https://gelkansoft.com/tr/passcrop/lisanslar.html"
    assert sss_url() == "https://gelkansoft.com/tr/passcrop/#sss"
    yukle("en")
    assert gizlilik_url() == "https://gelkansoft.com/passcrop/privacy.html"
    assert lisanslar_url() == "https://gelkansoft.com/passcrop/licenses.html"
    assert sss_url() == "https://gelkansoft.com/passcrop/#sss"
    assert destek_postasi() == "mailto:support@gelkansoft.com?subject=PassCrop"


def test_giris_dosyasi_paket_adiyla_ayni_degil():
    # Windows file names are case-insensitive: a PassCrop.py next to passcrop/ shadows the package
    assert not [p.name for p in KOK.glob("*.py") if p.stem.lower() == "passcrop"]


def test_ayarlar_bozuk_dosyada_varsayilana_doner(tmp_path, monkeypatch):
    from passcrop import ayarlar

    dosya = tmp_path / "ayarlar.json"
    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", dosya)
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    dosya.write_text("{bozuk", encoding="utf-8")
    ayarlar.yukle()
    assert ayarlar.al("dil") == "sistem" and ayarlar.al("tema") == "sistem"
    dosya.write_text('["liste", "sozluk degil"]', encoding="utf-8")
    ayarlar.yukle()
    assert ayarlar.al("tema") == "sistem"
    ayarlar.ata("tema", "koyu")
    ayarlar.kaydet()
    ayarlar.yukle()
    assert ayarlar.al("tema") == "koyu"
