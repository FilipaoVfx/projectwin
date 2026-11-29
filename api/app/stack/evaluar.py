"""Mide qué tan bien lee el radar: compara la lectura de cada .eml con la respuesta esperada de `indice.json`.

Uso:  python -m app.stack.evaluar --dir var/recibos-demo --lector reglas|ia [--limite 10]
(con --lector ia hace falta PULSO_IA_PROVEEDOR=cli o api)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path

from ..config import ajustes
from ..estado import e
from ..ia import IA
from .radar import abrir_correo, leer_reglas, limpiar, ESQUEMA_RECIBO, SISTEMA
from ..ia import bloque_texto

CAMPOS = ("servicio", "tipo", "total", "fecha", "pagado", "vence", "proximo_cobro", "referencia", "renovacion_automatica")


async def leer(c: dict, lector: str) -> dict:
    if lector == "reglas":
        return limpiar(leer_reglas(c))
    datos = await e.ia.estructurado(SISTEMA, [bloque_texto(f"Asunto: {c['asunto']}\nDe: {c['remitente']}\n\n{c['texto']}")], ESQUEMA_RECIBO)
    return limpiar(datos)


async def evaluar(directorio: Path, lector: str, limite: int | None) -> dict:
    a = ajustes()
    e.ia = IA(a.ia_proveedor, a.ia_modelo, a.ia_esfuerzo, a.ia_timeout_s)
    indice = json.loads((directorio / "indice.json").read_text())["recibos"][: limite or None]
    sem = asyncio.Semaphore(3)
    aciertos = {k: 0 for k in CAMPOS}
    fallos: list[tuple] = []
    tiempos: list[float] = []

    async def uno(esp: dict):
        async with sem:
            c = abrir_correo((directorio / esp["archivo"]).read_bytes())
            t0 = time.monotonic()
            l = await leer(c, lector)
            tiempos.append(time.monotonic() - t0)
            for k in CAMPOS:
                if esp.get(k) == l.get(k):
                    aciertos[k] += 1
                else:
                    fallos.append((esp["archivo"], k, esp.get(k), l.get(k)))

    await asyncio.gather(*(uno(x) for x in indice))
    n = len(indice)
    return {"lector": lector, "recibos": n, "precision": {k: round(v / n, 3) for k, v in aciertos.items()},
            "perfectos": n - len({f[0] for f in fallos}), "segundos_promedio": round(sum(tiempos) / max(1, len(tiempos)), 2), "fallos": fallos}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dir", default="var/recibos-demo")
    p.add_argument("--lector", choices=["reglas", "ia"], default="reglas")
    p.add_argument("--limite", type=int)
    args = p.parse_args()
    r = asyncio.run(evaluar(Path(args.dir), args.lector, args.limite))
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
