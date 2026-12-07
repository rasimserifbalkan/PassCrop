import pytest

UCRETSIZ = {"sablonlar", "otomatik_hizalama", "elle_duzeltme", "denetim", "fotograf_kaydet", "baski_sayfasi"}
PRO = {"sayfa_yerlesimi", "pdf_cikti", "ozel_olcu", "toplu_islem"}  # the four decided on 2026-10-12


def test_her_ozelligin_karari_var():
    from passcrop.ozellikler import PRO_GEREKIR, Ozellik

    assert set(PRO_GEREKIR) == set(Ozellik), "her ozellik tabloda tam bir kez yer alir"
    assert {o.value for o, pro in PRO_GEREKIR.items() if not pro} == UCRETSIZ, "ucretsiz verilen ucretsiz kalir"
    assert {o.value for o, pro in PRO_GEREKIR.items() if pro} == PRO, "tabloda yalniz kodu calisan Pro ozelligi durur"


def test_lisanssiz_programda_tum_ozellikler_acik(monkeypatch):
    from passcrop import ozellikler

    monkeypatch.setattr(ozellikler, "_pro_sorgula", None)
    assert ozellikler.pro_mu() is True
    for ozellik in ozellikler.Ozellik:
        assert ozellikler.acik_mi(ozellik) is True, ozellik


def test_pro_karari_tek_yerden_sorulur(monkeypatch):
    from passcrop import ozellikler

    monkeypatch.setattr(ozellikler, "_pro_sorgula", None)
    ozellikler.kaydet_pro_sorgula(lambda: True)
    assert ozellikler.pro_mu() is True
    assert all(ozellikler.acik_mi(o) for o in ozellikler.Ozellik)


def test_pro_sayfasinin_sayilari_ve_cumlesi_karar_kaydiyla_ayni():
    # the price is written once in the code; the user's decision is recorded in satis/surumler.md
    import json
    import re
    from pathlib import Path

    from passcrop import ozellikler

    kok = Path(__file__).parent.parent
    surumler_yolu = kok / "satis" / "surumler.md"
    if not surumler_yolu.exists():
        pytest.skip("satis/surumler.md is not present in open-source checkout")
    kayit = surumler_yolu.read_text(encoding="utf-8")
    fiyat = re.search(r"Fiyat: \*\*(\d+),(\d\d) USD\*\* tek seferlik · (\d+) bilgisayar · bütün 1\.x güncellemeleri · (\d+) gün", kayit)
    assert fiyat, "karar kaydinda fiyat satiri bulunamadi"
    assert f"{fiyat[1]}.{fiyat[2]}" == ozellikler.PRO_FIYATI_USD
    assert (int(fiyat[3]), int(fiyat[4])) == (ozellikler.CIHAZ_SAYISI, ozellikler.IADE_GUNU) == (3, 14)
    cumle = re.search(r'Pro tek cümleyle: "([^"]+)"', kayit)[1]
    tr = json.loads((kok / "passcrop" / "diller" / "tr.json").read_text(encoding="utf-8"))
    assert tr["pro_sayfa.deger"] == cumle, "Pro cumlesi karar kaydindakiyle ayni"


def test_her_ozelligin_adi_pro_olanin_faydasi_ve_yardim_konusu_var():
    import json
    from pathlib import Path

    from passcrop.arayuz.yardim_penceresi import KONULAR
    from passcrop.ozellikler import PRO_GEREKIR, YARDIM_KONUSU, Ozellik, pro_ozellikleri, ucretsiz_ozellikler

    assert set(YARDIM_KONUSU) == set(pro_ozellikleri()) and set(YARDIM_KONUSU.values()) <= set(KONULAR)
    assert pro_ozellikleri() + ucretsiz_ozellikler() == tuple(sorted(Ozellik, key=lambda o: not PRO_GEREKIR[o]))
    for dil in ("tr", "en"):
        metinler = json.loads((Path(__file__).parent.parent / "passcrop" / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
        assert {a for a in metinler if a.startswith("ozellik.") and a.endswith(".ad")} == {f"ozellik.{o.value}.ad" for o in Ozellik}
        assert ({a for a in metinler if a.startswith("ozellik.") and a.endswith(".fayda")}
                == {f"ozellik.{o.value}.fayda" for o in pro_ozellikleri()}), f"{dil}: fayda cumlesi yalniz Pro ozelliginde"


@pytest.mark.parametrize("pro", [False, True])
def test_ucretsiz_ozellik_lisans_durumuna_bakmaz(monkeypatch, pro):
    from passcrop import ozellikler

    monkeypatch.setattr(ozellikler, "_pro_sorgula", lambda: pro)
    assert all(ozellikler.acik_mi(o) for o in ozellikler.Ozellik if o.value in UCRETSIZ)
