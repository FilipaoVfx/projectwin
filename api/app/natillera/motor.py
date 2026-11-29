"""Motor determinista de la natillera: reglamento, libro, aportes, multas, préstamos y liquidación.

Aquí no hay IA. La IA interpreta correos y propone; este módulo valida, calcula y registra.
Todos los montos están en **pesos enteros** (COP sin decimales) y el libro es de **solo agregar**:
un error se corrige con un movimiento `AJUSTE`, nunca editando ni borrando.

Identidad contable (se prueba en tests/test_natillera.py):
    caja = Σ entradas − Σ salidas
    Σ liquidaciones = caja   (las multas y el capital que se deben se descuentan a quien los debe)
"""

from __future__ import annotations

import math
import re
import secrets
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..economia import fecha, sumar_meses
from ..formato import ahora_iso

# ---------- reglamento ----------

REGLAMENTO_EJEMPLO = (
    "Cuota de $100.000 quincenal, se paga hasta el 5 y el 20. Multa de $5.000 por cada semana de atraso. "
    "Préstamos hasta 2 veces lo ahorrado, al 2% mensual, máximo 6 meses, los aprueba la mitad más uno. "
    "En diciembre se reparte en proporción a lo que cada uno ahorró."
)

REGLAS_BASE = {
    "cuota": {"monto": 100000, "periodicidad": "quincenal", "fechas_limite": [5, 20]},
    "multa_mora": {"monto": 5000, "por": "semana", "gracia_dias": 0},
    "prestamos": {"tope_multiplo_ahorro": 2, "tasa_mensual": "0.02", "plazo_max_meses": 6, "aprobacion": "mayoria_simple"},
    "liquidacion": {"mes": 12, "utilidades": "proporcional_a_aportes"},
    "privacidad": {"escalar_mora_al_tesorero_tras_dias": 7, "publicar_morosos_en_grupo": False},
    "pago_dividido": {"permitido_veces_por_anio": 1},
}

ESQUEMA_REGLAMENTO = {
    "type": "object",
    "properties": {
        "cuota": {"type": "object", "properties": {
            "monto": {"type": "integer"}, "periodicidad": {"type": "string", "enum": ["semanal", "quincenal", "mensual"]},
            "fechas_limite": {"type": "array", "items": {"type": "integer"}}},
            "required": ["monto", "periodicidad", "fechas_limite"], "additionalProperties": False},
        "multa_mora": {"type": "object", "properties": {
            "monto": {"type": "integer"}, "por": {"type": "string", "enum": ["dia", "semana", "periodo"]}, "gracia_dias": {"type": "integer"}},
            "required": ["monto", "por", "gracia_dias"], "additionalProperties": False},
        "prestamos": {"type": "object", "properties": {
            "tope_multiplo_ahorro": {"type": "number"}, "tasa_mensual": {"type": "string"}, "plazo_max_meses": {"type": "integer"},
            "aprobacion": {"type": "string", "enum": ["mayoria_simple", "unanimidad", "tesorero"]}},
            "required": ["tope_multiplo_ahorro", "tasa_mensual", "plazo_max_meses", "aprobacion"], "additionalProperties": False},
        "liquidacion": {"type": "object", "properties": {
            "mes": {"type": "integer"}, "utilidades": {"type": "string", "enum": ["proporcional_a_aportes", "partes_iguales"]}},
            "required": ["mes", "utilidades"], "additionalProperties": False},
        "privacidad": {"type": "object", "properties": {
            "escalar_mora_al_tesorero_tras_dias": {"type": "integer"}, "publicar_morosos_en_grupo": {"type": "boolean"}},
            "required": ["escalar_mora_al_tesorero_tras_dias", "publicar_morosos_en_grupo"], "additionalProperties": False},
        "pago_dividido": {"type": "object", "properties": {"permitido_veces_por_anio": {"type": "integer"}},
                          "required": ["permitido_veces_por_anio"], "additionalProperties": False},
        "dudas": {"type": "array", "items": {"type": "string"}, "description": "Lo que el texto no deja claro, como pregunta corta"},
    },
    "required": ["cuota", "multa_mora", "prestamos", "liquidacion", "privacidad", "pago_dividido", "dudas"],
    "additionalProperties": False,
}


def _pesos(texto: str) -> int | None:
    m = re.search(r"\$\s*([\d.]+(?:,\d+)?)", texto)
    if not m:
        return None
    return int(m[1].replace(".", "").split(",")[0])


def compilar_reglas(texto: str) -> dict:
    """Respaldo sin IA: entiende las frases típicas de un reglamento. Lo que no reconoce queda como duda y con el valor base."""
    t = texto.lower()
    r = {k: dict(v) for k, v in REGLAS_BASE.items()}
    dudas = []
    frase_cuota = ""
    if m := re.search(r"cuota[^.]*?\$\s*[\d.]+[^.]*", t):
        frase_cuota = m[0]
        r["cuota"]["monto"] = _pesos(m[0]) or r["cuota"]["monto"]
    else:
        dudas.append("¿De cuánto es la cuota?")
    for p in ("semanal", "quincenal", "mensual"):  # la periodicidad de la cuota, no la de la tasa («2 % mensual»)
        if p in frase_cuota:
            r["cuota"]["periodicidad"] = p
    if m := re.search(r"hasta el (\d{1,2})(?: y el (\d{1,2}))?", t):
        r["cuota"]["fechas_limite"] = [int(x) for x in m.groups() if x]
        if len(r["cuota"]["fechas_limite"]) == 1 and r["cuota"]["periodicidad"] == "quincenal" and "quincenal" not in frase_cuota:
            r["cuota"]["periodicidad"] = "mensual"
    elif r["cuota"]["periodicidad"] != "semanal":
        dudas.append("¿Hasta qué día del mes se paga la cuota?")
    if m := re.search(r"multa(?:[^.]|\.\d)*", t):  # «$5.000»: el punto de miles no corta la frase
        r["multa_mora"]["monto"] = _pesos(m[0]) or r["multa_mora"]["monto"]
        r["multa_mora"]["por"] = "dia" if re.search(r"por (cada )?d[ií]a", m[0]) else "semana" if "semana" in m[0] else "periodo"
    else:
        r["multa_mora"]["monto"] = 0
    if m := re.search(r"hasta (\d+(?:[.,]\d+)?) veces lo ahorrado", t):
        r["prestamos"]["tope_multiplo_ahorro"] = float(m[1].replace(",", "."))
    if m := re.search(r"al (\d+(?:[.,]\d+)?)\s*% mensual", t):
        r["prestamos"]["tasa_mensual"] = str(Decimal(m[1].replace(",", ".")) / 100)
    if m := re.search(r"m[aá]ximo (\d+) meses", t):
        r["prestamos"]["plazo_max_meses"] = int(m[1])
    if "unanimidad" in t or "todos aprueban" in t:
        r["prestamos"]["aprobacion"] = "unanimidad"
    elif "tesorero aprueba" in t:
        r["prestamos"]["aprobacion"] = "tesorero"
    if "partes iguales" in t:
        r["liquidacion"]["utilidades"] = "partes_iguales"
    return {**r, "dudas": dudas}


def validar_reglas(r: dict) -> list[str]:
    """Errores que impiden aplicar el reglamento (lo que se aplica tiene que ser coherente)."""
    errores = []
    c = r.get("cuota", {})
    if not isinstance(c.get("monto"), int) or c["monto"] <= 0:
        errores.append("La cuota tiene que ser un monto positivo en pesos.")
    if c.get("periodicidad") in ("quincenal", "mensual"):
        fl = c.get("fechas_limite") or []
        esperado = 2 if c["periodicidad"] == "quincenal" else 1
        if len(fl) != esperado or not all(isinstance(d, int) and 1 <= d <= 28 for d in fl):
            errores.append(f"Una cuota {c['periodicidad']} necesita {esperado} día(s) límite entre 1 y 28.")
    p = r.get("prestamos", {})
    try:
        tasa = Decimal(str(p.get("tasa_mensual")))
        if not Decimal(0) <= tasa < Decimal("0.1"):
            errores.append("La tasa mensual de los préstamos tiene que estar entre 0 % y 10 %.")
    except Exception:  # noqa: BLE001
        errores.append("La tasa mensual de los préstamos no es un número.")
    if not 1 <= int(p.get("plazo_max_meses") or 0) <= 24:
        errores.append("El plazo máximo de los préstamos tiene que estar entre 1 y 24 meses.")
    if r.get("multa_mora", {}).get("monto", 0) < 0:
        errores.append("La multa no puede ser negativa.")
    return errores


# ---------- calendario de cuotas ----------


def fechas_limite(reglas: dict, desde: date, hasta: date) -> list[date]:
    """Fechas límite de cuota en [desde, hasta]."""
    c = reglas["cuota"]
    if c["periodicidad"] == "semanal":
        d, salida = desde, []
        while d <= hasta:
            salida.append(d)
            d += timedelta(days=7)
        return salida
    salida, mes = [], desde.replace(day=1)
    while mes <= hasta:
        for dia in sorted(c["fechas_limite"]):
            f = mes.replace(day=dia)
            if desde <= f <= hasta:
                salida.append(f)
        mes = sumar_meses(mes, 1)
    return salida


def proxima_fecha_limite(reglas: dict, h: date) -> date:
    return fechas_limite(reglas, h, h + timedelta(days=40))[0]


# ---------- libro ----------

TIPOS = ["APORTE", "MULTA", "PRESTAMO_DESEMBOLSO", "PRESTAMO_PAGO", "INTERES", "RIFA", "GASTO", "AJUSTE", "LIQUIDACION"]
EFECTO_CAJA = {"APORTE": 1, "MULTA": 0, "MULTA_PAGO": 1, "PRESTAMO_DESEMBOLSO": -1, "PRESTAMO_PAGO": 1, "INTERES": 0, "RIFA": 1, "GASTO": -1, "AJUSTE": 1, "LIQUIDACION": -1}


def movimiento(n: dict, tipo: str, monto: int, fecha_mov: date, miembro_id: str | None = None, concepto: str = "", fuente: dict | None = None,
               regla: str | None = None, **extra) -> dict:
    """Agrega un movimiento al libro (nunca edita). `monto` en pesos enteros; el signo de caja lo da el tipo (AJUSTE lleva el suyo)."""
    if tipo not in EFECTO_CAJA:
        raise ValueError(f"Tipo de movimiento desconocido: {tipo}")
    if not isinstance(monto, int):
        raise ValueError("Los montos del libro son pesos enteros.")
    if tipo != "AJUSTE" and monto < 0:
        raise ValueError("Solo un AJUSTE puede ser negativo.")
    mov = {"id": "mov_" + secrets.token_hex(5), "n": len(n["libro"]) + 1, "tipo": tipo, "monto": monto, "fecha": fecha_mov.isoformat(),
           "miembro_id": miembro_id, "concepto": concepto, "fuente": fuente or {"tipo": "sistema"}, "regla": regla, "registrado": ahora_iso(), **extra}
    n["libro"].append(mov)
    return mov


def caja(n: dict) -> int:
    return sum(m["monto"] * EFECTO_CAJA[m["tipo"]] for m in n["libro"])


def aportes_de(n: dict, miembro_id: str, hasta: date | None = None) -> int:
    return sum(m["monto"] for m in n["libro"] if m["tipo"] == "APORTE" and m["miembro_id"] == miembro_id and (hasta is None or fecha(m["fecha"]) <= hasta))


def estado_cuotas(n: dict, miembro: dict, h: date) -> list[dict]:
    """Cada fecha límite desde que entró el miembro, con cuándo quedó cubierta (los aportes cubren en orden, el más viejo primero)."""
    reglas = n["reglas"]
    cuota = reglas["cuota"]["monto"]
    limites = fechas_limite(reglas, fecha(miembro.get("desde") or n["inicio"]), h)
    pagos = sorted((fecha(m["fecha"]), m["monto"]) for m in n["libro"] if m["tipo"] == "APORTE" and m["miembro_id"] == miembro["id"])
    acumulado, i, salida = 0, 0, []
    for k, limite in enumerate(limites, 1):
        cubierta = None
        while acumulado < k * cuota and i < len(pagos):
            acumulado += pagos[i][1]
            i += 1
        if acumulado >= k * cuota:
            # Fecha del pago con el que se completó esta cuota.
            parcial, cubierta = 0, None
            for f, monto in pagos:
                parcial += monto
                if parcial >= k * cuota:
                    cubierta = f
                    break
        salida.append({"limite": limite, "cubierta": cubierta, "dias_tarde": max(0, ((cubierta or h) - limite).days) if (cubierta or h) > limite else 0,
                       "pagada": cubierta is not None})
    return salida


def multa_por(reglas: dict, dias_tarde: int) -> int:
    m = reglas["multa_mora"]
    efectivos = dias_tarde - m.get("gracia_dias", 0)
    if efectivos <= 0 or m["monto"] <= 0:
        return 0
    unidades = {"dia": efectivos, "semana": math.ceil(efectivos / 7), "periodo": 1}[m["por"]]
    return unidades * m["monto"]


def multas_pendientes(n: dict, miembro_id: str) -> int:
    cargadas = sum(m["monto"] for m in n["libro"] if m["tipo"] == "MULTA" and m["miembro_id"] == miembro_id)
    pagadas = sum(m["monto"] for m in n["libro"] if m["tipo"] == "MULTA_PAGO" and m["miembro_id"] == miembro_id)
    return cargadas - pagadas


# ---------- préstamos ----------

def _redondear(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), ROUND_HALF_UP))


def cuota_fija(capital: int, tasa_mensual: Decimal, meses: int) -> int:
    """Sistema francés (cuota fija). Con tasa 0, partes iguales."""
    if tasa_mensual == 0:
        return math.ceil(capital / meses)
    r = tasa_mensual
    return _redondear(Decimal(capital) * r / (1 - (1 + r) ** -meses))


def plan_cuotas(capital: int, tasa_mensual: Decimal, meses: int, inicio: date) -> list[dict]:
    cuota, saldo, plan = cuota_fija(capital, tasa_mensual, meses), capital, []
    for k in range(1, meses + 1):
        interes = _redondear(Decimal(saldo) * tasa_mensual)
        abono = cuota - interes if k < meses else saldo
        saldo -= abono
        plan.append({"n": k, "vence": sumar_meses(inicio, k).isoformat(), "cuota": abono + interes, "interes": interes, "capital": abono, "saldo": saldo})
    return plan


def tasa_efectiva_anual(tasa_mensual: Decimal) -> Decimal:
    return (1 + tasa_mensual) ** 12 - 1


def evaluar_prestamo(n: dict, miembro_id: str, monto: int, meses: int, h: date, usura_ea: Decimal, tarjeta_ea: Decimal) -> dict:
    """RF-15 y RF-16: tope por ahorro, caja disponible, plazo, usura y comparación con crédito formal (solo para el solicitante)."""
    p = n["reglas"]["prestamos"]
    tasa = Decimal(str(p["tasa_mensual"]))
    ahorro = aportes_de(n, miembro_id)
    deuda = saldo_prestamos(n, miembro_id)
    tope = int(Decimal(str(p["tope_multiplo_ahorro"])) * ahorro) - deuda
    disponible = caja(n) - comprometido_en_prestamos(n)
    maximo = max(0, min(tope, disponible))
    plazo = min(meses or p["plazo_max_meses"], p["plazo_max_meses"])
    problemas = []
    if monto > tope:
        problemas.append(f"Supera el tope: {p['tope_multiplo_ahorro']} veces lo ahorrado ({fmt_pesos(ahorro)}) menos lo que debe ({fmt_pesos(deuda)}) da {fmt_pesos(max(tope, 0))}.")
    if monto > disponible:
        problemas.append(f"La caja disponible para prestar es {fmt_pesos(max(disponible, 0))}.")
    if meses and meses > p["plazo_max_meses"]:
        problemas.append(f"El plazo máximo es de {p['plazo_max_meses']} meses.")
    ea = tasa_efectiva_anual(tasa)
    if ea >= usura_ea:
        problemas.append(f"La tasa del reglamento ({float(ea) * 100:.1f} % E.A.) no puede igualar ni superar la de usura ({float(usura_ea) * 100:.1f} % E.A.).")
    propuesto = monto if not problemas else (maximo if ea < usura_ea else 0)
    plan = plan_cuotas(propuesto, tasa, plazo, h) if propuesto > 0 else []
    tasa_tarjeta = (1 + tarjeta_ea) ** (Decimal(1) / 12) - 1
    plan_tarjeta = plan_cuotas(propuesto, tasa_tarjeta, plazo, h) if propuesto > 0 else []
    return {
        "solicitado": monto, "propuesto": propuesto, "plazo_meses": plazo, "dentro_de_reglas": not problemas, "problemas": problemas,
        "tasa_mensual": str(tasa), "tasa_ea": f"{ea:.4f}", "cuota": plan[0]["cuota"] if plan else 0,
        "total_a_pagar": sum(c["cuota"] for c in plan), "intereses": sum(c["interes"] for c in plan), "plan": plan,
        "comparacion_solo_solicitante": {
            "tasa_ea_referencia": f"{tarjeta_ea:.4f}", "aproximada": True,
            "intereses_con_tarjeta": sum(c["interes"] for c in plan_tarjeta),
            "ahorro_frente_a_tarjeta": sum(c["interes"] for c in plan_tarjeta) - sum(c["interes"] for c in plan),
        },
    }


def saldo_prestamos(n: dict, miembro_id: str | None = None) -> int:
    """Capital pendiente de los préstamos desembolsados (de un miembro o de todos)."""
    total = 0
    for p in n["prestamos"]:
        if p["estado"] in ("desembolsado", "al_dia", "atrasado") and (miembro_id is None or p["miembro_id"] == miembro_id):
            total += p["capital"] - sum(c["capital"] for c in p["plan"] if c.get("pagada"))
    return total


def comprometido_en_prestamos(n: dict) -> int:
    """Préstamos aprobados que todavía no salen de la caja (no se pueden volver a prestar)."""
    return sum(p["propuesto"] for p in n["prestamos"] if p["estado"] in ("aprobado", "por_desembolsar"))


def registrar_pago_prestamo(n: dict, prestamo: dict, monto: int, fecha_pago: date, fuente: dict) -> list[dict]:
    """Aplica un pago a las cuotas pendientes, en orden. El interés es utilidad; el capital vuelve a la caja."""
    movs, resto = [], monto
    for c in prestamo["plan"]:
        if c.get("pagada") or resto < c["cuota"]:
            continue
        c["pagada"], c["pagada_el"] = True, fecha_pago.isoformat()
        resto -= c["cuota"]
        movs.append(movimiento(n, "PRESTAMO_PAGO", c["cuota"], fecha_pago, prestamo["miembro_id"], f"Cuota {c['n']} del préstamo {prestamo['id']}",
                               fuente, "prestamos", prestamo_id=prestamo["id"], capital=c["capital"], interes=c["interes"]))
        movs.append(movimiento(n, "INTERES", c["interes"], fecha_pago, prestamo["miembro_id"], f"Interés de la cuota {c['n']}", fuente, "prestamos.tasa_mensual",
                               prestamo_id=prestamo["id"]))
    if all(c.get("pagada") for c in prestamo["plan"]):
        prestamo["estado"] = "pagado"
    return movs


# ---------- liquidación ----------


def liquidacion(n: dict, miembros: list[dict]) -> dict:
    """RF-24. Lo de cada miembro = aportes + su parte de las utilidades − multas que debe − capital que debe. La suma es la caja."""
    activos = [m for m in miembros if m.get("estado", "activo") in ("activo", "saliendo")]
    intereses = sum(m["monto"] for m in n["libro"] if m["tipo"] == "INTERES")
    multas = sum(m["monto"] for m in n["libro"] if m["tipo"] == "MULTA")
    rifas = sum(m["monto"] for m in n["libro"] if m["tipo"] == "RIFA")
    gastos = sum(m["monto"] for m in n["libro"] if m["tipo"] == "GASTO")
    ajustes = sum(m["monto"] for m in n["libro"] if m["tipo"] == "AJUSTE")
    utilidades = intereses + multas + rifas - gastos + ajustes
    aportes = {m["id"]: aportes_de(n, m["id"]) for m in activos}
    total_aportes = sum(aportes.values())
    partes: dict[str, int] = {}
    if n["reglas"]["liquidacion"]["utilidades"] == "partes_iguales" or total_aportes == 0:
        base = utilidades // max(len(activos), 1)
        partes = {m["id"]: base for m in activos}
    else:
        partes = {mid: utilidades * a // total_aportes for mid, a in aportes.items()}
    # Los pesos que sobran del redondeo van, uno a uno, a quienes más aportaron: la suma cuadra exacto.
    sobra = utilidades - sum(partes.values())
    for mid in sorted(aportes, key=lambda k: (-aportes[k], k))[: max(sobra, 0)]:
        partes[mid] += 1
    detalle = []
    for m in activos:
        multas_m = multas_pendientes(n, m["id"])
        capital_m = saldo_prestamos(n, m["id"])
        recibe = aportes[m["id"]] + partes[m["id"]] - multas_m - capital_m
        detalle.append({"miembro_id": m["id"], "nombre": m["nombre"], "belotag": m.get("belotag"), "aportes": aportes[m["id"]], "utilidades": partes[m["id"]],
                        "multas_pendientes": multas_m, "capital_pendiente": capital_m, "recibe": recibe})
    total = sum(d["recibe"] for d in detalle)
    return {"caja": caja(n), "utilidades": {"intereses": intereses, "multas": multas, "rifas": rifas, "gastos": gastos, "ajustes": ajustes, "total": utilidades},
            "criterio": n["reglas"]["liquidacion"]["utilidades"], "detalle": detalle, "total_a_repartir": total, "cuadra": total == caja(n)}


def fmt_pesos(v: int) -> str:
    return "$" + f"{v:,}".replace(",", ".")
