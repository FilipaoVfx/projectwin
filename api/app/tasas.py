"""Tasas de cambio para consolidar saldos en una moneda base.

Orden de confianza, y cada respuesta dice cuál se usó (`fuente`):
1. `simulado`: el precio vivo del Belo simulado.
2. `belo`: el último precio que Belo devolvió en una cotización real de esta sesión.
3. `referencia`: un valor aproximado fijo, solo para monedas locales estables frente al dólar.
Las cripto volátiles (BTC, ETH, SOL) nunca usan referencia: si no hay precio de Belo, quedan fuera
de la suma y se listan en `sin_tasa`, para no inventar un total.
"""

from decimal import Decimal

from .formato import ahora_iso

ESTABLES = {"USDT", "USDC"}
# Moneda local por 1 dólar digital. Aproximados de referencia: se reemplazan por el precio real de Belo
# en cuanto haya una cotización.
REFERENCIA = {
    "COLt": Decimal("3950"),
    "ARGt": Decimal("1450"),
    "MEXt": Decimal("19.92"),
    "BRAt": Decimal("5.45"),
    "CHLt": Decimal("940"),
    "PERt": Decimal("3.75"),
    "BOLt": Decimal("6.96"),
}
# Códigos ISO de una factura o un correo → moneda de Belo.
ISO_A_BELO = {
    "COP": "COLt", "ARS": "ARGt", "BRL": "BRAt", "MXN": "MEXt", "CLP": "CHLt", "PEN": "PERt", "BOB": "BOLt",
    "USD": "USDT", "USDT": "USDT", "USDC": "USDC",
}


def moneda_belo(codigo: str | None, por_defecto: str = "USDT") -> str:
    if not codigo:
        return por_defecto
    limpio = codigo.strip()
    if limpio in REFERENCIA or limpio in ESTABLES or limpio in {"BTC", "ETH", "SOL"}:
        return limpio
    return ISO_A_BELO.get(limpio.upper(), limpio)


class SinTasa(Exception):
    pass


class Tasas:
    def __init__(self, simulado=None) -> None:
        self.simulado = simulado
        self.observadas: dict[str, tuple[Decimal, str]] = {}

    def observar(self, par: str, precio) -> None:
        """Registra un precio de Belo. `par` es 'BASE/COTIZA' con la cripto primero."""
        if not precio or "/" not in par:
            return
        base, cotiza = par.split("/")
        precio = Decimal(str(precio))
        if precio <= 0:
            return
        if base in ESTABLES:
            self.observadas[cotiza] = (precio, ahora_iso())
        elif cotiza in ESTABLES:
            self.observadas[base] = (Decimal(1) / precio, ahora_iso())

    def por_dolar(self, moneda: str) -> tuple[Decimal, str]:
        """Unidades de `moneda` por 1 dólar digital y de dónde sale el dato."""
        if moneda in ESTABLES:
            return Decimal(1), "fija"
        if self.simulado is not None and moneda in self.simulado.precios:
            return self.simulado.precios[moneda], "simulado"
        if moneda in self.observadas:
            return self.observadas[moneda][0], "belo"
        if moneda in REFERENCIA:
            return REFERENCIA[moneda], "referencia"
        raise SinTasa(moneda)

    def convertir(self, monto, de: str, a: str) -> Decimal:
        monto = Decimal(str(monto))
        if de == a:
            return monto
        return monto / self.por_dolar(de)[0] * self.por_dolar(a)[0]

    def fuentes(self, monedas: list[str]) -> dict[str, str]:
        salida = {}
        for m in monedas:
            try:
                salida[m] = self.por_dolar(m)[1]
            except SinTasa:
                salida[m] = "sin_tasa"
        return salida
