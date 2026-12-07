import os
from pathlib import Path

_UYGULAMA_ADI = "PassCrop"

_yerel = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))

veri_dizini: Path = _yerel / _UYGULAMA_ADI
gunluk_dizini: Path = veri_dizini / "log"
cokme_dosyasi: Path = veri_dizini / "cokme.log"
lisans_dosyasi: Path = veri_dizini / "lisans.json"
ayarlar_dosyasi: Path = veri_dizini / "ayarlar.json"
