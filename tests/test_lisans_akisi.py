"""The licence flow through the watcher, the windows and a real local HTTP server ("like a release" switch, the
shared vectors' TEST keys): licence window -> watcher (worker thread) -> shared client over HTTP -> store ->
ozellikler -> menus and the edition label; the one-click link; the second instance; what leaves the computer;
nothing about the key in the log.

The server is a stand-in on 127.0.0.1: the shared client takes the address as a parameter (etkinlestir(..., adres));
outside tests the watcher gives None and the client uses its own address. The real server is tried by hand at the
end of Faz 4 (tasks/todo.md, step 10).
"""
import http.server
import json
import logging
import os
import re
import socket
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QMessageBox

from passcrop import SURUM, ozellikler, tek_ornek
from passcrop.arayuz import lisans_denetcisi
from passcrop.arayuz.lisans_denetcisi import LisansDenetcisi
from passcrop.lisans_istemcisi import etkinlestirme, lisans, urun_ayari
from passcrop.lisans_istemcisi.lisans import Durum
from passcrop.sistem import lisans_deposu
from tests.test_lisans import GUN, V, anahtar, belge, dosya_yaz, ortam  # noqa: F401 (ortam is a fixture)

KOK = Path(__file__).parent.parent
TAMAM = {"tamam": True, "belge": belge("gecerli"), "koltuk": 3, "kullanilan": 1}
OZET = V["makine"]["ozet"]
# An answer held back by an Event is let go after this long whatever happens, so that a failing test ends. Longer
# than the client's own time limit: a request nobody releases ends as "unreachable", never as an answer.
BIRAKMA_SINIRI = etkinlestirme.ZAMAN_ASIMI + 5


class SahteSunucu:
    """Stands in for the licence server: answers in the order given, records every request it receives."""

    def __init__(self):
        # (HTTP status, JSON body or None, seconds to wait before answering - or an Event the test sets to release it)
        self.cevaplar = []
        self.istekler = []  # (path, headers, body)
        sunucu = self

        class Isleyici(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                govde = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                sunucu.istekler.append((self.path, dict(self.headers.items()), json.loads(govde)))
                durum, cevap, gecikme = sunucu.cevaplar.pop(0) if sunucu.cevaplar else (500, None, 0)
                if isinstance(gecikme, threading.Event):
                    gecikme.wait(BIRAKMA_SINIRI)
                else:
                    time.sleep(gecikme)
                veri = json.dumps(cevap).encode() if cevap is not None else b""
                self.send_response(durum)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(veri)))
                self.end_headers()
                self.wfile.write(veri)

            def log_message(self, *_a):
                pass

        self._http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
        self.adres = f"http://127.0.0.1:{self._http.server_address[1]}/v1"
        self._is = threading.Thread(target=self._http.serve_forever, daemon=True)
        self._is.start()

    def kapat(self):
        self._http.shutdown()
        self._http.server_close()
        self._is.join(5)


def kapali_adres() -> str:
    """An address nobody listens on: the network is down."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{port}/v1"


def bekle(uygulama, kosul, sure=40.0):
    son = time.monotonic() + sure
    while not kosul():
        assert time.monotonic() < son, "zaman asimi"
        uygulama.processEvents()
        time.sleep(0.002)
    uygulama.processEvents()


@pytest.fixture
def sunucu(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")  # the stand-in is reached directly, whatever proxy this machine has
    s = SahteSunucu()
    yield s
    s.kapat()


def denetci_kur(uygulama, adres):
    d = LisansDenetcisi(adres=adres)
    d.sonuclar = []
    d.sonuc.connect(lambda tur, cevap: d.sonuclar.append((tur, cevap)))
    d.baslat()
    bekle(uygulama, lambda: not d.mesgul())
    return d


@pytest.fixture
def denetci(uygulama, ortam, sunucu):
    d = denetci_kur(uygulama, sunucu.adres)
    yield d
    d.kapat()


def is_bitsin(uygulama, d, adet=None):
    """Wait for the watcher's job; adet: how many outcomes of user jobs must have arrived by then."""
    bekle(uygulama, lambda: not d.mesgul() and (adet is None or len(d.sonuclar) >= adet))


# --- the watcher against the server: etkinlestirme-protokolu.md 5 ---

@pytest.mark.parametrize("ad", ["kurcalanmis", "baska_on_ek", "baska_urun_kodu", "yanlis_hat", "yabanci_anahtarla_imzali",
                                "bicim_surumu_2", "bos"])
def test_imzasi_tutmayan_anahtar_aga_gitmez(uygulama, denetci, sunucu, ad):
    denetci.anahtar_gir(anahtar(ad))
    is_bitsin(uygulama, denetci, 1)
    assert denetci.sonuclar == [("gecersiz", None)] and sunucu.istekler == []
    assert denetci.depo.oku().anahtar == "" and denetci.son.durum is Durum.UCRETSIZ and not denetci.pro_acik()


def test_etkinlestirme_pro_acar_giden_veri_yalniz_uc_alan(uygulama, denetci, sunucu, caplog):
    # L4 [M]: the only data that leaves the computer is the key, the site code and the machine digest
    kok = logging.getLogger("passcrop")
    onceki_yayilma, kok.propagate = kok.propagate, True
    sunucu.cevaplar.append((200, TAMAM, 0))
    try:
        with caplog.at_level(logging.DEBUG, logger="passcrop"):
            denetci.anahtar_gir(anahtar("satirlara_bolunmus_kucuk"))  # as pasted from an email: lines, lower case
            is_bitsin(uygulama, denetci, 1)
    finally:
        kok.propagate = onceki_yayilma
    (tur, cevap), = denetci.sonuclar
    assert tur == "etkinlesti" and (cevap.koltuk, cevap.kullanilan) == (3, 1)
    assert denetci.son.durum is Durum.PRO and denetci.hazir and denetci.pro_acik()
    assert denetci.son_is_parcacigi not in (0, threading.get_ident()), "ag ve imza isi arayuz is parcaciginda calismaz"

    (yol, basliklar, govde), = sunucu.istekler
    assert yol == "/v1/etkinlestir"
    assert govde == {"anahtar": anahtar("gecerli"), "urun": "deneme", "makine_ozeti": OZET}, "tam olarak uc alan"
    assert {b.lower() for b in basliklar} <= {"host", "content-type", "content-length", "user-agent", "accept-encoding",
                                              "connection"}, f"beklenmeyen baslik: {sorted(basliklar)}"
    assert basliklar["User-Agent"] == "Gelkansoft-lisans/1"
    # everything the request carried, except the address the stand-in itself listens on
    giden = json.dumps([{b: d for b, d in basliklar.items() if b.lower() != "host"}, govde]).lower()
    for sizinti in (V["makine"]["guid"], SURUM, os.environ.get("COMPUTERNAME", "bilgisayar-adi"),
                    os.environ.get("USERNAME", "kullanici-adi"), "passcrop", "python"):
        assert sizinti.lower() not in giden, f"sunucuya giden istekte: {sizinti}"

    # L5: the log has the outcome and the HTTP status, never the key, the digest or the certificate
    gunluk = caplog.text
    assert "lisans cevabi sonuc=etkinlesti http=200" in gunluk and "lisans durumu=pro" in gunluk
    for sizinti in (anahtar("gecerli"), anahtar("gecerli")[5:25], OZET, belge("gecerli")[:40], V["makine"]["guid"]):
        assert sizinti not in gunluk, "gunlukte anahtar, ozet, belge ya da kimlik olmaz"


def test_ilk_etkinlestirmede_ag_yok_5xx_429_anahtar_kalir_pro_acilmaz(uygulama, ortam, sunucu, monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    kopuk = denetci_kur(uygulama, kapali_adres())
    try:
        kopuk.anahtar_gir(anahtar("gecerli"))
        is_bitsin(uygulama, kopuk, 1)
        (tur, cevap), = kopuk.sonuclar
        assert tur == "ulasilamadi" and cevap.http_kodu == 0
        assert kopuk.son.durum is Durum.BEKLIYOR and not kopuk.pro_acik()
        assert kopuk.depo.oku().anahtar == anahtar("gecerli"), "anahtar kaydedilir, baglanti gelince yeniden denenir"
        assert kopuk._zamanlayici.isActive() and kopuk._zamanlayici.interval() == 15 * 60 * 1000
    finally:
        kopuk.kapat()
    d = denetci_kur(uygulama, sunucu.adres)  # the key is waiting: the watcher tries by itself at start
    try:
        for durum_kodu in (500, 429, 422):
            sunucu.cevaplar.append((durum_kodu, None, 0))
            d.etkinlestir()
            is_bitsin(uygulama, d, len(d.sonuclar) + 1)
            assert d.sonuclar[-1][0] == "ulasilamadi" and d.sonuclar[-1][1].http_kodu == durum_kodu
            assert d.son.durum is Durum.BEKLIYOR
    finally:
        d.kapat()


def test_koltuk_dolu_ve_red_sebepleri(uygulama, denetci, sunucu):
    sunucu.cevaplar.append((200, {"tamam": False, "sebep": "koltuk_dolu", "koltuk": 3, "kullanilan": 3}, 0))
    denetci.anahtar_gir(anahtar("gecerli"))
    is_bitsin(uygulama, denetci, 1)
    tur, cevap = denetci.sonuclar[-1]
    assert tur == "koltuk_dolu" and (cevap.kullanilan, cevap.koltuk) == (3, 3) and denetci.son.durum is Durum.BEKLIYOR

    sunucu.cevaplar.append((200, TAMAM, 0))
    denetci.etkinlestir()
    is_bitsin(uygulama, denetci, 2)
    assert denetci.son.durum is Durum.PRO
    # seats full while a valid certificate exists: the certificate is not touched
    sunucu.cevaplar.append((200, {"tamam": False, "sebep": "koltuk_dolu", "koltuk": 3, "kullanilan": 3}, 0))
    denetci.etkinlestir()
    is_bitsin(uygulama, denetci, 3)
    assert denetci.sonuclar[-1][0] == "koltuk_dolu" and denetci.son.durum is Durum.PRO

    for sira, sebep in enumerate(etkinlestirme.REDDEDEN):
        dosya_yaz(denetci.depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
        sunucu.cevaplar.append((200, {"tamam": False, "sebep": sebep}, 0))
        denetci.etkinlestir()
        is_bitsin(uygulama, denetci, 4 + sira)
        assert denetci.sonuclar[-1][0] == "red" and denetci.sonuclar[-1][1].sebep == sebep
        kalan = denetci.depo.oku()
        assert denetci.son.durum is Durum.REDDEDILDI and not denetci.pro_acik()
        assert (kalan.belge, kalan.red, kalan.anahtar) == ("", sebep, anahtar("gecerli")), "belge silinir, anahtar kalir"
        assert not denetci._zamanlayici.isActive(), "kapatilan anahtar kendiliginden yeniden denenmez"


def test_gecerli_belge_varken_baska_anahtarin_basarisiz_istegi_hicbir_seyi_silmez(uygulama, ortam, sunucu):
    # The stored text differs from the one entered (the vectors have one valid key: here it is stored the way it was
    # pasted). A failed request for the "new" key leaves the stored key and its certificate alone.
    depo = lisans_deposu.LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("satirlara_bolunmus_kucuk"), belge=belge("gecerli"))
    onceki = depo.yol.read_bytes()
    d = denetci_kur(uygulama, sunucu.adres)
    try:
        assert d.son.durum is Durum.PRO
        for cevap, beklenen in (((500, None, 0), "yeni_anahtar_ulasilamadi"),
                                ((200, {"tamam": False, "sebep": "bulunamadi"}, 0), "yeni_anahtar_reddedildi")):
            sunucu.cevaplar.append(cevap)
            d.anahtar_gir(anahtar("gecerli"))
            is_bitsin(uygulama, d, len(d.sonuclar) + 1)
            assert d.sonuclar[-1][0] == beklenen and d.son.durum is Durum.PRO and depo.yol.read_bytes() == onceki
    finally:
        d.kapat()


def test_yenileme_arka_planda_kullaniciya_ileti_yok_ag_yoksa_hicbir_sey_degismez(uygulama, ortam, sunucu, monkeypatch):
    depo = lisans_deposu.LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    yenileme = V["belge_verisi_gecerli"]["y"]
    monkeypatch.setattr(lisans_deposu, "time", type("saat", (), {"time": staticmethod(lambda: yenileme + GUN)}))
    sunucu.cevaplar.append((503, None, 0))  # the first try at start: the server is down
    d = denetci_kur(uygulama, sunucu.adres)
    try:
        bekle(uygulama, lambda: len(sunucu.istekler) == 1 and not d.mesgul())
        assert d.son.durum is Durum.PRO and d.son.yenile, "yenilemede ag yoksa belge b'ye kadar gecerli"
        assert d.sonuclar == [], "arka plan isi kullaniciya ileti gondermez"
        assert d._zamanlayici.isActive() and d._zamanlayici.interval() == 6 * 60 * 60 * 1000
        sunucu.cevaplar.append((200, TAMAM, 0))
        d._zamanlayici.timeout.emit()  # six hours later
        bekle(uygulama, lambda: len(sunucu.istekler) == 2 and not d.mesgul())
        assert d.son.durum is Durum.PRO and d.sonuclar == []
        assert sunucu.istekler[1][2] == {"anahtar": anahtar("gecerli"), "urun": "deneme", "makine_ozeti": OZET}
    finally:
        d.kapat()


def test_bu_bilgisayardan_kaldir_ag_yokken_de_yereli_siler(uygulama, ortam, sunucu, monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    for adres in (sunucu.adres, kapali_adres()):
        depo = lisans_deposu.LisansDeposu()
        dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
        d = denetci_kur(uygulama, adres)
        try:
            assert d.son.durum is Durum.PRO
            sunucu.cevaplar.append((200, {"tamam": True}, 0))
            d.kaldir()
            is_bitsin(uygulama, d, 1)
            kalan = depo.oku()
            assert d.sonuclar == [("kaldirildi", None)] and (kalan.anahtar, kalan.belge) == ("", "")
            assert d.son.durum is Durum.UCRETSIZ and not d.pro_acik()
        finally:
            d.kapat()
    (yol, _basliklar, govde), = sunucu.istekler
    assert yol == "/v1/birak" and govde == {"anahtar": anahtar("gecerli"), "urun": "deneme", "makine_ozeti": OZET}


def test_kaynaktan_gelistirici_kipte_aga_cikilmaz(uygulama, ortam, sunucu, monkeypatch):
    monkeypatch.delenv("PASSCROP_YAYIN_GIBI")
    depo = lisans_deposu.LisansDeposu()
    dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
    bitis = V["belge_verisi_gecerli"]["b"]
    monkeypatch.setattr(lisans_deposu, "time", type("saat", (), {"time": staticmethod(lambda: bitis + GUN)}))
    d = denetci_kur(uygulama, sunucu.adres)
    try:
        son = time.monotonic() + 0.3  # long enough for a background attempt to start, if one were (wrongly) planned
        bekle(uygulama, lambda: time.monotonic() >= son and not d.mesgul())
        assert d.son.durum is Durum.GELISTIRICI and d.pro_acik() and not d._zamanlayici.isActive()
        assert sunucu.istekler == [], "kaynaktan calisirken sunucuya hicbir istek gitmez"
        monkeypatch.setenv("PASSCROP_UCRETSIZ", "1")
        assert not d.pro_acik(), "PASSCROP_UCRETSIZ yalniz kapatir"
    finally:
        d.kapat()


def test_sunucu_adresi_uretimde_degistirilemez(uygulama, ortam, monkeypatch):
    # The address is the shared client's own; only a test hands the watcher another one. No environment variable
    # and no setting reaches it.
    for ad in ("PASSCROP_LISANS_ADRESI", "PASSCROP_SUNUCU", "PASSCROP_ADRES", "GELKANSOFT_LISANS_ADRESI", "LISANS_ADRESI"):
        monkeypatch.setenv(ad, "http://127.0.0.1:1/v1")
    d = LisansDenetcisi()
    kaynak = {p.relative_to(KOK).as_posix(): p.read_text(encoding="utf-8") for p in (KOK / "passcrop").rglob("*.py")}
    # (conftest points the client's address at a dead local port for the tests; the file itself says where it goes)
    assert d._adres is None and 'ADRES = "https://api.gelkansoft.com/v1"' in kaynak["passcrop/lisans_istemcisi/etkinlestirme.py"]
    kuranlar = {ad: metin for ad, metin in kaynak.items() if re.search(r"\bLisansDenetcisi\(", metin)
                and ad != "passcrop/arayuz/lisans_denetcisi.py"}
    # the program and its self-check (the self-check replaces the client's request function by a counter); neither
    # hands the watcher an address
    assert list(kuranlar) == ["passcrop/main.py", "passcrop/oz_denetim.py"]
    for metin in kuranlar.values():
        assert "adres" not in re.search(r"LisansDenetcisi\(([^)]*)\)", metin)[1]
    okunanlar = {(ad, degisken) for ad, metin in kaynak.items() if "lisans_istemcisi/" not in ad
                 for degisken in re.findall(r"environ(?:\.get\(|\[)\s*[\"']([A-Z_]+)[\"']", metin)}
    assert {d for _ad, d in okunanlar if d.startswith("PASSCROP")} == {"PASSCROP_UCRETSIZ", "PASSCROP_YAYIN_GIBI"}
    # both switches are read in one file and nowhere else
    assert {ad for ad, d in okunanlar if d.startswith("PASSCROP")} == {"passcrop/sistem/lisans_deposu.py"}
    assert all("environ" not in kaynak[f"passcrop/lisans_istemcisi/{ad}.py"] for ad in ("lisans", "etkinlestirme", "urun_ayari"))


# --- [M]: free features are never locked, whatever the licence says ---

@pytest.mark.parametrize("d", V["durumlar"], ids=[d["ad"] for d in V["durumlar"]])
def test_ucretsiz_ozellikler_hicbir_lisans_durumunda_kilitlenmez(uygulama, ortam, sunucu, monkeypatch, d):
    from passcrop.sistem import makine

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
    monkeypatch.setattr(lisans_deposu, "time", type("saat", (), {"time": staticmethod(lambda: d["simdi"])}))
    dosya_yaz(lisans_deposu.LisansDeposu(), anahtar=anahtar(d["anahtar"]), belge=belge(d["belge"]),
              son_zaman=d["son_zaman"], red=d["red"])
    sunucu.cevaplar.append((503, None, 0))  # and the server is down
    denetci = denetci_kur(uygulama, sunucu.adres)
    try:
        monkeypatch.setattr(ozellikler, "_pro_sorgula", denetci.pro_acik)
        assert denetci.son.durum.value == d["beklenen"]
        assert all(ozellikler.acik_mi(o) for o in ozellikler.ucretsiz_ozellikler()), "ucretsiz ozellik lisansa bakmaz"
        assert ozellikler.pro_mu() is True
    finally:
        denetci.kapat()


@pytest.mark.parametrize("durum", ["bozuk_dosya", "suresi_doldu", "iade", "butunluk_bozuk", "anahtarlar_bos"])
def test_lisans_ne_olursa_olsun_fotograf_acilir_ve_kaydedilir(uygulama, tr, ortam, sunucu, monkeypatch, tmp_path, durum):
    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere

    depo = lisans_deposu.LisansDeposu()
    if durum == "bozuk_dosya":
        depo.yol.parent.mkdir(parents=True, exist_ok=True)
        depo.yol.write_bytes(b"\x00\xff{{ bozuk")
    elif durum == "suresi_doldu":
        dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"), son_zaman=V["belge_verisi_gecerli"]["b"] + GUN)
    elif durum == "iade":
        dosya_yaz(depo, anahtar=anahtar("gecerli"), red="iade")
    else:
        dosya_yaz(depo, anahtar=anahtar("gecerli"), belge=belge("gecerli"))
        if durum == "butunluk_bozuk":
            monkeypatch.setattr(lisans_deposu, "butunluk_tamam", lambda: False)
        else:
            monkeypatch.setattr(urun_ayari, "URUN", None)
            monkeypatch.setattr(urun_ayari, "ETKINLESTIRME", {})
    denetci = denetci_kur(uygulama, kapali_adres())  # and no network
    monkeypatch.setattr(ozellikler, "_pro_sorgula", denetci.pro_acik)
    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    pencere = AnaPencere(denetci)
    pencere.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    pencere.move(-4000, -4000)
    pencere.show()
    try:
        bekle(uygulama, lambda: not denetci.mesgul())
        assert ozellikler.pro_mu() and not any(pencere._pro.kilitli_mi(k) for k in ("yerlesim", "coklu_ac", "ozel_ekle"))
        pencere.ac(Path(__file__).parent / "veri" / "sentetik_1.jpg")
        bekle(uygulama, lambda: pencere._is is None)
        assert pencere._oturum is not None and pencere._fotograf_eylemi.isEnabled() and pencere._sayfa_eylemi.isEnabled()
        pencere._cizgiyi_onayla()
        pencere.fotograf_yaz(tmp_path / "tek.jpg")
        pencere.sayfa_yaz(tmp_path / "sayfa.jpg")
        assert (tmp_path / "tek.jpg").stat().st_size > 1000 and (tmp_path / "sayfa.jpg").stat().st_size > 1000
        assert pencere._lisans_etiketi.text() in ("Ücretsiz", "Pro duraklatıldı")
    finally:
        pencere.close()
        denetci.kapat()


# --- the windows ---

@pytest.fixture
def pencere(uygulama, tr, tmp_path, monkeypatch, denetci):
    """The main window as the program builds it: with the licence watcher, Pro asked through ozellikler."""
    from passcrop import ayarlar
    from passcrop.arayuz.ana_pencere import AnaPencere

    monkeypatch.setattr(ozellikler, "_pro_sorgula", denetci.pro_acik)
    monkeypatch.setattr(ayarlar, "ayarlar_dosyasi", tmp_path / "ayarlar.json")
    monkeypatch.setattr(ayarlar, "_ayarlar", dict(ayarlar._VARSAYILAN))
    p = AnaPencere(denetci)
    p.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    p.move(-4000, -4000)
    p.show()
    yield p
    p.close()


@pytest.fixture
def lisans_pencereleri(monkeypatch):
    """The licence window is modal: tests do not run it. For every window that would have been run, what it showed
    at that moment is recorded as (key in the field, is the activate button enabled); the window itself is deleted
    as soon as it "closes"."""
    from passcrop.arayuz.lisans_penceresi import LisansPenceresi

    acilan = []
    monkeypatch.setattr(LisansPenceresi, "exec", lambda p: acilan.append((p.girdi.toPlainText(), p.etkinlestir.isEnabled())))
    return acilan


def test_lisans_penceresi_anahtar_etkinlestirme_ve_kaldirma(uygulama, pencere, denetci, sunucu, monkeypatch, lisans_pencereleri):
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QAction

    from passcrop.arayuz.gelkansoft_tema import BirincilDugme
    from passcrop.arayuz.lisans_penceresi import LisansPenceresi
    from passcrop.ceviri import D

    yardim = pencere.menuBar().actions()[2].menu()
    metinler = [e.text() for e in yardim.actions() if not e.isSeparator()]
    assert metinler[:4] == [D("menu.yardim.kilavuz"), D("menu.yardim.sss"), "L&isans…", "&Pro'yu al"]
    assert pencere._lisans_etiketi.text() == "Ücretsiz" and not pencere._pro_al_eylemi.isVisible()

    w = LisansPenceresi(denetci, pencere)
    assert w.windowTitle() == "Lisans — PassCrop" and w.durum.text() == "Ücretsiz sürüm"
    assert "hiçbir koşulda kilitlenmez" in w.aciklama.text() and w.findChildren(BirincilDugme) == [w.etkinlestir]
    assert not w.etkinlestir.isEnabled() and not w.kaldir.isEnabled() and w.pro_al.isVisibleTo(w)
    baglar = [e.text() for e in w.findChildren(QLabel) if "href" in e.text()]
    assert len(baglar) == 2 and "https://gelkansoft.com/tr/destek.html#anahtar" in baglar[0] and "Anahtarımı kaybettim" in baglar[0]
    assert "https://gelkansoft.com/tr/deneme/#surumler" not in baglar[1] and "/tr/passcrop/#surumler" in w.pro_al.text()
    assert all("?" not in b and "utm" not in b for b in baglar), "izleme parametresi yok"

    veri = QMimeData()
    veri.setText(anahtar("satirlara_bolunmus_kucuk"))
    w.girdi.insertFromMimeData(veri)
    assert w.girdi.toPlainText() == anahtar("gecerli"), "yapistirilan anahtar temizlenir"
    assert w.etkinlestir.isEnabled()

    sunucu.cevaplar.append((200, TAMAM, 0))
    w.etkinlestir.click()
    is_bitsin(uygulama, denetci, 1)
    assert w.durum.text() == "Pro etkin" and "1/3" in w.cihaz.text()
    assert w.mesaj.text() == ("Pro etkin — bu bilgisayar 1/3. Açılanlar: Sayfa yerleşimi, PDF çıktı, Özel ölçü, "
                              "Toplu işlem."), "tek seferlik basari durumu; acilanlar tek tablodan"
    assert not w.pro_al.isVisibleTo(w) and w.kaldir.isEnabled()
    # the main window followed: commands open in place, "Get Pro" gone, the label says Pro
    assert all(type(pencere._pro.al(k)) is QAction for k in ("yerlesim", "coklu_ac", "hepsini_kaydet", "ozel_ekle"))
    assert not pencere._pro_al_eylemi.isVisible() and pencere._lisans_etiketi.text() == "Pro"
    assert pencere._lisans_etiketi.accessibleName() == "Lisans durumu: Pro"
    pencere._lisans_etiketi.click()
    assert len(lisans_pencereleri) == 1, "Pro iken etiket Lisans penceresini acar"

    # remove from this computer: asks first, the default is to keep
    sorular = []

    def sor(kutu, sec):
        sorular.append((kutu.text(), [d.text() for d in kutu.buttons()], kutu.defaultButton().text()))
        kutu.buttons()[sec].click()

    monkeypatch.setattr(QMessageBox, "exec", lambda kutu: sor(kutu, 1))
    w.kaldir.click()
    assert not denetci.mesgul() and denetci.son.durum is Durum.PRO, "Vazgec: hicbir sey olmaz"
    assert sorular[-1][1:] == (["Kaldır", "Vazgeç"], "Vazgeç") and "silinmez" in sorular[-1][0]
    monkeypatch.setattr(QMessageBox, "exec", lambda kutu: sor(kutu, 0))
    sunucu.cevaplar.append((200, {"tamam": True}, 0))
    w.kaldir.click()
    is_bitsin(uygulama, denetci, 2)
    assert w.durum.text() == "Ücretsiz sürüm" and w.mesaj.text() == "Pro bu bilgisayardan kaldırıldı." and w.girdi.toPlainText() == ""
    assert not pencere._pro.kilitli_mi("yerlesim") and pencere._lisans_etiketi.text() == "Ücretsiz"
    assert [yol for yol, _b, _g in sunucu.istekler] == ["/v1/etkinlestir", "/v1/birak"]
    w.close()


def test_lisans_penceresi_her_durumda_metinli_ve_mesajlar_ne_yapilacagini_soyler(uygulama, pencere, denetci, monkeypatch):
    from passcrop.arayuz.lisans_penceresi import LisansPenceresi
    from passcrop.ceviri import D, yukle
    from passcrop.lisans_istemcisi.etkinlestirme import Cevap

    for dil in ("tr", "en"):
        yukle(dil)
        for durum in Durum:
            denetci.son, denetci.hazir = lisans.Sonuc(durum, 0, koltuk=3), True
            w = LisansPenceresi(denetci, pencere)
            assert w.durum.text() == D(f"lisans.durum.{durum.value}") != f"lisans.durum.{durum.value}"
            assert w.aciklama.text() and not w.aciklama.text().startswith("lisans."), (dil, durum)
            assert D(f"durum.lisans.{durum.value}") != f"durum.lisans.{durum.value}"
            w.deleteLater()
        w = LisansPenceresi(denetci, pencere)
        for tur, cevap in (("gecersiz", None), ("makine_okunamadi", None), ("ulasilamadi", Cevap(ulasilamadi=True)),
                           ("koltuk_dolu", Cevap(sebep="koltuk_dolu", koltuk=3, kullanilan=3)), ("kaldirildi", None),
                           ("yeni_anahtar_ulasilamadi", None), ("yeni_anahtar_reddedildi", None), ("hata", None),
                           *(("red", Cevap(sebep=s)) for s in etkinlestirme.REDDEDEN)):
            w._sonuc(tur, cevap)
            metin = w.mesaj.text()
            assert metin and not metin.startswith("lisans.") and w.mesaj.isVisibleTo(w), (dil, tur)
            assert not re.search(r"geçersiz lisans|invalid licen", metin.lower()), "tek kelimelik suclayici ifade yok"
        denetci.hazir = False
        w._tazele()
        assert w.durum.text() == D("lisans.denetleniyor") and w.aciklama.text() == ""
        w.deleteLater()
    yukle("tr")

    # seats full: the three computers are other ones, so the count line must not say "this computer included"
    dolu = Cevap(sebep="koltuk_dolu", koltuk=3, kullanilan=3)
    denetci.son, denetci.son_cevap, denetci.hazir = lisans.Sonuc(Durum.BEKLIYOR, 0, koltuk=3), dolu, True
    w = LisansPenceresi(denetci, pencere)
    w._sonuc("koltuk_dolu", dolu)
    assert w.cihaz.text() == "Bu anahtar en çok 3 bilgisayarda kullanılabilir." and "dahil" not in w.cihaz.text()
    assert "3/3 bilgisayarda kullanılıyor, sınır dolu" in w.mesaj.text()
    denetci.son, denetci.son_cevap = lisans.Sonuc(Durum.PRO, 0, koltuk=3), Cevap(belge="-", koltuk=3, kullanilan=2)
    w._tazele()
    assert w.cihaz.text() == "Bu bilgisayar dahil 2/3 bilgisayarda kullanılıyor."
    w.deleteLater()


def test_durum_etiketi_ucretsizken_not_acar_bag_pro_sayfasina_goturur_anahtarim_var_lisansi_acar(
        uygulama, pencere, denetci, monkeypatch, lisans_pencereleri):
    from passcrop.arayuz.pro_kapisi import Balon

    balonlar = []
    monkeypatch.setattr(Balon, "goster", lambda balon, _nokta: balonlar.append(balon))
    monkeypatch.setattr(Balon, "close", lambda balon: None)
    assert balonlar == [] and lisans_pencereleri == [], "hicbir sey kendiliginden acilmaz"
    pencere._lisans_etiketi.click()
    assert balonlar == [] and len(lisans_pencereleri) == 1, "tum ozellikler acikken etiket dogrudan Lisans penceresini acar"


# --- one-click activation ([M] 5.16.5) ---

def bag(anahtar_metni: str, site: str = "deneme") -> str:
    return f"gelkansoft-{site}://etkinlestir?anahtar={anahtar_metni}"


def test_bag_pencereyi_doldurur_etkinlestirmez(uygulama, pencere, denetci, sunucu, lisans_pencereleri, caplog):
    from passcrop import main

    kok = logging.getLogger("passcrop")
    onceki_yayilma, kok.propagate = kok.propagate, True
    try:
        with caplog.at_level(logging.DEBUG, logger="passcrop"):
            gelen = main._baglanti_anahtari(["PassCrop.exe", bag(anahtar("gecerli"))])
            assert gelen == anahtar("gecerli")
            pencere.lisans_ac(gelen)
            uygulama.processEvents()
    finally:
        kok.propagate = onceki_yayilma
    assert lisans_pencereleri == [(anahtar("gecerli"), True)], "pencere anahtar dolu acilir, dugme kullaniciyi bekler"
    assert sunucu.istekler == [] and denetci.son.durum is Durum.UCRETSIZ and denetci.depo.oku().anahtar == "", \
        "bag yalniz alani doldurur: etkinlestirme kullanicinin tiklamasini bekler"
    assert "etkinlestirme_bagi alindi" in caplog.text and anahtar("gecerli") not in caplog.text


@pytest.mark.parametrize("arguman", [
    bag(anahtar("kurcalanmis")), bag(anahtar("gecerli"), site="passcrop"), bag(anahtar("gecerli"), site="baskaurun"),
    bag(anahtar("gecerli")) + "&x=1", bag(anahtar("gecerli")) + "#parca", "gelkansoft-deneme://kaldir?anahtar=" + anahtar("gecerli"),
    "https://gelkansoft.com/activate/#deneme." + anahtar("gecerli"), bag("A" * 400), anahtar("gecerli"), "",
])
def test_bozuk_bag_yok_sayilir(ortam, arguman):
    from passcrop import main

    assert main._baglanti_anahtari(["PassCrop.exe", arguman]) is None


def test_ikinci_ornek_bagi_calisan_ornege_iletir_kanaldaki_imzasiz_anahtar_reddedilir(uygulama, pencere, denetci, sunucu,
                                                                                    monkeypatch, lisans_pencereleri):
    from passcrop import main

    giden = []
    monkeypatch.setattr(main, "_ilk_ornege_haber_ver", lambda ad, mesaj: giden.append(mesaj) or True)
    main._ikinci_ornek_cikisi("kanal", logging.getLogger("passcrop"), anahtar("gecerli"))
    assert giden == [tek_ornek.ETKINLESTIR + anahtar("gecerli").encode()]

    for sahte in (tek_ornek.ETKINLESTIR + anahtar("kurcalanmis").encode(), tek_ornek.ETKINLESTIR + b"\xff\xfe",
                  tek_ornek.ETKINLESTIR + b"A" * 600, b"baska bir sey", tek_ornek.GOSTER, b""):
        pencere.kanal_mesaji(sahte)
        uygulama.processEvents()
    assert lisans_pencereleri == [], "kanala her yerel program yazabilir: imzasi tutmayan anahtar pencereyi acmaz"
    pencere.kanal_mesaji(giden[0])
    bekle(uygulama, lambda: len(lisans_pencereleri) == 1)
    assert lisans_pencereleri == [(anahtar("gecerli"), True)] and sunucu.istekler == []


# --- the interface does not wait for the network ---

def test_sunucu_gecikirken_arayuz_yanit_verir(uygulama, denetci, sunucu):
    # No clock in this test: the server holds its answer until the interface has ticked 20 times WHILE the request is
    # on its way. A request made on the interface thread would keep that thread inside the call: no tick, the answer
    # is never released, and the request ends as "unreachable" instead of Pro.
    # (It used to assert "no gap between ticks longer than 250 ms" during a 1 s delay. Measured 2026-10-13: longest
    # gap 38 ms on the idle machine, 117 ms with 12 busy processes on 4 cores - the margin shrank with the load, so
    # the limit said as much about the machine as about the program.)
    birak = threading.Event()
    sunucu.cevaplar.append((200, TAMAM, birak))
    yoldayken = [0]

    def tik():
        if sunucu.istekler and not birak.is_set():
            yoldayken[0] += 1
            if yoldayken[0] >= 20:
                birak.set()

    sayac = QTimer()
    sayac.timeout.connect(tik)
    sayac.start(2)
    denetci.anahtar_gir(anahtar("gecerli"))
    is_bitsin(uygulama, denetci, 1)
    sayac.stop()
    assert birak.is_set() and yoldayken[0] == 20, f"istek yoldayken arayuz olay islemedi (tik {yoldayken[0]})"
    assert denetci.son.durum is Durum.PRO and len(sunucu.istekler) == 1
    assert denetci.son_is_parcacigi != threading.get_ident()
    assert lisans_denetcisi.BEKLEYEN_MS == 15 * 60 * 1000 and lisans_denetcisi.YENILEME_MS == 6 * 60 * 60 * 1000
