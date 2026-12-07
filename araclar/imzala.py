"""Build-time integrity signature (koruma/butunluk-imzasi.md 5).

Pattern taken from CsvDrill (araclar/imzala.py, read 2026-10-13; the same as Proofshot's and CloakPaste's); this
file is PassCrop's own. It does NOT make keys: the shared build key is already on the build machine and a new one
is never produced here ([M]).

    python araclar/imzala.py <exe>                 # appends the signature block
    python araclar/imzala.py --dogrula <exe>       # verifies with the product's own code

The private key is only in %USERPROFILE%\\.gelkansoft\\derleme_anahtari.pem (not in the repository, the package or
on a server); it is read and never printed, logged or written anywhere. Signing uses `cryptography` (build machine
only, requirements-derleme.txt; it does not go into the package).
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cryptography.hazmat.primitives import serialization  # noqa: E402

from passcrop.cekirdek import butunluk  # noqa: E402
from passcrop.lisans_istemcisi.urun_ayari import SITE_KODU  # noqa: E402

VARSAYILAN_ANAHTAR = Path(os.environ.get("USERPROFILE", Path.home())) / ".gelkansoft" / "derleme_anahtari.pem"
ANAHTAR_NO = 1


class ImzaHatasi(RuntimeError):
    pass


def acik_anahtar(anahtar_yolu) -> bytes:
    """The public half of the build key (compared with urun_ayari.DERLEME before a release is built)."""
    ozel = serialization.load_pem_private_key(Path(anahtar_yolu).read_bytes(), password=None)
    return ozel.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def imzala(exe, anahtar_yolu, k: int = ANAHTAR_NO, site_kodu: str = SITE_KODU) -> None:
    exe = Path(exe)
    veri = exe.read_bytes()
    if butunluk.blok_bul(veri) is not None:
        raise ImzaHatasi("zaten imzali")
    if butunluk._alanlar(veri)[2] is not None:
        raise ImzaHatasi("Authenticode tablosu var: bizim blok Authenticode'dan ONCE eklenir")
    ozel = serialization.load_pem_private_key(Path(anahtar_yolu).read_bytes(), password=None)
    imza = ozel.sign(butunluk.mesaj(site_kodu, butunluk.ozet(veri, len(veri))))
    exe.write_bytes(veri + imza + bytes([k]) + b"\0\0\0" + butunluk.SIHIR)


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("exe", type=Path)
    a.add_argument("--dogrula", action="store_true")
    a.add_argument("--anahtar", type=Path, default=VARSAYILAN_ANAHTAR)
    args = a.parse_args(argv)
    if args.dogrula:
        from passcrop.lisans_istemcisi.urun_ayari import DERLEME

        tamam = butunluk.dogrula(args.exe.read_bytes(), SITE_KODU, DERLEME)
        print("gecerli" if tamam else "GECERSIZ")
        return 0 if tamam else 1
    imzala(args.exe, args.anahtar)
    print(f"imzalandi: {args.exe.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
