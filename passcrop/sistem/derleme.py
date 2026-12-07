"""Is this the compiled program, where is its exe, and is that file intact (koruma/butunluk-imzasi.md 4)?

Pattern taken from CsvDrill (csvdrill/sistem/derleme.py, read 2026-10-13); this file is PassCrop's own.

Compiled or not is asked the Nuitka way (proje-baslama-talimatlari.md 8.1): Nuitka puts __compiled__ into the
globals of every module it compiles; nothing here depends on PyInstaller.

The integrity check runs in the compiled program only, once per process, in a background thread started before
Qt (the exe is read, SHA-256, one Ed25519 verification in pure Python); a caller that asks while it runs waits on
the lock. From source there is no exe to check. No block, a bad signature, an unreadable exe -> the answer is "no":
only Pro closes (licence state BUTUNLUK_BOZUK), the program does not crash and the free features never ask.
"""
from __future__ import annotations

import ctypes
import logging
import threading
import time
from pathlib import Path

from passcrop.cekirdek import butunluk
from passcrop.lisans_istemcisi import urun_ayari

_log = logging.getLogger(__name__)
_kilit = threading.Lock()
_sonuc: bool | None = None  # None: not checked yet


def derlenmis() -> bool:
    return "__compiled__" in globals()


def exe_yolu() -> Path:
    """The exe of this very process, from Windows. Not sys.executable: in a Nuitka standalone folder that names a
    python.exe that does not exist (measured in CloakPaste's first trial build)."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
    kernel32.GetModuleFileNameW.restype = ctypes.c_uint32
    boy = 32768
    tampon = ctypes.create_unicode_buffer(boy)
    n = kernel32.GetModuleFileNameW(None, tampon, boy)
    if n == 0 or n >= boy:
        raise ctypes.WinError(ctypes.get_last_error())
    return Path(tampon.value)


def butunlugu_baslat() -> None:
    """At start-up, before Qt: begin the check in the background. From source it does nothing."""
    if derlenmis():
        threading.Thread(target=butunluk_tamam, name="butunluk", daemon=True).start()


def butunluk_biliniyor() -> bool:
    return _sonuc is not None


def butunluk_tamam() -> bool:
    """Once per process; a caller that asks while the check runs waits. From source: True."""
    global _sonuc
    with _kilit:
        if _sonuc is None:
            _sonuc = _denetle()
        return _sonuc


def _denetle() -> bool:
    if not derlenmis():
        return True
    bas = time.monotonic()
    try:
        veri = exe_yolu().read_bytes()
    except OSError as hata:
        _log.warning("exe okunamadi tur=%s", type(hata).__name__)
        veri = b""
    tamam = butunluk.dogrula(veri, urun_ayari.SITE_KODU, urun_ayari.DERLEME)
    _log.info("butunluk denetimi ms=%d tamam=%s", (time.monotonic() - bas) * 1000, tamam)
    return tamam
