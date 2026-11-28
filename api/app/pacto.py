"""El pacto: reglas deterministas que la persona firma. La IA propone; el pacto decide.

Ninguna regla lee texto libre (facturas, mensajes, notas): solo montos, monedas y destinos.
Por eso una instrucción maliciosa escondida en un texto no puede cambiar lo que se permite.
"""

import json
from decimal import Decimal
from pathlib import Path

from .formato import fmt

PACTO_INICIAL = {
    "pausado": False,
    # Máximo que puede salir en una sola operación, por moneda. Sin tope = solo con tu OK.
    "topes_por_operacion": {"USDT": "20", "USDC": "20", "COLt": "80000", "ARGt": "30000"},
    # Monedas que el agente no puede tocar.
    "monedas_protegidas": [],
    # Si hay destinos en la lista, solo se puede enviar a ellos.
    "destinos_permitidos": [],
    # Qué tipos de operación puede proponer el agente.
    "tipos_permitidos": ["conversion", "transferencia"],
}


class Pacto:
    def __init__(self, ruta: Path) -> None:
        self.ruta = ruta
        self.datos = {**PACTO_INICIAL, **(json.loads(ruta.read_text()) if ruta.exists() else {})}

    def guardar(self, datos: dict) -> dict:
        self.datos = {**PACTO_INICIAL, **datos}
        self.ruta.write_text(json.dumps(self.datos, indent=2, ensure_ascii=False))
        return self.datos

    def evaluar(self, op: dict) -> list[dict]:
        p = self.datos
        resultado = []
        # La pausa frena al agente, no a la persona: sus operaciones manuales (sin `agente`) siguen.
        if op.get("agente"):
            resultado.append(
                {
                    "regla": "agente_activo",
                    "ok": not p["pausado"],
                    "detalle": "El agente está pausado: no puede proponer movimientos." if p["pausado"] else "El agente está activo.",
                }
            )
        permitidos = p.get("tipos_permitidos", PACTO_INICIAL["tipos_permitidos"])
        if op["tipo"] not in permitidos:
            resultado.append({"regla": "tipo_permitido", "ok": False, "detalle": f"Tu pacto no permite operaciones de tipo «{op['tipo']}»."})
        for salida in op["cotizacion"]["sale"]:
            moneda, monto = salida["moneda"], Decimal(salida["monto"])
            if moneda in p["monedas_protegidas"]:
                resultado.append(
                    {"regla": "moneda_protegida", "ok": False, "detalle": f"Tu pacto protege {moneda}: el agente no puede usarla."}
                )
            tope = p["topes_por_operacion"].get(moneda)
            if tope is not None:
                ok = monto <= Decimal(tope)
                resultado.append(
                    {
                        "regla": "tope_por_operacion",
                        "ok": ok,
                        "detalle": f"Saldrían {fmt(monto)} {moneda}; tu tope por operación es {fmt(tope)} {moneda}.",
                    }
                )
        if op["tipo"] == "transferencia" and p["destinos_permitidos"]:
            destino = op["solicitud"]["destino"]
            ok = destino in p["destinos_permitidos"]
            resultado.append(
                {
                    "regla": "destino_permitido",
                    "ok": ok,
                    "detalle": f"{destino} {'está' if ok else 'no está'} en tus destinos permitidos.",
                }
            )
        return resultado
