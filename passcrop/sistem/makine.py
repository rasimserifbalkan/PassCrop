r"""Machine identity and the protected clock value (Windows registry).

Pattern taken from CsvDrill (sistem/makine.py, read 2026-10-12, manager's instruction); this file is PassCrop's own.

MachineGuid is only read, from HKLM (no administrator needed). The raw value is only digested
(lisans.makine_ozeti): it is never sent, stored or logged. The second copy of the latest clock value the program
has seen lives under HKCU\Software\Gelkansoft\PassCrop, the user-data key of the shared installer template
(removed with the user's data when they ask for that at uninstall).
"""
import winreg

from passcrop import AD

_KRIPTO = r"SOFTWARE\Microsoft\Cryptography"
_SAAT = r"Software\Gelkansoft" + "\\" + AD


class MakineHatasi(OSError):
    """MachineGuid could not be read: no activation, Pro stays off (etkinlestirme-protokolu.md 1)."""


def guid() -> str:
    """MachineGuid from the 64-bit view of the registry."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _KRIPTO, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as anahtar:
            deger, tur = winreg.QueryValueEx(anahtar, "MachineGuid")
    except OSError as hata:
        raise MakineHatasi(f"MachineGuid okunamadi tur={type(hata).__name__}") from None
    if tur != winreg.REG_SZ or not deger.strip():
        raise MakineHatasi("MachineGuid bos")
    return deger


def son_zaman_oku() -> int:
    """Second copy of the latest clock value seen (the first is in the licence file). 0 if there is none."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _SAAT) as anahtar:
            deger, tur = winreg.QueryValueEx(anahtar, "SonZaman")
    except OSError:
        return 0
    return deger if tur == winreg.REG_QWORD else 0


def son_zaman_yaz(deger: int) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _SAAT) as anahtar:
        winreg.SetValueEx(anahtar, "SonZaman", 0, winreg.REG_QWORD, int(deger))
