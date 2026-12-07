# Gelkansoft tema v1.1.0 -- DEGISTIRME, yerel yama yapma.
# Asil kopya: D:\Projects\gelkansoft.com\koruma\tema (proje-baslama-talimatlari.md 5.15.5). Urune ozgu dosya yok, paket butunuyle kopyalanir.
"""Gelkansoft shared Qt theme: one visual language for every Gelkansoft desktop product
(proje-baslama-talimatlari.md 5.15). Copy this whole package unchanged into
<paket>/arayuz/gelkansoft_tema/ and call uygula(app) once, before creating any window.

Public API:
    uygula(app)              -- style + palette setup, tracks OS light/dark switches
    etkin_belirtecler()      -- current Belirtecler (ACIK or KOYU) token set
    tema_degisti_sinyali()   -- Signal emitted whenever the effective theme changes
    ACIK, KOYU               -- the two token sets (belirtecler.py)
    ProRozeti                -- shared "Pro" badge widget (rozet.py)
    simge(ad, boyut, dolu)   -- single-colour QIcon from the bundled Fluent icon subset
    Kart, IstatistikKutusu,
    BirincilDugme            -- shared special components (bilesenler.py), QSS-exempt (5.15.1)

See README.md for adoption steps and DEGISIKLIKLER.md for the version history.
"""
from .belirtecler import ACIK, Belirtecler, KOYU
from .bilesenler import BirincilDugme, IstatistikKutusu, Kart
from .rozet import ProRozeti
from .simgeler import simge
from .tema import etkin_belirtecler, secilecek_stil, tema_degisti_sinyali, uygula

SURUM = "1.2.1"

__all__ = [
    "SURUM",
    "ACIK",
    "KOYU",
    "Belirtecler",
    "uygula",
    "etkin_belirtecler",
    "secilecek_stil",
    "tema_degisti_sinyali",
    "ProRozeti",
    "simge",
    "Kart",
    "IstatistikKutusu",
    "BirincilDugme",
]
