"""Millimetre <-> pixel conversion. Print sizes are exact only as far as whole pixels allow: the rounding error is
always below half a pixel (0.042 mm at 300 dpi, deney/d4_sonuc.md)."""
import math

MM_INC = 25.4


def mm_px(mm: float, dpi: int) -> int:
    """Whole pixels for a length in mm; halves round up (round() would round them to even)."""
    return math.floor(mm * dpi / MM_INC + 0.5)


def px_mm(px: float, dpi: int) -> float:
    return px * MM_INC / dpi
