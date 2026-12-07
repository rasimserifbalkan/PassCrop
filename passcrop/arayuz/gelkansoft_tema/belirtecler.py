# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
"""Design tokens for the shared Gelkansoft Qt theme (proje-baslama-talimatlari.md 5.15.2).

Two immutable instances are provided: ACIK (light) and KOYU (dark). Every hex value here
matches the source table verbatim -- do not "improve" a colour without updating the table
and this file together, otherwise contrast guarantees (checked by testler/test_tema.py) can
silently break.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Belirtecler:
    """One colour token set (light or dark). Field names mirror the spec table's rows."""

    # Renkler (proje-baslama-talimatlari.md 5.15.2)
    vurgu: str  # ince vurgu: secili durum, odak halkasi, ilerleme cubugu, ince cizgi
    vurgu_dolgu: str  # birincil dugme dolgusu
    vurgu_dolgu_metin: str  # vurgu_dolgu uzerindeki yazi rengi
    vurgu_acik: str  # Pro rozeti zemini, secili satir zemini
    metin: str  # govde metni
    metin_soluk: str  # aciklama, ikincil bilgi
    zemin: str  # pencere zemini
    zemin_alt: str  # kenar gezinme, grup zemini
    cizgi: str  # ayirici, kenarlik
    olumlu: str  # basari durumu (simgeyle birlikte)
    uyari: str  # uyari durumu (simgeyle birlikte)
    olumsuz: str  # sorun durumu (simgeyle birlikte)


ACIK = Belirtecler(
    vurgu="#3A7BFD",
    vurgu_dolgu="#2B62D9",
    vurgu_dolgu_metin="#FFFFFF",
    vurgu_acik="#EAF1FF",
    metin="#0F141B",
    metin_soluk="#566171",
    zemin="#FFFFFF",
    zemin_alt="#F5F7FA",
    cizgi="#E2E7EE",
    olumlu="#1A7F4B",
    uyari="#9A5B00",
    olumsuz="#B4232A",
)

KOYU = Belirtecler(
    vurgu="#8AB4FF",
    vurgu_dolgu="#8AB4FF",
    vurgu_dolgu_metin="#0B1017",
    vurgu_acik="#16233A",
    metin="#EEF2F7",
    metin_soluk="#9AA7B6",
    zemin="#0B1017",
    zemin_alt="#121923",
    cizgi="#253041",
    olumlu="#4CC38A",
    uyari="#F0B34A",
    olumsuz="#FF7B80",
)

# Bosluk: 4'un katlari (proje-baslama-talimatlari.md 5.15.1)
BOSLUK_4 = 4
BOSLUK_8 = 8
BOSLUK_12 = 12
BOSLUK_16 = 16
BOSLUK_24 = 24
BOSLUK_32 = 32
BOSLUKLAR = (BOSLUK_4, BOSLUK_8, BOSLUK_12, BOSLUK_16, BOSLUK_24, BOSLUK_32)

# Kose yaricapi: kontrol 4 px, kart/panel 8 px
YARICAP_KONTROL = 4
YARICAP_PANEL = 8

# Yazi boyutlari (pt); govde icin None = sistem/stil varsayilani degistirilmez
PUNTO_GOVDE = None
PUNTO_ALT_BASLIK = 11
PUNTO_BASLIK = 14
KALIN_ALT_BASLIK = True
KALIN_BASLIK = True

# Hareket: yalniz islevsel gecis, en fazla 200 ms
ANIMASYON_SURE_MAKS_MS = 200
