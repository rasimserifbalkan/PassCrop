"""The self-test of the compiled program (`--oz-denetim`, passcrop/oz_denetim.py), run here from source: every step
passes on a healthy program, and a broken step is caught, named, and turns the exit code to 1."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from passcrop import oz_denetim, ozellikler
from passcrop.arayuz import toplu
from passcrop.sistem import algilama, derleme, goruntu, lisans_deposu, makine
from tests.test_katman3 import derlenmis, saat  # noqa: F401 - fixtures
from tests.test_lisans import V, anahtar, belge, dosya_yaz, ortam  # noqa: F401 - ortam is a fixture

KOK = Path(__file__).parent.parent
VERI = Path(__file__).parent / "veri"
GIRISLER = {"sayfa_ciz", "pdf_yaz", "yeni_dosyaya_yaz", "hazirla", "oturum_kur", "sablon_sec"}
ADIMLAR = ["paket", "model", "ucretsiz", "pro_girisleri", "lisans_penceresi"]


def sonuc(klasor: Path) -> dict:
    return json.loads((klasor / "oz_denetim.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def makine_kimligi(monkeypatch):
    """The machine id of the person running the tests is not read: the vectors' stands in."""
    monkeypatch.setattr(makine, "guid", lambda: V["makine"]["guid"])


def test_kaynaktan_her_adim_gecer_pro_acikken_alti_giris_calisir(tmp_path):
    # from source the licence state is "developer": Pro is on, so the six entry points must do their job
    (tmp_path / "yuz.jpg").write_bytes((VERI / "sentetik_1.jpg").read_bytes())
    (tmp_path / "vektorler.json").write_bytes((VERI / "vektorler.json").read_bytes())
    onceki = ozellikler._pro_sorgula
    assert oz_denetim.calistir(tmp_path) == 0
    s = sonuc(tmp_path)
    assert s["tamam"] and not s["derlenmis"] and s["lisans"] == "gelistirici" and "katman3" not in s
    assert [ad for ad in (*ADIMLAR, "kanit_suresi") if s[ad]["tamam"]] == [*ADIMLAR, "kanit_suresi"]
    assert s["paket_eksik"] == [] and s["olcu_sayisi"] >= 9
    assert s["lisans_penceresi_ayrinti"] == {"hazir": True, "dugme_etkindi": True, "ileti_geldi": True, "istek_sayisi": 0,
                                            "durum_ayni": True, "dosya_yazildi": False, "kaldir_pasif": True}
    assert s["yuz_sayisi"] == 1 and s["bos_goruntude_yuz"] is False
    assert s["tek"] == [413, 531] and s["dpi"] == [300, 300] and s["sayfa"] == [1181, 1772]
    assert set(s["pro_reddedilen"]) == GIRISLER and not any(s["pro_reddedilen"].values())
    assert (tmp_path / "pro" / "sayfa.pdf").is_file() and (tmp_path / "pro" / "toplu.jpg").is_file()
    assert len(s["kanit_ms_seri_ortancalari"]) == 3 and s["kanit_ms"] > 0
    assert ozellikler._pro_sorgula is onceki, "denetim Pro sorusunu buldugu gibi birakir"


def test_lisanssizken_alti_giris_calisir_ucretsizler_calisir(tmp_path, ortam):  # noqa: F811
    # "like a release" and no licence file: all features are open in the MIT release
    assert oz_denetim.calistir(tmp_path) == 0
    s = sonuc(tmp_path)
    assert s["lisans"] == "ucretsiz" and s["tamam"] and s["ucretsiz"]["tamam"]
    assert set(s["pro_reddedilen"]) == GIRISLER and not any(s["pro_reddedilen"].values())
    assert (tmp_path / "pro" / "sayfa.pdf").is_file() and (tmp_path / "pro" / "toplu.jpg").is_file()
    assert (tmp_path / "tek.jpg").is_file() and (tmp_path / "sayfa.jpg").is_file()
    assert "yuz_sayisi" not in s and "kanit_suresi" not in s, "klasorde yoksa bu iki ek adim calismaz"


def test_derlenmis_gibi_katman3_karar_yamaliyken_de_altisini_reddeder(tmp_path, derlenmis, monkeypatch):  # noqa: F811
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(lisans_deposu, "butunluk_tamam", lambda: True)
    assert oz_denetim.calistir(tmp_path) == 1
    s = sonuc(tmp_path)
    assert s["derlenmis"] and s["lisans"] == "ucretsiz" and s["katman3"]["tamam"] and s["katman3_moduller_derlenmis"]
    assert set(s["katman3_reddedilen"]) == GIRISLER and all(s["katman3_reddedilen"].values())
    assert list((tmp_path / "katman3").iterdir()) == []
    assert ozellikler.acik_mi.__module__ == "passcrop.ozellikler", "yamali karar geri konur"

    # with a valid certificate the same check lets all six through (the decision is patched to yes, the proof agrees)
    ikinci = tmp_path / "lisansli"
    dosya_yaz(lisans_deposu.LisansDeposu(), anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    assert oz_denetim.calistir(ikinci) == 0
    s = sonuc(ikinci)
    assert s["lisans"] == "pro" and not any(s["katman3_reddedilen"].values()) and not any(s["pro_reddedilen"].values())


def test_derlenmis_gibi_ikinci_kanit_calismiyorsa_katman3_yakalar(tmp_path, derlenmis, monkeypatch):  # noqa: F811
    # one entry point lost its second proof (here: its module no longer believes it is compiled)
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    monkeypatch.setattr(lisans_deposu, "butunluk_tamam", lambda: True)
    monkeypatch.delitem(vars(toplu), "__compiled__")
    assert oz_denetim.calistir(tmp_path) == 1
    s = sonuc(tmp_path)
    assert not s["tamam"] and not s["katman3"]["tamam"] and not s["katman3_moduller_derlenmis"]
    assert s["katman3_reddedilen"]["hazirla"] is False and s["katman3_reddedilen"]["pdf_yaz"] is True


@pytest.mark.parametrize("bozulan, adim", [
    ("dil", "paket"), ("model_ozeti", "paket"), ("model_dosyasi", "model"), ("yuz_bulunamadi", "model"), ("motor", "ucretsiz"),
    ("tek_boyutu", "ucretsiz"), ("sayfa_boyutu", "ucretsiz"), ("pro", "pro_girisleri"), ("pro_acikken_red", "pro_girisleri"),
    ("dugme_baglantisi", "lisans_penceresi"), ("gecersiz_anahtar_aga_gider", "lisans_penceresi")])
def test_bozuk_adim_adiyla_yakalanir_cikis_kodu_1(tmp_path, monkeypatch, bozulan, adim):
    if bozulan == "dugme_baglantisi":
        # the button no longer reaches the watcher: the click is lost and the window never answers
        from passcrop.arayuz import lisans_penceresi

        monkeypatch.setattr(oz_denetim, "_PENCERE_BEKLEME", 1.0)
        monkeypatch.setattr(lisans_penceresi.LisansPenceresi, "_etkinlestir", lambda self: None)
    elif bozulan == "gecersiz_anahtar_aga_gider":
        # a key that is not this product's is no longer turned away offline: a request would leave
        from passcrop.lisans_istemcisi import lisans

        monkeypatch.setattr(oz_denetim, "_PENCERE_BEKLEME", 3.0)
        monkeypatch.setattr(lisans, "anahtar_coz", lambda *a, **k: {"lisans_no": 1, "koltuk": 3, "hat": 1})
    elif bozulan in ("tek_boyutu", "sayfa_boyutu"):
        # a file that decodes but has lost a row of pixels: only the size check of that file can notice
        asil_yaz, hedef_adi = goruntu.jpg_yaz, {"tek_boyutu": "tek.jpg", "sayfa_boyutu": "sayfa.jpg"}[bozulan]
        monkeypatch.setattr(goruntu, "jpg_yaz", lambda bgr, hedef, dpi, ozgun=None: asil_yaz(
            bgr[1:] if Path(hedef).name == hedef_adi else bgr, hedef, dpi, ozgun))
    elif bozulan == "pro_acikken_red":
        # from source Pro is on: an entry point that refuses although the licence opens it is broken too
        monkeypatch.setattr(ozellikler, "acik_mi", lambda o: o is not ozellikler.Ozellik.OZEL_OLCU)
    elif bozulan == "yuz_bulunamadi":
        # the build hands over a picture with a face; a detector that loads but finds nothing in it is broken
        import cv2
        import numpy as np

        (tmp_path / "yuz.jpg").write_bytes(cv2.imencode(".jpg", np.full((800, 600, 3), 128, np.uint8))[1].tobytes())
    elif bozulan == "dil":
        monkeypatch.setattr(oz_denetim, "__file__", str(tmp_path / "yok" / "oz_denetim.py"))  # the package data is not there
    elif bozulan == "model_ozeti":
        monkeypatch.setitem(algilama.MODEL_OZETLERI, algilama.NOKTA, "0" * 64)
    elif bozulan == "model_dosyasi":
        monkeypatch.setattr(algilama, "NOKTA", "yok.tflite")
    elif bozulan == "motor":
        monkeypatch.setattr(goruntu, "jpg_kodla", lambda _bgr, _dpi: b"jpeg degil")
    else:
        # Pro is off, yet the question lets the user's own sizes through: two of the six entry points do the job
        monkeypatch.setenv("PASSCROP_YAYIN_GIBI", "1")
        monkeypatch.setattr(ozellikler, "pro_mu", lambda: False)
        monkeypatch.setattr(ozellikler, "acik_mi", lambda o: o is ozellikler.Ozellik.OZEL_OLCU or ozellikler.pro_mu())
    assert oz_denetim.calistir(tmp_path) == 1
    s = sonuc(tmp_path)
    assert not s["tamam"] and not s[adim]["tamam"], s
    if bozulan == "model_ozeti":
        assert s["paket_eksik"] == [f"model:{algilama.NOKTA}"]


def test_komut_satirindan_cikis_kodlari_pencere_acilmaz(tmp_path):
    # through the real entry point, in its own process, with its own empty data folder: no window, no lock file.
    # Run as plain source (state "developer"): that way the process neither reads the machine id nor writes the
    # clock value to the registry of the person running the tests; the unlicensed case is tested in-process above.
    ortam_ = {ad: deger for ad, deger in os.environ.items() if not ad.startswith("PASSCROP_")} | {"LOCALAPPDATA": str(tmp_path / "veri")}
    (tmp_path / "veri").mkdir()
    for ekler, beklenen in ((["--oz-denetim"], 2), (["--oz-denetim", str(tmp_path / "cikti")], 0)):
        tamam = subprocess.run([sys.executable, "-m", "passcrop.main", *ekler], cwd=KOK, env=ortam_, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=180)
        assert tamam.returncode == beklenen, tamam.stderr.decode(errors="replace")[-400:]
    s = sonuc(tmp_path / "cikti")
    assert s["tamam"] and s["lisans"] == "gelistirici" and not any(s["pro_reddedilen"].values())
    gunluk = "\n".join(p.read_text(encoding="utf-8") for p in (tmp_path / "veri").rglob("passcrop.log"))
    assert "oz denetim tamam=True lisans=gelistirici" in gunluk and gunluk.count("cikis sebep=oz_denetim") == 2
    assert "hazir surum=" not in gunluk and not list((tmp_path / "veri").rglob("calisiyor.lock")), "pencere ve tek ornek kilidi yok"
    assert str(tmp_path) not in gunluk, "gunlukte klasor yolu yok"
