from passcrop.ceviri import etkin_dil

_TEMEL = "https://gelkansoft.com"
DESTEK_EPOSTA = "support@gelkansoft.com"


def gizlilik_url() -> str:
    if etkin_dil() == "tr":
        return f"{_TEMEL}/tr/passcrop/gizlilik.html"
    return f"{_TEMEL}/passcrop/privacy.html"


def lisanslar_url() -> str:
    if etkin_dil() == "tr":
        return f"{_TEMEL}/tr/passcrop/lisanslar.html"
    return f"{_TEMEL}/passcrop/licenses.html"


def sss_url() -> str:
    if etkin_dil() == "tr":
        return f"{_TEMEL}/tr/passcrop/#sss"
    return f"{_TEMEL}/passcrop/#sss"


def pro_al_url() -> str:
    """Where "Get Pro" leads: the product page's editions section, in the interface language. No tracking
    parameter is ever added (proje-baslama-talimatlari.md 5.16.2, 5.16.11)."""
    if etkin_dil() == "tr":
        return f"{_TEMEL}/tr/passcrop/#surumler"
    return f"{_TEMEL}/passcrop/#surumler"


def kayip_anahtar_url() -> str:
    """"I lost my key" in the licence window (proje-baslama-talimatlari.md 6.5): the key form of the support page."""
    if etkin_dil() == "tr":
        return f"{_TEMEL}/tr/destek.html#anahtar"
    return f"{_TEMEL}/support.html#anahtar"


def destek_postasi() -> str:
    return f"mailto:{DESTEK_EPOSTA}?subject=PassCrop"
