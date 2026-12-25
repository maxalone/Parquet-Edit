"""Numeri e dimensioni scritti secondo la lingua dell'interfaccia."""
from __future__ import annotations

from . import i18n
from .i18n import tr


def _local(s: str) -> str:
    """Da 1,234.5 al formato della lingua in uso (in russo le migliaia hanno lo spazio unificatore)."""
    if not i18n.decimal_comma():
        return s
    return s.replace(",", "§").replace(".", ",").replace("§", "\u00a0" if i18n.language() == "ru" else ".")


def fmt_int(n: int) -> str:
    return _local(f"{n:,}")


def fmt_num(x) -> str:
    if x is None:
        return "—"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    if f != f or f in (float("inf"), float("-inf")):
        return str(f)
    if f.is_integer() and abs(f) < 1e15:
        return fmt_int(int(f))
    s = f"{f:,.6g}" if abs(f) >= 1e15 or abs(f) < 1e-4 else f"{f:,.4f}".rstrip("0").rstrip(".")
    return _local(s)


def fmt_bytes(n: int) -> str:
    for unit in ("byte", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {tr(unit)}" if unit == "byte" else f"{_local(f'{n:.1f}')} {tr(unit)}"
        n /= 1024
    return str(n)
