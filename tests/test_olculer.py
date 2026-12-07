import copy
import json
import re
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).parent.parent
DOSYA = KOK / "passcrop" / "cekirdek" / "olculer.json"
KANIT = KOK / "deney" / "_veri" / "d5"
# raw copy of the official page each template was read from (deney/d5_kaynak.py keeps them)
KANIT_DOSYASI = {
    "tr_biyometrik": ["tr_nvi.html", "tr_mfa_kuveyt.pdf", "tr_nvi_sss_kimlik.html", "tr_nvi_sss_pasaport.html",
                      "tr_nvi_sss_surucu.html"],
    "us_pasaport": ["us_photos.html"],
    "gb_pasaport": ["uk_photo_requirements.html"],
    "fr_kimlik": ["fr_f10619.html"],
    "ca_pasaport": ["ca_photos.html"],
    "au_pasaport": ["au_embassy_cn.html"],
    "schengen_vize": ["eu_visa_code.html", "../icao_9303_p3_8ed.pdf"],
    "icao_genel": ["../icao_9303_p3_8ed.pdf"],
}


def _kayitlar():
    return json.loads(DOSYA.read_text(encoding="utf-8"))


def _belge():
    return next(k for k in _kayitlar() if k["kod"] == "gb_pasaport")


def test_yuklenir_ve_dokuz_sablon():
    from passcrop.cekirdek.olculer import yukle

    olculer = yukle()
    assert [o.kod for o in olculer] == ["tr_biyometrik", "us_pasaport", "gb_pasaport", "fr_kimlik", "ca_pasaport",
                                        "au_pasaport", "schengen_vize", "icao_genel", "genel_45x60"]
    assert sum(o.tur == "belge" for o in olculer) == 8 and sum(o.tur == "genel" for o in olculer) == 1
    gb = next(o for o in olculer if o.kod == "gb_pasaport")
    assert (gb.genislik_mm, gb.yukseklik_mm, gb.bas_mm, gb.bas_hedef_mm) == (35, 45, (29, 34), 31.5)


@pytest.mark.parametrize("alan", ["kaynak_url", "kontrol_tarihi", "kaynak_alinti", "kullanim_tarama", "kullanim_notu"])
def test_belge_sablonunda_kaynak_alanlari_zorunlu(alan):
    from passcrop.cekirdek.olculer import hatalar

    assert hatalar(_belge()) == []
    eksik = _belge()
    del eksik[alan]
    assert hatalar(eksik), f"{alan} silinince sablon reddedilmeli"
    bos = _belge()
    bos[alan] = "" if alan != "kullanim_notu" else "metin, liste degil"
    assert hatalar(bos), f"{alan} bosken sablon reddedilmeli"


def test_bas_kurali_tanimsiz_ya_da_kaynaksiz_olamaz():
    from passcrop.cekirdek.olculer import hatalar

    for alan in ("bas_hukum", "bas_tanimi", "bas_kaynak_sozu"):
        kayit = _belge()
        del kayit[alan]
        assert hatalar(kayit), alan
    ters = _belge()
    ters["bas_mm"] = [34, 29]
    assert hatalar(ters)
    uydurma = _belge()
    uydurma["bas_tanimi"] = "kafadan"
    assert hatalar(uydurma)
    kuralsiz = _belge()
    del kuralsiz["bas_mm"]
    assert hatalar(kuralsiz), "bas_mm yokken tanim ve hukum kalamaz"


def test_kullanim_notu_durumsuz_olamaz():
    from passcrop.cekirdek.olculer import hatalar

    kayit = _belge()
    kayit["kullanim_durumu"] = None
    assert hatalar(kayit)
    kayit = _belge()
    kayit["kullanim_notu"] = []
    assert hatalar(kayit), "not bosken durum da bos olmali"
    kayit["kullanim_durumu"] = None
    assert hatalar(kayit) == []


def test_genel_olcu_kural_tasiyamaz():
    from passcrop.cekirdek.olculer import hatalar

    genel = {"kod": "genel_45x60", "tur": "genel", "genislik_mm": 45, "yukseklik_mm": 60}
    assert hatalar(genel) == []
    for alan, deger in (("bas_mm", [30, 40]), ("kaynak_url", "https://ornek.gov"), ("kullanim_notu", [])):
        kotu = copy.deepcopy(genel)
        kotu[alan] = deger
        assert hatalar(kotu), alan


def test_bozuk_dosya_yuklenmez(tmp_path):
    from passcrop.cekirdek.olculer import yukle

    kayitlar = _kayitlar()
    kayitlar.append(copy.deepcopy(kayitlar[0]))
    dosya = tmp_path / "olculer.json"
    dosya.write_text(json.dumps(kayitlar), encoding="utf-8")
    with pytest.raises(ValueError, match="tekrar"):
        yukle(dosya)


def test_uyarili_sablonlar_kaynagin_cumlesini_tasir():
    from passcrop.cekirdek.olculer import yukle

    olculer = {o.kod: o for o in yukle()}
    assert olculer["ca_pasaport"].kullanim_durumu == "uyari"
    assert any("printed at home" in n for n in olculer["ca_pasaport"].kullanim_notu)
    assert olculer["fr_kimlik"].kullanim_durumu == "uyari"
    assert any("professionnel habilité" in n for n in olculer["fr_kimlik"].kullanim_notu)
    assert olculer["us_pasaport"].kullanim_durumu == "uyari"
    # the same kind of rule in three sources: the photo may not be altered (found when the raw copies were searched
    # for it; the British and Canadian sentences had been left out of the notes)
    assert any("Do not change your photo using computer software" in n for n in olculer["us_pasaport"].kullanim_notu)
    assert olculer["gb_pasaport"].kullanim_durumu == "uyari"
    assert "unaltered by computer software" in olculer["gb_pasaport"].kullanim_notu
    assert "The photo must not be altered in any way." in olculer["ca_pasaport"].kullanim_notu
    assert olculer["icao_genel"].kullanim_notu == () and olculer["icao_genel"].kullanim_durumu is None
    # Türkiye: the condition is on the registry's FAQ pages, not on the page the size was read from (found 2026-10-13;
    # until then the size carried no warning). One sentence per document: ID card, passport, driving licence.
    tr = olculer["tr_biyometrik"]
    assert tr.kullanim_durumu == "uyari" and tr.kullanim_tarama == "2026-10-13"
    assert "Fotokopi, bilgisayarda çoğaltılan veya biyometrik olmayan fotoğraflar kabul edilmez." in tr.kullanim_notu
    assert sum("bilgisayarda çoğaltılan" in n for n in tr.kullanim_notu) == 3 == len(tr.kullanim_kaynak_url)
    assert all(a.startswith("https://www.nvi.gov.tr/sss-") for a in tr.kullanim_kaynak_url)
    assert all(not o.kullanim_kaynak_url for kod, o in olculer.items() if kod != "tr_biyometrik"), "oburlerinde sart, olcunun sayfasinda"
    assert olculer["tr_biyometrik"].bas_hukum == "bilgi", "NVI rakam vermiyor: TR'de bas bandi hukum degil bilgi"
    assert olculer["schengen_vize"].bas_hukum == "bilgi", "tuzuk 9303 Part 1 6. baskiya atif yapar, rakamlar Part 3 8. baskidan"


def test_uyarili_her_olcunun_ozeti_ve_ayni_aciklamasi_var():
    # A warning quoted in English or French is summed up in one sentence of ours in every interface language; the
    # sizes whose source forbids altering the photo all carry the same remark on what the program does.
    import json

    from passcrop.cekirdek.olculer import yukle

    uyarili = [o.kod for o in yukle() if o.kullanim_durumu == "uyari"]
    assert sorted(uyarili) == ["ca_pasaport", "fr_kimlik", "gb_pasaport", "tr_biyometrik", "us_pasaport"]
    for dil, etiket in (("tr", "Özet: "), ("en", "Summary: ")):
        metinler = json.loads((KOK / "passcrop" / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
        for kod in uyarili:
            ozet = metinler.get(f"sablon.{kod}.ozet", "")
            assert ozet.startswith(etiket) and ozet.count(".") == 1 and ozet.endswith("."), f"{dil} {kod}: tek cumle"
        fazla = [a for a in metinler if a.startswith("sablon.") and a.endswith(".ozet") and a.split(".")[1] not in uyarili]
        assert not fazla, f"ozet yalniz uyarili olcude: {fazla}"
        aciklamalar = {metinler[f"sablon.{kod}.sart_notu"] for kod in ("us_pasaport", "gb_pasaport", "ca_pasaport")}
        assert len(aciklamalar) == 1, f"{dil}: degisikligi yasaklayan uc olcude ayni aciklama"
        sart_notlari = {a.split(".")[1] for a in metinler if a.startswith("sablon.") and a.endswith(".sart_notu")}
        assert sart_notlari <= set(uyarili), "sart aciklamasi yalniz sarti gorunen (uyarili) olcude: panelde sarttan sonra durur"


def test_turkiye_sarti_hicbir_dilde_ve_hicbir_metinde_yorumlanmaz():
    # What "reproduced on a computer" covers is never said, in either language, in the interface or in the help:
    # the texts repeat the source and send the user to the office they apply to (manager, 2026-10-13).
    import json

    yorum = re.compile(r"kapsa|evde|yazıcı|covers?\b|at home|home[- ]print|\bprinter", re.I)
    for dil, kurum in (("tr", "kuruma sorun"), ("en", "office you apply to")):
        metinler = json.loads((KOK / "passcrop" / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
        parcalar = [metinler["sablon.tr_biyometrik.ozet"], metinler["sablon.tr_biyometrik.sart_notu"]]
        yardim = KOK / "passcrop" / "yardim" / dil
        sablonlar = re.sub(r"\s+", " ", (yardim / "sablonlar.md").read_text(encoding="utf-8"))
        parcalar += re.findall(r"- \*\*Türkiye:\*\* (.+?)(?= - \*\*)", sablonlar)
        sss = re.sub(r"\s+", " ", (yardim / "sss.md").read_text(encoding="utf-8"))
        parcalar += [c for c in re.split(r"(?<=\.) ", sss) if "Türkiye" in c and re.search("fotokopi|photocop", c, re.I)]
        assert len(parcalar) == 4, (dil, len(parcalar))
        for parca in parcalar:
            assert not yorum.search(parca), f"{dil}: {yorum.search(parca).group()!r} / {parca[:60]}"
        assert kurum in metinler["sablon.tr_biyometrik.sart_notu"] and kurum in parcalar[2] and kurum in parcalar[3], dil


def test_ozel_olcu_dogrulama_ve_geri_okuma():
    # P3: a size the user types in. It carries no source and no rule field; the head range is optional.
    from passcrop.cekirdek.olculer import Olcu, ozel_kayit, ozel_olcu

    aralikli = ozel_olcu("ozel_1", {"ad": "  Öğrenci kartı ", "genislik_mm": 30, "yukseklik_mm": 40,
                                    "bas_mm": [24, 28], "bas_tanimi": "tepe_sac_haric"})
    assert aralikli == Olcu("ozel_1", "ozel", 30.0, 40.0, (24.0, 28.0), "kural", "tepe_sac_haric", ad="Öğrenci kartı")
    assert not aralikli.kaynak_url and not aralikli.kaynak_alinti and aralikli.kullanim_notu == () and not aralikli.bas_kaynak_sozu
    yalin = ozel_olcu("ozel_2", {"ad": "Vize 40x50", "genislik_mm": 40.0, "yukseklik_mm": 50.0})
    assert yalin.bas_mm is None and yalin.bas_hukum is None and yalin.bas_tanimi is None and yalin.tur == "ozel"
    for olcu in (aralikli, yalin):
        assert ozel_olcu(olcu.kod, ozel_kayit(olcu)) == olcu, "saklanan kayit ayni olcuyu geri verir"

    gecerli = {"ad": "x", "genislik_mm": 35, "yukseklik_mm": 45}
    for degisen, alan in (({"ad": "   "}, "ad"), ({"ad": "a" * 41}, "ad"), ({"ad": 5}, "ad"),
                          ({"genislik_mm": 9.9}, "boyut"), ({"yukseklik_mm": 200.1}, "boyut"), ({"genislik_mm": "35"}, "boyut"),
                          ({"genislik_mm": True}, "boyut"),
                          ({"bas_mm": [30, 30], "bas_tanimi": "tepe"}, "bas"), ({"bas_mm": [30, 45], "bas_tanimi": "tepe"}, "bas"),
                          ({"bas_mm": [0, 30], "bas_tanimi": "tepe"}, "bas"), ({"bas_mm": [30], "bas_tanimi": "tepe"}, "bas"),
                          ({"bas_mm": [30, 36]}, "tanim"), ({"bas_mm": [30, 36], "bas_tanimi": "kafa"}, "tanim")):
        with pytest.raises(ValueError, match=f"^{alan}$"):
            ozel_olcu("ozel_3", gecerli | degisen)
    with pytest.raises(ValueError, match="^kod$"):
        ozel_olcu("tr_biyometrik", gecerli)  # a user's size can never take the code of a document size


def test_ozel_tur_olculer_dosyasina_giremez():
    from passcrop.cekirdek.olculer import hatalar

    assert any("tur" in h for h in hatalar({"kod": "ozel_1", "tur": "ozel", "genislik_mm": 35, "yukseklik_mm": 45}))


def test_her_sablon_proje_md_tablosunda():
    proje = (KOK / "proje.md").read_text(encoding="utf-8")
    for k in _kayitlar():
        if k["tur"] == "belge":
            for tam in (k["kaynak_url"], *k.get("kullanim_kaynak_url", [])):
                adres = re.sub(r"^https://(www\.)?", "", tam)
                assert adres in proje, f"{k['kod']}: {adres} proje.md D5 tablosunda yok"


def _sik(metin: str) -> str:
    return re.sub(r"\s+", "", metin)


def _kanit_metni(dosya: Path) -> str:
    sys.path.insert(0, str(KOK / "deney"))
    try:
        if dosya.suffix == ".pdf":
            from pdf_metin import sayfalar

            return "\n".join(sayfalar(dosya.read_bytes()))
        from d5_kaynak import metne_cevir

        return metne_cevir(dosya.read_bytes())
    finally:
        sys.path.remove(str(KOK / "deney"))


@pytest.mark.parametrize("kod", sorted(KANIT_DOSYASI))
def test_alintilar_ham_kaynakta_kelimesi_kelimesine(kod):
    # every quoted sentence must be found in the raw copy of the official page (white space aside)
    kayit = next(k for k in _kayitlar() if k["kod"] == kod)
    metin = _sik("\n".join(_kanit_metni(KANIT / ad) for ad in KANIT_DOSYASI[kod]))
    alintilar = kayit["kaynak_alinti"].split(" | ") + list(kayit["kullanim_notu"]) + [kayit.get("bas_kaynak_sozu", "")]
    alintilar += kayit.get("ek_kaynak_alinti", "").split(" | ")
    bulunamayan = [a for a in alintilar if a and _sik(a).rstrip(".") not in metin]
    assert not bulunamayan, f"{kod}: ham kaynakta yok: {bulunamayan}"


def test_kanit_haritasi_butun_belge_sablonlarini_kapsar():
    assert set(KANIT_DOSYASI) == {k["kod"] for k in _kayitlar() if k["tur"] == "belge"}


def test_her_kanit_dosyasinin_adresi_kayitta_yazar():
    # a sentence quoted from a page must have that page's address in the record: one raw copy per address. Taking
    # kullanim_kaynak_url out of the Türkiye record leaves three raw copies without an address, and this fails.
    for k in _kayitlar():
        if k["tur"] == "belge":
            adres_sayisi = 1 + ("ek_kaynak_url" in k) + len(k.get("kullanim_kaynak_url", []))
            assert len(KANIT_DOSYASI[k["kod"]]) == adres_sayisi, k["kod"]
    for dosya in (d for adlar in KANIT_DOSYASI.values() for d in adlar):
        assert (KANIT / dosya).is_file(), dosya


def test_kullanim_kaynak_adresi_bicimi():
    from passcrop.cekirdek.olculer import hatalar

    tr = next(k for k in _kayitlar() if k["kod"] == "tr_biyometrik")
    assert hatalar(tr) == []
    for bozuk in ("https://www.nvi.gov.tr/sss-kimlik-karti", [], ["http://www.nvi.gov.tr/sss"], [5], ["https://"], ["https://nvi"],
                  ["https://www.nvi.gov.tr/sss-kimlik-karti"] * 2):
        assert any("kullanim_kaynak_url" in h for h in hatalar(tr | {"kullanim_kaynak_url": bozuk})), bozuk
    notsuz = tr | {"kullanim_notu": [], "kullanim_durumu": None}
    assert any("kullanim_kaynak_url" in h for h in hatalar(notsuz)), "sart yokken sart adresi verilmez"
    genel = {"kod": "genel_x", "tur": "genel", "genislik_mm": 40, "yukseklik_mm": 50, "kullanim_kaynak_url": ["https://ornek.gov"]}
    assert any("kullanim_kaynak_url" in h for h in hatalar(genel)), "genel olcu kaynak alani tasimaz"
