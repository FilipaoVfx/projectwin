"""Gemelo digital económico: la foto y la película de la plata de la persona.

- **Foto:** saldos reales de Belo consolidados en la moneda base (`/economia/resumen`) y cuánto es
  realmente libre después de lo comprometido (`/economia/disponibilidad`).
- **Película:** flujo de caja día a día con obligaciones, ingresos esperados y rendimiento
  (`/economia/proyeccion`), y la misma película con cambios hipotéticos (`/economia/escenarios`).
- **Plan:** cómo repartir lo disponible según prioridades (`/economia/optimizar`).

Los saldos salen de Belo; obligaciones, ingresos esperados, metas y eventos los guarda Pulso.
Todo cálculo es determinista: la IA no participa aquí.
"""

import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from .belo import dec, normalizar_movimiento, normalizar_saldos
from .estado import auditar, e, hoy
from .formato import fmt, txt
from .tasas import ESTABLES, SinTasa

MONTO = r"^\d+(\.\d+)?$"
Recurrencia = Literal["unica", "semanal", "quincenal", "mensual", "bimestral", "trimestral", "anual"]
Prioridad = Literal["alta", "media", "baja"]
PESO_PRIORIDAD = {"alta": 0, "media": 1, "baja": 2}
PERFIL_INICIAL = {
    "nombre": "Persona",
    "belotag": None,
    "moneda_base": "USDT",
    "colchon_minimo": {"monto": "0", "moneda": "USDT"},
    "pais": None,
}


# ---------- fechas y recurrencias ----------


def sumar_meses(d: date, meses: int) -> date:
    mes = d.month - 1 + meses
    anio = d.year + mes // 12
    mes = mes % 12 + 1
    return date(anio, mes, min(d.day, calendar.monthrange(anio, mes)[1]))


def ocurrencias(inicio: date, recurrencia: str | None, desde: date, hasta: date) -> list[date]:
    """Fechas en [desde, hasta] de algo que empieza en `inicio` y se repite según `recurrencia`."""
    if recurrencia in (None, "unica"):
        return [inicio] if desde <= inicio <= hasta else []
    pasos = {"semanal": ("d", 7), "quincenal": ("d", 15), "mensual": ("m", 1), "bimestral": ("m", 2), "trimestral": ("m", 3), "anual": ("m", 12)}
    tipo, n = pasos[recurrencia]
    salida, i, actual = [], 0, inicio
    while actual <= hasta and i < 2000:
        if actual >= desde:
            salida.append(actual)
        i += 1
        actual = inicio + timedelta(days=n * i) if tipo == "d" else sumar_meses(inicio, n * i)
    return salida


def fecha(texto: str | date | None) -> date | None:
    if texto is None or isinstance(texto, date):
        return texto
    return date.fromisoformat(str(texto)[:10])


# ---------- entradas de la API ----------


class Perfil(BaseModel):
    nombre: str = Field(examples=["Valentina Ríos"])
    belotag: str | None = Field(None, examples=["valen.rios"])
    moneda_base: str = Field("USDT", examples=["COLt"], description="Moneda en la que se consolidan resumen, proyección y disponibilidad")
    colchon_minimo: dict = Field(default_factory=lambda: {"monto": "0", "moneda": "USDT"}, examples=[{"monto": "300000", "moneda": "COLt"}])
    pais: str | None = Field(None, examples=["CO"])


class ObligacionEntrada(BaseModel):
    nombre: str = Field(examples=["Arriendo"])
    monto: str = Field(pattern=MONTO, examples=["1400000"])
    moneda: str = Field(examples=["COLt"])
    vence: date = Field(description="Próximo vencimiento (o el primero, si se repite)", examples=["2026-12-05"])
    recurrencia: Recurrencia = "unica"
    categoria: str = Field("otros", examples=["vivienda"])
    prioridad: Prioridad = "media"
    destino: str | None = Field(None, examples=["arriendo.demo"], description="A quién se paga (belotag, alias…) para que el agente pueda proponer el pago")
    tipo_destino: str = Field("BELOTAG", examples=["BELOTAG"])
    notas: str | None = None


class ObligacionCambio(BaseModel):
    nombre: str | None = None
    monto: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    vence: date | None = None
    recurrencia: Recurrencia | None = None
    categoria: str | None = None
    prioridad: Prioridad | None = None
    destino: str | None = None
    tipo_destino: str | None = None
    estado: Literal["pendiente", "pagada", "cancelada"] | None = None
    notas: str | None = None


class IngresoEntrada(BaseModel):
    descripcion: str = Field(examples=["Pago cliente Miami"])
    monto: str = Field(pattern=MONTO, examples=["1200"])
    moneda: str = Field(examples=["USDT"])
    fecha: date = Field(examples=["2026-12-15"])
    recurrencia: Recurrencia = "unica"
    pagador: str | None = Field(None, examples=["Cliente Miami LLC"])
    probabilidad: float = Field(1.0, ge=0, le=1, description="Qué tan seguro es (1 = seguro). La proyección conservadora ignora los menores a 1")


class IngresoCambio(BaseModel):
    descripcion: str | None = None
    monto: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    fecha: date | None = None
    recurrencia: Recurrencia | None = None
    pagador: str | None = None
    probabilidad: float | None = Field(None, ge=0, le=1)
    estado: Literal["esperado", "recibido", "cancelado"] | None = None


class MetaEntrada(BaseModel):
    nombre: str = Field(examples=["Viaje a Brasil"])
    monto_objetivo: str = Field(pattern=MONTO, examples=["800"])
    moneda: str = Field(examples=["USDT"])
    fecha_objetivo: date = Field(examples=["2027-07-01"])
    ahorrado: str = Field("0", pattern=MONTO)
    prioridad: Prioridad = "media"
    aporte_mensual: str | None = Field(None, pattern=MONTO, description="Lo que la persona se compromete a apartar cada mes")


class MetaCambio(BaseModel):
    nombre: str | None = None
    monto_objetivo: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    fecha_objetivo: date | None = None
    ahorrado: str | None = Field(None, pattern=MONTO)
    prioridad: Prioridad | None = None
    aporte_mensual: str | None = Field(None, pattern=MONTO)
    estado: Literal["activa", "cumplida", "pausada"] | None = None


class EventoEntrada(BaseModel):
    tipo: Literal["ingreso", "gasto", "cambio_precio", "cambio_obligacion", "alerta", "nota", "otro"] = "nota"
    descripcion: str = Field(examples=["El arriendo sube a 1.450.000 desde enero"])
    monto: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    fecha: date | None = None
    datos: dict | None = None


class Cambio(BaseModel):
    """Un cambio hipotético para escenarios y simulaciones."""

    tipo: Literal["gasto_unico", "ingreso_unico", "nueva_obligacion", "quitar_obligacion", "ajustar_obligacion", "pagar_ocurrencia", "aporte_meta", "transferencia",
                  "quitar_ingreso", "retrasar_ingreso"]
    monto: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    fecha: date | None = None
    nombre: str | None = None
    recurrencia: Recurrencia = "unica"
    obligacion_id: str | None = None
    meta_id: str | None = None
    ingreso_id: str | None = Field(None, description="Para quitar_ingreso (¿y si no llega?) y retrasar_ingreso (¿y si llega el `fecha`?)")


class Escenario(BaseModel):
    nombre: str = Field(examples=["Comprar portátil en diciembre"])
    cambios: list[Cambio]


class EscenariosEntrada(BaseModel):
    dias: int = Field(60, ge=7, le=365)
    conservador: bool = False
    escenarios: list[Escenario] = Field(min_length=1, max_length=6)


class OptimizarEntrada(BaseModel):
    monto: str | None = Field(None, pattern=MONTO, description="Monto a repartir (p. ej. un cobro que acaba de entrar). Si falta, se reparte todo el saldo")
    moneda: str | None = None
    dias: int = Field(30, ge=7, le=120)


# ---------- el gemelo ----------


class Gemelo:
    def __init__(self, docs, belo, tasas) -> None:
        self.docs = docs
        self.belo = belo
        self.tasas = tasas

    # perfil

    def perfil(self) -> dict:
        return self.docs.buscar("perfil", "yo") or {"id": "yo", **PERFIL_INICIAL}

    def guardar_perfil(self, datos: dict) -> dict:
        return self.docs.guardar("perfil", {**self.perfil(), **datos, "id": "yo"})

    # conversión

    def decimales(self, moneda: str) -> int:
        return 6 if moneda in ESTABLES or moneda in {"BTC", "ETH", "SOL"} else 2

    def cifra(self, valor, moneda: str) -> str:
        return txt(valor, self.decimales(moneda))

    def a_base(self, monto, moneda: str, base: str) -> Decimal | None:
        try:
            return self.tasas.convertir(dec(monto), moneda, base)
        except SinTasa:
            return None

    async def saldos(self) -> list[dict]:
        return normalizar_saldos(await self.belo.llamar("belo_get_balances"))

    async def foto(self, saldos: list[dict] | None = None) -> dict:
        """Saldos consolidados en la moneda base."""
        base = self.perfil()["moneda_base"]
        saldos = saldos if saldos is not None else await self.saldos()
        total, ponderado, filas, sin_tasa = Decimal(0), Decimal(0), [], []
        for s in saldos:
            disponible = dec(s["disponible"])
            en_base = self.a_base(disponible, s["moneda"], base)
            tasa = dec(s.get("rendimiento_anual") or 0)
            if en_base is None:
                if disponible > 0:
                    sin_tasa.append(s["moneda"])
            else:
                total += en_base
                ponderado += en_base * tasa
            filas.append({**s, "en_moneda_base": self.cifra(en_base, base) if en_base is not None else None})
        rendimiento = ponderado / total if total else Decimal(0)
        return {"moneda_base": base, "total": total, "rendimiento": rendimiento, "saldos": filas, "sin_tasa": sin_tasa}

    # flujos: obligaciones, ingresos y cambios hipotéticos expandidos a fechas

    def flujos(self, desde: date, hasta: date, base: str, cambios: list[dict] | None = None, conservador: bool = False) -> list[dict]:
        cambios = cambios or []
        quitar = {c["obligacion_id"] for c in cambios if c["tipo"] == "quitar_obligacion"}
        ajustes = {c["obligacion_id"]: c["monto"] for c in cambios if c["tipo"] == "ajustar_obligacion"}
        adelantadas = {(c["obligacion_id"], str(c.get("fecha"))[:10]) for c in cambios if c["tipo"] == "pagar_ocurrencia"}
        salida: list[dict] = []
        for o in self.docs.listar("obligaciones", lambda d: d.get("estado", "pendiente") == "pendiente"):
            if o["id"] in quitar:
                continue
            monto = dec(ajustes.get(o["id"], o["monto"]))
            pagadas = set(o.get("pagadas", []))
            for f in ocurrencias(fecha(o["vence"]), o.get("recurrencia"), desde, hasta):
                if f.isoformat() in pagadas or (o["id"], f.isoformat()) in adelantadas:
                    continue
                salida.append(self._flujo(f, "obligacion", o["nombre"], -monto, o["moneda"], base, o["id"], o.get("prioridad", "media")))
        sin_ingreso = {c.get("ingreso_id") for c in cambios if c["tipo"] == "quitar_ingreso"}
        retrasos = {c.get("ingreso_id"): fecha(c.get("fecha")) for c in cambios if c["tipo"] == "retrasar_ingreso" and c.get("fecha")}
        for i in self.docs.listar("ingresos_esperados", lambda d: d.get("estado", "esperado") == "esperado"):
            if (conservador and float(i.get("probabilidad", 1)) < 1) or i["id"] in sin_ingreso:
                continue
            recibidas = set(i.get("recibidas", []))
            inicio = retrasos.get(i["id"]) or fecha(i["fecha"])
            for f in ocurrencias(inicio, i.get("recurrencia"), desde, hasta):
                if f.isoformat() in recibidas:
                    continue
                factor = Decimal(str(i.get("probabilidad", 1)))
                salida.append(self._flujo(f, "ingreso", i["descripcion"], dec(i["monto"]) * factor, i["moneda"], base, i["id"]))
        for c in cambios:
            if c["tipo"] in {"gasto_unico", "aporte_meta", "transferencia", "ingreso_unico"}:
                signo = 1 if c["tipo"] == "ingreso_unico" else -1
                f = fecha(c.get("fecha")) or desde
                if desde <= f <= hasta:
                    salida.append(self._flujo(f, c["tipo"], c.get("nombre") or c["tipo"], signo * dec(c["monto"]), c["moneda"] or base, base, c.get("meta_id")))
            elif c["tipo"] == "nueva_obligacion":
                for f in ocurrencias(fecha(c.get("fecha")) or desde, c.get("recurrencia"), desde, hasta):
                    salida.append(self._flujo(f, "obligacion", c.get("nombre") or "Nueva obligación", -dec(c["monto"]), c["moneda"] or base, base, None))
        return sorted(salida, key=lambda x: (x["fecha"], x["monto_base"]))

    def _flujo(self, f, tipo, concepto, monto, moneda, base, ref, prioridad=None) -> dict:
        en_base = self.a_base(monto, moneda, base)
        return {
            "fecha": f,
            "tipo": tipo,
            "concepto": concepto,
            "monto": monto,
            "moneda": moneda,
            "monto_base": en_base if en_base is not None else Decimal(0),
            "sin_tasa": en_base is None,
            "referencia_id": ref,
            "prioridad": prioridad,
        }

    def colchon(self, base: str) -> Decimal:
        c = self.perfil().get("colchon_minimo") or {}
        return self.a_base(c.get("monto", "0"), c.get("moneda", base), base) or Decimal(0)

    # disponibilidad

    async def disponibilidad(self, dias: int = 30, foto: dict | None = None) -> dict:
        foto = foto or await self.foto()
        base, h = foto["moneda_base"], hoy()
        flujos = self.flujos(h - timedelta(days=60), h + timedelta(days=dias), base)
        obligaciones = [f for f in flujos if f["tipo"] == "obligacion"]
        comprometido_obl = -sum((f["monto_base"] for f in obligaciones), Decimal(0))
        colchon = self.colchon(base)
        metas = [m for m in self.docs.listar("metas", lambda d: d.get("estado", "activa") == "activa") if m.get("aporte_mensual")]
        comprometido_metas = sum(
            ((self.a_base(m["aporte_mensual"], m["moneda"], base) or Decimal(0)) * Decimal(dias) / Decimal(30) for m in metas), Decimal(0)
        )
        libre = foto["total"] - comprometido_obl - colchon - comprometido_metas
        desglose = [
            {"concepto": f["concepto"], "tipo": "obligacion", "fecha": f["fecha"].isoformat(), "vencida": f["fecha"] < h,
             "monto": self.cifra(-f["monto"], f["moneda"]), "moneda": f["moneda"], "monto_base": self.cifra(-f["monto_base"], base)}
            for f in obligaciones
        ]
        if colchon:
            desglose.append({"concepto": "Colchón mínimo", "tipo": "colchon", "monto_base": self.cifra(colchon, base)})
        for m in metas:
            desglose.append({"concepto": f"Aporte a «{m['nombre']}»", "tipo": "meta", "meta_id": m["id"],
                             "monto_base": self.cifra((self.a_base(m["aporte_mensual"], m["moneda"], base) or 0) * Decimal(dias) / 30, base)})
        explicacion = (
            f"De tus {fmt(foto['total'])} {base}, {fmt(comprometido_obl)} ya están comprometidos en {len(obligaciones)} pagos "
            f"de los próximos {dias} días"
            + (f", {fmt(colchon)} son tu colchón" if colchon else "")
            + (f" y {fmt(comprometido_metas)} van a tus metas" if comprometido_metas else "")
            + (f". Lo realmente libre son {fmt(max(libre, 0))} {base}." if libre >= 0 else f". Te faltan {fmt(-libre)} {base} para cubrir todo.")
        )
        return {
            "moneda_base": base,
            "dias": dias,
            "total": self.cifra(foto["total"], base),
            "comprometido": {
                "obligaciones": self.cifra(comprometido_obl, base),
                "colchon": self.cifra(colchon, base),
                "metas": self.cifra(comprometido_metas, base),
            },
            "libre": self.cifra(max(libre, Decimal(0)), base),
            "faltante": self.cifra(max(-libre, Decimal(0)), base),
            "desglose": desglose,
            "sin_tasa": foto["sin_tasa"],
            "explicacion": explicacion,
        }

    # proyección

    async def proyeccion(self, dias: int = 30, cambios: list[dict] | None = None, conservador: bool = False, foto: dict | None = None) -> dict:
        foto = foto or await self.foto()
        base, h = foto["moneda_base"], hoy()
        flujos = self.flujos(h, h + timedelta(days=dias), base, cambios, conservador)
        por_dia: dict[date, list[dict]] = {}
        for f in flujos:
            por_dia.setdefault(f["fecha"], []).append(f)
        colchon = self.colchon(base)
        diario = foto["rendimiento"] / Decimal(365)
        saldo = foto["total"]
        serie, alertas = [], []
        minimo = (h, saldo)
        entradas_tot = salidas_tot = rendimiento_tot = Decimal(0)
        bajo_colchon = negativos = 0
        for i in range(dias + 1):
            d = h + timedelta(days=i)
            movs = por_dia.get(d, [])
            entradas = sum((f["monto_base"] for f in movs if f["monto_base"] > 0), Decimal(0))
            salidas = -sum((f["monto_base"] for f in movs if f["monto_base"] < 0), Decimal(0))
            rendimiento = saldo * diario if saldo > 0 and i > 0 else Decimal(0)
            saldo = saldo + entradas - salidas + rendimiento
            entradas_tot += entradas
            salidas_tot += salidas
            rendimiento_tot += rendimiento
            if saldo < minimo[1]:
                minimo = (d, saldo)
            if saldo < 0:
                negativos += 1
                if not any(a["tipo"] == "negativo" for a in alertas):
                    alertas.append({"tipo": "negativo", "fecha": d.isoformat(), "saldo": self.cifra(saldo, base),
                                    "mensaje": f"El {d.isoformat()} el saldo quedaría en negativo ({fmt(saldo)} {base})."})
            elif saldo < colchon:
                bajo_colchon += 1
                if not any(a["tipo"] == "bajo_colchon" for a in alertas):
                    alertas.append({"tipo": "bajo_colchon", "fecha": d.isoformat(), "saldo": self.cifra(saldo, base),
                                    "mensaje": f"El {d.isoformat()} el saldo bajaría de tu colchón de {fmt(colchon)} {base}."})
            serie.append({
                "fecha": d.isoformat(),
                "entradas": self.cifra(entradas, base),
                "salidas": self.cifra(salidas, base),
                "rendimiento": self.cifra(rendimiento, base),
                "saldo": self.cifra(saldo, base),
                "movimientos": [{"concepto": f["concepto"], "tipo": f["tipo"], "monto": self.cifra(f["monto"], f["moneda"]), "moneda": f["moneda"]} for f in movs],
            })
        return {
            "moneda_base": base,
            "dias": dias,
            "conservador": conservador,
            "resumen": {
                "saldo_inicial": self.cifra(foto["total"], base),
                "saldo_final": self.cifra(saldo, base),
                "saldo_minimo": {"fecha": minimo[0].isoformat(), "saldo": self.cifra(minimo[1], base)},
                "entradas": self.cifra(entradas_tot, base),
                "salidas": self.cifra(salidas_tot, base),
                "rendimiento": self.cifra(rendimiento_tot, base),
                "dias_bajo_colchon": bajo_colchon,
                "dias_en_negativo": negativos,
            },
            "alertas": alertas,
            "serie": serie,
            "sin_tasa": foto["sin_tasa"],
        }

    # escenarios

    async def escenarios(self, entrada: dict) -> dict:
        foto = await self.foto()
        dias, conservador = entrada["dias"], entrada["conservador"]
        actual = await self.proyeccion(dias, None, conservador, foto)
        resultados = [{"nombre": "Actual (sin cambios)", "cambios": [], "resumen": actual["resumen"], "alertas": actual["alertas"]}]
        for esc in entrada["escenarios"]:
            p = await self.proyeccion(dias, esc["cambios"], conservador, foto)
            delta = dec(p["resumen"]["saldo_final"]) - dec(actual["resumen"]["saldo_final"])
            resultados.append({
                "nombre": esc["nombre"],
                "cambios": esc["cambios"],
                "resumen": p["resumen"],
                "alertas": p["alertas"],
                "diferencia_saldo_final": self.cifra(delta, foto["moneda_base"]),
            })

        def puntaje(r):
            s = r["resumen"]
            return (s["dias_en_negativo"], s["dias_bajo_colchon"], -dec(s["saldo_minimo"]["saldo"]), -dec(s["saldo_final"]))

        mejor = min(resultados[1:], key=puntaje)
        return {
            "moneda_base": foto["moneda_base"],
            "dias": dias,
            "escenarios": resultados,
            "recomendado": mejor["nombre"],
            "criterio": "Menos días en negativo, después menos días bajo el colchón, después el saldo mínimo más alto y por último el saldo final.",
        }

    # optimizar

    async def optimizar(self, entrada: dict) -> dict:
        foto = await self.foto()
        base, h, dias = foto["moneda_base"], hoy(), entrada["dias"]
        if entrada.get("monto"):
            recursos = self.a_base(entrada["monto"], entrada.get("moneda") or base, base) or Decimal(0)
            origen = f"{fmt(dec(entrada['monto']))} {entrada.get('moneda') or base}"
        else:
            recursos = foto["total"]
            origen = "todo tu saldo"
        restante = recursos
        asignaciones, sugerencias, sin_cubrir = [], [], []

        def asignar(concepto, tipo, monto, razon, **extra):
            nonlocal restante
            if monto <= 0:
                return Decimal(0)
            puesto = min(monto, restante)
            if puesto < monto:
                sin_cubrir.append({"concepto": concepto, "tipo": tipo, "falta": self.cifra(monto - puesto, base)})
            if puesto <= 0:
                return Decimal(0)
            restante -= puesto
            asignaciones.append({"concepto": concepto, "tipo": tipo, "monto_base": self.cifra(puesto, base), "razon": razon, **extra})
            return puesto

        # 1. Obligaciones próximas, por fecha y prioridad.
        obligaciones = [f for f in self.flujos(h - timedelta(days=60), h + timedelta(days=dias), base) if f["tipo"] == "obligacion"]
        obligaciones.sort(key=lambda f: (f["fecha"], PESO_PRIORIDAD.get(f["prioridad"] or "media", 1)))
        por_moneda: dict[str, Decimal] = {}
        for f in obligaciones:
            puesto = asignar(f["concepto"], "obligacion", -f["monto_base"], f"Vence el {f['fecha'].isoformat()}.",
                             fecha=f["fecha"].isoformat(), obligacion_id=f["referencia_id"])
            if puesto and f["moneda"] != base:
                por_moneda[f["moneda"]] = por_moneda.get(f["moneda"], Decimal(0)) + (-f["monto"])
        # 2. Colchón.
        asignar("Colchón mínimo", "colchon", self.colchon(base), "Tu reserva para imprevistos.")
        # 3. Metas por prioridad, con el aporte que les toca en el período.
        for m in sorted(self.docs.listar("metas", lambda d: d.get("estado", "activa") == "activa"), key=lambda d: (PESO_PRIORIDAD.get(d.get("prioridad", "media"), 1), d["fecha_objetivo"])):
            prog = progreso_meta(m)
            requerido = self.a_base(prog["aporte_mensual_requerido"], m["moneda"], base) or Decimal(0)
            asignar(f"Meta «{m['nombre']}»", "meta", requerido * Decimal(dias) / 30, f"Para llegar a {fmt(dec(m['monto_objetivo']))} {m['moneda']} el {m['fecha_objetivo']}.", meta_id=m["id"])
        libre = restante
        if libre > 0:
            asignaciones.append({"concepto": "Libre", "tipo": "libre", "monto_base": self.cifra(libre, base), "razon": "No está comprometido."})
        # Sugerencias de operaciones (no se ejecutan: el agente las propone y tú apruebas).
        for moneda, monto in por_moneda.items():
            sugerencias.append({
                "tipo": "conversion_justo_a_tiempo",
                "detalle": f"Convertir a {moneda} solo lo necesario ({fmt(monto)} {moneda}) uno o dos días antes de cada vencimiento, y mientras tanto mantenerlo donde rinde.",
                "moneda_destino": moneda,
                "monto": self.cifra(monto, moneda),
            })
        mejor = max(foto["saldos"], key=lambda s: dec(s.get("rendimiento_anual") or 0), default=None)
        if libre > 0 and mejor and dec(mejor.get("rendimiento_anual") or 0) > 0:
            sugerencias.append({
                "tipo": "poner_a_rendir",
                "detalle": f"Lo libre puede quedar en {mejor['moneda']}, que hoy rinde {fmt(dec(mejor['rendimiento_anual']) * 100)} % anual. Ojo: cambiar de moneda tiene riesgo cambiario.",
                "moneda_destino": mejor["moneda"],
            })
        return {
            "moneda_base": base,
            "dias": dias,
            "recursos": self.cifra(recursos, base),
            "origen": origen,
            "asignaciones": asignaciones,
            "sin_asignar": self.cifra(libre, base),
            "cubre_todo": not sin_cubrir,
            "sin_cubrir": sin_cubrir,
            "sugerencias": sugerencias,
            "orden": "Primero lo que vence (por fecha y prioridad), después el colchón, después las metas por prioridad; lo que sobra queda libre.",
        }

    # resumen

    async def resumen(self) -> dict:
        foto = await self.foto()
        base, h = foto["moneda_base"], hoy()
        flujos = self.flujos(h - timedelta(days=60), h + timedelta(days=30), base)
        obligaciones = [f for f in flujos if f["tipo"] == "obligacion"]
        ingresos = [f for f in flujos if f["tipo"] == "ingreso" and f["fecha"] >= h]
        disp = await self.disponibilidad(30, foto)
        proxima = obligaciones[0] if obligaciones else None
        return {
            "moneda_base": base,
            "total": self.cifra(foto["total"], base),
            "saldos": foto["saldos"],
            "rendimiento_anual_ponderado": txt(foto["rendimiento"], 4),
            "rendimiento_mensual_estimado": self.cifra(foto["total"] * foto["rendimiento"] / 12, base),
            "obligaciones_30_dias": {
                "cantidad": len(obligaciones),
                "total": self.cifra(-sum((f["monto_base"] for f in obligaciones), Decimal(0)), base),
                "vencidas": sum(1 for f in obligaciones if f["fecha"] < h),
                "proxima": {"concepto": proxima["concepto"], "fecha": proxima["fecha"].isoformat(), "monto": self.cifra(-proxima["monto"], proxima["moneda"]), "moneda": proxima["moneda"]} if proxima else None,
            },
            "ingresos_esperados_30_dias": {
                "cantidad": len(ingresos),
                "total": self.cifra(sum((f["monto_base"] for f in ingresos), Decimal(0)), base),
            },
            "metas": [{"id": m["id"], "nombre": m["nombre"], **{k: v for k, v in progreso_meta(m).items() if k in ("progreso_pct", "al_dia")}} for m in self.docs.listar("metas", lambda d: d.get("estado", "activa") == "activa")],
            "disponibilidad": {"libre": disp["libre"], "faltante": disp["faltante"], "explicacion": disp["explicacion"]},
            "sin_tasa": foto["sin_tasa"],
            "fuentes_tasas": self.tasas.fuentes([s["moneda"] for s in foto["saldos"]]),
        }


def progreso_meta(m: dict) -> dict:
    objetivo, ahorrado = dec(m["monto_objetivo"]), dec(m.get("ahorrado", "0"))
    h, limite = hoy(), fecha(m["fecha_objetivo"])
    inicio = fecha(m.get("creado", h.isoformat())[:10])
    meses = max((limite.year - h.year) * 12 + limite.month - h.month, 1)
    total_dias = max((limite - inicio).days, 1)
    transcurrido = min(max((h - inicio).days, 0), total_dias)
    esperado = objetivo * Decimal(transcurrido) / Decimal(total_dias)
    faltante = max(objetivo - ahorrado, Decimal(0))
    return {
        "progreso_pct": txt(ahorrado / objetivo * 100 if objetivo else 0, 1),
        "faltante": txt(faltante, 2),
        "meses_restantes": meses,
        "aporte_mensual_requerido": txt(faltante / meses, 2),
        "al_dia": ahorrado >= esperado,
        "esperado_a_hoy": txt(esperado, 2),
    }


# ---------- rutas ----------

router = APIRouter(tags=["gemelo digital económico"])


@router.get("/perfil", summary="Perfil de la persona (moneda base, colchón, belotag)")
async def leer_perfil():
    return e.gemelo.perfil()


@router.put("/perfil", summary="Cambiar el perfil")
async def cambiar_perfil(perfil: Perfil):
    datos = e.gemelo.guardar_perfil(perfil.model_dump())
    auditar("persona", "perfil.actualizado", f"Moneda base {datos['moneda_base']}", {"tipo": "perfil", "id": "yo"})
    return datos


@router.get("/economia/resumen", summary="Estado económico consolidado")
async def resumen():
    """Saldos de Belo consolidados en la moneda base, rendimiento, obligaciones e ingresos de los
    próximos 30 días, progreso de metas y lo realmente libre."""
    return await e.gemelo.resumen()


@router.get("/economia/proyeccion", summary="Flujo de caja futuro")
async def proyeccion(dias: int = Query(30, ge=1, le=365), conservador: bool = Query(False, description="Ignora ingresos con probabilidad menor a 1")):
    """Día a día: entradas, salidas, rendimiento y saldo proyectado, con alertas de saldo bajo el colchón o negativo."""
    return await e.gemelo.proyeccion(dias, None, conservador)


@router.get("/economia/obligaciones", summary="Gastos y compromisos futuros")
async def listar_obligaciones(estado: Literal["pendiente", "pagada", "cancelada", "todas"] = "pendiente"):
    return e.docs.listar("obligaciones", None if estado == "todas" else lambda d: d.get("estado", "pendiente") == estado)


@router.post("/economia/obligaciones", status_code=201, summary="Registrar una obligación")
async def crear_obligacion(o: ObligacionEntrada):
    doc = e.docs.crear("obligaciones", {**o.model_dump(mode="json"), "estado": "pendiente", "pagadas": [], "origen": "manual"})
    auditar("persona", "obligacion.creada", f"{doc['nombre']}: {doc['monto']} {doc['moneda']} vence {doc['vence']}", {"tipo": "obligacion", "id": doc["id"]})
    return doc


@router.get("/economia/obligaciones/{obligacion_id}", summary="Ver una obligación")
async def ver_obligacion(obligacion_id: str):
    return e.docs.obtener("obligaciones", obligacion_id)


@router.put("/economia/obligaciones/{obligacion_id}", summary="Cambiar una obligación")
async def cambiar_obligacion(obligacion_id: str, cambio: ObligacionCambio):
    doc = e.docs.obtener("obligaciones", obligacion_id)
    doc.update({k: v for k, v in cambio.model_dump(mode="json").items() if v is not None})
    auditar("persona", "obligacion.actualizada", doc["nombre"], {"tipo": "obligacion", "id": obligacion_id})
    return e.docs.guardar("obligaciones", doc)


@router.delete("/economia/obligaciones/{obligacion_id}", status_code=204, summary="Borrar una obligación")
async def borrar_obligacion(obligacion_id: str):
    e.docs.borrar("obligaciones", obligacion_id)
    auditar("persona", "obligacion.borrada", obligacion_id, {"tipo": "obligacion", "id": obligacion_id})


@router.post("/economia/obligaciones/{obligacion_id}/pagada", summary="Marcar una ocurrencia como pagada")
async def marcar_pagada(obligacion_id: str, fecha_ocurrencia: date | None = Query(None, alias="fecha", description="Vencimiento que se pagó; por defecto el más cercano pendiente")):
    doc = e.docs.obtener("obligaciones", obligacion_id)
    marcar_ocurrencia_pagada(doc, fecha_ocurrencia)
    auditar("persona", "obligacion.pagada", doc["nombre"], {"tipo": "obligacion", "id": obligacion_id})
    return e.docs.guardar("obligaciones", doc)


def marcar_ocurrencia_pagada(doc: dict, cual: date | None = None) -> None:
    h = hoy()
    pendientes = [f for f in ocurrencias(fecha(doc["vence"]), doc.get("recurrencia"), fecha(doc["vence"]), h + timedelta(days=400)) if f.isoformat() not in doc.get("pagadas", [])]
    objetivo = cual or (pendientes[0] if pendientes else fecha(doc["vence"]))
    doc.setdefault("pagadas", []).append(objetivo.isoformat())
    if doc.get("recurrencia", "unica") == "unica":
        doc["estado"] = "pagada"


@router.get("/economia/ingresos-esperados", summary="Ingresos pendientes")
async def listar_ingresos(estado: Literal["esperado", "recibido", "cancelado", "todos"] = "esperado"):
    return e.docs.listar("ingresos_esperados", None if estado == "todos" else lambda d: d.get("estado", "esperado") == estado)


@router.post("/economia/ingresos-esperados", status_code=201, summary="Registrar un ingreso esperado")
async def crear_ingreso(i: IngresoEntrada):
    doc = e.docs.crear("ingresos_esperados", {**i.model_dump(mode="json"), "estado": "esperado", "recibidas": [], "origen": "manual"})
    auditar("persona", "ingreso.creado", f"{doc['descripcion']}: {doc['monto']} {doc['moneda']} el {doc['fecha']}", {"tipo": "ingreso", "id": doc["id"]})
    return doc


@router.put("/economia/ingresos-esperados/{ingreso_id}", summary="Cambiar un ingreso esperado")
async def cambiar_ingreso(ingreso_id: str, cambio: IngresoCambio):
    doc = e.docs.obtener("ingresos_esperados", ingreso_id)
    doc.update({k: v for k, v in cambio.model_dump(mode="json").items() if v is not None})
    return e.docs.guardar("ingresos_esperados", doc)


@router.delete("/economia/ingresos-esperados/{ingreso_id}", status_code=204, summary="Borrar un ingreso esperado")
async def borrar_ingreso(ingreso_id: str):
    e.docs.borrar("ingresos_esperados", ingreso_id)


@router.get("/economia/metas", summary="Objetivos económicos")
async def listar_metas():
    return [{**m, "progreso": progreso_meta(m)} for m in e.docs.listar("metas")]


@router.post("/economia/metas", status_code=201, summary="Crear una meta")
async def crear_meta(m: MetaEntrada):
    doc = e.docs.crear("metas", {**m.model_dump(mode="json"), "estado": "activa", "origen": "manual"})
    auditar("persona", "meta.creada", f"{doc['nombre']}: {doc['monto_objetivo']} {doc['moneda']}", {"tipo": "meta", "id": doc["id"]})
    return {**doc, "progreso": progreso_meta(doc)}


@router.put("/economia/metas/{meta_id}", summary="Cambiar una meta (p. ej. registrar lo ahorrado)")
async def cambiar_meta(meta_id: str, cambio: MetaCambio):
    doc = e.docs.obtener("metas", meta_id)
    doc.update({k: v for k, v in cambio.model_dump(mode="json").items() if v is not None})
    doc = e.docs.guardar("metas", doc)
    return {**doc, "progreso": progreso_meta(doc)}


@router.delete("/economia/metas/{meta_id}", status_code=204, summary="Borrar una meta")
async def borrar_meta(meta_id: str):
    e.docs.borrar("metas", meta_id)


@router.post("/economia/escenarios", summary="Comparar decisiones alternativas")
async def escenarios(entrada: EscenariosEntrada):
    """Proyecta cada escenario con sus cambios hipotéticos y lo compara con no hacer nada. No toca nada real."""
    return await e.gemelo.escenarios(entrada.model_dump(mode="json"))


@router.get("/economia/disponibilidad", summary="Dinero realmente libre")
async def disponibilidad(dias: int = Query(30, ge=1, le=120)):
    """Saldo total menos lo que vence en los próximos `dias`, el colchón y los aportes comprometidos a metas."""
    return await e.gemelo.disponibilidad(dias)


@router.post("/economia/optimizar", summary="Distribuir recursos según prioridades")
async def optimizar(entrada: OptimizarEntrada):
    """Reparte un monto (o todo el saldo): primero lo que vence, después el colchón, después las metas.
    Devuelve el reparto y sugerencias de operaciones; no ejecuta nada."""
    return await e.gemelo.optimizar(entrada.model_dump(mode="json"))


@router.get("/economia/eventos", summary="Acontecimientos económicos")
async def listar_eventos(incluir_movimientos: bool = Query(True, description="Sumar los movimientos recientes de Belo"), limite: int = Query(50, ge=1, le=200)):
    eventos = [{**ev, "fuente": "pulso"} for ev in e.docs.listar("eventos", recientes_primero=True)]
    if incluir_movimientos:
        try:
            crudo = await e.belo.llamar("belo_list_transactions", {"limit": 20})
            for m in crudo.get("data", []):
                mov = normalizar_movimiento(m)
                eventos.append({
                    "id": mov["id"], "tipo": f"movimiento.{mov['tipo']}", "descripcion": f"{mov['tipo']} {mov['monto']} {mov['moneda']}"
                    + (f" · {mov['contraparte']}" if mov.get("contraparte") else ""),
                    "monto": mov["monto"], "moneda": mov["moneda"], "fecha": (mov.get("creado") or "")[:10], "creado": mov.get("creado"),
                    "fuente": "belo", "estado": mov["estado"],
                })
        except Exception:  # noqa: BLE001 — sin Belo conectado se muestran solo los eventos propios
            pass
    eventos.sort(key=lambda ev: ev.get("creado") or "", reverse=True)
    return eventos[:limite]


@router.post("/economia/eventos", status_code=201, summary="Registrar un acontecimiento económico")
async def crear_evento(ev: EventoEntrada):
    doc = e.docs.crear("eventos", {**ev.model_dump(mode="json"), "fecha": (ev.fecha or hoy()).isoformat(), "origen": "manual"})
    e.bus.publicar("evento_economico", doc)
    auditar("persona", "evento.registrado", doc["descripcion"], {"tipo": "evento", "id": doc["id"]})
    return doc
