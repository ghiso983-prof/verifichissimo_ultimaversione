"""Conversione di valori numerici esatti usata dal motore simbolico."""

from __future__ import annotations

from fractions import Fraction
from typing import Any


def da_frac(valore: Any) -> Fraction:
    """Converte un valore numerico in ``fractions.Fraction`` esatta."""
    if isinstance(valore, Fraction):
        return valore
    if hasattr(valore, "_frazione"):
        return Fraction(valore._frazione())
    if hasattr(valore, "n") and hasattr(valore, "d"):
        segno = getattr(valore, "segno", 1)
        return Fraction(segno * int(valore.n), int(valore.d))
    return Fraction(valore)
