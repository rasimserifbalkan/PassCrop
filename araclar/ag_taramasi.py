"""The static half of the network rule on the built program (Faz 5, F6b): every file of the package is searched
for the addresses telemetry is sent to and for the names of the usual telemetry clients. Uses no network.

The patterns come from the experiment that caught mediapipe sending usage metrics (deney/d3_ag_izi.py,
deney/d3_mediapipe_telemetri.md). A static search proves no behaviour: it says whether such a code path could be
in the package. The other half is measured while the program runs (deney/d17).

Two kinds of finding:
  - a known telemetry endpoint inside a URL: always stops the build, there is no exception list for it;
  - a term (telemetry, sentry, ...): stops the build unless that file and term are in BILINEN below with the
    number of matches seen and what they really are. A new match, or one match more or fewer than was looked at,
    is read by a person before the list is changed.

    python araclar/ag_taramasi.py <folder> [--ayrinti]
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

URL = re.compile(rb"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]{4,200}")
DIZGI = re.compile(rb"[\x20-\x7e]{6,160}")
# term -> pattern (case-insensitive). The short ones (1ds, aria) are bounded so that random bytes do not match.
TERIMLER = {
    "clearcut": rb"clearcut",
    "play.googleapis": rb"play\.googleapis",
    "1ds": rb"(?<![A-Za-z0-9])1ds(?![A-Za-z0-9])|OneDS|onedscollector",
    "aria": rb"(?<![A-Za-z])aria(?:[-_.]?sdk|[-_.]?telemetry|\.microsoft)|ARIA_|AriaSDK",
    "events.data.microsoft.com": rb"events\.data\.microsoft\.com",
    "vortex": rb"vortex(?:\.data|-win|[-.]sandbox)?\.(?:data\.)?microsoft\.com|(?<![A-Za-z])vortex(?![A-Za-z])",
    "telemetry": rb"telemetry",
    "applicationinsights": rb"applicationinsights|dc\.services\.visualstudio\.com",
    "sentry": rb"sentry\.io|sentry[-_]dsn|(?<![A-Za-z])sentry(?![A-Za-z])",
    "crashpad": rb"crashpad",
}
# host names that count as a place data is sent to: a URL with one of these stops the build
UC_ALANLARI = re.compile(r"play\.googleapis\.com|events\.data\.microsoft\.com|vortex|applicationinsights|visualstudio\.com|"
                         r"sentry\.io|google-analytics\.com|app-measurement\.com|firebaselogging", re.I)
# (path inside the package, lower case; term) -> (matches counted, what they are). Each was opened and read: the first
# seven in deney/d3_ag_sonuc.md, the last when this product's own package was first scanned (deney/d16_sonuc.md).
# The count is part of the entry: a second "telemetry" in a file is a new finding, not a known one.
BILINEN = {
    ("_ssl.pyd", "aria"): (1, "names of ARIA cipher suites (TLS_RSA_WITH_ARIA_128_GCM_SHA256 ...)"),
    ("libcrypto-3.dll", "aria"): (36, "names of ARIA cipher suites"),
    ("libssl-3.dll", "aria"): (54, "names of ARIA cipher suites"),
    ("libcrypto-3.dll", "sentry"): (1, "a format string: '%*sEntry %0d:'"),
    ("cv2/cv2.pyd", "1ds"): (3, "random bytes inside machine code, no readable text around them"),
    ("qt6gui.dll", "vortex"): (1, "table of monitor makers: 'Vortex Computersysteme GmbH'"),
    ("vcruntime140.dll", "telemetry"): (2, "symbols of the VC runtime: __telemetry_main_invoke_trigger, __telemetry_main_return_trigger"),
    ("passcrop.exe", "telemetry"): (1, "our own docstring in sistem/algilama.py, compiled in: 'no mediapipe, no onnxruntime (both "
                                       "ship telemetry, see deney/d3_mediapipe_telemetri.md)'"),
}


def incele(veri: bytes) -> tuple[dict[str, int], list[str], collections.Counter]:
    """(count per term, known endpoints found in URLs, every host name in a URL with its count)."""
    sayilar = {ad: len(re.findall(desen, veri, flags=re.I)) for ad, desen in TERIMLER.items()}
    alanlar, uclar = collections.Counter(), []
    for m in URL.finditer(veri):
        adres = m.group().decode("ascii", "replace")
        alan = adres.split("/")[2].lower()
        alanlar[alan] += 1
        if UC_ALANLARI.search(alan) and adres[:120] not in uclar:
            uclar.append(adres[:120])
    return sayilar, uclar, alanlar


def ornekler(veri: bytes, terim: str, en_cok: int = 5) -> list[str]:
    """Readable strings around the matches of one term: what a person looks at before a match goes into BILINEN."""
    desen, gorulen = re.compile(TERIMLER[terim], re.I), []
    for m in DIZGI.finditer(veri):
        if desen.search(m.group()) and m.group() not in gorulen:
            gorulen.append(m.group())
            if len(gorulen) >= en_cok:
                break
    return [g.decode("ascii", "replace")[:150] for g in gorulen]


def tara(klasor: Path, bilinen: dict | None = None) -> dict:
    """Scan every file under `klasor`. Result: files scanned, "uclar" (file -> endpoints: must be empty),
    "yeni" (file -> {term: examples} not in the known list: must be empty), "bilinen" (the known matches that were
    seen), "alan_adlari" (every host name in a URL, with the number of files it is in)."""
    bilinen = BILINEN if bilinen is None else bilinen
    sonuc = {"dosya": 0, "uclar": {}, "yeni": {}, "bilinen": {}, "alan_adlari": collections.Counter()}
    for yol in sorted(p for p in klasor.rglob("*") if p.is_file()):
        ad = yol.relative_to(klasor).as_posix().lower()
        veri = yol.read_bytes()
        sayilar, uclar, alanlar = incele(veri)
        sonuc["dosya"] += 1
        sonuc["alan_adlari"].update(set(alanlar))
        if uclar:
            sonuc["uclar"][ad] = uclar
        for terim, adet in sayilar.items():
            if not adet:
                continue
            if bilinen.get((ad, terim), (None,))[0] == adet:
                sonuc["bilinen"][f"{ad}: {terim}"] = adet
            else:
                beklenen = [f"(bilinen {bilinen[(ad, terim)][0]}, bulunan {adet})"] if (ad, terim) in bilinen else []
                sonuc["yeni"].setdefault(ad, {})[terim] = beklenen + ornekler(veri, terim)
    sonuc["alan_adlari"] = dict(sorted(sonuc["alan_adlari"].items()))
    return sonuc


def temiz(sonuc: dict) -> bool:
    return not sonuc["uclar"] and not sonuc["yeni"]


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("klasor", type=Path)
    a.add_argument("--ayrinti", action="store_true", help="every host name found in a URL as well")
    args = a.parse_args(argv)
    sonuc = tara(args.klasor)
    print(f"taranan dosya: {sonuc['dosya']} | bilinen telemetri ucu iceren: {len(sonuc['uclar'])} | listede olmayan terim "
          f"eslesmesi olan dosya: {len(sonuc['yeni'])} | bilinen (gerekcesi yazili) eslesme: {len(sonuc['bilinen'])}")
    for ad, uclar in sonuc["uclar"].items():
        print(f"UC  {ad}: {'; '.join(uclar)}")
    for ad, terimler in sonuc["yeni"].items():
        for terim, satirlar in terimler.items():
            print(f"YENI  {ad}: {terim}")
            for satir in satirlar:
                print(f"      > {satir}")
    if args.ayrinti:
        for alan, adet in sonuc["alan_adlari"].items():
            print(f"  {adet:3d} dosya  {alan}")
    return 0 if temiz(sonuc) else 1


if __name__ == "__main__":
    sys.exit(main())
