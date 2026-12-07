"""The compiled program checking itself (smoke test of the build, proje-baslama-talimatlari.md 8.2 step 3):
`PassCrop.exe --oz-denetim <folder>`.

Pattern taken from CsvDrill (csvdrill/oz_denetim.py, read 2026-10-13); this file is PassCrop's own.

Without a window and only inside the given folder:
  paket          what must be in the package: languages, every help topic, the sizes, the theme icons, the two
                 models with the digests of the licence table, the Qt pieces (platform, style, SVG icons, the
                 translation of Qt's own buttons)
  model          both models load from wherever the program is installed and run on an empty picture; if the folder
                 holds `yuz.jpg` (the build puts a synthetic face there), one face must be found in it
  ucretsiz       the free jobs: frame, single photo as a JPEG with its print resolution, the 10 x 15 sheet, checklist
  pro_girisleri  the six Pro entry points (Katman 3, tasks/katman3.md) agree with the licence: while Pro is off (the
                 smoke test runs unlicensed) all refuse and write nothing, while it is on all work
  katman3        compiled program only: with the one Pro question made to say "yes" the second proof still refuses
                 all six unless a valid certificate is there (U-KOR-03 shown in the real exe)
  lisans_penceresi  the Licence window's "Activate key" button is wired in this program: click -> watcher -> window
                 message, with a text that is no key (nothing is sent: the request function is replaced by a counter)
  kanit_suresi   if the folder holds the shared test vectors (`vektorler.json`): what the pieces of the second
                 proof cost here (reading the licence file, verifying a signature, the machine digest)

The result is `<folder>/oz_denetim.json`; exit code 0 = every step passed. No file of the user is touched; no
connection is opened (the licence is judged from the file, nothing is activated or renewed).
"""
from __future__ import annotations

import hashlib
import json
import logging
import statistics
import struct
import time
from pathlib import Path

from passcrop import SURUM

_log = logging.getLogger(__name__)
_SERI, _TEKRAR = 3, 20  # the timing of the second proof: series x calls (deney/d14: the tool before the verdict)
_PENCERE_BEKLEME = 20.0  # seconds the licence window check waits for each answer of the watcher


def _adim(sonuc: dict, ad: str, islev) -> None:
    bas = time.perf_counter()
    try:
        deger = islev()
        sonuc[ad] = {"tamam": bool(deger), "ms": round((time.perf_counter() - bas) * 1000)}
    except Exception as hata:  # noqa: BLE001 - the check records every step; the type goes to the log and the result
        sonuc[ad] = {"tamam": False, "hata": type(hata).__name__}
        _log.error("oz denetim adim=%s tur=%s", ad, type(hata).__name__)


def _paket(s: dict) -> bool:
    import PySide6
    from PySide6.QtCore import QCoreApplication, QLibraryInfo

    from passcrop.arayuz.yardim_penceresi import KONULAR
    from passcrop.cekirdek import olculer
    from passcrop.sistem import algilama

    kok = Path(__file__).resolve().parent
    dosyalar = [kok / "diller" / "tr.json", kok / "diller" / "en.json", kok / "cekirdek" / "olculer.json",
                kok / "arayuz" / "simge.svg", *(kok / "yardim" / dil / f"{konu}.md" for dil in ("tr", "en") for konu in KONULAR)]
    eksik = [p.relative_to(kok).as_posix() for p in dosyalar if not p.is_file()]
    if not any((kok / "arayuz" / "gelkansoft_tema" / "simgeler").glob("*.svg")):
        eksik.append("arayuz/gelkansoft_tema/simgeler")
    for ad, beklenen in algilama.MODEL_OZETLERI.items():
        yol = algilama.MODELLER / ad
        if not yol.is_file() or hashlib.sha256(yol.read_bytes()).hexdigest() != beklenen:
            eksik.append(f"model:{ad}")
    if not eksik:
        s["olcu_sayisi"] = len(olculer.yukle())
    # where Qt looks for plug-ins: from source QLibraryInfo; in a Nuitka standalone folder PySide6/qt-plugins, which
    # Nuitka hands to Qt as library paths (QLibraryInfo does not point there)
    yollar = [Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)), *(Path(y) for y in QCoreApplication.libraryPaths()),
              Path(PySide6.__file__).parent / "qt-plugins"]
    for ad, desen in (("platform", "platforms/qwindows*.dll"), ("stil", "styles/*.dll"), ("svg_simge", "iconengines/qsvgicon*.dll"),
                      ("svg", "imageformats/qsvg*.dll")):
        if not any(list(y.glob(desen)) for y in yollar if y.is_dir()):
            eksik.append(f"qt:{ad}")
    ceviriler = [Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)), Path(PySide6.__file__).parent / "translations"]
    if not any((y / "qtbase_tr.qm").is_file() for y in ceviriler):
        eksik.append("qt:qtbase_tr.qm")
    s["paket_eksik"] = eksik
    return not eksik


def _model(s: dict, klasor: Path, algilayici) -> bool:
    import numpy as np

    from passcrop.sistem import goruntu

    bos = algilayici.algila(np.full((480, 360, 3), 128, np.uint8))
    s["bos_goruntude_yuz"] = bos is not None
    yuz = klasor / "yuz.jpg"
    if yuz.is_file():
        bulunan = algilayici.algila(goruntu.oku(yuz))
        s["yuz_sayisi"] = bulunan.yuz_sayisi if bulunan else 0
        return bos is None and s["yuz_sayisi"] == 1
    return bos is None


def _ucretsiz(s: dict, klasor: Path) -> bool:
    import cv2
    import numpy as np

    from passcrop.arayuz.oturum import Oturum
    from passcrop.cekirdek import baski, olculer
    from passcrop.cekirdek.birim import mm_px
    from passcrop.sistem import goruntu

    olcu = next(o for o in olculer.yukle() if o.kod == "icao_genel")
    bgr = np.full((1600, 1200, 3), 200, np.uint8)
    oturum = Oturum(yol=klasor / "girdi.jpg", genislik=1200, yukseklik=1600, yuz=None, yuz_sayisi=0, olcu=olcu)
    foto = goruntu.fotograf(bgr, oturum.cerceve(), 300)
    goruntu.jpg_yaz(foto, klasor / "tek.jpg", 300)
    sayfa = baski.yerlesim(olcu.genislik_mm, olcu.yukseklik_mm)
    goruntu.jpg_yaz(goruntu.sayfa_ciz(foto, sayfa, 300), klasor / "sayfa.jpg", 300)

    def boyut(ad: str) -> tuple[int, int]:
        h, w = cv2.imdecode(np.frombuffer((klasor / ad).read_bytes(), np.uint8), cv2.IMREAD_COLOR).shape[:2]
        return w, h

    veri = (klasor / "tek.jpg").read_bytes()
    dpi = struct.unpack(">HH", veri[14:18]) if veri[6:11] == b"JFIF\x00" and veri[13] == 1 else None
    s["tek"], s["sayfa"], s["dpi"] = boyut("tek.jpg"), boyut("sayfa.jpg"), dpi
    return (s["tek"] == (mm_px(olcu.genislik_mm, 300), mm_px(olcu.yukseklik_mm, 300)) and dpi == (300, 300)
            and s["sayfa"] == (mm_px(sayfa.genislik_mm, 300), mm_px(sayfa.yukseklik_mm, 300)) and bool(oturum.bulgular(0.0)))


def _pro_girisleri(klasor: Path, girdi: Path, algilayici) -> dict[str, bool]:
    """The six Pro entry points (Katman 3) with the smallest job each, writing into `klasor`: entry -> refused?
    An entry that is not refused must have done its job; any error other than the refusal goes up."""
    import numpy as np

    from passcrop.arayuz import toplu
    from passcrop.arayuz.oturum import Oturum
    from passcrop.cekirdek import baski, olculer
    from passcrop.cekirdek.birim import mm_px
    from passcrop.sistem import goruntu
    from passcrop.sistem.goruntu import GoruntuHatasi

    belge = next(o for o in olculer.yukle() if o.kod == "icao_genel")
    ozel = olculer.ozel_olcu("ozel_1", {"ad": "oz denetim", "genislik_mm": 30, "yukseklik_mm": 40})
    foto = np.full((mm_px(45, 300), mm_px(35, 300), 3), 128, np.uint8)
    karisik = baski.karisik_yerlesim([baski.Oge(35, 45, 2)], baski.KAGITLAR["13x18"])

    def oturum(olcu) -> Oturum:
        return Oturum(yol=girdi, genislik=600, yukseklik=800, yuz=None, yuz_sayisi=0, olcu=olcu)

    def pdf_yaz() -> bool:
        goruntu.pdf_yaz([foto], karisik, klasor / "sayfa.pdf", 300)
        return (klasor / "sayfa.pdf").read_bytes().startswith(b"%PDF")

    def sablon_sec() -> bool:
        o = oturum(belge)
        o.sablon_sec(ozel)
        return o.olcu is ozel

    girisler = {
        "sayfa_ciz": lambda: goruntu.sayfa_ciz([foto], karisik, 300).ndim == 3,
        "pdf_yaz": pdf_yaz,
        "yeni_dosyaya_yaz": lambda: goruntu.yeni_dosyaya_yaz(b"oz denetim", klasor, "toplu").read_bytes() == b"oz denetim",
        "hazirla": lambda: bool(toplu.hazirla(toplu.KuyrukOgesi(girdi), belge, 300, algilayici).jpeg),
        "oturum_kur": lambda: oturum(ozel).olcu is ozel,
        "sablon_sec": sablon_sec,
    }
    reddedilen = {}
    for ad, islev in girisler.items():
        try:
            if not islev():
                raise RuntimeError(ad)  # let through but did not do its job: the step fails, by type and name
            reddedilen[ad] = False
        except GoruntuHatasi as hata:
            if hata.kod != "pro":
                raise
            reddedilen[ad] = True
    return reddedilen


def _lisans_penceresi(s: dict) -> bool:
    """The Licence window's "Activate key" button is wired in THIS program (compiled or not): the window is built
    (never shown), a text that is not a key of this product is put in the field, the button is clicked, and the click
    must reach the watcher's worker and come back to the window as the message "not this program's key". The shared
    client's request function is replaced by one that counts, so nothing can leave and the count must stay 0 (an
    invalid key is turned away offline). No real key, no network, no modal window; the watcher works in a data file
    inside a throw-away folder. Pressing the buttons with a real key stays a by-hand check."""
    import tempfile

    from PySide6.QtWidgets import QApplication

    from passcrop.arayuz.lisans_denetcisi import LisansDenetcisi
    from passcrop.arayuz.lisans_penceresi import LisansPenceresi
    from passcrop.ceviri import D, yukle
    from passcrop.lisans_istemcisi import etkinlestirme
    from passcrop.lisans_istemcisi.lisans import Durum
    from passcrop.sistem.lisans_deposu import LisansDeposu

    app = QApplication.instance() or QApplication(["oz-denetim"])
    yukle("en")
    istekler: list = []
    asil = etkinlestirme.etkinlestir
    etkinlestirme.etkinlestir = lambda *a, **k: istekler.append(1) or etkinlestirme.Cevap(ulasilamadi=True)

    def bekle(kosul) -> bool:
        son = time.monotonic() + _PENCERE_BEKLEME
        while not kosul() and time.monotonic() < son:
            app.processEvents()
            time.sleep(0.01)
        app.processEvents()
        return bool(kosul())

    with tempfile.TemporaryDirectory(prefix="passcrop-oz-lisans-") as t:
        dosya = Path(t) / "lisans.json"
        denetci = LisansDenetcisi(depo=LisansDeposu(dosya))  # no address: nothing can leave, the request function is replaced
        pencere = None
        try:
            denetci.baslat()
            hazir = bekle(lambda: denetci.hazir and not denetci.mesgul())
            onceki_durum = denetci.son.durum  # "free" in the exe; "developer" from source: the click must not change it
            pencere = LisansPenceresi(denetci)
            pencere.girdi.setPlainText("PC-1-bu-metin-bu-urunun-anahtari-degil")
            etkin_once = pencere.etkinlestir.isEnabled()
            pencere.etkinlestir.click()
            ileti = D("lisans.mesaj.gecersiz")
            geldi = bekle(lambda: pencere.mesaj.text() == ileti and not denetci.mesgul())
            s["lisans_penceresi_ayrinti"] = {"hazir": hazir, "dugme_etkindi": etkin_once, "ileti_geldi": geldi, "istek_sayisi": len(istekler),
                                             "durum_ayni": denetci.son.durum is onceki_durum, "dosya_yazildi": dosya.exists(),
                                             "kaldir_pasif": not pencere.kaldir.isEnabled()}
            return (hazir and etkin_once and geldi and not istekler and denetci.son.durum is onceki_durum
                    and onceki_durum is not Durum.PRO and not dosya.exists() and not pencere.kaldir.isEnabled())
        finally:
            etkinlestirme.etkinlestir = asil
            denetci.kapat()
            if pencere is not None:
                pencere.deleteLater()
            app.processEvents()


def _kanit_suresi(s: dict, vektorler: Path) -> bool:
    """What one passing second proof would cost here, from its three pieces, in three series (the spread of the
    tool is in the result). The certificate and keys are the shared TEST vectors; they decide nothing."""
    from passcrop.lisans_istemcisi import lisans
    from passcrop.sistem.lisans_deposu import LisansDeposu

    v = json.loads(vektorler.read_text(encoding="utf-8"))
    belge = v["belgeler"]["gecerli"]["belge"]
    anahtarlar = {int(k): bytes.fromhex(x) for k, x in v["acik_anahtarlar"]["etkinlestirme"].items()}
    if lisans.belge_coz(belge, anahtarlar) is None:
        return False

    def bir_kanit() -> float:
        bas = time.perf_counter()
        depo = LisansDeposu()
        depo.oku()
        lisans.belge_coz(belge, anahtarlar)
        depo.makine()
        return (time.perf_counter() - bas) * 1000

    bir_kanit()  # warm-up, not part of the series
    seriler = [[bir_kanit() for _ in range(_TEKRAR)] for _ in range(_SERI)]
    s["kanit_ms_seri_ortancalari"] = [round(statistics.median(seri), 2) for seri in seriler]
    s["kanit_ms_seri_yayilimi_yuzde"] = [round((max(seri) - min(seri)) / statistics.median(seri) * 100) for seri in seriler]
    s["kanit_ms"] = round(statistics.median(x for seri in seriler for x in seri), 2)
    return True


def calistir(klasor) -> int:
    """Run the check; writes oz_denetim.json; returns 0 (all passed) or 1."""
    import cv2
    import numpy as np

    from passcrop import ozellikler
    from passcrop.arayuz import oturum as oturum_modulu
    from passcrop.arayuz import toplu
    from passcrop.sistem import derleme, goruntu, lisans_deposu
    from passcrop.sistem.algilama import YuzAlgilayici
    from passcrop.sistem.lisans_deposu import LisansDeposu

    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    s: dict = {"surum": SURUM, "derlenmis": derleme.derlenmis()}
    # the licence as the program judges it, without the window's watcher: from the file, nothing sent anywhere
    durum = LisansDeposu().durum()
    s["lisans"] = durum.durum.value
    onceki_soru = ozellikler._pro_sorgula
    ozellikler.kaydet_pro_sorgula(lambda: lisans_deposu.pro_acik(durum))
    try:
        _adim(s, "paket", lambda: _paket(s))
        algilayici = None

        def model() -> bool:
            nonlocal algilayici
            algilayici = YuzAlgilayici()
            return _model(s, klasor, algilayici)

        _adim(s, "model", model)
        _adim(s, "ucretsiz", lambda: _ucretsiz(s, klasor))
        girdi = klasor / "girdi.jpg"
        girdi.write_bytes(cv2.imencode(".jpg", np.full((800, 600, 3), 200, np.uint8))[1].tobytes())

        def pro_girisleri() -> bool:
            hedef = klasor / "pro"
            hedef.mkdir(exist_ok=True)
            s["pro_reddedilen"] = _pro_girisleri(hedef, girdi, algilayici)
            if ozellikler.pro_mu():
                return not any(s["pro_reddedilen"].values())
            return all(s["pro_reddedilen"].values()) and not any(hedef.iterdir())

        def katman3() -> bool:
            # only this check, in this process: the decision says "yes" for a moment and is put back in `finally`
            hedef = klasor / "katman3"
            hedef.mkdir(exist_ok=True)
            s["katman3_moduller_derlenmis"] = all("__compiled__" in vars(m) for m in (goruntu, toplu, oturum_modulu))
            asil = ozellikler.acik_mi
            ozellikler.acik_mi = lambda _ozellik: True
            try:
                s["katman3_reddedilen"] = _pro_girisleri(hedef, girdi, algilayici)
            finally:
                ozellikler.acik_mi = asil
            beklenen = not LisansDeposu().gecerli_belge_var()  # the smoke test is unlicensed: all six must refuse
            return (s["katman3_moduller_derlenmis"] and all(v == beklenen for v in s["katman3_reddedilen"].values())
                    and (not beklenen or not any(hedef.iterdir())))

        if algilayici is not None:
            _adim(s, "pro_girisleri", pro_girisleri)
            if derleme.derlenmis():
                _adim(s, "katman3", katman3)
        _adim(s, "lisans_penceresi", lambda: _lisans_penceresi(s))
        if (klasor / "vektorler.json").is_file():
            _adim(s, "kanit_suresi", lambda: _kanit_suresi(s, klasor / "vektorler.json"))
    finally:
        ozellikler._pro_sorgula = onceki_soru
    s["tamam"] = all(v["tamam"] for v in s.values() if isinstance(v, dict) and "tamam" in v)
    (klasor / "oz_denetim.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    _log.info("oz denetim tamam=%s lisans=%s", s["tamam"], s["lisans"])
    return 0 if s["tamam"] else 1
