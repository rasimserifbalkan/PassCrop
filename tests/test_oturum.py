"""Workflow rules of the open photo (no window needed)."""
from pathlib import Path

import pytest

from passcrop.arayuz.oturum import DONME_SINIRI, YAKINLIK_SINIRI, Oturum
from passcrop.cekirdek import denetim, kirpma
from passcrop.cekirdek.kirpma import Ayar, YuzNoktalari
from passcrop.cekirdek.olculer import yukle

OLCULER = {o.kod: o for o in yukle()}
YUZ = YuzNoktalari(sag_goz=(1370.0, 2100.0), sol_goz=(1630.0, 2100.0), cene=(1500.0, 2600.0), alin=(1500.0, 1870.0))


def oturum(kod="gb_pasaport", yuz=YUZ):
    return Oturum(yol=Path("foto.jpg"), genislik=3000, yukseklik=4000, yuz=yuz, yuz_sayisi=1 if yuz else 0, olcu=OLCULER[kod])


def bas(o: Oturum):
    return next(b for b in o.bulgular() if b.kod == "bas")


def test_baslangicta_cizgi_oneri_ve_onaysiz():
    o = oturum()
    assert o.cizgi == kirpma.baslangic_cizgisi(YUZ, "tepe") and not o.cizgi_onayli and not o.cizgi_elle
    assert bas(o).anahtar == "denetim.bas.onay_bekliyor", "onaydan once hukum yok"


def test_sac_bitimi_sablonunda_cizgi_sac_bitimi_tahmininde():
    # TR measures to the hairline: the line starts above the forehead point by the ratio measured on real photos
    # (deney/d13_sac_bitimi.md), not at the crown estimate. The user corrects it (the line is only a suggestion).
    o = oturum("tr_biyometrik")
    assert kirpma.eksendeki_uzaklik(YUZ, o.cizgi) == pytest.approx(
        kirpma.SAC_BITIMI_KATSAYISI * kirpma.eksendeki_uzaklik(YUZ, YUZ.alin))
    assert kirpma.bas_yuksekligi_mm(YUZ, o.cizgi, o.cerceve()) == pytest.approx(34.0), "yuz (sac bitimi-cene) bandin ortasinda"


def test_onay_tek_tikla_ya_da_surukleyerek():
    o = oturum()
    o.cizgi_onayla()
    assert o.cizgi_onayli and bas(o).durum == denetim.ARALIKTA
    o2 = oturum()
    o2.cizgi_tasi((1900.0, 1500.0))
    assert o2.cizgi == pytest.approx((1500.0, 1500.0)) and o2.cizgi_elle and o2.cizgi_onayli
    assert kirpma.bas_yuksekligi_mm(YUZ, o2.cizgi, o2.cerceve()) == pytest.approx(31.5), "cerceve yeni cizgiye gore yeniden olceklenir"


def test_cizgi_fare_olmadan_da_tasinir():
    # keyboard and buttons: the line moves by millimetres of the framed photo and counts as placed by the user
    o = oturum()
    onceki, olcek = o.cizgi, o.cerceve().olcek
    o.cizgi_kaydir(2.0)
    assert o.cizgi == pytest.approx((onceki[0], onceki[1] - 2.0 * olcek)), "yukari: goruntude y azalir"
    assert o.cizgi_elle and o.cizgi_onayli
    o.cizgi_kaydir(-1000.0)
    assert kirpma.eksendeki_uzaklik(YUZ, o.cizgi) > 0, "cizgi cenenin altina inmez"
    yuzsuz = oturum(yuz=None)
    yer = yuzsuz.cizgi
    yuzsuz.cizgi_kaydir(2.0)
    assert yuzsuz.cizgi == yer and not yuzsuz.cizgi_elle, "yuz yokken cizgi kullanilmaz"


def test_cizgi_cenenin_altina_inemez():
    o = oturum()
    onceki = o.cizgi
    o.cizgi_tasi((1500.0, 2900.0))
    assert o.cizgi == onceki and not o.cizgi_onayli


def test_dokunulmamis_cizgi_sablonun_onerisini_izler():
    o = oturum("gb_pasaport")
    o.sablon_sec(OLCULER["tr_biyometrik"])
    assert o.cizgi == kirpma.baslangic_cizgisi(YUZ, "sac_bitimi_cene")
    o.sablon_sec(OLCULER["fr_kimlik"])
    assert o.cizgi == kirpma.baslangic_cizgisi(YUZ, "tepe_sac_haric")


def test_elle_konan_cizgi_yerinde_kalir_tanim_degisince_onay_sifirlanir():
    o = oturum("gb_pasaport")
    o.cizgi_tasi((1500.0, 1550.0))
    yer = o.cizgi
    o.sablon_sec(OLCULER["ca_pasaport"])  # same definition ("tepe"): the confirmation stays
    assert o.cizgi == yer and o.cizgi_onayli
    o.sablon_sec(OLCULER["fr_kimlik"])    # the source measures something else: confirm again
    assert o.cizgi == yer and not o.cizgi_onayli
    assert bas(o).anahtar == "denetim.bas.onay_bekliyor"


def test_elle_ayar_cizgiyi_ve_onayi_bozmaz():
    o = oturum()
    o.cizgi_onayla()
    yer = o.cizgi
    o.kaydir(2, -1)
    o.yakinlastir(1.2)
    o.dondur(3)
    assert o.cizgi == yer and o.cizgi_onayli
    assert o.ayar == Ayar(kaydir_x_mm=2, kaydir_y_mm=-1, yakinlik=pytest.approx(1.2), donme_derece=3)
    o.otomatige_don()
    assert o.ayar == Ayar() and o.cizgi == yer and o.cizgi_onayli, "otomatige donmek cizgiyi ve onayi korur"


def test_yakinlik_ve_donme_sinirli():
    o = oturum()
    for _ in range(60):
        o.yakinlastir(1.2)
        o.dondur(5)
    assert o.ayar.yakinlik == YAKINLIK_SINIRI[1] and o.ayar.donme_derece == DONME_SINIRI
    for _ in range(120):
        o.yakinlastir(0.8)
        o.dondur(-5)
    assert o.ayar.yakinlik == YAKINLIK_SINIRI[0] and o.ayar.donme_derece == -DONME_SINIRI


def test_yuz_yoksa_cerceve_elle_kullanilir_hukum_verilmez():
    o = oturum(yuz=None)
    assert not o.yuz_var
    cerceve = o.cerceve()
    assert cerceve.goruntu_icinde(3000, 4000), "baslangic cercevesi fotografin icinde"
    o.cizgi_onayla()
    assert not o.cizgi_onayli, "yuz yokken onay verilemez"
    kodlar = {b.kod: b for b in o.bulgular()}
    assert kodlar["yuz"].anahtar == "denetim.yuz.bulunamadi" and "bas" not in kodlar
    o.kaydir(3, 3)
    o.yakinlastir(1.3)
    assert o.cerceve() != cerceve


def test_yeni_fotograf_her_seyi_sifirlar():
    o = oturum()
    o.cizgi_tasi((1500.0, 1500.0))
    o.kaydir(5, 5)
    yeni = oturum()
    assert not yeni.cizgi_elle and not yeni.cizgi_onayli and yeni.ayar == Ayar()
