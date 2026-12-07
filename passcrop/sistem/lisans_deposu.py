"""The licence state on disk and in the registry (no Qt).

Pattern taken from CsvDrill (sistem/lisans_deposu.py, read 2026-10-12, manager's instruction); this file is
PassCrop's own.

The licence file (urun_ayari.LISANS_DOSYASI) holds the key, the GA-1 certificate and the last refusal reason; the
latest clock value seen is kept both in the file and under HKCU, and the larger one counts. The decision itself is
the shared client's lisans.durum_hesapla (etkinlestirme-protokolu.md 5) and is not rewritten here. The key, the
machine digest and the certificate are never logged.

Two environment switches, neither of which can turn Pro on: PASSCROP_YAYIN_GIBI=1 makes a program run from source
obey the licence like the compiled one (to try the licence flow by hand; the compiled program never reads it);
PASSCROP_UCRETSIZ=1 (pro_acik below, the rule the licence watcher answers with) only turns Pro off.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import replace

from passcrop.lisans_istemcisi import lisans, urun_ayari
from passcrop.lisans_istemcisi.lisans import LisansDosyasi
from passcrop.sistem import derleme, makine

_log = logging.getLogger(__name__)


def derlenmis() -> bool:
    """Compiled, for the licence decision. Run from source, PASSCROP_YAYIN_GIBI=1 behaves as compiled."""
    return derleme.derlenmis() or os.environ.get("PASSCROP_YAYIN_GIBI") == "1"


def butunluk_tamam() -> bool:
    """In the compiled program: is the signed block valid? From source there is no exe to check."""
    return derleme.butunluk_tamam() if derleme.derlenmis() else True


def pro_acik(sonuc) -> bool:
    """Does this decision (lisans.Sonuc) open Pro right now? The one rule behind the one question of ozellikler:
    the licence watcher answers with it, and so does the self-test, which has no watcher. PASSCROP_UCRETSIZ=1 can
    only turn Pro off."""
    return os.environ.get("PASSCROP_UCRETSIZ") != "1" and sonuc.durum.pro


def cevabi_uygula(dosya: LisansDosyasi, cevap, etkinlestirme_anahtarlari: dict):
    """One server answer applied to the licence file (the table of etkinlestirme-protokolu.md 5). Returns
    (file, reset the clock, outcome); outcome: "ulasilamadi" | "etkinlesti" | "koltuk_dolu" | "red". After a
    successful activation or renewal son_zaman = v (the server's signed clock, even if smaller): an honest user
    whose clock once ran ahead is not locked out for good."""
    if cevap.ulasilamadi:
        return dosya, False, "ulasilamadi"  # nothing changes; a valid certificate stays valid until b
    if cevap.belge:
        bilgi = lisans.belge_coz(cevap.belge, etkinlestirme_anahtarlari)
        if bilgi is None:  # trust comes from the signature, not from the transport: an unsigned answer is no answer
            return dosya, False, "ulasilamadi"
        return replace(dosya, belge=cevap.belge, red="", son_zaman=bilgi["v"]), True, "etkinlesti"
    if cevap.sebep == "koltuk_dolu":
        return dosya, False, "koltuk_dolu"  # an existing valid certificate is not touched
    return replace(dosya, belge="", red=cevap.sebep), False, "red"  # the key stays in the file (for support)


class LisansDeposu:
    def __init__(self, yol=None):
        """yol: the licence file; a test gives its own."""
        self.yol = yol or urun_ayari.LISANS_DOSYASI
        self.anahtarlar = lisans.Anahtarlar(urun_ayari.URUN, dict(urun_ayari.ETKINLESTIRME))
        self._makine = None

    def makine(self) -> str | None:
        """The machine digest; None if MachineGuid cannot be read (then there is no activation)."""
        if self._makine is None:
            try:
                self._makine = lisans.makine_ozeti(makine.guid())
            except makine.MakineHatasi as hata:
                _log.warning("%s", hata)
                return None
        return self._makine

    def oku(self) -> LisansDosyasi:
        try:
            dosya = LisansDosyasi.coz(self.yol.read_text(encoding="utf-8"))
        except FileNotFoundError:
            dosya = LisansDosyasi()
        except (OSError, UnicodeDecodeError, ValueError) as hata:  # damaged file: Pro off, the program goes on
            _log.warning("lisans dosyasi okunamadi tur=%s", type(hata).__name__)
            dosya = LisansDosyasi()
        dosya.son_zaman = max(dosya.son_zaman, makine.son_zaman_oku())
        return dosya

    def yaz(self, dosya: LisansDosyasi, saati_sifirla: bool = False) -> None:
        """Temporary file + flush + fsync + os.replace: no half-written licence file is left. saati_sifirla: only
        after a successful activation or renewal; every other write can only move the clock value forward."""
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        gecici = self.yol.with_name(self.yol.name + ".tmp")
        with open(gecici, "w", encoding="utf-8") as f:
            f.write(dosya.metin())
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, self.yol)
        if saati_sifirla:
            try:
                makine.son_zaman_yaz(dosya.son_zaman)  # the registry copy too, or oku() would bring the old maximum back
            except OSError as hata:
                _log.warning("saat degeri sifirlanamadi tur=%s", type(hata).__name__)
        else:
            self._saat(dosya.son_zaman)

    def gecerli_belge_var(self, simdi=None) -> bool:
        """Does the stored key have a certificate that opens Pro right now (signature, product, key, machine,
        time)? The answer of the compiled program; from source the same answer."""
        sonuc = lisans.durum_hesapla(self.oku(), self.makine(), time.time() if simdi is None else simdi,
                                     self.anahtarlar, True, True)
        return sonuc.durum is lisans.Durum.PRO

    def anahtar_kaydet(self, anahtar: str) -> None:
        """First activation only (no valid certificate; "key entered" in protocol 5): the key is stored before the
        request; an old certificate and refusal go, the clock value stays."""
        self.yaz(replace(self.oku(), anahtar=lisans.normalize(anahtar), belge="", red=""))

    def cevap_isle(self, cevap, yeni_anahtar: str | None = None) -> str:
        """Apply a server answer; returns the outcome of cevabi_uygula. yeni_anahtar: another key entered while a
        valid certificate exists; it is stored, with its certificate, only on success. On any failure the stored
        key and certificate stay as they are -> "yeni_anahtar_ulasilamadi" | "yeni_anahtar_reddedildi"."""
        dosya = self.oku()
        if yeni_anahtar:
            aday = replace(dosya, anahtar=lisans.normalize(yeni_anahtar), belge="", red="")
            yeni, sifirla, sonuc = cevabi_uygula(aday, cevap, self.anahtarlar.etkinlestirme)
            if sonuc != "etkinlesti":
                return "yeni_anahtar_ulasilamadi" if sonuc == "ulasilamadi" else "yeni_anahtar_reddedildi"
            self.yaz(yeni, saati_sifirla=sifirla)
            return sonuc
        yeni, sifirla, sonuc = cevabi_uygula(dosya, cevap, self.anahtarlar.etkinlestirme)
        if yeni is not dosya:
            self.yaz(yeni, saati_sifirla=sifirla)
        return sonuc

    def kaldir(self) -> None:
        """Remove from this computer: key and certificate go, the clock value stays (winding back never helps)."""
        self.yaz(LisansDosyasi(son_zaman=self.oku().son_zaman))

    def hizli_durum(self):
        """The decision at once where no signature has to be checked (from source, no integrity, no key, empty
        public keys): durum_hesapla returns from those branches without verifying anything. Otherwise None: the
        decision is made in the worker (the shared client's pure-Python Ed25519 is too slow for the interface
        thread)."""
        dosya = self.oku()
        if derlenmis() and butunluk_tamam() and dosya.anahtar and self.anahtarlar.urun and self.anahtarlar.etkinlestirme:
            return None
        return self.durum()

    def durum(self, simdi=None):
        dosya = self.oku()
        dl = derlenmis()
        sonuc = lisans.durum_hesapla(dosya, self.makine() if dl else None, time.time() if simdi is None else simdi,
                                     self.anahtarlar, dl, butunluk_tamam())
        if dl and sonuc.son_zaman > dosya.son_zaman:  # from source the clock value enters no decision: not written
            self._saat(sonuc.son_zaman)
        return sonuc

    def _saat(self, deger: int) -> None:
        try:
            if deger > makine.son_zaman_oku():
                makine.son_zaman_yaz(deger)
        except OSError as hata:
            _log.warning("saat degeri yazilamadi tur=%s", type(hata).__name__)
