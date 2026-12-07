# Gelkansoft lisans istemcisi v1.1.1 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\istemci\lisans_istemcisi (koruma/lisans-standardi.md 4). Urune ozgu tek dosya: urun_ayari.py
"""Activation client (etkinlestirme-protokolu.md sections 2-3). Blocking: call off the UI thread.

Sends exactly {anahtar, urun, makine_ozeti}. HTTPS with certificate checks on, the Windows
certificate store and system proxy (urllib reads both). Trust comes from the signed
certificate in the reply, not from the transport.
"""

import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import urun_ayari

ADRES = "https://api.gelkansoft.com/v1"
ZAMAN_ASIMI = 10
# Sabit istemci kimligi (v1.1.1). Urllib varsayilani "Python-urllib/x" Cloudflare bot kuralinca 403/1010 ile
# reddediliyordu (Attestshot buldu, 2026-09-30). Surum/urun/makine bilgisi TASIMAZ: sunucuya giden tek veri govdedir.
KIMLIK = "Gelkansoft-lisans/1"
REDDEDEN = ("iade", "iptal", "bulunamadi", "urun_uyusmuyor")


@dataclass(frozen=True)
class Cevap:
    """ulasilamadi: network error, 422, 429, 5xx, unreadable body (protocol section 3).
    http_kodu: teshis icin HTTP durumu (0 = baglanti yok); urun gunluge yalniz bunu yazar (v1.1.1)."""
    ulasilamadi: bool = False
    belge: str = ""
    sebep: str = ""          # "koltuk_dolu" or one of REDDEDEN
    koltuk: int = 0
    kullanilan: int = 0
    http_kodu: int = 0


def _gonder(yol, anahtar, makine, adres):
    """(cevap sozlugu ya da None, HTTP kodu; 0 = baglanti kurulamadi)."""
    adres = adres or ADRES
    govde = json.dumps({"anahtar": anahtar, "urun": urun_ayari.SITE_KODU, "makine_ozeti": makine}).encode()
    istek = urllib.request.Request(f"{adres}/{yol}", data=govde, method="POST",
                                   headers={"Content-Type": "application/json", "User-Agent": KIMLIK})
    baglam = ssl.create_default_context()  # verification on; Windows store via load_default_certs
    try:
        with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI, context=baglam) as yanit:
            if yanit.status != 200:
                return None, yanit.status
            return json.loads(yanit.read(64 * 1024)), 200
    except urllib.error.HTTPError as e:
        return None, e.code
    except (urllib.error.URLError, OSError, ValueError):
        return None, 0


def etkinlestir(anahtar, makine, adres=None):
    """First activation and renewal (idempotent on the server)."""
    d, kod = _gonder("etkinlestir", anahtar, makine, adres)
    if not isinstance(d, dict) or not isinstance(d.get("tamam"), bool):
        return Cevap(ulasilamadi=True, http_kodu=kod)
    sayi = {k: d[k] for k in ("koltuk", "kullanilan") if isinstance(d.get(k), int)}
    if d["tamam"]:
        if not isinstance(d.get("belge"), str):
            return Cevap(ulasilamadi=True, http_kodu=kod)
        return Cevap(belge=d["belge"], http_kodu=kod, **sayi)
    sebep = d.get("sebep")
    if sebep == "koltuk_dolu" or sebep in REDDEDEN:
        return Cevap(sebep=sebep, http_kodu=kod, **sayi)
    return Cevap(ulasilamadi=True, http_kodu=kod)


def birak(anahtar, makine, adres=None):
    """Free this machine's seat. Best effort: the caller removes the local license anyway."""
    return _gonder("birak", anahtar, makine, adres)[0] is not None
