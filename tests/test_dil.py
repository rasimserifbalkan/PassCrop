import json
import re
from pathlib import Path

PAKET = Path(__file__).parent.parent / "passcrop"
DILLER = PAKET / "diller"
ZORUNLU = ("tr", "en")


def _veri(kod):
    return json.loads((DILLER / f"{kod}.json").read_text(encoding="utf-8"))


def _kaynaklar():
    return [p for p in PAKET.rglob("*.py") if "gelkansoft_tema" not in p.parts]


def test_tr_en_ayni_anahtarlar():
    tr, en = set(_veri("tr")), set(_veri("en"))
    assert not tr - en, f"en.json'da eksik: {tr - en}"
    assert not en - tr, f"tr.json'da eksik: {en - tr}"


def test_diger_dillerde_fazla_anahtar_yok():
    en = set(_veri("en"))
    for dosya in DILLER.glob("*.json"):
        if dosya.stem not in ZORUNLU:
            fazla = set(_veri(dosya.stem)) - en
            assert not fazla, f"{dosya.name} fazla anahtar: {fazla}"


def test_yer_tutucular_eslesir():
    tr_veri, en_veri = _veri("tr"), _veri("en")
    desen = re.compile(r"\{(\w*)\}")
    hatalar = []
    for anahtar in tr_veri:
        tr_tt = set(desen.findall(tr_veri[anahtar]))
        en_tt = set(desen.findall(en_veri.get(anahtar, "")))
        if tr_tt != en_tt or "" in tr_tt:
            hatalar.append(f"{anahtar}: tr={tr_tt} en={en_tt}")
    assert not hatalar, "isimsiz ya da eslesmeyen yer tutucu:\n" + "\n".join(hatalar)


def test_deger_bos_degil():
    for kod in ZORUNLU:
        bos = [k for k, v in _veri(kod).items() if not v.strip()]
        assert not bos, f"{kod}.json'da bos degerler: {bos}"


def test_koddaki_her_anahtar_tanimli():
    tanimli = set(_veri("en"))
    kullanilan = set()
    for dosya in _kaynaklar():
        metin = dosya.read_text(encoding="utf-8")
        kullanilan.update(re.findall(r"""\bD\(\s*["']([^"'{}]+)["']""", metin))
        for onek in re.findall(r"""\bD\(\s*f["']([^"'{}]+)\{""", metin):
            assert any(a.startswith(onek) for a in tanimli), f"{dosya.name}: '{onek}' ile baslayan anahtar yok"
    assert kullanilan, "tarama hicbir D() cagrisi bulamadi"
    assert not kullanilan - tanimli, f"dil dosyasinda olmayan anahtar: {kullanilan - tanimli}"


def test_kullanilmayan_anahtar_yok():
    metin = "\n".join(d.read_text(encoding="utf-8") for d in _kaynaklar())
    onekler = re.findall(r"""\bD\(\s*f["']([^"'{}]+)\{""", metin)
    artik = [a for a in _veri("en")
             if f'"{a}"' not in metin and f"'{a}'" not in metin and not any(a.startswith(o) for o in onekler)]
    assert not artik, f"kodda kullanilmayan anahtar: {artik}"


def test_arayuz_metni_koda_yazilmamis():
    # user-visible text lives in the language files: no Turkish letters in source strings outside the language
    # names of the settings window
    izinli = {"Türkçe"}
    hatalar = []
    for dosya in _kaynaklar():
        for sabit in re.findall(r'"([^"\n]*[çğıöşüÇĞİÖŞÜ][^"\n]*)"', dosya.read_text(encoding="utf-8")):
            if sabit not in izinli:
                hatalar.append(f"{dosya.name}: {sabit!r}")
    assert not hatalar, "\n".join(hatalar)


def test_dil_dosyalarinda_kullanici_yolu_yok():
    for kod in ZORUNLU:
        for anahtar, deger in _veri(kod).items():
            assert not re.search(r"[A-Za-z]:\\Users\\", deger), f"{kod}.json[{anahtar}]"
