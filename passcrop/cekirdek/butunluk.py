"""Exe integrity signature (koruma/butunluk-imzasi.md). Pure: works on bytes.

Pattern and code taken from CsvDrill (csvdrill/cekirdek/butunluk.py, read 2026-10-13; itself the same as CloakPaste's
and Proofshot's: one problem, one solution across the products); this file is PassCrop's own.

Block appended by the build script (araclar/imzala.py), before any Authenticode signing:
    signature(64) | k(1) | 00 00 00 | b"GKIMZA01"
Digest input: the file up to the block, without the optional header CheckSum (4 bytes) and the Security
data-directory entry (8 bytes). Everything from the block on (the block, the 0-7 zero bytes Authenticode pads with,
the certificate table) is outside, so signing with Authenticode later keeps our signature valid.
    message = b"GKIMZA1\\n" + site code + b"\\n" + sha256(digest input)  (raw 32 bytes)
"""
from __future__ import annotations

import hashlib
import struct

from passcrop.lisans_istemcisi import ed25519

SIHIR = b"GKIMZA01"
BLOK = 76


class PEHatasi(ValueError):
    """Not a PE file this module understands."""


def _alanlar(veri: bytes) -> tuple[int, int, int | None]:
    """(CheckSum offset, Security entry offset, certificate table start or None)."""
    if len(veri) < 0x40 or veri[:2] != b"MZ":
        raise PEHatasi("no MZ header")
    pe = struct.unpack_from("<I", veri, 0x3C)[0]
    if veri[pe:pe + 4] != b"PE\0\0":
        raise PEHatasi("no PE signature")
    opt = pe + 24
    sihir = struct.unpack_from("<H", veri, opt)[0]
    if sihir == 0x10B:
        dizinler = opt + 96
    elif sihir == 0x20B:
        dizinler = opt + 112
    else:
        raise PEHatasi("unknown optional header")
    guvenlik = dizinler + 4 * 8
    adres, boy = struct.unpack_from("<II", veri, guvenlik)
    return opt + 64, guvenlik, (adres if boy else None)


def blok_bul(veri: bytes) -> tuple[int, bytes, int] | None:
    """(block start, signature, k) or None."""
    _, _, sertifika = _alanlar(veri)
    son = sertifika if sertifika is not None else len(veri)
    for atla in range(8):  # Authenticode aligns the certificate table to 8 bytes
        bitis = son - atla
        if bitis < BLOK:
            break
        if veri[bitis - 8:bitis] == SIHIR and not any(veri[bitis:son]):
            bas = bitis - BLOK
            return bas, bytes(veri[bas:bas + 64]), veri[bas + 64]
        if veri[bitis - 1] != 0:
            break
    return None


def ozet(veri: bytes, bitis: int) -> bytes:
    """sha256 of veri[:bitis] without the CheckSum and Security entry fields."""
    denetim, guvenlik, _ = _alanlar(veri)
    h = hashlib.sha256()
    h.update(veri[:denetim])
    h.update(veri[denetim + 4:guvenlik])
    h.update(veri[guvenlik + 8:bitis])
    return h.digest()


def mesaj(site_kodu: str, ozet_: bytes) -> bytes:
    return b"GKIMZA1\n" + site_kodu.encode() + b"\n" + ozet_


def dogrula(veri: bytes, site_kodu: str, acik_anahtarlar: dict) -> bool:
    """True only when the block is present and signed by a known build key."""
    try:
        bulunan = blok_bul(veri)
        if bulunan is None:
            return False
        bas, imza, k = bulunan
        acik = acik_anahtarlar.get(k)
        return bool(acik) and ed25519.dogrula(acik, mesaj(site_kodu, ozet(veri, bas)), imza)
    except (PEHatasi, struct.error):
        return False
