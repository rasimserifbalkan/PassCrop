"""Batch work without a window: what is kept for each photo of the queue and how the prepared photos are sorted."""
from pathlib import Path

from passcrop.arayuz.oturum import Oturum
from passcrop.arayuz.toplu import Hazir, cikti_adi, durum_al, durum_uygula, ozet
from passcrop.cekirdek import denetim
from passcrop.cekirdek.denetim import Bulgu
from passcrop.cekirdek.kirpma import YuzNoktalari
from passcrop.cekirdek.olculer import yukle

OLCULER = {o.kod: o for o in yukle()}
YUZ = YuzNoktalari(sag_goz=(1370.0, 2100.0), sol_goz=(1630.0, 2100.0), cene=(1500.0, 2600.0), alin=(1500.0, 1870.0))


def oturum(kod="gb_pasaport", yuz=YUZ):
    return Oturum(yol=Path("foto.jpg"), genislik=3000, yukseklik=4000, yuz=yuz, yuz_sayisi=1 if yuz else 0, olcu=OLCULER[kod])


def test_fotografin_isi_saklanir_ve_geri_konur():
    o = oturum()
    o.cizgi_tasi((1500.0, 1500.0))
    o.yakinlastir(1.2)
    o.kaydir(3.0, -2.0)
    yeni = oturum()
    assert yeni.cerceve() != o.cerceve()
    durum_uygula(yeni, durum_al(o))
    assert (yeni.cizgi, yeni.cizgi_elle, yeni.cizgi_onayli, yeni.ayar) == (o.cizgi, True, True, o.ayar)
    assert yeni.cerceve() == o.cerceve() and yeni.bulgular(0.0) == o.bulgular(0.0)


def test_bakilmamis_fotograf_oneriyle_ve_onaysiz_kalir():
    o = oturum()
    onceki = (o.cizgi, o.cizgi_elle, o.cizgi_onayli, o.ayar)
    durum_uygula(o, None)
    assert (o.cizgi, o.cizgi_elle, o.cizgi_onayli, o.ayar) == onceki and not o.cizgi_onayli


def test_baska_seyi_olcen_olcude_onay_dusur_cizgi_yerinde_kalir():
    # as when the size is changed on an open photo (Oturum.sablon_sec): the user's line stays, the verdict waits
    o = oturum("gb_pasaport")
    o.cizgi_tasi((1500.0, 1500.0))
    assert OLCULER["gb_pasaport"].bas_tanimi != OLCULER["tr_biyometrik"].bas_tanimi
    yeni = oturum("tr_biyometrik")
    durum_uygula(yeni, durum_al(o))
    assert yeni.cizgi == o.cizgi and yeni.cizgi_elle and not yeni.cizgi_onayli
    # a line that was only confirmed where the program suggested it follows the suggestion of the new size
    o2 = oturum("gb_pasaport")
    o2.cizgi_onayla()
    yeni2 = oturum("tr_biyometrik")
    oneri = yeni2.cizgi
    durum_uygula(yeni2, durum_al(o2))
    assert yeni2.cizgi == oneri and not yeni2.cizgi_onayli


def test_yuz_bulunamayan_fotografta_onay_geri_gelmez():
    o = oturum()
    o.cizgi_onayla()
    yuzsuz = oturum(yuz=None)
    durum_uygula(yuzsuz, durum_al(o))
    assert not yuzsuz.cizgi_onayli, "yuz yokken bas hukmu verilemez"


def test_ozet_fotograflari_yerleriyle_ayirir():
    def bulgu(kod, durum):
        return Bulgu(kod, durum, "denetim.sinama")

    hazirlar = [
        Hazir(Path("a.jpg"), b"x", [bulgu("bas", denetim.ARALIKTA)]),
        Hazir(Path("b.jpg"), b"x", [bulgu("cerceve", denetim.UYARI)], onaysiz=True),
        Hazir(Path("c.jpg"), sorun="bozuk"),
        Hazir(Path("d.jpg"), b"x", [bulgu("bas", denetim.ARALIK_DISI)]),
        Hazir(Path("e.jpg"), b"x", [bulgu("kullanim", denetim.UYARI), bulgu("bas", denetim.BILGI)], onaysiz=True),
        Hazir(Path("f.jpg"), b"x", [bulgu("fon", denetim.BILGI)]),
    ]
    assert ozet(hazirlar) == {"temiz": [0, 4, 5], "uyarili": [1, 3], "acilamayan": [2], "onaysiz": [1, 4]}, \
        "kaynagin sarti fotografa ait bir uyari degildir; hazirlanamayan fotograf baska hicbir yerde sayilmaz"
    # the background row as the checklist really gives it: information, so it never makes a photo "with warnings"
    fon = next(b for b in oturum().bulgular(fon_sapmasi=40.0) if b.kod == "fon")
    assert ozet([Hazir(Path("g.jpg"), b"x", [fon])]) == {"temiz": [0], "uyarili": [], "acilamayan": [], "onaysiz": []}


def test_cikti_adi_fotografin_adindan_ve_olcuden():
    assert cikti_adi(Path("C:/Müşteriler/Ayşe Yılmaz.JPG"), "tr_biyometrik") == "Ayşe Yılmaz-passcrop-tr_biyometrik"
