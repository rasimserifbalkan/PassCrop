"""The only product-specific file of the Gelkansoft license client (koruma/lisans-standardi.md 4): PassCrop.

Filled from urun_ayari.ornek.py. ed25519.py, lisans.py, etkinlestirme.py and __init__.py are the same in every
Gelkansoft product and are never patched here; copying a new client version replaces those four only and never
overwrites this file. Identities come from lisans-standardi.md 3 and never change.

Public keys only. Private halves never come here: product license and activation keys live on the server, the
build key only on the build machine. Empty means "not set up yet": a compiled build then keeps Pro off
(Durum.YAPILANDIRILMAMIS) and the build script refuses to produce a release.

| Field            | Type               | Meaning                                                          |
|------------------|--------------------|------------------------------------------------------------------|
| SITE_KODU        | str                | Product folder on gelkansoft.com, Paddle custom_data.urun_kodu,  |
|                  |                    | salt of the machine digest. Never changes.                       |
| URUN_KODU        | int                | Product number in the key body (lisans-standardi.md 3)           |
| ON_EK            | str                | Key prefix: "PC-1-..."                                           |
| KABUL_EDILEN_HAT | int                | Key line this program accepts (1 at first sale)                  |
| URUN             | bytes (32) or None | Public half of this product's license key pair (from gelkansoft) |
| ETKINLESTIRME    | {int: bytes (32)}  | GA-1 activation public keys by number k (shared by all products) |
| DERLEME          | {int: bytes (32)}  | Exe integrity public keys by number k (shared by all products)   |
| LISANS_DOSYASI   | pathlib.Path       | Where the license file lives (product data folder)               |
"""

from passcrop.yollar import lisans_dosyasi

SITE_KODU = "passcrop"
URUN_KODU = 11
ON_EK = "PC"
KABUL_EDILEN_HAT = 1

# Product license key (server record made 2026-10-13; checked here against the signature of a key the server issued):
URUN = bytes.fromhex("b9253dc11f9ec6d2d2f51b062cdbf6fbcbb957ffa579c8ecbf3208ae6bee26d3")
# GA-1 activation key 1 (the same in every Gelkansoft product):
ETKINLESTIRME = {1: bytes.fromhex("afdc44fa132f97c760d08251d082a5d4a6a10b623108806cd5a3eb8af9437ecf")}
# Shared build key 1 (private half only in %USERPROFILE%\.gelkansoft\derleme_anahtari.pem, generated 2026-09-27):
DERLEME = {1: bytes.fromhex("a0ee8cbfdfa3cec579c4efd57648fcdab58af1a25e182578a5bbbed37cdca0d4")}

# Per-user install: %LOCALAPPDATA%\PassCrop\lisans.json, from the product's single path module.
LISANS_DOSYASI = lisans_dosyasi
