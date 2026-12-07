# PassCrop

**PassCrop** is an offline Windows desktop tool for passport, visa, and biometric ID photos. All features—including country size presets, automatic face and eye-line alignment, manual adjustments, compliance checklist, custom sizes, print sheet layouts (10×15 cm, A4, custom paper sizes), PDF export, and batch processing—are **100% Free & Open Source** under the [MIT License](LICENSE).

- **Website:** https://gelkansoft.com/passcrop/
- **Repository:** https://github.com/rasimserifbalkan/PassCrop

## Features

- **Country Presets & Official Sources:** Built-in passport and ID photo dimensions with official reference details.
- **Automatic Alignment:** Detects faces and eye lines offline (MediaPipe / OpenCV) to place the crop frame automatically.
- **Manual Fine-Tuning:** Pan, zoom, rotate, and adjust guide lines directly on the canvas.
- **Compliance Checklist:** Verifies head height, eye position, and framing against the selected template.
- **Print Sheets & PDF Export:** Export single 300 DPI JPGs, 10×15 cm or A4 print sheets with a 50 mm calibration ruler, multiple people per sheet, or PDF output.
- **Custom Sizes & Batch Queue:** Define custom millimeter dimensions and process multiple photos in a single session.
- **100% Offline:** No photos or personal data ever leave your computer.

## Running from Source

Requires Windows 10/11 (x64) and Python 3.12+.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m passcrop.main
```

## Running Tests

```powershell
.venv\Scripts\python -m pytest -q
```

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Rasim Serif Balkan / Gelkansoft.
