import json
import re
from pathlib import Path

PAKET = Path(__file__).parent.parent / "passcrop"
YARDIM = PAKET / "yardim"


def test_her_konu_tr_ve_en_var():
    from passcrop.arayuz.yardim_penceresi import KONULAR

    for dil in ("tr", "en"):
        dosyalar = {p.stem for p in (YARDIM / dil).glob("*.md")}
        assert dosyalar == set(KONULAR), f"{dil}: {dosyalar ^ set(KONULAR)}"
        for konu in KONULAR:
            assert (YARDIM / dil / f"{konu}.md").read_text(encoding="utf-8").lstrip().startswith("# ")


def test_konu_basliklari_dil_dosyasinda():
    from passcrop.arayuz.yardim_penceresi import KONULAR

    for dil in ("tr", "en"):
        veri = json.loads((PAKET / "diller" / f"{dil}.json").read_text(encoding="utf-8"))
        assert {f"yardim.konu.{k}" for k in KONULAR} <= set(veri)


def test_konu_metni_ingilizceye_duser():
    from passcrop.arayuz.yardim_penceresi import konu_metni

    assert konu_metni("baslarken", "tr").startswith("# Başlarken")
    assert konu_metni("baslarken", "de").startswith("# Getting started")
    assert konu_metni("olmayan_konu", "tr") == ""


def test_yardim_olmayan_ozelligi_vaat_etmez():
    # Help and interface never promise acceptance and never claim identity checking or recognition. (Words for
    # features that do not exist are not banned here: a text may say what the program does NOT do, as the FAQ does
    # for the background; three attempts at such a ban only produced false alarms.)
    yasak = re.compile(r"garanti|guarantee|kimlik do[gğ]rulama|y[uü]z tan[ıi]ma|face recognition|"
                       r"biyometrik do[gğ]rulama|biometric verification|\bonaylı\b|kabul edilir|"
                       r"otomatik (baş|tepe)|automatic (head|crown)", re.I)
    metinler = {d.name + "/" + d.parent.name: d.read_text(encoding="utf-8") for d in YARDIM.rglob("*.md")}
    for dil in ("tr", "en"):
        # only what the user reads: the values, not the key names
        metinler[f"{dil}.json"] = "\n".join(json.loads((PAKET / "diller" / f"{dil}.json").read_text(encoding="utf-8")).values())
    for ad, metin in metinler.items():
        bulunan = yasak.search(metin)
        assert not bulunan, f"{ad}: {bulunan.group()!r}"


def test_yardim_penceresi_konuyu_gosterir(tr):
    from passcrop.arayuz.yardim_penceresi import KONULAR, YardimPenceresi

    pencere = YardimPenceresi("gizlilik")
    try:
        assert pencere.liste.currentRow() == KONULAR.index("gizlilik")
        assert "LOCALAPPDATA" in pencere.metin.toPlainText()
        assert pencere.liste.count() == len(KONULAR)
        boyutlar = set()
        blok = pencere.metin.document().begin()
        while blok.isValid():
            parca = blok.begin()
            while not parca.atEnd():
                if parca.fragment().isValid():
                    boyutlar.add(round(parca.fragment().charFormat().font().pointSizeF(), 1))
                parca += 1
            blok = blok.next()
        assert len(boyutlar) <= 3, f"bir pencerede en cok 3 yazi boyutu: {boyutlar}"
    finally:
        pencere.close()
