from pathlib import Path

from PySide6.QtGui import QPalette

PAKET = Path(__file__).parent.parent / "passcrop"


def test_tema_ayari_paleti_degistirir(uygulama):
    from passcrop.arayuz.ayarlar_penceresi import tema_uygula

    try:
        tema_uygula("koyu")
        uygulama.processEvents()
        assert uygulama.palette().color(QPalette.ColorRole.Window).lightness() < 128
        tema_uygula("acik")
        uygulama.processEvents()
        assert uygulama.palette().color(QPalette.ColorRole.Window).lightness() >= 128
    finally:
        tema_uygula("sistem")
        uygulama.processEvents()


def test_kodda_sabit_renk_ve_stil_sayfasi_yok():
    # colour comes from the shared theme only; a stylesheet on a long-lived widget keeps the old colour after a
    # theme change
    import re

    hatalar = []
    for dosya in PAKET.rglob("*.py"):
        if "gelkansoft_tema" in dosya.parts:
            continue
        metin = dosya.read_text(encoding="utf-8")
        # QColor(<theme token>) is fine; a colour written as a literal (hex, numbers, a Qt constant) is not
        if re.search(r"#[0-9A-Fa-f]{6}\b", metin) or "setStyleSheet" in metin or re.search(r"QColor\(\s*[\"'\d]|QColor\(\s*Qt\.", metin):
            hatalar.append(dosya.name)
    assert not hatalar, f"sabit renk ya da stil sayfasi: {hatalar}"


def test_bosluklar_dordun_kati_en_cok_uc_yazi_boyutu(tr, uygulama, tmp_path, monkeypatch):
    # visual checklist 5.15.6: gaps come from the design tokens (the style's own defaults are 9 and 6 px, measured)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialogButtonBox, QLayout, QMainWindow, QStackedWidget, QStatusBar, QWidget

    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere
    from passcrop.arayuz.ayarlar_penceresi import AyarlarPenceresi
    from passcrop.arayuz.hakkinda import HakkindaPenceresi
    from passcrop.arayuz.yardim_penceresi import YardimPenceresi

    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    qt_ici = (QMainWindow, QStatusBar, QDialogButtonBox, QStackedWidget)  # layouts Qt builds for its own widgets
    for sinif in (AnaPencere, AyarlarPenceresi, HakkindaPenceresi, YardimPenceresi):
        pencere = sinif()
        try:
            pencere.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            pencere.move(-4000, -4000)
            pencere.show()
            if sinif is AnaPencere:
                pencere._sayfalar.setCurrentIndex(1)
            uygulama.processEvents()
            denetlenen = 0
            for duzen in pencere.findChildren(QLayout):
                sahip = duzen.parentWidget()
                if isinstance(sahip, qt_ici):
                    continue
                k = duzen.contentsMargins()
                degerler = (k.left(), k.top(), k.right(), k.bottom(), duzen.spacing())
                assert all(v >= 0 and v % 4 == 0 for v in degerler), f"{sinif.__name__}/{type(sahip).__name__}: {degerler}"
                denetlenen += 1
            assert denetlenen >= 1
            boyutlar = {round(w.font().pointSizeF(), 1) for w in pencere.findChildren(QWidget) if w.isVisibleTo(pencere)}
            assert len(boyutlar) <= 3, f"{sinif.__name__}: {boyutlar}"
        finally:
            pencere.close()
