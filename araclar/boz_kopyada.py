"""Mutation check ("bozma denemesi") in a throw-away COPY of the repository: do the tests notice when the code is
broken on purpose?

The source tree is never changed. A mutation applied in place once met another session's run of the whole suite
(2026-10-13: for 18 seconds araclar/msix.py was a broken file, and a run that collected its tests in that moment
reported "1 failed"); so the rule is: a copy in a temporary folder, deleted when the work is done. Nothing of this
goes into the package or into the tests.

    python araclar/boz_kopyada.py <hedef dosya (depoya gore)> <test yolu> <bozmalar.json> [-x]

bozmalar.json: [[ad, eski, yeni], ...]; every "eski" must occur exactly once in the target file. Without -x every
test of the given path runs, so the output says how many tests each mutation breaks. Exit code 0 only if every
mutation was noticed.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
# what a test run does not need: environments, build output, experiment output, notes, version control
_ATLA = shutil.ignore_patterns(".venv", "build", "__pycache__", "_cikti", ".git", ".claude", "tasks", "*.pyc")
VERI_KALAN = ("d5",)  # of deney/_veri only the raw copies of the official pages (the quotation tests read them)


def ATLA(klasor: str, adlar: list[str]) -> set[str]:
    """Photos of real people (deney/_veri/gercek, dogrulama, ...) never leave deney/: of the experiment data only the
    raw source pages and the documents lying directly in _veri are copied."""
    atlanan = set(_ATLA(klasor, adlar))
    if Path(klasor).name == "_veri" and Path(klasor).parent.name == "deney":
        atlanan |= {ad for ad in adlar if (Path(klasor) / ad).is_dir() and ad not in VERI_KALAN}
        atlanan |= {ad for ad in adlar if Path(ad).suffix.lower() in (".jpg", ".jpeg", ".png", ".heic")}
    return atlanan


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    hedef, test_yolu, bozmalar = sys.argv[1], sys.argv[2], json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
    # an absolute path would win over the copy's folder when the two are joined, and the mutation would land in the
    # source tree: only a path inside the repository, written relative to it, is accepted
    if Path(hedef).is_absolute() or Path(hedef).drive or ".." in Path(hedef).parts or not (KOK / hedef).is_file():
        print(f"hedef depoya gore goreli bir dosya yolu olmali: {hedef}")
        return 2
    ek = ["-x"] if "-x" in sys.argv[4:] else []
    komut = [sys.executable, "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider"]
    with tempfile.TemporaryDirectory(prefix="passcrop-bozma-") as t:
        kopya = Path(t) / KOK.name
        shutil.copytree(KOK, kopya, ignore=ATLA)
        dosya = (kopya / hedef).resolve()
        if kopya.resolve() not in dosya.parents:
            print("hedef kopyanin disina cikiyor: durdu")
            return 2
        asil = dosya.read_text(encoding="utf-8")
        calistir = dict(cwd=kopya, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        s = subprocess.run([*komut, *test_yolu.split()], **calistir)
        print("bozmadan once (kopyada):", (s.stdout.strip().splitlines() or ["?"])[-1], flush=True)
        if s.returncode != 0:
            print(s.stdout[-1500:])
            return 2
        yakalanan = 0
        for ad, eski, yeni in bozmalar:
            if asil.count(eski) != 1:
                print(f"bozma uygulanamadi ({ad}): aranan metin {asil.count(eski)} kez geciyor")
                return 2
            dosya.write_text(asil.replace(eski, yeni), encoding="utf-8")
            s = subprocess.run([*komut, *ek, *test_yolu.split()], **calistir)
            # a mutation that breaks collection or a fixture is noticed too (pytest then writes ERROR, not FAILED)
            dusen = re.findall(r"^(?:FAILED|ERROR) (\S+)", s.stdout, re.M)
            fark_edildi = bool(dusen) or s.returncode not in (0, 5)
            yakalanan += fark_edildi
            print(f"[{'YAKALANDI' if fark_edildi else 'KACTI'}] {ad}: {(s.stdout.strip().splitlines() or ['?'])[-1]} | "
                  f"{[d.split('::')[-1][:60] for d in dusen]}", flush=True)
        dosya.write_text(asil, encoding="utf-8")
    print(f"{yakalanan}/{len(bozmalar)} yakalandi; kaynak agaca dokunulmadi, kopya silindi")
    return 0 if yakalanan == len(bozmalar) else 1


if __name__ == "__main__":
    sys.exit(main())
