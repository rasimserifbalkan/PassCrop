# Gelkansoft lisans istemcisi v1.1.1 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\istemci\lisans_istemcisi (koruma/lisans-standardi.md 4). Urune ozgu tek dosya: urun_ayari.py
"""Gelkansoft license logic (koruma/lisans-standardi.md). Shared by every product: product values
come only from urun_ayari.py, read at call time.

Pure: no Qt, no network, no registry. Signatures go through the pure-Python ed25519 module.

Key, same layout as the server's lisansserver/ortak/anahtar.py:
    <ON_EK>-1-<base32(body + Ed25519 signature)>
    body = struct "<HBIHB": product(2) line(1) license_no(4) day(2) seats(1)

Activation certificate (GA-1, etkinlestirme-protokolu.md section 4):
    GA-1-<base32(data)>-<base32(signature)>,  signature over b"GA-1\\n" + data
    data = JSON {k, u, a, m, v, y, b}
"""

import base64
import binascii
import hashlib
import json
import re
import struct
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from urllib.parse import parse_qs, urlsplit

from . import ed25519, urun_ayari

BICIM_SURUMU = 1
_GOVDE = "<HBIHB"
_GOVDE_UZUNLUK = struct.calcsize(_GOVDE)
_TARIH_BASI = date(2026, 1, 1)  # anahtar.py BASLANGIC


class Durum(Enum):
    UCRETSIZ = "ucretsiz"                   # no key
    GELISTIRICI = "gelistirici"             # running from source: Pro on, never in the exe
    YAPILANDIRILMAMIS = "yapilandirilmamis"  # build without public keys: Pro off
    BUTUNLUK_BOZUK = "butunluk_bozuk"       # exe modified: Pro off
    ANAHTAR_GECERSIZ = "anahtar_gecersiz"   # stored key fails its signature
    MAKINE_OKUNAMADI = "makine_okunamadi"   # MachineGuid unreadable: no activation (section 1)
    BEKLIYOR = "bekliyor"                   # valid key, no valid certificate for this machine
    REDDEDILDI = "reddedildi"               # server said refund/cancel/not found/wrong product
    PRO = "pro"
    SURESI_DOLDU = "suresi_doldu"           # certificate expired: connect to renew

    @property
    def pro(self):
        return self in (Durum.PRO, Durum.GELISTIRICI)


@dataclass
class LisansDosyasi:
    anahtar: str = ""
    belge: str = ""
    son_zaman: int = 0      # latest clock value seen; winding the clock back does not help
    red: str = ""           # last refusal reason from the server, for display

    @classmethod
    def coz(cls, ham):
        try:
            d = json.loads(ham)
        except ValueError:
            return cls()
        if not isinstance(d, dict):
            return cls()
        return cls(
            anahtar=d.get("anahtar") if isinstance(d.get("anahtar"), str) else "",
            belge=d.get("belge") if isinstance(d.get("belge"), str) else "",
            son_zaman=d.get("son_zaman") if isinstance(d.get("son_zaman"), int) else 0,
            red=d.get("red") if isinstance(d.get("red"), str) else "",
        )

    def metin(self):
        return json.dumps({"anahtar": self.anahtar, "belge": self.belge,
                           "son_zaman": self.son_zaman, "red": self.red}, ensure_ascii=False)


def normalize(anahtar):
    """All whitespace removed, upper case. The server must hash the same form (GA-1 'a')."""
    return "".join(anahtar.split()).upper()


# Tek tik etkinlestirme (v1.1.0): anahtar e-postasindaki bag -> gelkansoft.com/etkinlestir sayfasi ->
# "gelkansoft-<SITE_KODU>://etkinlestir?anahtar=<anahtar>". Kurulum semayi kaydeder, Windows bagi argv'de verir.
BAGLANTI_SEMA_ONEKI = "gelkansoft-"
_BAGLANTI_AZAMI = 256
_ANAHTAR_KARAKTER = re.compile(r"^[A-Z0-9-]+$")


def baglanti_anahtari(argumanlar, acik_anahtar):
    """argv icindeki bu urunun etkinlestirme baginin anahtari (normalize) ya da None.

    Yalniz pencereyi DOLDURMAK icindir: program bu anahtarla KENDILIGINDEN etkinlestirmez, kullanici onaylar
    (baska bir site de bu semayi tetikleyebilir). Kati: sema tam bu urun, eylem yalniz "etkinlestir", tek
    parametre "anahtar", uzunluk sinirli, karakter kumesi dar ve imzasi bu urunun acik anahtariyla dogru.
    """
    sema = BAGLANTI_SEMA_ONEKI + urun_ayari.SITE_KODU
    for arguman in argumanlar or ():
        if not isinstance(arguman, str) or len(arguman) > _BAGLANTI_AZAMI:
            continue
        try:
            parca = urlsplit(arguman.strip())
        except ValueError:
            continue
        if parca.scheme.lower() != sema or parca.netloc.lower() != "etkinlestir" or parca.path not in ("", "/"):
            continue
        if parca.fragment:
            return None
        try:
            degerler = parse_qs(parca.query, strict_parsing=True, max_num_fields=1)
        except ValueError:
            return None
        if list(degerler) != ["anahtar"] or len(degerler["anahtar"]) != 1:
            return None
        anahtar = normalize(degerler["anahtar"][0])
        if not _ANAHTAR_KARAKTER.match(anahtar) or anahtar_coz(anahtar, acik_anahtar) is None:
            return None
        return anahtar
    return None


def _b32(metin):
    return base64.b32decode(metin + "=" * (-len(metin) % 8), casefold=True)


def anahtar_coz(anahtar, acik_anahtar):
    """Product key -> {lisans_no, koltuk, verilis, hat} or None. Signature first, then content."""
    if not acik_anahtar:
        return None
    parcalar = normalize(anahtar).split("-")
    if len(parcalar) < 3 or parcalar[0] != urun_ayari.ON_EK or parcalar[1] != str(BICIM_SURUMU):
        return None
    try:
        ham = _b32("".join(parcalar[2:]))
    except (binascii.Error, ValueError):
        return None
    if len(ham) != _GOVDE_UZUNLUK + 64:
        return None
    govde, imza = ham[:_GOVDE_UZUNLUK], ham[_GOVDE_UZUNLUK:]
    if not ed25519.dogrula(acik_anahtar, govde, imza):
        return None
    urun, hat, lisans_no, gun, koltuk = struct.unpack(_GOVDE, govde)
    if urun != urun_ayari.URUN_KODU or hat != urun_ayari.KABUL_EDILEN_HAT:
        return None
    return {"lisans_no": lisans_no, "koltuk": koltuk, "hat": hat,
            "verilis": _TARIH_BASI + timedelta(days=gun)}


def anahtar_ozeti(anahtar):
    return hashlib.sha256(normalize(anahtar).encode()).hexdigest()[:32]


def makine_ozeti(guid):
    """etkinlestirme-protokolu.md section 1. The raw GUID never leaves this function."""
    guid = "".join(guid.split()).lower()
    return hashlib.sha256(f"gelkansoft-makine-1|{urun_ayari.SITE_KODU}|{guid}".encode()).hexdigest()


def belge_coz(belge, acik_anahtarlar):
    """GA-1 -> data dict, or None. acik_anahtarlar: {k: public key}. The key that verifies
    must be the one the data names."""
    belge = belge.strip()
    if not belge.startswith("GA-1-"):
        return None
    parcalar = belge[5:].split("-")
    if len(parcalar) != 2:
        return None
    try:
        veri, imza = _b32(parcalar[0]), _b32(parcalar[1])
    except (binascii.Error, ValueError):
        return None
    dogrulayan = next((k for k, acik in acik_anahtarlar.items()
                       if ed25519.dogrula(acik, b"GA-1\n" + veri, imza)), None)
    if dogrulayan is None:
        return None
    try:
        bilgi = json.loads(veri)
    except ValueError:
        return None
    if not isinstance(bilgi, dict) or bilgi.get("k") != dogrulayan:
        return None
    if not all(isinstance(bilgi.get(a), int) for a in ("k", "v", "y", "b")):
        return None
    if not all(isinstance(bilgi.get(a), str) for a in ("u", "a", "m")):
        return None
    return bilgi


@dataclass(frozen=True)
class Anahtarlar:
    """Public keys compiled into the program (urun_ayari.py)."""
    urun: bytes | None
    etkinlestirme: dict


@dataclass(frozen=True)
class Sonuc:
    durum: Durum
    son_zaman: int          # to be persisted (file + registry)
    yenile: bool = False    # certificate past its renewal time: try renewing
    bitis: int = 0          # certificate end, for display
    koltuk: int = 0


def durum_hesapla(dosya, makine, simdi, anahtarlar, derlenmis, butunluk_tamam):
    """Section 5 of the protocol as one pure decision. son_zaman: max of every clock seen,
    so winding the clock back does not extend a certificate."""
    etkin = max(int(simdi), dosya.son_zaman)
    if not derlenmis:
        return Sonuc(Durum.GELISTIRICI, etkin)
    if not butunluk_tamam:
        return Sonuc(Durum.BUTUNLUK_BOZUK, etkin)
    if not dosya.anahtar:
        return Sonuc(Durum.UCRETSIZ, etkin)
    if not anahtarlar.urun or not anahtarlar.etkinlestirme:
        return Sonuc(Durum.YAPILANDIRILMAMIS, etkin)
    kimlik = anahtar_coz(dosya.anahtar, anahtarlar.urun)
    if kimlik is None:
        return Sonuc(Durum.ANAHTAR_GECERSIZ, etkin)
    if not makine:
        return Sonuc(Durum.MAKINE_OKUNAMADI, etkin, koltuk=kimlik["koltuk"])
    if dosya.red:
        return Sonuc(Durum.REDDEDILDI, etkin, koltuk=kimlik["koltuk"])
    bilgi = belge_coz(dosya.belge, anahtarlar.etkinlestirme) if dosya.belge else None
    if (bilgi is None or bilgi["u"] != urun_ayari.SITE_KODU or bilgi["a"] != anahtar_ozeti(dosya.anahtar)
            or bilgi["m"] != makine):
        return Sonuc(Durum.BEKLIYOR, etkin, koltuk=kimlik["koltuk"])
    if etkin >= bilgi["b"]:
        return Sonuc(Durum.SURESI_DOLDU, etkin, yenile=True, bitis=bilgi["b"], koltuk=kimlik["koltuk"])
    return Sonuc(Durum.PRO, etkin, yenile=etkin >= bilgi["y"], bitis=bilgi["b"], koltuk=kimlik["koltuk"])
