"""cekirdek/ without any interface: unit conversion, crop geometry, checklist, print sheet layout."""
import math

import pytest

from passcrop.cekirdek import baski, denetim, kirpma
from passcrop.cekirdek.birim import mm_px, px_mm
from passcrop.cekirdek.kirpma import Ayar, YuzNoktalari
from passcrop.cekirdek.olculer import yukle

OLCULER = {o.kod: o for o in yukle()}
# an upright face in a 3000 x 4000 photo: chin (1500, 2600), eyes 500 px above it and 260 px apart
DIK = YuzNoktalari(sag_goz=(1370.0, 2100.0), sol_goz=(1630.0, 2100.0), cene=(1500.0, 2600.0), alin=(1500.0, 1870.0))


def donuk(yuz: YuzNoktalari, derece: float, merkez=(1500.0, 2000.0)) -> YuzNoktalari:
    a = math.radians(derece)

    def d(p):
        x, y = p[0] - merkez[0], p[1] - merkez[1]
        return (merkez[0] + x * math.cos(a) - y * math.sin(a), merkez[1] + x * math.sin(a) + y * math.cos(a))

    return YuzNoktalari(d(yuz.sag_goz), d(yuz.sol_goz), d(yuz.cene), d(yuz.alin))


# --- birim (D4 table, deney/d4_sonuc.md) ---

@pytest.mark.parametrize("mm,dpi,px", [(50, 300, 591), (60, 300, 709), (50, 600, 1181), (60, 600, 1417), (35, 300, 413),
                                       (45, 300, 531), (51, 300, 602), (35, 600, 827), (45, 600, 1063), (150, 300, 1772),
                                       (100, 300, 1181)])
def test_mm_px_d4_tablosu(mm, dpi, px):
    assert mm_px(mm, dpi) == px
    assert abs(px_mm(px, dpi) - mm) < px_mm(0.5, dpi) + 1e-9, "yuvarlama hatasi yarim pikselden kucuk"


def test_mm_px_yarimlari_yukari_yuvarlar():
    assert mm_px(25.4 * 2.5, 1) == 3 and mm_px(25.4 * 3.5, 1) == 4


# --- kirpma ---

@pytest.mark.parametrize("kod", sorted(OLCULER))
def test_bas_yuksekligi_bandin_ortasina_oturur(kod):
    olcu = OLCULER[kod]
    cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
    cerceve = kirpma.yerlestir(DIK, olcu, cizgi)
    assert kirpma.bas_yuksekligi_mm(DIK, cizgi, cerceve) == pytest.approx(kirpma.bas_hedef_mm(olcu), abs=1e-9)
    assert kirpma.yuz_sapmasi_mm(DIK, cerceve) == pytest.approx(0, abs=1e-9), "yuz ekseni cercevenin ortasinda"
    assert kirpma.goz_egimi_derece(DIK, cerceve) == pytest.approx(0, abs=1e-9)
    assert cerceve.genislik_px / cerceve.yukseklik_px == pytest.approx(olcu.genislik_mm / olcu.yukseklik_mm)


def test_baslangic_cizgisi_tanima_gore():
    t_alin = kirpma.eksendeki_uzaklik(DIK, DIK.alin)
    sac = kirpma.baslangic_cizgisi(DIK, "sac_bitimi_cene")
    tepe = kirpma.baslangic_cizgisi(DIK, "tepe_sac_haric")
    assert kirpma.eksendeki_uzaklik(DIK, sac) == pytest.approx(kirpma.SAC_BITIMI_KATSAYISI * t_alin), \
        "sac bitimi olcen sablonda cizgi alin noktasinin olculmus oran kadar ustunde"
    assert kirpma.eksendeki_uzaklik(DIK, tepe) == pytest.approx(kirpma.TEPE_KATSAYISI * t_alin)
    assert kirpma.baslangic_cizgisi(DIK, "tepe") == tepe == kirpma.baslangic_cizgisi(DIK, None)
    assert kirpma.TEPE_KATSAYISI == 1.355, "katsayi tek yerde; kaynagi deney/d6_tepe_sonuc.md"
    assert kirpma.SAC_BITIMI_KATSAYISI == 1.124, "katsayi tek yerde; kaynagi deney/d13_sac_bitimi.md"
    assert t_alin < kirpma.eksendeki_uzaklik(DIK, sac) < kirpma.eksendeki_uzaklik(DIK, tepe), "alin < sac bitimi < tepe"


def test_egik_yuz_dik_oturur():
    egik = donuk(DIK, 12)
    olcu = OLCULER["gb_pasaport"]
    cizgi = kirpma.baslangic_cizgisi(egik, olcu.bas_tanimi)
    cerceve = kirpma.yerlestir(egik, olcu, cizgi)
    assert kirpma.goz_egimi_derece(egik, cerceve) == pytest.approx(0, abs=1e-9)
    assert kirpma.yuz_sapmasi_mm(egik, cerceve) == pytest.approx(0, abs=1e-9)
    cene_x, cene_y = cerceve.cerceveye(egik.cene)
    cizgi_x, cizgi_y = cerceve.cerceveye(cizgi)
    assert cene_x == pytest.approx(olcu.genislik_mm / 2) == pytest.approx(cizgi_x)
    assert cene_y - cizgi_y == pytest.approx(olcu.bas_hedef_mm), "cercevede cizgi cenenin tam ustunde, hedef kadar"


def test_cene_yana_kaymis_yuzde_gozler_yatay():
    # A slightly turned head: the chin point slides sideways while the eyes stay where they are. The frame stands on
    # the eye line, not on the chin (an axis through the chin tilted the eyes by more than 1 degree in 166 of 300
    # images, deney/d8_sonuc.md).
    yan = YuzNoktalari(DIK.sag_goz, DIK.sol_goz, cene=(1560.0, 2600.0), alin=(1490.0, 1870.0))
    for kod in ("gb_pasaport", "tr_biyometrik"):
        olcu = OLCULER[kod]
        cizgi = kirpma.baslangic_cizgisi(yan, olcu.bas_tanimi)
        cerceve = kirpma.yerlestir(yan, olcu, cizgi)
        assert kirpma.goz_egimi_derece(yan, cerceve) == pytest.approx(0, abs=1e-9), kod
        assert kirpma.yuz_sapmasi_mm(yan, cerceve) == pytest.approx(0, abs=1e-9), "goz ortasi cercevenin ortasinda"
        # the head is what a ruler reads on the print: straight down from the line to the level of the chin
        assert cerceve.cerceveye(yan.cene)[1] - cerceve.cerceveye(cizgi)[1] == pytest.approx(olcu.bas_hedef_mm)
        assert cerceve.cerceveye(cizgi)[0] == pytest.approx(olcu.genislik_mm / 2), "cizgi yuz ekseninde saklanir"
    assert kirpma.yuz_ekseni(yan) == pytest.approx((0.0, -1.0))
    assert kirpma.yuz_ekseni(donuk(yan, 180)) == pytest.approx((0.0, 1.0)), "bas asagi fotografta eksen de doner"
    ters_etiket = YuzNoktalari(yan.sol_goz, yan.sag_goz, yan.cene, yan.alin)
    assert kirpma.yuz_ekseni(ters_etiket) == pytest.approx((0.0, -1.0)), "eksen her zaman ceneden gozlere dogru"


def test_ust_bosluk_basin_ustunde_kalir():
    for kod in ("gb_pasaport", "tr_biyometrik", "us_pasaport"):
        olcu = OLCULER[kod]
        cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
        cerceve = kirpma.yerlestir(DIK, olcu, cizgi)
        tepe_t = kirpma.eksendeki_uzaklik(DIK, DIK.alin) * kirpma.TEPE_KATSAYISI
        tepe = (DIK.cene[0], DIK.cene[1] - tepe_t)
        ust = cerceve.cerceveye(tepe)[1]
        alt = olcu.yukseklik_mm - cerceve.cerceveye(DIK.cene)[1]
        assert ust > 0 and alt > 0, f"{kod}: bas cerceveye sigar"
        assert ust == pytest.approx(kirpma.UST_BOSLUK_PAYI * (ust + alt)), kod


def test_cerceve_koordinatlari_gidis_donus():
    cerceve = kirpma.yerlestir(donuk(DIK, -7), OLCULER["ca_pasaport"], kirpma.baslangic_cizgisi(donuk(DIK, -7), "tepe"),
                               Ayar(kaydir_x_mm=1.5, kaydir_y_mm=-2, yakinlik=1.1, donme_derece=3))
    for nokta in ((0.0, 0.0), (50.0, 70.0), (12.3, 45.6)):
        geri = cerceve.cerceveye(cerceve.goruntuye(*nokta))
        assert geri == pytest.approx(nokta, abs=1e-9)
    sol_ust, sag_ust, sag_alt, sol_alt = cerceve.koseler()
    assert math.dist(sol_ust, sag_ust) == pytest.approx(cerceve.genislik_px)
    assert math.dist(sol_ust, sol_alt) == pytest.approx(cerceve.yukseklik_px)


def test_elle_ayar_cerceve_biriminde():
    olcu = OLCULER["gb_pasaport"]
    cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
    temel = kirpma.yerlestir(DIK, olcu, cizgi)
    kaymis = kirpma.yerlestir(DIK, olcu, cizgi, Ayar(kaydir_x_mm=2, kaydir_y_mm=1))
    assert kirpma.yuz_sapmasi_mm(DIK, kaymis) == pytest.approx(-2), "cerceve saga kayinca yuz solda kalir"
    assert kaymis.cerceveye(DIK.cene)[1] == pytest.approx(temel.cerceveye(DIK.cene)[1] - 1)
    yakin = kirpma.yerlestir(DIK, olcu, cizgi, Ayar(yakinlik=1.25))
    assert kirpma.bas_yuksekligi_mm(DIK, cizgi, yakin) == pytest.approx(olcu.bas_hedef_mm * 1.25)
    donmus = kirpma.yerlestir(DIK, olcu, cizgi, Ayar(donme_derece=5))
    assert abs(kirpma.goz_egimi_derece(DIK, donmus)) == pytest.approx(5)


def test_cizgi_goruntu_koordinatinda_kalir():
    # the guide line is a point of the image: template or manual changes move the frame, never the line
    cizgi = kirpma.eksene_izdusur(DIK, (1810.0, 1650.0))
    assert cizgi == pytest.approx((1500.0, 1650.0)), "suruklenen nokta yuz eksenine izduser"
    for kod in OLCULER:
        for ayar in (Ayar(), Ayar(kaydir_x_mm=3, yakinlik=0.8, donme_derece=-4)):
            cerceve = kirpma.yerlestir(DIK, OLCULER[kod], cizgi, ayar)
            assert cerceve.goruntuye(*cerceve.cerceveye(cizgi)) == pytest.approx(cizgi)
    assert kirpma.eksendeki_uzaklik(DIK, cizgi) == pytest.approx(950.0)


def test_gecersiz_girdi_reddedilir():
    olcu = OLCULER["gb_pasaport"]
    with pytest.raises(ValueError):
        kirpma.yerlestir(DIK, olcu, (1500.0, 2700.0))  # line below the chin
    with pytest.raises(ValueError):
        kirpma.yerlestir(DIK, olcu, kirpma.baslangic_cizgisi(DIK, "tepe"), Ayar(yakinlik=0))


def test_goruntu_icinde():
    olcu = OLCULER["gb_pasaport"]
    cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
    assert kirpma.yerlestir(DIK, olcu, cizgi).goruntu_icinde(3000, 4000)
    assert not kirpma.yerlestir(DIK, olcu, cizgi).goruntu_icinde(1600, 4000)
    assert not kirpma.yerlestir(DIK, olcu, cizgi, Ayar(yakinlik=0.3)).goruntu_icinde(3000, 4000)


# --- denetim ---

def bulgular(kod, onayli, cizgi=None, ayar=Ayar(), **ek):
    olcu = OLCULER[kod]
    cizgi = cizgi or kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
    cerceve = kirpma.yerlestir(DIK, olcu, cizgi, ayar)
    return {b.kod: b for b in denetim.denetle(olcu, DIK, cizgi, onayli, cerceve, (3000, 4000), 300, **ek)}


def test_bas_hukmu_yalniz_onaydan_sonra():
    bekleyen = bulgular("gb_pasaport", onayli=False)["bas"]
    assert (bekleyen.durum, bekleyen.anahtar) == (denetim.BILGI, "denetim.bas.onay_bekliyor")
    onayli = bulgular("gb_pasaport", onayli=True)["bas"]
    assert (onayli.durum, onayli.anahtar) == (denetim.ARALIKTA, "denetim.bas.aralikta")
    assert onayli.alanlar == {"olculen": pytest.approx(31.5), "alt": 29, "ust": 34}


def test_bas_aralik_disi_iki_yonde():
    buyuk = bulgular("gb_pasaport", onayli=True, ayar=Ayar(yakinlik=1.2))["bas"]
    kucuk = bulgular("gb_pasaport", onayli=True, ayar=Ayar(yakinlik=0.8))["bas"]
    assert buyuk.durum == kucuk.durum == denetim.ARALIK_DISI
    assert buyuk.alanlar["olculen"] > 34 and kucuk.alanlar["olculen"] < 29
    sinirda = bulgular("gb_pasaport", onayli=True, ayar=Ayar(yakinlik=34 / 31.5))["bas"]
    assert sinirda.durum == denetim.ARALIKTA, "sinir degeri araligin icinde sayilir"


def test_bilgi_sablonunda_ve_genel_olcude_hukum_yok():
    tr = bulgular("tr_biyometrik", onayli=True, ayar=Ayar(yakinlik=1.5))["bas"]
    assert (tr.durum, tr.anahtar) == (denetim.BILGI, "denetim.bas.bilgi"), "NVI rakam vermiyor: aralik disinda bile hukum yok"
    genel = bulgular("genel_45x60", onayli=True)["bas"]
    assert (genel.durum, genel.anahtar, genel.alanlar) == (denetim.BILGI, "denetim.bas.kural_yok", {})


def test_ozel_olcude_hukum_dili_ayni_kural_sozu_yok():
    # a size the user typed in is judged against the user's own range, in the same two words, and nothing in its
    # texts speaks of a rule (it has no official source)
    import json
    from pathlib import Path

    from passcrop.cekirdek.olculer import ozel_olcu

    aralikli = ozel_olcu("ozel_1", {"ad": "Kart", "genislik_mm": 35, "yukseklik_mm": 45, "bas_mm": [29, 34], "bas_tanimi": "tepe"})
    yalin = ozel_olcu("ozel_2", {"ad": "Kart", "genislik_mm": 35, "yukseklik_mm": 45})
    anahtarlar = set()
    for olcu, yakinlik, beklenen in ((aralikli, 1.0, denetim.ARALIKTA), (aralikli, 1.3, denetim.ARALIK_DISI), (yalin, 1.0, denetim.BILGI)):
        cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
        cerceve = kirpma.yerlestir(DIK, olcu, cizgi, Ayar(yakinlik=yakinlik))
        bas = next(b for b in denetim.denetle(olcu, DIK, cizgi, True, cerceve, (3000, 4000), 300) if b.kod == "bas")
        assert bas.durum == beklenen
        anahtarlar.add(bas.anahtar)
    assert anahtarlar == {"denetim.bas.aralikta", "denetim.bas.aralik_disi", "denetim.bas.aralik_yok"}
    diller = Path(__file__).parent.parent / "passcrop" / "diller"
    for dil, yasak in (("tr", "kural"), ("en", "rule")):
        metinler = json.loads((diller / f"{dil}.json").read_text(encoding="utf-8"))
        gorunen = [metinler[a] for a in (*anahtarlar, "panel.ozel_notu")] + [v for a, v in metinler.items() if a.startswith(("kilavuz.ozel.", "ozel."))]
        assert not [m for m in gorunen if yasak in m.lower()], f"{dil}: ozel olcunun metinlerinde '{yasak}' sozu gecmez"


def test_hukum_kelimeleri_iki_durumlu():
    durumlar = {bulgular(kod, onayli=True, ayar=Ayar(yakinlik=y))["bas"].durum for kod in OLCULER for y in (0.7, 1.0, 1.4)}
    assert durumlar <= {denetim.ARALIKTA, denetim.ARALIK_DISI, denetim.BILGI}


def test_ortalama_egim_cozunurluk_kadraj_fon():
    iyi = bulgular("gb_pasaport", onayli=True, fon_sapmasi=3.0)
    assert {iyi[k].durum for k in ("ortalama", "egim", "cozunurluk", "kadraj", "fon")} == {denetim.UYGUN}
    assert bulgular("gb_pasaport", True, ayar=Ayar(kaydir_x_mm=2))["ortalama"].durum == denetim.UYARI
    assert bulgular("gb_pasaport", True, ayar=Ayar(donme_derece=4))["egim"].durum == denetim.UYARI
    assert bulgular("gb_pasaport", True, ayar=Ayar(yakinlik=0.3))["kadraj"].durum == denetim.UYARI
    # the background row is an estimate not yet confirmed on photos it was not tuned on: information, never a
    # warning (it is listed, but saving does not ask about it)
    duz_degil = bulgular("gb_pasaport", True, fon_sapmasi=40.0)["fon"]
    assert (duz_degil.durum, duz_degil.anahtar) == (denetim.BILGI, "denetim.fon.bilgi")
    assert bulgular("gb_pasaport", True, fon_sapmasi=denetim.FON_ESIGI)["fon"].durum == denetim.UYGUN, "esik dahil"
    assert "fon" not in bulgular("gb_pasaport", True), "fon olculmediyse satir yok"
    tasan = bulgular("gb_pasaport", True, ayar=Ayar(yakinlik=0.3), fon_sapmasi=3.0)
    assert tasan["kadraj"].durum == denetim.UYARI and "fon" not in tasan, "cerceve fotografin disindaysa fon hukmu yok"
    kucuk_foto = YuzNoktalari((137.0, 210.0), (163.0, 210.0), (150.0, 260.0), (150.0, 187.0))
    olcu = OLCULER["gb_pasaport"]
    cizgi = kirpma.baslangic_cizgisi(kucuk_foto, olcu.bas_tanimi)
    dusuk = {b.kod: b for b in denetim.denetle(olcu, kucuk_foto, cizgi, True, kirpma.yerlestir(kucuk_foto, olcu, cizgi), (300, 400), 300)}
    assert dusuk["cozunurluk"].durum == denetim.UYARI and dusuk["cozunurluk"].alanlar["gereken"] == 413


def test_liste_sirasi_once_bakilacaklar_en_sonda_kaynagin_sarti():
    # in a small window only the top of the list is in view: the long condition of the source used to fill it
    olcu = OLCULER["ca_pasaport"]
    cizgi = kirpma.baslangic_cizgisi(DIK, olcu.bas_tanimi)
    cerceve = kirpma.yerlestir(DIK, olcu, cizgi, Ayar(kaydir_x_mm=45, yakinlik=1.3))  # off centre, out of range, outside
    liste = denetim.denetle(olcu, DIK, cizgi, True, cerceve, (3000, 4000), 300, fon_sapmasi=3.0, yuz_sayisi=2)
    kodlar = [b.kod for b in liste]
    assert kodlar[-1] == "kullanim" and liste[-1].durum == denetim.UYARI, "kaynagin sarti uyari olsa da en sonda"
    bakilacak = {denetim.UYARI, denetim.ARALIK_DISI}
    sayi = sum(1 for b in liste[:-1] if b.durum in bakilacak)
    assert sayi >= 4 and all(b.durum in bakilacak for b in liste[:sayi]), "once fotografa ait uyarilar"
    assert kodlar[:sayi] == ["yuz", "bas", "ortalama", "kadraj"], "grup icinde eski sira korunur"
    assert all(b.durum == denetim.UYGUN for b in liste[sayi:-1])
    sakin = [b.kod for b in denetim.denetle(olcu, DIK, cizgi, False, kirpma.yerlestir(DIK, olcu, cizgi), (3000, 4000), 300)]
    assert sakin[0] == "bas" and sakin[-1] == "kullanim", "uyari yokken bas bulgusu ve bilgi satirlari uygunlardan once"


def test_kullanim_notu_ve_yuz_durumlari():
    ca = bulgular("ca_pasaport", onayli=True)["kullanim"]
    assert ca.durum == denetim.UYARI and "printed at home" in ca.alanlar["alinti"]
    assert bulgular("au_pasaport", True)["kullanim"].durum == denetim.BILGI
    assert bulgular("gb_pasaport", True)["kullanim"].durum == denetim.UYARI
    assert ca.alanlar["olcu"] == "ca_pasaport", "arayuz uyarinin ozetini olcu kodundan bulur"
    assert "kullanim" not in bulgular("icao_genel", True) and "kullanim" not in bulgular("genel_45x60", True)
    assert bulgular("gb_pasaport", True, yuz_sayisi=2)["yuz"].anahtar == "denetim.yuz.birden_cok"
    olcu = OLCULER["gb_pasaport"]
    cerceve = kirpma.yerlestir(DIK, olcu, kirpma.baslangic_cizgisi(DIK, "tepe"))
    yuzsuz = {b.kod: b for b in denetim.denetle(olcu, None, None, False, cerceve, (3000, 4000), 300)}
    assert yuzsuz["yuz"].anahtar == "denetim.yuz.bulunamadi" and "bas" not in yuzsuz


def test_denetim_anahtarlari_dil_dosyasinda():
    import json
    import re
    from pathlib import Path

    paket = Path(__file__).parent.parent / "passcrop"
    kaynak = (paket / "cekirdek" / "denetim.py").read_text(encoding="utf-8")
    anahtarlar = set(re.findall(r'"(denetim\.[a-z_.]+)"', kaynak))
    assert len(anahtarlar) >= 14
    for dil in ("tr", "en"):
        tanimli = set(json.loads((paket / "diller" / f"{dil}.json").read_text(encoding="utf-8")))
        assert anahtarlar <= tanimli, f"{dil}.json eksik: {sorted(anahtarlar - tanimli)}"


# --- baski ---

@pytest.mark.parametrize("w,h,adet", [(50, 60, 2), (35, 45, 4), (51, 51, 2), (50, 70, 2), (45, 60, 3)])
def test_sayfaya_sigan_adet(w, h, adet):
    sayfa = baski.yerlesim(w, h)
    assert len(sayfa.kutular) == adet
    assert {sayfa.genislik_mm, sayfa.yukseklik_mm} == {150.0, 100.0}
    for x, y, kw, kh in sayfa.kutular:
        assert (kw, kh) == (w, h), "fotograf dondurulmez, olceklenmez"
        assert x >= baski.KENAR_MM - 1e-9 and x + kw <= sayfa.genislik_mm - baski.KENAR_MM + 1e-9
        assert y >= baski.KENAR_MM - 1e-9 and y + kh <= sayfa.yukseklik_mm - baski.KENAR_MM - baski.CETVEL_SERIDI_MM + 1e-9


def test_kutular_cakismaz_ve_aralikli():
    sayfa = baski.yerlesim(35, 45)
    xs = sorted({k[0] for k in sayfa.kutular})
    ys = sorted({k[1] for k in sayfa.kutular})
    assert xs[1] - xs[0] == pytest.approx(35 + baski.ARALIK_MM) and ys[1] - ys[0] == pytest.approx(45 + baski.ARALIK_MM)
    sol, sag = min(xs), sayfa.genislik_mm - (max(xs) + 35)
    assert sol == pytest.approx(sag), "izgara yatayda ortali"


def test_cetvel_50_mm_ve_fotograflarin_altinda():
    sayfa = baski.yerlesim(50, 60)
    x, y, boy = sayfa.cetvel
    assert boy == 50.0 and x == pytest.approx((sayfa.genislik_mm - 50) / 2)
    assert y > max(k[1] + k[3] for k in sayfa.kutular) and y < sayfa.yukseklik_mm - baski.KENAR_MM


def test_sigmayan_fotograf_reddedilir():
    with pytest.raises(ValueError):
        baski.yerlesim(160, 120)


# --- baski: several photos and paper sizes (Pro: sheet layout) ---

def test_karisik_yerlesim_kutular_alanda_ve_cakismaz():
    ogeler = [baski.Oge(35, 45, 6), baski.Oge(50, 60, 2), baski.Oge(51, 51, 1)]
    sayfa = baski.karisik_yerlesim(ogeler, baski.KAGITLAR["a4"])
    assert (sayfa.genislik_mm, sayfa.yukseklik_mm) == (210.0, 297.0), "sigiyorsa kagit cevrilmez"
    assert sayfa.icerik == (0,) * 6 + (1,) * 2 + (2,), "her kutu hangi fotografi tasidigini bilir, sira korunur"
    alt_sinir = sayfa.yukseklik_mm - baski.KENAR_MM - baski.CETVEL_SERIDI_MM
    for sira, (x, y, w, h) in enumerate(sayfa.kutular):
        oge = ogeler[sayfa.icerik[sira]]
        assert (w, h) == (oge.genislik_mm, oge.yukseklik_mm), "fotograf olceklenmez, dondurulmez"
        assert x >= baski.KENAR_MM - 1e-9 and x + w <= sayfa.genislik_mm - baski.KENAR_MM + 1e-9
        assert y >= baski.KENAR_MM - 1e-9 and y + h <= alt_sinir + 1e-9, "olcek cizgisinin seridi bos kalir"
    for i, a in enumerate(sayfa.kutular):
        for b in sayfa.kutular[i + 1:]:
            yatay = max(a[0], b[0]) - min(a[0] + a[2], b[0] + b[2])
            dikey = max(a[1], b[1]) - min(a[1] + a[3], b[1] + b[3])
            assert max(yatay, dikey) >= baski.ARALIK_MM - 1e-9, "kutular arasinda kesim payi"
    assert baski.karisik_yerlesim(ogeler, baski.KAGITLAR["a4"]) == sayfa, "ayni girdi ayni yerlesim"


@pytest.mark.parametrize("kagit", sorted(baski.KAGITLAR))
def test_tek_olcude_tam_izgara_ucretsiz_yerlesimle_ayni(kagit):
    # the layout feature and the free 10 x 15 sheet must agree where they overlap
    for w, h in sorted({(o.genislik_mm, o.yukseklik_mm) for o in OLCULER.values()}):
        adet = baski.sigan_adet(w, h, baski.KAGITLAR[kagit])
        if adet == 0:
            continue
        karisik = baski.karisik_yerlesim([baski.Oge(w, h, adet)], baski.KAGITLAR[kagit])
        assert len(karisik.kutular) == adet and set(karisik.icerik) == {0}
        if kagit == "10x15":
            ucretsiz = baski.yerlesim(w, h)
            assert (karisik.genislik_mm, karisik.yukseklik_mm) == (ucretsiz.genislik_mm, ucretsiz.yukseklik_mm)
            assert [v for k in karisik.kutular for v in k] == pytest.approx([v for k in ucretsiz.kutular for v in k])
            assert karisik.cetvel == ucretsiz.cetvel
        with pytest.raises(ValueError, match="sigmiyor"):
            baski.karisik_yerlesim([baski.Oge(w, h, adet + 1)], baski.KAGITLAR[kagit])


def test_kagit_gerekirse_cevrilir_ve_ozel_kagit_sinirli():
    genis = baski.karisik_yerlesim([baski.Oge(120, 60, 1)], (100.0, 150.0))
    assert (genis.genislik_mm, genis.yukseklik_mm) == (150.0, 100.0)
    assert baski.sigan_adet(35, 45, baski.KAGITLAR["a4"]) == 30 and baski.sigan_adet(35, 45, baski.SAYFA_10X15) == 4
    assert baski.ozel_kagit(100, 148) == (100.0, 148.0)
    for olcu in ((49, 100), (100, 501), (0, 0)):
        with pytest.raises(ValueError, match="sinir"):
            baski.ozel_kagit(*olcu)
    for bozuk in ([], [baski.Oge(35, 45, 0)], [baski.Oge(0, 45, 1)]):
        with pytest.raises(ValueError, match="gecersiz"):
            baski.karisik_yerlesim(bozuk, baski.KAGITLAR["a4"])
