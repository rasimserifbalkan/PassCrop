"""Katman 3 (tasks/katman3.md): every Pro job asks the Pro question itself and, in the compiled program, verifies
the licence certificate once more with the shared client. One patched "yes" in the decision chain must not be
enough to make any of the six entry points work.

"Compiled" is what the entry points look at themselves: the name __compiled__ in their own module. The licence
states come from the shared test vectors (keys everybody knows, product "deneme"); the clock is the one each module
reads. The free jobs are run with all of this switched on and must never open the licence file.
"""
import types
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog

from passcrop import ozellikler
from passcrop.arayuz import oturum as oturum_modulu
from passcrop.arayuz import toplu
from passcrop.arayuz.oturum import Oturum
from passcrop.cekirdek import baski, olculer
from passcrop.cekirdek.birim import mm_px
from passcrop.lisans_istemcisi import urun_ayari
from passcrop.ozellikler import Ozellik
from passcrop.sistem import goruntu, makine
from passcrop.sistem.goruntu import GoruntuHatasi
from passcrop.sistem.lisans_deposu import LisansDeposu
from tests.test_akis import (  # noqa: F401 - the names without a call below are fixtures
    ac,
    balonlar,
    genis_foto,
    kopyalar,
    kuyruk_bekle,
    onay_kutusu,
    ozet_kutusu,
    pencere,
    sablon_sec,
)
from tests.test_lisans import GUN, T0, V, anahtar, belge, dosya_yaz, ortam  # noqa: F401 - ortam is a fixture

KOK = Path(__file__).parent.parent
MODULLER = (goruntu, toplu, oturum_modulu)
SATIR_ICI = {"sistem/goruntu.py": 3, "arayuz/toplu.py": 1, "arayuz/oturum.py": 2}  # entry points per module
BITIS = V["belge_verisi_gecerli"]["b"]  # the valid certificate opens Pro until this moment (exclusive)

BELGELER = {o.kod: o for o in olculer.yukle()}
BELGE, BASKA_BELGE = BELGELER["icao_genel"], BELGELER["tr_biyometrik"]
OZEL = olculer.ozel_olcu("ozel_1", {"ad": "Kart", "genislik_mm": 30, "yukseklik_mm": 40})
FOTO = np.full((mm_px(45, 300), mm_px(35, 300), 3), 128, np.uint8)
KARISIK = baski.karisik_yerlesim([baski.Oge(35, 45, 2)], baski.KAGITLAR["13x18"])


class _YuzBulmayan:
    def algila(self, _bgr):
        return None


def _oturum(olcu) -> Oturum:
    return Oturum(yol=Path("foto.jpg"), genislik=600, yukseklik=800, yuz=None, yuz_sayisi=0, olcu=olcu)


# --- the six entry points: each does its job and checks that it was done ---

def sayfa_ciz(klasor):
    assert goruntu.sayfa_ciz([FOTO], KARISIK, 300).ndim == 3


def pdf_yaz(klasor):
    goruntu.pdf_yaz([FOTO], KARISIK, klasor / "sayfa.pdf", 300)
    assert (klasor / "sayfa.pdf").read_bytes().startswith(b"%PDF")


def yeni_dosyaya_yaz(klasor):
    assert goruntu.yeni_dosyaya_yaz(b"jpeg", klasor, "foto").read_bytes() == b"jpeg"


def hazirla(klasor):
    assert toplu.hazirla(toplu.KuyrukOgesi(klasor.parent / "girdi.jpg"), BELGE, 300, _YuzBulmayan()).jpeg


def oturum_kur(klasor):
    assert _oturum(OZEL).olcu is OZEL


def ozel_sablon_sec(klasor):
    o = _oturum(BELGE)
    o.sablon_sec(OZEL)
    assert o.olcu is OZEL


GIRISLER = {"goruntu.sayfa_ciz": sayfa_ciz, "goruntu.pdf_yaz": pdf_yaz, "goruntu.yeni_dosyaya_yaz": yeni_dosyaya_yaz,
            "toplu.hazirla": hazirla, "Oturum.__post_init__": oturum_kur, "Oturum.sablon_sec": ozel_sablon_sec}
her_giris = pytest.mark.parametrize("giris", list(GIRISLER))


def reddedilir(giris: str, klasor: Path) -> None:
    with pytest.raises(GoruntuHatasi) as hata:
        GIRISLER[giris](klasor)
    assert hata.value.kod == "pro"
    assert list(klasor.iterdir()) == [], "reddedilen is dosya yazmaz"


# --- surroundings ---

@pytest.fixture
def klasor(tmp_path):
    """An empty folder the jobs write to; beside it the photo batch work reads."""
    (tmp_path / "girdi.jpg").write_bytes(cv2.imencode(".jpg", np.full((800, 600, 3), 200, np.uint8))[1].tobytes())
    cikti = tmp_path / "cikti"
    cikti.mkdir()
    return cikti


@pytest.fixture
def saat(monkeypatch):
    """The clock the entry points read: one day after the vectors' certificate was issued, unless a test moves it."""
    deger = {"simdi": T0 + GUN}
    sahte = types.SimpleNamespace(time=lambda: deger["simdi"])
    for modul in MODULLER:
        monkeypatch.setattr(modul, "time", sahte)
    return deger


@pytest.fixture
def derlenmis(monkeypatch, ortam, saat):  # noqa: F811
    """The three modules believe they are compiled; product and machine are the vectors'. Returns the dictionary
    that stands in for the HKCU copy of the clock value."""
    for modul in MODULLER:
        monkeypatch.setitem(vars(modul), "__compiled__", True)
    return ortam


@pytest.fixture
def evet(monkeypatch):
    """The Pro question answers yes whatever the licence says."""
    monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: True)


@pytest.fixture
def okumalar(monkeypatch):
    """How often the licence store was built and its file read."""
    sayac = {"depo": 0, "oku": 0}
    asil_kur, asil_oku = LisansDeposu.__init__, LisansDeposu.oku

    def kur(self, *a, **k):
        sayac["depo"] += 1
        asil_kur(self, *a, **k)

    def oku(self):
        sayac["oku"] += 1
        return asil_oku(self)

    monkeypatch.setattr(LisansDeposu, "__init__", kur)
    monkeypatch.setattr(LisansDeposu, "oku", oku)
    return sayac


def lisans_yaz(anahtar_adi="gecerli", belge_adi="gecerli", **alanlar) -> None:
    dosya_yaz(LisansDeposu(), anahtar=anahtar(anahtar_adi), belge=belge(belge_adi), **alanlar)


# what must NOT open a Pro job in the compiled program, although the Pro question says yes
def _dosya_yok(_m, _saat, _hkcu):
    pass


def _dosya_bozuk(_m, _saat, _hkcu):
    yol = LisansDeposu().yol
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(b"\xff\xfe{ bozuk")


def _makine_okunamadi(m, _saat, _hkcu):
    def okunamaz():
        raise makine.MakineHatasi("MachineGuid okunamadi tur=FileNotFoundError")

    lisans_yaz()
    m.setattr(makine, "guid", okunamaz)


def _acik_anahtar_bos(m, _saat, _hkcu):
    lisans_yaz()
    m.setattr(urun_ayari, "ETKINLESTIRME", {})


def _suresi_gecmis(_m, saat, _hkcu):
    lisans_yaz()
    saat["simdi"] = BITIS


def _saat_geri_dosyada(_m, _saat, _hkcu):
    lisans_yaz(son_zaman=BITIS)


def _saat_geri_kayit_defterinde(_m, _saat, hkcu):
    lisans_yaz()
    hkcu["deger"] = BITIS


GECERSIZ = {
    "dosya_yok": _dosya_yok,
    "dosya_bozuk": _dosya_bozuk,
    "belge_yok": lambda _m, _s, _h: lisans_yaz(belge_adi=""),
    **{ad: (lambda _m, _s, _h, ad=ad: lisans_yaz(belge_adi=ad))
       for ad in ("baska_makine", "baska_urun", "baska_anahtar_ozeti", "yabanci_anahtarla_imzali", "k_uyusmuyor",
                  "eksik_alan", "kurcalanmis_veri", "bicim_yanlis")},
    "baska_anahtar": lambda _m, _s, _h: lisans_yaz(anahtar_adi="kurcalanmis"),
    "makine_okunamadi": _makine_okunamadi,
    "acik_anahtar_bos": _acik_anahtar_bos,
    "suresi_gecmis": _suresi_gecmis,
    "saat_geri_dosyada": _saat_geri_dosyada,
    "saat_geri_kayit_defterinde": _saat_geri_kayit_defterinde,
}


# --- the entry points ---

def test_alti_giris_satir_ici_ve_cekirdek_lisansa_bakmaz():
    # the second proof stands in each entry point itself: as many times as there are entry points, in these three
    # modules and nowhere else; it does not hang on one shared "compiled?" function
    paket = KOK / "passcrop"
    bulunan = {str(d.relative_to(paket)).replace("\\", "/"): d.read_text(encoding="utf-8").count('if "__compiled__" in globals():')
               for d in paket.rglob("*.py")}
    assert {yol: adet for yol, adet in bulunan.items() if adet} == SATIR_ICI
    assert sum(SATIR_ICI.values()) == len(GIRISLER)
    for yol in SATIR_ICI:
        metin = (paket / yol).read_text(encoding="utf-8")
        assert metin.count("lisans.belge_coz(ld.belge, urun_ayari.ETKINLESTIRME)") == SATIR_ICI[yol]
        assert "derlenmis()" not in metin, "derlenmis mi sorusu tek bir isleve baglanmaz"


@her_giris
@pytest.mark.parametrize("anahtar_adi", ["gecerli", "satirlara_bolunmus_kucuk"])
def test_derlenmis_gecerli_belgeyle_is_yapilir(derlenmis, evet, klasor, giris, anahtar_adi):
    lisans_yaz(anahtar_adi=anahtar_adi)
    GIRISLER[giris](klasor)


@her_giris
@pytest.mark.parametrize("halka", ["acik_mi", "pro_mu", "pro_acik"])
@pytest.mark.parametrize("lisans", ["dosya_yok", "belge_yok"])
def test_karar_zinciri_yamali_belge_yokken_is_yapilmaz(uygulama, derlenmis, klasor, monkeypatch, giris, halka, lisans):
    # the one-line patch: any link of the decision chain made to say "yes" for good
    if halka == "acik_mi":
        monkeypatch.setattr(ozellikler, "acik_mi", lambda _ozellik: True)
    elif halka == "pro_mu":
        monkeypatch.setattr(ozellikler, "pro_mu", lambda: True)
    else:
        from passcrop.arayuz.lisans_denetcisi import LisansDenetcisi

        monkeypatch.setattr(LisansDenetcisi, "pro_acik", lambda _self: True)
        monkeypatch.setattr(ozellikler, "_pro_sorgula", LisansDenetcisi().pro_acik)
    assert all(ozellikler.acik_mi(o) for o in Ozellik), "yama tutmus olmali: karar her seye evet diyor"
    GECERSIZ[lisans](monkeypatch, None, derlenmis)
    reddedilir(giris, klasor)


@her_giris
@pytest.mark.parametrize("durum", list(GECERSIZ))
def test_derlenmis_gecersiz_kanitla_is_yapilmaz(derlenmis, evet, saat, klasor, monkeypatch, giris, durum):
    GECERSIZ[durum](monkeypatch, saat, derlenmis)
    reddedilir(giris, klasor)


@her_giris
def test_belge_bitis_aninda_kapanir_bir_saniye_once_acik(derlenmis, evet, saat, klasor, giris):
    lisans_yaz()
    saat["simdi"] = BITIS - 1
    GIRISLER[giris](klasor)
    for yol in klasor.iterdir():
        yol.unlink()
    saat["simdi"] = BITIS
    reddedilir(giris, klasor)


@her_giris
def test_derlenmis_gecerli_belge_varken_de_karar_sorulur(derlenmis, klasor, monkeypatch, giris):
    # Open-source release: all features are unlocked without a licence check.
    lisans_yaz()
    monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: False)
    assert ozellikler.pro_mu() is True
    GIRISLER[giris](klasor)


@her_giris
def test_kaynaktan_ikinci_kanit_calismaz_karar_tek_kaynaktan(saat, okumalar, klasor, monkeypatch, giris):
    assert all("__compiled__" not in vars(modul) for modul in MODULLER)
    GIRISLER[giris](klasor)  # no licence file at all
    assert okumalar == {"depo": 0, "oku": 0}, "kaynaktan calisirken lisans dosyasina bakilmaz"


# --- the free jobs ---

def test_ucretsiz_isler_derlenmis_ve_lisanssiz_calisir_lisans_dosyasi_hic_okunmaz(derlenmis, okumalar, klasor):
    # [M]: nothing free hangs on the licence. Compiled, no licence file; all features open.
    assert ozellikler.pro_mu()
    goruntu.jpg_yaz(FOTO, klasor / "tek.jpg", 300)
    sayfa = goruntu.sayfa_ciz(FOTO, baski.yerlesim(35, 45), 300)  # the 10 x 15 sheet: no content list
    goruntu.jpg_yaz(sayfa, klasor / "sayfa.jpg", 300)
    o = _oturum(BELGE)
    o.sablon_sec(BASKA_BELGE)
    assert o.cerceve() is not None and o.bulgular(0.0)
    assert sorted(p.name for p in klasor.iterdir()) == ["sayfa.jpg", "tek.jpg"]
    assert okumalar == {"depo": 0, "oku": 0}


def test_ucretsiz_akis_pencerede_derlenmis_ve_lisanssiz_calisir(uygulama, derlenmis, okumalar, pencere, genis_foto, tmp_path,  # noqa: F811
                                                               onay_kutusu):  # noqa: F811
    ac(uygulama, pencere, genis_foto)
    for kod in ("icao_genel", "tr_biyometrik"):
        sablon_sec(uygulama, pencere, kod)
    pencere.fotograf_yaz(tmp_path / "tek.jpg")
    pencere.sayfa_yaz(tmp_path / "sayfa.jpg")
    assert (tmp_path / "tek.jpg").stat().st_size > 0 and (tmp_path / "sayfa.jpg").stat().st_size > 0
    assert okumalar == {"depo": 0, "oku": 0}


# --- the interface: a refusal is the note of the locked feature, never an error box ---
# (conftest fails the test on any QMessageBox; the note itself is recorded by `balonlar` instead of being shown)

def derlenmis_yap(monkeypatch, *moduller) -> None:
    """From here on these modules are compiled: Pro was on a moment ago and its proof is gone."""
    for modul in moduller:
        monkeypatch.setitem(vars(modul), "__compiled__", True)


def not_basliklari(balonlar) -> list[str]:  # noqa: F811
    return [b.baslik.text() for b in balonlar]


def ozellik_adi(ozellik: Ozellik) -> str:
    from passcrop.ceviri import D

    return D(f"ozellik.{ozellik.value}.ad")


def test_yerlesim_penceresinde_red_pencereyi_kapatir_not_acar_sepet_kalir(uygulama, ortam, saat, evet, pencere, genis_foto,  # noqa: F811
                                                                         tmp_path, monkeypatch, balonlar, onay_kutusu):  # noqa: F811
    from passcrop.arayuz.sayfa_penceresi import SayfaPenceresi

    ac(uygulama, pencere, genis_foto)
    sablon_sec(uygulama, pencere, "icao_genel")
    pencere.sepete_ekle()
    denetimler = []
    monkeypatch.setattr(pencere, "lisans", types.SimpleNamespace(denetle=lambda: denetimler.append(1)))
    gorulen = []

    def kullanici(p):
        # the window opened while Pro was on; the proof goes away, then the user presses the save buttons
        gorulen.append((p.pro_reddi, p._jpg.isEnabled(), p._pdf.isEnabled()))
        derlenmis_yap(monkeypatch, goruntu)
        for uzanti, kaydet in (("pdf", p.pdf_kaydet), ("jpg", p.jpg_kaydet)):
            monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, uzanti=uzanti, **_k: (str(tmp_path / f"sayfa.{uzanti}"), ""))
            kaydet()
        gorulen.append(p.pro_reddi)

    monkeypatch.setattr(SayfaPenceresi, "exec", kullanici)
    pencere.yerlesim_ac()
    assert gorulen == [(None, True, True), Ozellik.PDF_CIKTI], "ilk reddedilen is not olur; ikincisi yeni bir not acmaz"
    assert not (tmp_path / "sayfa.pdf").exists() and not (tmp_path / "sayfa.jpg").exists()
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.PDF_CIKTI)] and denetimler == [1]
    assert len(pencere._sepet) == 1, "sepet oldugu gibi kalir"

    # opened again with the proof gone: the preview cannot be drawn, the window closes itself, the note says why
    balonlar.clear()
    gorulen.clear()
    monkeypatch.setattr(SayfaPenceresi, "exec", lambda p: gorulen.append((p.pro_reddi, p._jpg.isEnabled(), p._pdf.isEnabled())))
    pencere.yerlesim_ac()
    assert gorulen == [(Ozellik.SAYFA_YERLESIMI, False, False)]
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.SAYFA_YERLESIMI)] and len(pencere._sepet) == 1


def test_toplu_hazirlamada_red_isi_durdurur_not_acar_dosya_yazilmaz(uygulama, ortam, saat, evet, pencere, genis_foto, tmp_path,  # noqa: F811
                                                                   monkeypatch, balonlar, ozet_kutusu):  # noqa: F811
    gorulen, _sec = ozet_kutusu
    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg", "uc.jpg"])
    cikti = tmp_path / "cikti"
    cikti.mkdir()
    monkeypatch.setattr(pencere, "_klasor_sor", lambda: cikti)
    pencere.kuyruk_ac(yollar)
    kuyruk_bekle(uygulama, pencere)
    derlenmis_yap(monkeypatch, toplu)
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.TOPLU_ISLEM)]
    assert gorulen == [], "fotograflar 'hazirlanamadi' diye listelenmez: ozet penceresi hic acilmaz"
    assert list(cikti.iterdir()) == [] and len(pencere._kuyruk) == 3, "dosya yazilmaz, kuyruk durur"


def test_toplu_yazmada_red_not_acar_dosya_yazilmaz(uygulama, ortam, saat, evet, pencere, genis_foto, tmp_path, monkeypatch,  # noqa: F811
                                                  balonlar, ozet_kutusu):  # noqa: F811
    yollar = kopyalar(genis_foto, tmp_path / "kuyruk", ["bir.jpg", "iki.jpg"])
    cikti = tmp_path / "cikti"
    cikti.mkdir()

    def klasor_sec():
        derlenmis_yap(monkeypatch, goruntu)  # the proof goes away between the question and the writing
        return cikti

    monkeypatch.setattr(pencere, "_klasor_sor", klasor_sec)
    pencere.kuyruk_ac(yollar)
    kuyruk_bekle(uygulama, pencere)
    pencere.hepsini_kaydet()
    kuyruk_bekle(uygulama, pencere)
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.TOPLU_ISLEM)] and list(cikti.iterdir()) == []


def test_ozel_olcude_red_belge_olcusune_doner_not_acar_olcu_silinmez(uygulama, ortam, saat, evet, pencere, genis_foto,  # noqa: F811
                                                                    monkeypatch, balonlar, onay_kutusu):  # noqa: F811
    ac(uygulama, pencere, genis_foto)
    pencere.ozel_olcu_ekle({"ad": "Kart", "genislik_mm": 30, "yukseklik_mm": 40})
    ozel = pencere._sablon.currentData()
    assert pencere._oturum.olcu.tur == "ozel"
    sablon_sec(uygulama, pencere, "tr_biyometrik")
    derlenmis_yap(monkeypatch, oturum_modulu)

    sablon_sec(uygulama, pencere, ozel)  # choosing it on the open photo
    ilk_belge = pencere._olculer[0].kod
    assert pencere._sablon.currentData() == ilk_belge and pencere._oturum.olcu.kod == ilk_belge
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.OZEL_OLCU)]
    assert [o.kod for o in pencere._ozel_olculer] == [ozel], "kullanicinin olcusu silinmez"

    # the size already chosen when a photo is opened
    balonlar.clear()
    pencere._sablon.blockSignals(True)
    pencere._sablon.setCurrentIndex(pencere._sablon.findData(ozel))
    pencere._sablon.blockSignals(False)
    ac(uygulama, pencere, genis_foto)
    assert pencere._oturum is not None and pencere._oturum.olcu.kod == ilk_belge == pencere._sablon.currentData()
    assert not_basliklari(balonlar) == [ozellik_adi(Ozellik.OZEL_OLCU)]

    # adding the open photo, framed with the user's size, to the sheet: the layout window closes with the note
    from passcrop.arayuz.sayfa_penceresi import SayfaPenceresi

    monkeypatch.delitem(vars(oturum_modulu), "__compiled__")
    sablon_sec(uygulama, pencere, ozel)
    assert pencere._oturum.olcu.tur == "ozel"
    derlenmis_yap(monkeypatch, oturum_modulu)
    balonlar.clear()
    monkeypatch.setattr(SayfaPenceresi, "exec", lambda p: p._ekle_tiklandi())
    pencere.yerlesim_ac()
    assert pencere._sepet == [] and not_basliklari(balonlar) == [ozellik_adi(Ozellik.OZEL_OLCU)]
