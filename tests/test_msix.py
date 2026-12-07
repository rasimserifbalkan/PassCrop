"""The Store package tool (araclar/msix.py): what it packs, under which identity it registers, and when it stops.
Packing, the local registration and WACK themselves run on the build machine (tasks/todo.md, Faz 5 step 13)."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

KOK = Path(__file__).parent.parent
sys.path.insert(0, str(KOK / "araclar"))

import msix  # noqa: E402

AD_ALANLARI = {"m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
               "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
               "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"}


def temiz_ozet(**degisen) -> dict:
    return {"surum": msix.SURUM, "deneme": False, "exe_sha256": "a" * 64, "kurcalama": "reddedildi",
            "duman": {"imzali": {"lisans": "ucretsiz"}}, **degisen}


def sorunlar(ozet=None, exe_ozeti="a" * 64, exe_surumu=None, imza_var=True, imza_gecerli=True, deneme=False) -> list[str]:
    return msix.girdi_sorunlari(temiz_ozet() if ozet is None else ozet, exe_ozeti, exe_surumu or msix.paket_surumu(), imza_var,
                                imza_gecerli, deneme)


def test_yalniz_derleme_hattindan_gecen_program_klasoru_paketlenir():
    assert sorunlar() == []
    assert sorunlar(exe_ozeti="b" * 64) != [], "exe ozetteki derlemenin exe'si degil"
    assert sorunlar(exe_surumu="0.0.1.0") != [] and sorunlar(ozet=temiz_ozet(surum="0.0.1")) != []
    assert sorunlar(ozet=temiz_ozet(kurcalama=None)) != [], "kurcalama testi gecmemis"
    assert sorunlar(ozet=temiz_ozet(duman={"imzasiz": {"lisans": "butunluk_bozuk"}})) != [], "imzali duman testi yok"
    assert sorunlar(ozet=temiz_ozet(duman={"imzali": {"lisans": "gelistirici"}})) != []
    assert sorunlar(imza_var=False) != []
    assert sorunlar(imza_gecerli=False) != [], "yayin paketi kaynagin anahtarlariyla dogrulanmali"


def test_deneme_derlemesi_yalniz_deneme_diye_paketlenir():
    deneme = temiz_ozet(deneme=True)
    assert sorunlar(ozet=deneme) != [], "deneme derlemesi Store paketi diye cikmaz"
    assert sorunlar(ozet=deneme, deneme=True, imza_gecerli=False) == [], "deneme anahtari atilir: kaniti derleme ozetidir"
    assert sorunlar(deneme=True) != [], "yayin derlemesi --deneme ile paketlenmez"
    assert sorunlar(ozet=deneme, deneme=True, imza_var=False) != []


def test_bildirim_kalici_kimligi_ve_yalniz_gereken_yetenekleri_tasir():
    from passcrop.lisans_istemcisi import urun_ayari

    kok = ET.fromstring(msix.bildirim())
    kimlik = kok.find("m:Identity", AD_ALANLARI)
    assert kimlik.attrib == {"Name": "GelkanSoft.PassCrop", "Publisher": "CN=CD6574DC-1CF2-482E-84CF-C82CF6F207C2",
                             "Version": msix.SURUM + ".0", "ProcessorArchitecture": "x64"}
    proje = (KOK / "proje.md").read_text(encoding="utf-8")
    assert kimlik.get("Name") in proje and kimlik.get("Publisher") in proje, "[M] kimlik proje.md'deki tabloyla ayni"
    yetenekler = [e.get("Name") for e in kok.find("m:Capabilities", AD_ALANLARI)]
    assert sorted(yetenekler) == ["internetClient", "runFullTrust"]
    uygulamalar = kok.findall("m:Applications/m:Application", AD_ALANLARI)
    assert [(u.get("Id"), u.get("Executable")) for u in uygulamalar] == [("PassCrop", "PassCrop.exe")]
    uzantilar = uygulamalar[0].findall("m:Extensions/*", AD_ALANLARI)
    assert [u.get("Category") for u in uzantilar] == ["windows.protocol"], "dosya turu iliskisi, baslangic gorevi, takma ad yok"
    assert uzantilar[0].find("uap:Protocol", AD_ALANLARI).get("Name") == "gelkansoft-" + urun_ayari.SITE_KODU
    diller = sorted(e.get("Language")[:2] for e in kok.find("m:Resources", AD_ALANLARI))
    assert diller == sorted(p.stem for p in (KOK / "passcrop" / "diller").glob("*.json"))


def test_bildirim_metni_yasak_iddia_tasimaz():
    # [M] the product's claim is cropping to size and print layout: no acceptance, no recognition, no "signed"
    metin = msix.bildirim().lower()
    for yasak in ("guarantee", "approved", "accepted", "biometric", "recognition", "verification", "signed", "automatic head"):
        assert yasak not in metin.split("-->", 1)[1], yasak


def test_yerel_kayit_test_kimligiyle_yapilir_magaza_kimligiyle_degil(tmp_path, monkeypatch):
    yerel, magaza = msix.bildirim(msix.YEREL_ADI), msix.bildirim()
    assert '<Identity Name="GelkanSoft.PassCrop.Yerel"' in yerel and '<Identity Name="GelkanSoft.PassCrop"' not in yerel
    farkli = [(a, b) for a, b in zip(magaza.splitlines(), yerel.splitlines()) if a != b]
    assert len(farkli) == 1 and "Identity" in farkli[0][0], "yalniz kimlik satiri degisir"

    komutlar, kayit_anindaki = [], []

    def sahte_powershell(komut, zaman_asimi=300):
        komutlar.append(komut)
        kayit_anindaki.append((tmp_path / "AppxManifest.xml").read_text(encoding="utf-8"))
        return type("S", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(msix, "DUZEN", tmp_path)
    monkeypatch.setattr(msix, "powershell", sahte_powershell)
    monkeypatch.setattr(msix, "gelistirici_modu", lambda: False)
    with pytest.raises(SystemExit):
        msix.kaydet()
    assert komutlar == [] and not (tmp_path / "AppxManifest.xml").exists(), "Gelistirici Modu kapaliyken hicbir sey yapilmaz"
    monkeypatch.setattr(msix, "gelistirici_modu", lambda: True)
    msix.kaydet()
    assert len(komutlar) == 1 and komutlar[0].startswith("Add-AppxPackage -Register ")
    assert '<Identity Name="GelkanSoft.PassCrop.Yerel"' in kayit_anindaki[0]
    msix.kaldir()
    assert "'GelkanSoft.PassCrop.Yerel'" in komutlar[1] and "Remove-AppxPackage" in komutlar[1]
    assert '<Identity Name="GelkanSoft.PassCrop"' in (tmp_path / "AppxManifest.xml").read_text(encoding="utf-8"), \
        "kaldirmadan sonra duzen yine Store paketinin bildirimi"


@pytest.mark.parametrize("engel", ["kayitli_paket", "kurulu_site_surumu"])
def test_yerel_denetim_kayitli_paket_ya_da_kurulu_kopya_varsa_hicbir_sey_degistirmeden_durur(engel, monkeypatch):
    def dokunma(*a, **k):
        raise AssertionError("engel varken bir sey calistirildi ya da degistirildi")

    monkeypatch.setattr(msix, "kayitli_paketler", lambda: ["GelkanSoft.PassCrop_0.1.0.0_x64__795sycc9y81sr"] if engel == "kayitli_paket" else [])
    monkeypatch.setattr(msix, "_protokol", lambda alt="": engel == "kurulu_site_surumu" and alt.endswith("command"))
    for ad in ("kaydet", "kaldir", "_veriyi_kenara_al", "_veriyi_geri_koy", "_kayit_disari", "_pencereleri_kapat", "powershell"):
        monkeypatch.setattr(msix, ad, dokunma)
    monkeypatch.setattr(msix.subprocess, "run", dokunma)
    with pytest.raises(SystemExit) as cikis:
        msix.denetim()
    assert "hicbir sey degismedi" in str(cikis.value)


def test_paket_duzeni_program_klasoru_arti_bildirim_ve_uc_logodur():
    program = {"PassCrop.exe": "1", "cv2/cv2.pyd": "2"}
    ekler = {"AppxManifest.xml": "m", **{f"Assets/{ad}": "v" for ad in msix.VARLIKLAR}}
    assert msix.duzen_sorunlari({**program, **ekler}, program) == []
    assert msix.duzen_sorunlari({**program, **ekler, "fazla.dll": "x"}, program) == ["duzende fazla dosya: fazla.dll"]
    assert msix.duzen_sorunlari({"PassCrop.exe": "1", **ekler}, program) == ["duzende eksik dosya: cv2/cv2.pyd"]
    assert msix.duzen_sorunlari({**program, "AppxManifest.xml": "m"}, program) != [], "logo eksik"
    assert msix.duzen_sorunlari({**program, **ekler, "PassCrop.exe": "9"}, program) == ["duzende degismis dosya: PassCrop.exe"]


def test_msix_araci_yonetici_istemez_ve_gelistirici_modunu_acmaz():
    kaynak = (KOK / "araclar" / "msix.py").read_text(encoding="utf-8")
    assert "runas" not in kaynak.lower() and "Start-Process" not in kaynak and "-Verb" not in kaynak
    assert "SetValue" not in kaynak and "reg add" not in kaynak.lower(), "kayit defterine yazmaz (yalniz bos protokol kalintisini siler)"
    assert kaynak.count("Add-AppxPackage -Register") == 1 and "AllowUnsigned" not in kaynak


def _main_kos(bayrak, monkeypatch):
    paketlenen = []
    monkeypatch.setattr(msix, "girdiyi_dogrula", lambda deneme: None)
    monkeypatch.setattr(msix, "duzen_kur", lambda: None)
    monkeypatch.setattr(msix, "paketle", lambda deneme, ad=msix.PAKET_ADI: paketlenen.append(ad) or Path("x"))
    monkeypatch.setattr(msix, "denetim", lambda: None)
    monkeypatch.setattr(msix, "wack", lambda yol: None)
    monkeypatch.setattr(sys, "argv", ["msix.py", *bayrak])
    msix.main()
    return paketlenen


@pytest.mark.parametrize("bayrak", ["--denetim", "--yalniz-wack", "--wack"])
def test_denetim_ve_wack_store_paketine_dokunmaz(bayrak, monkeypatch):
    assert msix.PAKET_ADI not in _main_kos([bayrak], monkeypatch)


def test_duz_kosu_store_paketini_uretir(monkeypatch):
    assert _main_kos([], monkeypatch) == [msix.PAKET_ADI]


def test_var_olan_store_paketinin_uzerine_yazilmaz_ozeti_degismez(tmp_path, monkeypatch):
    paket = tmp_path / f"{msix.AD}-{msix.SURUM}.msix"
    paket.write_bytes(b"dondurulmus paket")
    once = paket.read_bytes()
    monkeypatch.setattr(msix, "CIKTI", tmp_path)
    monkeypatch.setattr(msix.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("makeappx calisti")))
    with pytest.raises(SystemExit) as cikis:
        msix.paketle(False)
    assert "uzerine yazilmaz" in str(cikis.value)
    assert paket.read_bytes() == once
