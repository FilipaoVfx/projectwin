"""Planificador de rutas de pago: un solo plan, sin contar dos veces el mismo saldo, con cada ruta comparada en números.

Para los pagos de los próximos días (por fecha y prioridad):
1. Primero se usa lo que ya hay en la moneda del pago, y queda **reservado**.
2. Si falta, se evalúan todas las monedas que pueden cubrirlo (pesos ↔ dólares digitales, y USDT ↔ USDC) y se elige la de
   **menor costo total estimado**:
       costo = diferencial estimado de la conversión + rendimiento que se deja de ganar en 30 días
   Gastar primero el dólar que menos rinde conserva más rendimiento. Si una sola fuente no alcanza, se combinan.
3. La conversión se programa **justo a tiempo** (un día antes del pago); convertir antes cuesta rendimiento.
4. Lo que no alcanza se dice con el monto exacto y en qué orden se cubrió lo demás.

Nada de esto usa IA: los números los calcula el motor. Los diferenciales son **estimados** (Belo incluye la comisión en el
precio y solo la muestra al cotizar); al aceptar, la cotización real pasa por el pacto, que frena desvíos de precio.
Las criptomonedas de precio variable (BTC, ETH, SOL) no se usan como fuente.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_UP, Decimal

from .belo import dec
from .config import ajustes
from .formato import fmt, txt
from .tasas import ESTABLES

VOLATILES = {"BTC", "ETH", "SOL"}
PESO_PRIORIDAD = {"alta": 0, "media": 1, "baja": 2}
DIAS_COSTO = Decimal(30)  # el rendimiento perdido se compara a 30 días para sumarlo con el diferencial


def spreads() -> dict[str, Decimal]:
    a = ajustes()
    return {"local": Decimal(a.rutas_spread_local), "estables": Decimal(a.rutas_spread_estables)}


def ruta_posible(origen: str, destino: str) -> bool:
    if origen == destino or origen in VOLATILES or destino in VOLATILES:
        return False
    return origen in ESTABLES or destino in ESTABLES  # pesos ↔ dólar digital, o entre dólares digitales


def solicitud(origen: str, destino: str, monto_destino: Decimal) -> dict:
    """Conversión que deja exactamente `monto_destino` de `destino` pagando con `origen` (forma de POST /operaciones)."""
    monto = txt(monto_destino.quantize(Decimal("0.01"), rounding=ROUND_UP), 2)
    if origen in ESTABLES and destino in ESTABLES:
        # Par de Belo entre dólares: USDC/USDT (base USDC). Recibir USDT pagando USDC = vender USDC; recibir USDC = comprarlo.
        return {"tipo": "conversion", "par": "USDC/USDT", "lado": "SELL" if destino == "USDT" else "BUY", "moneda_monto": destino, "monto": monto}
    if origen in ESTABLES:
        return {"tipo": "conversion", "par": f"{origen}/{destino}", "lado": "SELL", "moneda_monto": destino, "monto": monto}
    return {"tipo": "conversion", "par": f"{destino}/{origen}", "lado": "BUY", "moneda_monto": destino, "monto": monto}


def _cuando(vence: date, h: date) -> date:
    return max(h, vence - timedelta(days=1))


def planear(saldos: dict[str, Decimal], rendimientos: dict[str, Decimal], obligaciones: list[dict], convertir, base: str, h: date) -> dict:
    """Si alcanza para todo, se cubre por fecha. Si no, se compara con cubrir primero lo de prioridad alta y se elige el plan
    que deja menos de lo esencial sin cubrir (a igualdad, el de menos faltante total)."""
    por_fecha = _planear(saldos, rendimientos, obligaciones, convertir, base, h, lambda o: (o["fecha"], PESO_PRIORIDAD.get(o.get("prioridad") or "media", 1)))
    if not por_fecha["sin_cubrir"]:
        return {**por_fecha, "criterio": "fecha"}
    por_prioridad = _planear(saldos, rendimientos, obligaciones, convertir, base, h, lambda o: (PESO_PRIORIDAD.get(o.get("prioridad") or "media", 1), o["fecha"]))
    prioridad_de = {o["id"]: o.get("prioridad") or "media" for o in obligaciones}

    def faltante(plan, solo_alta):
        return sum((x["falta_base"] or 0 for x in plan["sin_cubrir"] if not solo_alta or prioridad_de.get(x["obligacion_id"]) == "alta"), Decimal(0))

    if (faltante(por_prioridad, True), faltante(por_prioridad, False)) < (faltante(por_fecha, True), faltante(por_fecha, False)):
        return {**por_prioridad, "criterio": "prioridad"}
    return {**por_fecha, "criterio": "fecha"}


def _planear(saldos: dict[str, Decimal], rendimientos: dict[str, Decimal], obligaciones: list[dict], convertir, base: str, h: date, orden) -> dict:
    """`obligaciones`: [{id, nombre, monto, moneda, fecha, prioridad, destino}]. `convertir(monto, de, a)` → Decimal o None."""
    sp = spreads()
    disponible = {m: max(Decimal(0), v) for m, v in saldos.items()}
    pasos, sin_cubrir = [], []
    no_usadas = sorted(m for m in VOLATILES if disponible.get(m, 0) > 0)
    for o in sorted(obligaciones, key=orden):
        moneda, monto = o["moneda"], dec(o["monto"])
        propio = min(disponible.get(moneda, Decimal(0)), monto)
        disponible[moneda] = disponible.get(moneda, Decimal(0)) - propio
        falta = monto - propio
        evaluadas, tramos = [], []
        if falta > 0:
            falta_base = convertir(falta, moneda, base) or Decimal(0)
            for origen in sorted(disponible):
                if disponible[origen] <= 0 or not ruta_posible(origen, moneda):
                    continue
                por_unidad = convertir(Decimal(1), moneda, origen)  # cuánto `origen` vale 1 `moneda`
                if not por_unidad:
                    continue
                diferencial = sp["estables"] if origen in ESTABLES and moneda in ESTABLES else sp["local"]
                tasa = rendimientos.get(origen, Decimal(0))
                capacidad = disponible[origen] / (por_unidad * (1 + diferencial))  # cuánto de `moneda` puede dar
                costo_dif = falta_base * diferencial
                perdido_30 = falta_base * tasa * DIAS_COSTO / 365
                evaluadas.append({"origen": origen, "diferencial": diferencial, "rendimiento_anual": tasa, "por_unidad": por_unidad,
                                  "capacidad": capacidad, "cubre_todo": capacidad >= falta, "costo_diferencial_base": costo_dif,
                                  "rendimiento_perdido_30d_base": perdido_30, "costo_total_base": costo_dif + perdido_30,
                                  "rendimiento_perdido_anual_base": falta_base * tasa})
            evaluadas.sort(key=lambda r: (r["costo_total_base"], -r["capacidad"]))
            resto = falta
            for r in evaluadas:  # de la más barata a la más cara; se combinan si una no alcanza
                if resto <= 0:
                    break
                toma = min(resto, r["capacidad"])
                if toma <= 0:
                    continue
                paga = (toma * r["por_unidad"] * (1 + r["diferencial"])).quantize(Decimal("0.000001"), rounding=ROUND_UP)
                paga = min(paga, disponible[r["origen"]])
                disponible[r["origen"]] -= paga
                toma_base = convertir(toma, moneda, base) or Decimal(0)
                tramos.append({"origen": r["origen"], "destino": moneda, "recibe": toma, "paga": paga, "costo_diferencial_base": toma_base * r["diferencial"],
                               "rendimiento_perdido_anual_base": toma_base * r["rendimiento_anual"], "solicitud": solicitud(r["origen"], moneda, toma)})
                r["elegida"] = True
                resto -= toma
            if resto > Decimal("0.005"):
                sin_cubrir.append({"obligacion_id": o["id"], "nombre": o["nombre"], "moneda": moneda, "falta": resto, "falta_base": convertir(resto, moneda, base),
                                   "fecha": o["fecha"]})
        pasos.append({"obligacion": o, "propio": propio, "falta": falta, "tramos": tramos, "evaluadas": evaluadas,
                      "convertir_el": _cuando(o["fecha"], h) if tramos else None, "cubierta": falta <= 0 or sum((t["recibe"] for t in tramos), Decimal(0)) >= falta - Decimal("0.005")})
    return {"pasos": pasos, "sin_cubrir": sin_cubrir, "restante": disponible, "volatiles_no_usadas": no_usadas,
            "supuestos": {"diferencial_local": str(sp["local"]), "diferencial_entre_dolares": str(sp["estables"]), "costo_a_dias": int(DIAS_COSTO),
                          "nota": "Diferenciales estimados: Belo incluye su comisión en el precio y solo la muestra al cotizar."}}


# ---------- textos con números (sin IA) ----------


def texto_ruta(t: dict, base: str) -> str:
    return (f"{fmt(t['paga'])} {t['origen']} → {fmt(t['recibe'])} {t['destino']} "
            f"(conversión ≈ {fmt(t['costo_diferencial_base'])} {base}; dejas de ganar ≈ {fmt(t['rendimiento_perdido_anual_base'])} {base} al año)")


def alternativas(paso: dict, base: str, h: date) -> list[str]:
    """Las otras rutas evaluadas, con su costo, y qué pasa si se convierte hoy en vez de justo a tiempo."""
    o, salida = paso["obligacion"], []
    elegido = {t["origen"] for t in paso["tramos"]}
    costo_elegido = sum((t["costo_diferencial_base"] for t in paso["tramos"]), Decimal(0)) + sum(
        (t["rendimiento_perdido_anual_base"] * DIAS_COSTO / 365 for t in paso["tramos"]), Decimal(0))
    for r in paso["evaluadas"]:
        if r["origen"] in elegido and len(elegido) == 1:
            continue
        extra = r["costo_total_base"] - costo_elegido
        salida.append(f"Pagar todo desde {r['origen']}: costaría ≈ {fmt(r['costo_total_base'])} {base} a 30 días"
                      + (f" ({fmt(extra)} {base} más)" if extra > 0 else "") + ("" if r["cubre_todo"] else f"; no alcanza sola (da {fmt(r['capacidad'])} {o['moneda']})") + ".")
    dias = (o["fecha"] - (paso["convertir_el"] or o["fecha"])).days
    adelantar = (o["fecha"] - h).days
    if paso["tramos"] and adelantar > 1:
        perdido_hoy = sum((t["rendimiento_perdido_anual_base"] for t in paso["tramos"]), Decimal(0)) * Decimal(adelantar - dias) / 365
        salida.append(f"Convertir hoy en vez del {paso['convertir_el'].isoformat()}: dejas de ganar ≈ {fmt(perdido_hoy)} {base} más, a cambio de fijar el precio ya.")
    return salida
