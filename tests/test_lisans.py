"""The licence store (sistem/lisans_deposu.py): the shared client's decision through file + registry, the table of
etkinlestirme-protokolu.md 5 (server answers), the clock rules, a damaged file, the atomic write, the "like a
release" switch.

The shared test vectors (tests/veri/vektorler.json, an unchanged copy of gelkansoft.com koruma/istemci/testler)
carry keys and certificates signed with TEST keys everybody knows; the tests turn urun_ayari into the vectors'
product ("deneme"). The real registry and licence file are never touched (conftest.lisans_yalitimi).
"""
import hashlib
import json
import types
from pathlib import Path

import pytest

from passcrop.lisans_istemcisi import urun_ayari
from passcrop.lisans_istemcisi.etkinlestirme import REDDEDEN, Cevap
from passcrop.lisans_istemcisi.lisans import Durum, LisansDosyasi
from passcrop.sistem import derleme, lisans_deposu, makine
from passcrop.sistem.lisans_deposu import LisansDeposu, cevabi_uygula

KOK = Path(__file__).parent.parent
V = json.loads((Path(__file__).parent / "veri" / "vektorler.json").read_text(encoding="utf-8"))
T0 = V["T0"]
GUN = 86400
ORTAK = Path(r"C:\pp\gelkansoft.com\koruma\istemci")


def anahtar(ad: str) -> str:
    return V["anahtarlar"][ad]["anahtar"]


def belge(ad: str) -> str:
    return V["belgeler"][ad]["belge"] if ad else ""


def dosya_yaz(depo: LisansDeposu, **alanlar) -> None:
    depo.yol.parent.mkdir(parents=True, exist_ok=True)
    depo.yol.write_text(LisansDosyasi(**alanlar).metin(), encoding="utf-8")


@pytest.fixture
def ortam(monkeypatch, lisans_yalitimi):
    """Run from source "like a release" (PASSCROP_YAYIN_GIBI=1: compiled + intact), product = the vectors'."""
    for ad, deger in V["urun_ayari"].items():
        monkeypatch.setattr(urun_ayari, ad, deger)
    monkeypatch.setattr(urun_ayari, "URUN", bytes.fromhex(V["acik_anahtarlar"]["urun"]))
    monkeypatch.setattr(urun_ayari, "ETKINLESTIRME",
                        {int(k): bytes.fromhex(x) for k, x in V["acik_anahtarlar"]["etkinlestirme"].items()})
    monkeypatch.setattr(makine, "guid", lambda: V["makine"]["guid"])
    monkeypatch.setenv("PASSCROP_YAYIN_GIBI", "1")
    # the vectors' certificate ends at T0 + 60 days: the store's clock is T0 + 1 day, so no test depends on the calendar
    monkeypatch.setattr(lisans_deposu, "time", types.SimpleNamespace(time=lambda: T0 + GUN))
    return lisans_yalitimi  # the clock dictionary: the HKCU copy


def test_ortak_dosyalar_asil_kopyayla_bayt_bayt_ayni():
    # L1. The four shared files are never patched here; the vectors are an unchanged copy too.
    if not ORTAK.is_dir():
        pytest.skip("asil kopya bu makinede yok: karsilastirma yapilamadi")
    for ad in ("__init__.py", "ed25519.py", "lisans.py", "etkinlestirme.py"):
        asil, kopya = ORTAK / "lisans_istemcisi" / ad, KOK / "passcrop" / "lisans_istemcisi" / ad
        assert hashlib.sha256(kopya.read_bytes()).digest() == hashlib.sha256(asil.read_bytes()).digest(), ad
    assert (Path(__file__).parent / "veri" / "vektorler.json").read_bytes() == (ORTAK / "testler" / "vektorler.json").read_bytes()


def test_urun_ayari_kimlikleri_degismez():
    assert (urun_ayari.SITE_KODU, urun_ayari.URUN_KODU, urun_ayari.ON_EK, urun_ayari.KABUL_EDILEN_HAT) == ("passcrop", 11, "PC", 1)
    assert urun_ayari.LISANS_DOSYASI.name == "lisans.json" and urun_ayari.LISANS_DOSYASI.parent.name == "PassCrop"
    assert list(urun_ayari.DERLEME) == [1] and len(urun_ayari.DERLEME[1]) == 32
    assert urun_ayari.URUN is None or len(urun_ayari.URUN) == 32, "ozel yari buraya girmez: 32 baytlik acik anahtar ya da bos"


@pytest.mark.parametrize("d", V["durumlar"], ids=[d["ad"] for d in V["durumlar"]])
def test_ortak_durum_vektorleri_depo_uzerinden(ortam, monkeypatch, d):
    # the vectors' 17 states written to the file and read back through the store: the product's store and its
    # switches give the decision the shared client gives
    if not d["derlenmis"]:
        monkeypatch.delenv("PASSCROP_YAYIN_GIBI")
    if not d["butunluk"]:
        monkeypatch.setattr(lisans_deposu, "butunluk_tamam", lambda: False)
    if d["anahtarlar_bos"]:
        monkeypatch.setattr(urun_ayari, "URUN", None)
        monkeypatch.setattr(urun_ayari, "ETKINLESTIRME", {})
    if not d["makine"]:
        def okunamaz():
            raise makine.MakineHatasi("MachineGuid okunamadi tur=FileNotFoundError")
        monkeypatch.setattr(makine, "guid", okunamaz)
    depo = LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar(d["anahtar"]), belge=belge(d["belge"]), son_zaman=d["son_zaman"], red=d["red"])
    sonuc = depo.durum(simdi=d["simdi"])
    assert (sonuc.durum.value, sonuc.yenile) == (d["beklenen"], d["yenile"])


def test_yayin_gibi_anahtari_yalniz_kaynakta_ve_pro_acamaz(ortam, monkeypatch):
    # PASSCROP_YAYIN_GIBI makes the source obey the licence; in the compiled program an unsigned exe fails the
    # integrity check, Pro is off and the switch cannot turn it on. Without the switch the source is GELISTIRICI.
    depo = LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    assert depo.durum(simdi=T0 + GUN).durum is Durum.PRO
    monkeypatch.delenv("PASSCROP_YAYIN_GIBI")
    assert depo.durum(simdi=T0 + GUN).durum is Durum.GELISTIRICI
    monkeypatch.setattr(derleme, "derlenmis", lambda: True)
    for deger in ("1", "0"):
        monkeypatch.setenv("PASSCROP_YAYIN_GIBI", deger)
        assert depo.durum(simdi=T0 + GUN).durum is Durum.BUTUNLUK_BOZUK
    dosya_yaz(depo)  # no key at all
    monkeypatch.setenv("PASSCROP_YAYIN_GIBI", "1")
    monkeypatch.setattr(lisans_deposu, "butunluk_tamam", lambda: True)
    assert depo.durum(simdi=T0 + GUN).durum is Durum.UCRETSIZ, "anahtar olmadan hicbir ortam degiskeni Pro acmaz"


def test_kaynaktan_saat_degeri_kayit_defterine_yazilmaz(lisans_yalitimi):
    LisansDeposu().durum()
    assert lisans_yalitimi["deger"] == 0, "gelistirici kipte saat bir karara girmez"


def test_bozuk_ya_da_eksik_dosya_ucretsiz_program_surer(ortam, caplog):
    depo = LisansDeposu()
    assert depo.durum().durum is Durum.UCRETSIZ, "dosya yok"
    for icerik in (b"", b"\xff\xfe bozuk", b"[1, 2]", b'{"anahtar": 5, "belge": null}', b"{" * 4000):
        depo.yol.parent.mkdir(parents=True, exist_ok=True)
        depo.yol.write_bytes(icerik)
        assert depo.durum().durum is Durum.UCRETSIZ, icerik[:12]
    depo.yol.unlink()
    depo.yol.mkdir()  # a folder where the file should be: unreadable, still no crash
    try:
        assert depo.durum().durum is Durum.UCRETSIZ
    finally:
        depo.yol.rmdir()


def test_sunucu_cevabi_tablosu(ortam):
    # etkinlestirme-protokolu.md 5, one row after another
    depo = LisansDeposu()
    etkin = dict(urun_ayari.ETKINLESTIRME)
    bos = LisansDosyasi(anahtar=anahtar("gecerli"))
    gecerli = LisansDosyasi(anahtar=anahtar("gecerli"), belge=belge("gecerli"), son_zaman=T0 + 5 * GUN)

    # network down / 5xx / 429: nothing changes
    assert cevabi_uygula(gecerli, Cevap(ulasilamadi=True), etkin) == (gecerli, False, "ulasilamadi")
    # tamam: the certificate is stored, the refusal goes, son_zaman = v even when it is smaller
    yeni, sifirla, sonuc = cevabi_uygula(LisansDosyasi(anahtar=anahtar("gecerli"), red="iade", son_zaman=T0 + 500 * GUN),
                                         Cevap(belge=belge("gecerli")), etkin)
    assert (sonuc, sifirla, yeni.belge, yeni.red) == ("etkinlesti", True, belge("gecerli"), "")
    assert yeni.son_zaman == V["belge_verisi_gecerli"]["v"] < T0 + 500 * GUN, "saati bir kez ileri kacmis kullanici kilitli kalmaz"
    # an answer whose certificate is not signed by the activation key is no answer
    for sahte in ("yabanci_anahtarla_imzali", "kurcalanmis_veri", "bicim_yanlis"):
        assert cevabi_uygula(bos, Cevap(belge=belge(sahte)), etkin) == (bos, False, "ulasilamadi"), sahte
    # seats full: an existing valid certificate is not touched
    assert cevabi_uygula(gecerli, Cevap(sebep="koltuk_dolu", koltuk=3, kullanilan=3), etkin) == (gecerli, False, "koltuk_dolu")
    # refund / cancel / not found / wrong product: certificate goes, key stays, reason is kept
    for sebep in REDDEDEN:
        yeni, sifirla, sonuc = cevabi_uygula(gecerli, Cevap(sebep=sebep), etkin)
        assert (sonuc, sifirla, yeni.belge, yeni.red, yeni.anahtar) == ("red", False, "", sebep, gecerli.anahtar)

    # through the store: a refusal turns Pro off and is remembered; a later success turns it on again
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    assert depo.durum().durum is Durum.PRO
    assert depo.cevap_isle(Cevap(sebep="iade")) == "red" and depo.durum().durum is Durum.REDDEDILDI
    assert depo.oku().anahtar == anahtar("gecerli"), "anahtar dosyada kalir (destek icin)"
    assert depo.cevap_isle(Cevap(belge=belge("gecerli"))) == "etkinlesti" and depo.durum().durum is Durum.PRO


def test_gecerli_belge_varken_baska_anahtar_yalniz_basarida_kaydedilir(ortam):
    depo = LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    onceki = depo.yol.read_bytes()
    diger = anahtar("yabanci_anahtarla_imzali")  # any other key: the store keeps the old one unless the answer is a success
    assert depo.cevap_isle(Cevap(ulasilamadi=True), yeni_anahtar=diger) == "yeni_anahtar_ulasilamadi"
    assert depo.cevap_isle(Cevap(sebep="bulunamadi"), yeni_anahtar=diger) == "yeni_anahtar_reddedildi"
    assert depo.cevap_isle(Cevap(sebep="koltuk_dolu"), yeni_anahtar=diger) == "yeni_anahtar_reddedildi"
    assert depo.yol.read_bytes() == onceki and depo.durum().durum is Durum.PRO, "basarisiz istek eski anahtar ve belgeyi silmez"


def test_saat_kurallari(ortam):
    depo = LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    bitis = V["belge_verisi_gecerli"]["b"]
    assert depo.durum(simdi=bitis - 1).durum is Durum.PRO
    assert depo.durum(simdi=bitis + GUN).durum is Durum.SURESI_DOLDU
    assert ortam["deger"] == bitis + GUN, "gorulen en ileri saat kayit defterindeki kopyaya da yazilir"
    # winding the clock back does not extend the certificate, even if the file is put back as it was
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"), son_zaman=0)
    assert depo.durum(simdi=T0 + GUN).durum is Durum.SURESI_DOLDU
    # a successful renewal resets both copies to the server's signed clock: the honest user is not locked out
    assert depo.cevap_isle(Cevap(belge=belge("gecerli"))) == "etkinlesti"
    assert ortam["deger"] == V["belge_verisi_gecerli"]["v"] and depo.durum(simdi=T0 + GUN).durum is Durum.PRO


def test_yazma_atomik_ve_kaldirma_saati_korur(ortam):
    depo = LisansDeposu()
    depo.anahtar_kaydet("  " + anahtar("satirlara_bolunmus_kucuk") + "\n")
    assert depo.oku().anahtar == anahtar("gecerli"), "anahtar tek kuralla temizlenip saklanir"
    assert [p.name for p in depo.yol.parent.iterdir() if p.name.startswith("lisans")] == ["lisans.json"], "gecici dosya kalmaz"
    depo.cevap_isle(Cevap(belge=belge("gecerli")))
    depo.durum(simdi=T0 + 3 * GUN)
    depo.kaldir()
    kalan = depo.oku()
    assert (kalan.anahtar, kalan.belge, kalan.red) == ("", "", "") and kalan.son_zaman == T0 + 3 * GUN
    assert depo.durum().durum is Durum.UCRETSIZ


def test_makine_ozeti_ham_kimligi_tasimaz_ve_gunluge_yazilmaz(ortam, caplog):
    import logging

    depo = LisansDeposu()
    with caplog.at_level(logging.DEBUG):
        ozet = depo.makine()
        dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
        depo.durum()
        depo.cevap_isle(Cevap(sebep="iade"))
    assert ozet == V["makine"]["ozet"] and V["makine"]["guid"].lower() not in ozet
    for sizinti in (V["makine"]["guid"], ozet, anahtar("gecerli"), belge("gecerli")[:40]):
        assert sizinti not in caplog.text, "gunlukte anahtar, belge, kimlik ya da ozet olmaz"
