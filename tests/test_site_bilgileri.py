"""The texts written for the website and the Store listing (site-bilgileri/) say what the product is: the same
Free/Pro table, the same price, the same number of sizes, the limits spelled out, and none of the claims the product
does not make ([M]: marketing text never contradicts the product)."""
import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest

KOK = Path(__file__).parent.parent
KIT = KOK / "site-bilgileri"
pytestmark = pytest.mark.skipif(not KIT.exists(), reason="site-bilgileri/ is not present in open-source checkout")
METIN = KIT / "metinler"
URUN = {"tr": METIN / "urun-tr.md", "en": METIN / "urun-en.md"}
STORE = {"tr": METIN / "store-tr.md", "en": METIN / "store-en.md"}
REHBER = {"tr": KIT / "rehberler" / "tr", "en": KIT / "rehberler" / "en"}
GIZLILIK = {"tr": KIT / "yasal" / "gizlilik-tr.md", "en": KIT / "yasal" / "privacy-en.md"}


def oku(yol: Path) -> str:
    return yol.read_text(encoding="utf-8")


def tablo(metin: str, baslik: str) -> list[list[str]]:
    """Rows of the first Markdown table after the given heading (without the header and separator rows)."""
    bolum = metin.split(baslik, 1)[1]
    satirlar = []
    for satir in bolum.splitlines()[1:]:
        if satir.startswith("|"):
            satirlar.append([h.strip() for h in satir.strip().strip("|").split("|")])
        elif satirlar:
            break
    return satirlar[2:]


def bolum(metin: str, baslik: str) -> str:
    """The text from the given heading up to the next heading of the same kind."""
    govde = metin.split(baslik, 1)[1]
    sonraki = re.search(r"^## |^[A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ ]{6,}$", govde, re.M)
    return govde[:sonraki.start()] if sonraki else govde


def test_ucretsiz_pro_tablosu_surumler_ve_kodla_ayni():
    from passcrop import ozellikler

    karar = [(s[0], s[1], s[2]) for s in tablo(oku(KOK / "satis" / "surumler.md"), "## Karar")]
    tr = tablo(oku(URUN["tr"]), "## Ücretsiz / Pro")
    en = tablo(oku(URUN["en"]), "## Free / Pro")
    assert [tuple(s) for s in tr[:-1]] == karar, "TR tablo satis/surumler.md ile satir satir ayni"
    assert tr[-1][0] == "Fiyat" and en[-1][0] == "Price"
    pro_gerekir = list(ozellikler.PRO_GEREKIR.values())
    for satirlar in (tr, en):
        assert [(s[1], s[2]) for s in satirlar[:-1]] == [("—" if pro else "✓", "✓") for pro in pro_gerekir], \
            "ucretsiz ve Pro sutunlari koddaki Pro kararinin aynisi, ayni sirada"


def test_fiyat_ve_kosullar_koddaki_sabitlerle_ayni():
    from passcrop import ozellikler

    fiyat = ozellikler.PRO_FIYATI_USD
    beklenen = {"tr": (fiyat.replace(".", ",") + " USD", f"{ozellikler.CIHAZ_SAYISI} bilgisayar", f"{ozellikler.IADE_GUNU} gün"),
                "en": ("$" + fiyat, f"{ozellikler.CIHAZ_SAYISI} computers", f"{ozellikler.IADE_GUNU} days")}
    for dil in ("tr", "en"):
        for yol in (URUN[dil], STORE[dil]):
            metin = oku(yol).replace(f"{ozellikler.IADE_GUNU}-day", f"{ozellikler.IADE_GUNU} days")  # "14-day refund" is the other products' wording
            for parca in beklenen[dil]:
                assert parca in metin, f"{yol.name}: {parca}"
            # no other price anywhere in the text, however it is written (9 USD, USD 9.00, $ 9, 9 dolar, ...)
            sayilar = re.findall(r"(\d+(?:[.,]\d+)?)\s?(?:USD|\$|dolar|dollars?)|(?:USD|\$)\s?(\d+(?:[.,]\d+)?)", metin, re.I)
            assert {a or b for a, b in sayilar} == {fiyat.replace(".", ",") if dil == "tr" else fiyat}, (yol.name, sayilar)


def test_olcu_sayisi_olculer_dosyasiyla_ayni():
    adet = len(json.loads(oku(KOK / "passcrop" / "cekirdek" / "olculer.json")))
    yazi = {9: ("Dokuz", "Nine")}[adet]  # a tenth size changes the texts: this line then fails on purpose
    assert f"{yazi[0]} ölçü" in oku(STORE["tr"]) and f"{yazi[1]} sizes" in oku(STORE["en"])
    # wherever a text counts the sizes in digits, it is this number and no other
    for yol, kalip in ((URUN["tr"], r"(\d+) ölçü\b"), (URUN["en"], r"(\d+) sizes\b"), (STORE["tr"], r"(\d+) ölçü\b"), (STORE["en"], r"(\d+) sizes\b")):
        sayilar = set(re.findall(kalip, oku(yol)))
        assert sayilar <= {str(adet)}, f"{yol.name}: {sayilar}"
    assert f"{adet} ölçü" in oku(URUN["tr"]) and f"{adet} sizes" in oku(URUN["en"])
    # ... and wherever it counts them in words: all sizes, the document sizes (the general one has no source), and the
    # sizes with a warning. A count that has gone stale ("four sizes carry a warning") fails here.
    olculer = json.loads(oku(KOK / "passcrop" / "cekirdek" / "olculer.json"))
    belge, uyarili = sum(o["tur"] == "belge" for o in olculer), sum(o.get("kullanim_durumu") == "uyari" for o in olculer)
    soz = {"tr": dict(zip("bir iki üç dört beş altı yedi sekiz dokuz on".split(), range(1, 11))),
           "en": dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))}
    kalip = {"tr": (r"\b(\w+) belge ölçü", r"\b(\w+) ölçü(?:de|nün|\b)"), "en": (r"\b(\w+) document sizes", r"\b(\w+) sizes")}
    for dil in ("tr", "en"):
        for yol in (URUN[dil], STORE[dil], METIN / "degisiklik-gunlugu.md"):
            metin = re.sub(r"\s+", " ", oku(yol)).lower()
            belgeler = {soz[dil][s] for s in re.findall(kalip[dil][0], metin) if s in soz[dil]}
            assert belgeler <= {belge}, f"{yol.name}: belge olcusu sayisi {belgeler}"
            hepsi = {soz[dil][s] for s in re.findall(kalip[dil][1], metin) if s in soz[dil]} - {1}
            assert hepsi <= {adet, uyarili}, f"{yol.name}: olcu sayisi {hepsi}"


def test_yapilmayan_iddialar_site_ve_store_metinlerinde_yok():
    # the same claims the built-in help never makes (tests/test_yardim.py), plus "signed" (there is no Authenticode
    # signature) and "uncrackable". README.md lists them as what not to write and is not a published text.
    yasak = re.compile(r"garanti|guarantee|kimlik do[gğ]rulama|y[uü]z tan[ıi]ma|face recognition|identity verification|"
                       r"biyometrik do[gğ]rulama|biometric verification|\bonaylı\b|onaylanmış|kabul edilir|kabul edilecektir|"
                       r"\bcertified\b|\bcompliant\b|officially approved|uyumludur|otomatik (baş|tepe)|"
                       r"automatic (head|crown)|\bimzalı\b|\bsigned\b|kırılmaz|uncrackable", re.I)
    dosyalar = [p for p in KIT.rglob("*.md") if p.name != "README.md"]
    assert len(dosyalar) >= 14
    for yol in dosyalar:
        bulunan = yasak.search(oku(yol))
        assert not bulunan, f"{yol.relative_to(KIT)}: {bulunan.group()!r}"


ULKE = {"tr_biyometrik": ("Türkiye", "Türkiye"), "ca_pasaport": ("Kanada", "Canada"), "fr_kimlik": ("Fransa", "France"),
        "us_pasaport": ("ABD", "United States"), "gb_pasaport": ("Birleşik Krallık", "United Kingdom")}
SAYI_ADI = {5: ("Beş ölçüde", "Five sizes")}
SINIRLAR = {
    "tr": {"kaynagin uyarisi": ("Kanada", "Fransa", "ABD", "Birleşik Krallık"), "kabul sozu yok": ("söyleyemez",),
           "fon satiri tahmin": ("tahmin",), "HEIC": ("HEIC",), "cocuk": ("Çocuk ve bebek",), "kucuk yuz": ("küçükse",)},
    "en": {"kaynagin uyarisi": ("Canada", "France", "United States", "United Kingdom"), "kabul sozu yok": ("cannot tell", "accepted"),
           "fon satiri tahmin": ("estimate",), "HEIC": ("HEIC",), "cocuk": ("children and babies",), "kucuk yuz": ("small in the picture",)},
}


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_sinirlar_metnin_icinde_acikca_yazar(dil):
    # the limits are part of the page, in a section of their own; they are not left to the FAQ
    basliklar = {"tr": ("## Bilmeniz gerekenler", "BİLMENİZ GEREKENLER"), "en": ("## What you should know", "WHAT YOU SHOULD KNOW")}[dil]
    for yol, baslik in ((URUN[dil], basliklar[0]), (STORE[dil], basliklar[1])):
        govde = re.sub(r"\s+", " ", bolum(oku(yol), baslik))  # a name may run over a line break
        for ad, parcalar in SINIRLAR[dil].items():
            for parca in parcalar:
                assert parca in govde, f"{yol.name}, {ad}: {parca!r} bolumde yok"


@pytest.mark.parametrize("dil", ["tr", "en"])
def test_uyarili_olculer_programdakilerle_ayni(dil):
    # the texts name exactly the sizes for which the program shows the source's warning, and count them the same way
    # (Türkiye joined them on 2026-10-13: its condition had been on pages the first scan did not read)
    uyarili = [o["kod"] for o in json.loads(oku(KOK / "passcrop" / "cekirdek" / "olculer.json")) if o.get("kullanim_durumu") == "uyari"]
    assert sorted(uyarili) == sorted(ULKE), "yeni uyarili olcu: metinler ve bu test birlikte guncellenir"
    sira = 0 if dil == "tr" else 1
    basliklar = {"tr": ("## Bilmeniz gerekenler", "BİLMENİZ GEREKENLER"), "en": ("## What you should know", "WHAT YOU SHOULD KNOW")}[dil]
    for yol, baslik in ((URUN[dil], basliklar[0]), (STORE[dil], basliklar[1])):
        govde = re.sub(r"\s+", " ", bolum(oku(yol), baslik))
        assert SAYI_ADI[len(uyarili)][sira] in govde, f"{yol.name}: uyarili olcu sayisi"
        for kod in uyarili:
            assert ULKE[kod][sira] in govde, f"{yol.name}: {kod}"
    nvi = {"tr": "fotokopi, bilgisayarda çoğaltılan ya da biyometrik olmayan", "en": "photocopies, photos reproduced on a computer and photos that are not biometric"}[dil]
    for yol in (URUN[dil], STORE[dil]):
        metin = re.sub(r"\s+", " ", oku(yol))
        assert nvi in metin, yol.name
        # what "reproduced on a computer" covers is never interpreted
        for yorum in ("evde basılan fotoğraf kabul edilmez", "home prints are not accepted", "yazıcıdan çıkan"):
            assert yorum not in metin, f"{yol.name}: {yorum}"


def test_tr_ve_en_ayni_bolumleri_ve_ayni_sayida_soruyu_tasir():
    for cift in (URUN, STORE, GIZLILIK):
        tr, en = oku(cift["tr"]), oku(cift["en"])
        assert len(re.findall(r"^## ", tr, re.M)) == len(re.findall(r"^## ", en, re.M)), cift["tr"].name
    sorular = [len(re.findall(r"^\*\*[^*]+\*\*$", bolum(oku(URUN[dil]), baslik), re.M)) for dil, baslik in (("tr", "## SSS"), ("en", "## FAQ"))]
    assert sorular[0] == sorular[1] and 8 <= sorular[0] <= 12, sorular
    assert len(list(REHBER["tr"].glob("*.md"))) == len(list(REHBER["en"].glob("*.md"))) == 3


def test_turkiye_rehberi_kaynagin_cumlelerini_kelimesi_kelimesine_verir():
    olcu = next(o for o in json.loads(oku(KOK / "passcrop" / "cekirdek" / "olculer.json")) if o["kod"] == "tr_biyometrik")
    cumleler = [c.strip() for c in olcu["kaynak_alinti"].split("|")] + olcu["kullanim_notu"] + [olcu["bas_kaynak_sozu"]]
    cumleler += [c.strip().replace("’", "'") for c in olcu["ek_kaynak_alinti"].split("|")]
    for dil, ad in (("tr", "turkiye-biyometrik-50x60.md"), ("en", "turkiye-biometric-photo-50x60.md")):
        metin = re.sub(r"\s+", " ", oku(REHBER[dil] / ad).replace("’", "'"))  # a quotation may run over a line break
        for cumle in cumleler:
            assert cumle.replace("’", "'") in metin, f"{ad}: {cumle[:50]!r}"
        # read on nvi.gov.tr on 2026-10-13 (the FAQ pages for the ID card and passport services)
        assert "Fotokopi, bilgisayarda çoğaltılan veya biyometrik olmayan fotoğraflar kabul edilmez." in metin, ad


def test_gizlilik_sayfasi_lisans_sunucusunu_ve_gonderilen_uc_seyi_soyler():
    # the address as written in the shared client (in the tests the module's own value points at a dead local port)
    kaynak = oku(KOK / "passcrop" / "lisans_istemcisi" / "etkinlestirme.py")
    sunucu = urlparse(re.search(r'^ADRES = "([^"]+)"', kaynak, re.M).group(1)).hostname
    assert sunucu.endswith("gelkansoft.com")
    for dil, ucu in (("tr", ("lisans anahtarınız", "ürünün adı", "özet")), ("en", ("licence key", "name of the product", "digest"))):
        metin = oku(GIZLILIK[dil])
        assert sunucu in metin and "`passcrop`" in metin and "%LOCALAPPDATA%\\PassCrop" in metin
        for parca in ucu:
            assert parca in metin, f"{GIZLILIK[dil].name}: {parca}"


def test_store_kisa_aciklama_sinirin_altinda_ve_kilavuz_cizgisi_olcuye_gore():
    # Partner Center allows 270 characters; 260 leaves room (the first draft was 290 in English, found by the manager)
    for dil, baslik in (("tr", "## Kısa açıklama"), ("en", "## Short description")):
        kisa = re.sub(r"\s+", " ", bolum(oku(STORE[dil]), baslik)).strip()
        assert 0 < len(kisa) <= 260, (dil, len(kisa))
    # the guide line goes where the SIZE says (Türkiye: the hairline), never "on the top of the head" alone
    for yol in (URUN["tr"], URUN["en"], STORE["tr"], STORE["en"]):
        metin = re.sub(r"\s+", " ", oku(yol))
        assert not re.search(r"başın üstüne siz|on the top of the head\b(?! or)", metin), yol.name
    # the 50 mm line proves the print was not scaled; it does not prove the photo size by itself (not measured on paper)
    for yol in (URUN["tr"], URUN["en"], *REHBER["tr"].glob("*baski*"), *REHBER["en"].glob("*printing*")):
        assert not re.search(r"doğru boyuttadır|are the right size too", re.sub(r"\s+", " ", oku(yol))), yol.name


def test_baski_olcek_cumlesi_yardimda_ve_sitede_ayni_ve_kagitta_olculmemis_sonuc_yok():
    # the sentence about the 50 mm line is the same in the program's own help and in the website guide; nothing in the
    # package says that a 50 mm line means the photos are the right size (not measured on paper)
    cumle = {"tr": "**50 mm** çıkıyorsa baskı ölçeklenmemiştir; emin olmak için bir fotoğrafın enini de ölçün.",
             "en": "If it is **50 mm**, the print was not scaled; to be sure, measure the width of one photo as well."}
    rehber = {"tr": "10x15-baski-ve-yuzde-100-olcek.md", "en": "printing-10x15-at-100-percent.md"}
    for dil in ("tr", "en"):
        yardim = re.sub(r"\s+", " ", oku(KOK / "passcrop" / "yardim" / dil / "baski.md"))
        site = re.sub(r"\s+", " ", oku(REHBER[dil] / rehber[dil]))
        assert cumle[dil] in yardim and cumle[dil] in site, dil
        for yol in (KOK / "passcrop" / "yardim" / dil).glob("*.md"):
            assert not re.search(r"doğru boyuttadır|right size too|are the right size", re.sub(r"\s+", " ", oku(yol))), yol.name


def test_store_ekran_goruntuleri_yalniz_uygulama_pencereleri():
    for dil in ("tr", "en"):
        adlar = re.findall(r"`([a-z_]+-" + dil + r"-(?:acik|koyu)-100\.png)`", oku(STORE[dil]))
        assert len(adlar) == 6 and not [a for a in adlar if a.startswith(("yuz_yok", "baski"))], adlar


def test_store_ozellik_maddeleri_sinirin_icinde_ve_yazim_siteyle_ayni():
    # the other products' listings: at most 10 features of at most 200 characters; TR and EN carry the same number
    sayilar = []
    for dil, baslik in (("tr", "## Ürün özellikleri"), ("en", "## Product features")):
        maddeler = re.findall(r"^\d+\. (.+)$", bolum(oku(STORE[dil]), baslik), re.M)
        assert 1 <= len(maddeler) <= 10 and all(len(m) <= 200 for m in maddeler), (dil, len(maddeler))
        sayilar.append(len(maddeler))
    assert sayilar[0] == sayilar[1]
    # English spelling of the website: the noun is "licence". The one exception is the name of the menu command,
    # written as the program shows it.
    menu = json.loads(oku(KOK / "passcrop" / "diller" / "en.json"))["menu.yardim.lisans"].replace("&", "")
    for yol in (URUN["en"], STORE["en"], GIZLILIK["en"], *REHBER["en"].glob("*.md")):
        metin = oku(yol).replace(f"**Help → {menu}**", "")
        assert not re.search(r"\blicense\b", metin, re.I), f"{yol.name}: ad 'licence' yazilir"
    assert f"**Help → {menu}**" in oku(URUN["en"])


def test_store_ekran_goruntuleri_var_ve_sentetik_yuzle():
    klasor = KOK / "tasks" / "faz2-ekran"
    if not klasor.is_dir():
        pytest.skip("ekran goruntuleri uretilmemis (araclar/ekran_goruntuleri.py): dosya adlari denetlenemedi")
    for dil in ("tr", "en"):
        adlar = re.findall(r"`([a-z_]+-" + dil + r"-(?:acik|koyu)-100\.png)`", oku(STORE[dil]))
        assert len(adlar) == 6, adlar
        for ad in adlar:
            assert (klasor / ad).is_file(), ad
    # the screenshots are made from the synthetic test face only (tests/veri/KAYNAK.md)
    assert 'FOTO = KOK / "tests" / "veri" / "sentetik_1.jpg"' in oku(KOK / "araclar" / "ekran_goruntuleri.py")
