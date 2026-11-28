"""Formato de números para explicar en español (miles con punto, decimales con coma)."""

from datetime import UTC, datetime
from decimal import Decimal


def fmt(valor) -> str:
    d = Decimal(str(valor))
    if abs(d) >= 1000:
        decimales = 0
    elif abs(d) >= 1:
        decimales = 2
    else:
        decimales = 6
    texto = f"{d:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if "," in texto:
        texto = texto.rstrip("0").rstrip(",")
    return texto


def ahora_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def leer_iso(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None


def txt(valor, decimales: int = 2) -> str:
    """Decimal → texto con decimales fijos. Los montos viajan siempre como texto, nunca como float."""
    from decimal import ROUND_HALF_UP

    d = Decimal(str(valor if valor not in (None, "") else 0))
    return str(d.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP))
