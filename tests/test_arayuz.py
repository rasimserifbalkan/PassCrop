import logging

import pytest
from PySide6.QtWidgets import QLabel, QPushButton


def _erisim_tusu(metin: str) -> str:
    konum = metin.replace("&&", "").find("&")
    return metin.replace("&&", "")[konum + 1].lower() if konum >= 0 else ""


@pytest.fixture(params=["tr", "en"])
def pencere(request, uygulama):
    from passcrop.arayuz.ana_pencere import AnaPencere
    from passcrop.ceviri import yukle

    yukle(request.param)
    p = AnaPencere()
    yield p
    p.close()
    yukle("en")


def test_menu_cubugu_standart_sirada(pencere):
    from passcrop.ceviri import D

    menuler = [e.menu() for e in pencere.menuBar().actions()]
    assert [m.title() for m in menuler] == [D("menu.dosya"), D("menu.araclar"), D("menu.yardim")]
    dosya, araclar, yardim = ([e for e in m.actions() if not e.isSeparator()] for m in menuler)
    assert dosya[-1].text() == D("menu.dosya.cikis")
    assert araclar[-1].text() == D("menu.araclar.ayarlar")
    assert yardim[0].text() == D("menu.yardim.kilavuz") and yardim[0].shortcut().toString() == "F1"
    assert yardim[-1].text() == D("menu.yardim.hakkinda"), "Hakkinda Yardim menusunun sonunda"

    assert [e.text() for e in dosya[:-1]] == [D("menu.dosya.ac"), D("menu.dosya.coklu_ac"),
                                              D("menu.dosya.fotograf_kaydet"), D("menu.dosya.sayfa_kaydet"),
                                              D("menu.dosya.yerlesim"), D("menu.dosya.hepsini_kaydet")]
    assert [e.text() for e in araclar[:-1]] == [D("menu.araclar.ozel_ekle"), D("menu.araclar.ozel_sil")]
    assert [e.text() for e in yardim] == [D("menu.yardim.kilavuz"), D("menu.yardim.sss"), D("pro.al"),
                                          D("menu.yardim.log_klasoru"), D("menu.yardim.destek"), D("menu.yardim.hakkinda")]
    for eylem in dosya[:-1] + araclar[:-1]:
        gorunen = getattr(eylem, "satir_metni", eylem.text())  # a locked row shows the command's own text
        assert gorunen.endswith("…"), "pencere acan ya da soru soran komut uc nokta alir"
    for eylem in [dosya[-1], araclar[-1]] + yardim:
        assert not eylem.text().endswith(("…", "...")), "ek bilgi istemeyen komut uc nokta almaz"
    assert araclar[0].isEnabled() and not araclar[1].isEnabled(), \
        "ozel olcu ekleme acik; silme secili ozel olcu yokken pasif"
    assert [e.isEnabled() for e in dosya[:-1]] == [True, True, False, False, False, False], \
        "fotograf veya kuyruk acilmadan kaydetme/yerlesim komutlari pasif"


def test_erisim_tuslari_var_ve_tekrarsiz(pencere):
    cubuk = [e.text() for e in pencere.menuBar().actions()]
    gruplar = [cubuk] + [[e.text() for e in a.menu().actions() if not e.isSeparator()]
                         for a in pencere.menuBar().actions()]
    for grup in gruplar:
        tuslar = [_erisim_tusu(m) for m in grup]
        assert all(tuslar), f"erisim tusu eksik: {grup}"
        assert len(set(tuslar)) == len(tuslar), f"ayni menude tekrar eden erisim tusu: {grup}"


def test_kodu_olmayan_komut_gosterilmez(pencere):
    # A window without a licence watcher has no licence window to open: no "Licence..." command, no edition label,
    # nothing for "I already have a key" (the program itself always starts with a watcher: tests/test_lisans_akisi).
    # The four Pro commands are in the code, so they are shown: locked, each with the shared badge, and the badge
    # is nowhere else.
    from passcrop.arayuz.gelkansoft_tema import ProRozeti

    # without the access-key mark: "L&isans…" must be found as "lisans"
    metinler = " ".join(e.text().replace("&", "").lower() for a in pencere.menuBar().actions() for e in a.menu().actions())
    assert "lisans" not in metinler and "licen" not in metinler and "anahtar" not in metinler and "key" not in metinler
    assert pencere.lisans is None and not hasattr(pencere, "_lisans_etiketi")
    pencere.lisans_ac()  # nothing to open: the safety net of conftest would fail the test if a dialog appeared
    assert len(pencere.findChildren(ProRozeti)) == 0


def test_pencere_en_kucuk_boyut_ve_bos_durum(pencere):
    from passcrop.ceviri import D

    assert pencere.minimumWidth() >= 640 and pencere.minimumHeight() >= 480
    assert pencere.windowTitle() == "PassCrop"
    assert any(e.text() == D("ana.bos") for e in pencere.findChildren(QLabel))
    assert pencere.styleSheet() == ""


def test_kapanis_cikis_sebebini_yazar(uygulama, caplog):
    from passcrop.arayuz.ana_pencere import AnaPencere

    kok = logging.getLogger("passcrop")
    onceki = kok.propagate
    kok.propagate = True  # caplog listens on the root logger
    try:
        with caplog.at_level(logging.INFO, logger="passcrop"):
            p = AnaPencere()
            p.close()
    finally:
        kok.propagate = onceki
    assert "cikis sebep=pencere_menusu" in caplog.text


def test_hakkinda_surum_ve_baglantilar(tr):
    from passcrop import SURUM
    from passcrop.arayuz.hakkinda import HakkindaPenceresi

    p = HakkindaPenceresi()
    try:
        metin = " ".join(e.text() for e in p.findChildren(QLabel))
        assert f"Sürüm {SURUM}" in metin and "© " in metin and "Gelkansoft" in metin
        assert "https://gelkansoft.com/tr/passcrop/gizlilik.html" in metin
        assert "https://gelkansoft.com/tr/passcrop/lisanslar.html" in metin
        assert "mailto:support@gelkansoft.com" in metin
        assert {d.text() for d in p.findChildren(QPushButton)} == {"Log klasörünü aç", "Kapat"}
    finally:
        p.close()


def test_uygulama_simgesi_butun_boyutlarda_cizilir_ve_ico_ayni_boyutlari_tasir(uygulama):
    # the window icon is drawn from the SVG araclar/simge.py wrote: an SVG Qt cannot read would give an empty icon
    # without a word; the icon of the exe and the installer carries the same sizes
    import struct
    from pathlib import Path

    from passcrop.arayuz.uygulama_simgesi import BOYUTLAR, uygulama_simgesi

    simge = uygulama_simgesi()
    assert sorted(b.width() for b in simge.availableSizes()) == sorted(BOYUTLAR)
    resim = simge.pixmap(32, 32).toImage()
    assert resim.pixelColor(resim.width() // 2, resim.height() // 10).alpha() == 255, "cerceve dolu"
    assert resim.pixelColor(0, 0).alpha() == 0, "kose yuvarlak, zemin saydam"
    ico = (Path(__file__).parent.parent / "araclar" / "simge.ico").read_bytes()
    adet = struct.unpack("<HHH", ico[:6])[2]
    assert sorted(ico[6 + 16 * i] or 256 for i in range(adet)) == sorted(BOYUTLAR)


def test_ayarlar_temayi_kaydeder_ve_uygular(tr, uygulama, tmp_path, monkeypatch):
    from PySide6.QtGui import QPalette

    from passcrop import ayarlar
    from passcrop.arayuz.ayarlar_penceresi import AyarlarPenceresi, tema_uygula

    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    p = AyarlarPenceresi()
    try:
        assert p._dil.count() == 3 and p._tema.count() == 3
        p._tema.setCurrentIndex(p._tema.findData("koyu"))
        p._kaydet()  # language unchanged: no restart message
        uygulama.processEvents()
        assert uygulama.palette().color(QPalette.ColorRole.Window).lightness() < 128
        ayarlar.yukle()
        assert ayarlar.al("tema") == "koyu" and ayarlar.al("dil") == "sistem"
    finally:
        p.close()
        tema_uygula("sistem")
        uygulama.processEvents()
