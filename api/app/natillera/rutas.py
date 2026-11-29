"""Rutas de la natillera (`/natilleras`). La API la usa el tesorero: la persona conectada es el custodio y la caja es su cuenta Belo.

Ninguna ruta devuelve las notas privadas ni el texto de los correos de los miembros: el tesorero ve señales, no razones (P6).
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..config import ajustes
from ..estado import auditar, e, hoy
from ..formato import ahora_iso
from ..ia import ErrorIA, IANoDisponible, bloque_texto
from . import ciclo, correo, motor, servicio

router = APIRouter(prefix="/natilleras", tags=["natillera"])


# ---------- creación y reglamento ----------


class MiembroEntrada(BaseModel):
    nombre: str
    correo: str = Field(description="Desde aquí escribe al buzón; así se le identifica")
    belotag: str | None = None
    alias_bancarios: list[str] = Field(default_factory=list, description="Cómo aparece su nombre en las alertas del banco")


class NatilleraEntrada(BaseModel):
    nombre: str = Field(examples=["Natillera Los Amigos"])
    reglamento: str = Field(examples=[motor.REGLAMENTO_EJEMPLO], description="En lenguaje natural; se compila y lo confirmas")
    miembros: list[MiembroEntrada] = Field(default_factory=list)
    bancos: list[str] = Field(default_factory=list, description="Dominios de los bancos cuyas alertas se aceptan (p. ej. «bancolombia.com.co»)")
    correo_tesorero: str | None = Field(None, description="El buzón de la natillera; por defecto, la cuenta de Gmail conectada")


def crear(nombre: str, reglamento: str, miembros: list[dict], bancos: list[str], inicio: date | None = None, confirmar: bool = False,
          compiladas: dict | None = None, correo_tesorero: str | None = None) -> dict:
    perfil = e.gemelo.perfil()
    buzon = correo_tesorero or _cuenta_gmail() or "buzon@natillera.example"
    h = hoy()
    yo = {"id": "yo", "nombre": perfil.get("nombre") or "Tesorería", "belotag": perfil.get("belotag"), "rol": "administrador", "estado": "activo", "es_yo": True,
          "tesorero": True, "correo": buzon, "alias_bancarios": [], "desde": (inicio or h).isoformat(), "capacidad_mensual": None,
          "consentimiento": {"fecha": h.isoformat(), "alcance": "tesorero"}}
    otros = [{"id": m.get("id") or secrets.token_hex(3), "nombre": m["nombre"], "belotag": m.get("belotag"), "correo": m["correo"].lower(),
              "alias_bancarios": m.get("alias_bancarios", []), "rol": "integrante", "estado": "activo", "es_yo": False, "desde": (inicio or h).isoformat(),
              "capacidad_mensual": None, "consentimiento": {"fecha": h.isoformat(), "alcance": "leer su correo al buzón y escribirle"}} for m in miembros]
    compiladas = compiladas or motor.compilar_reglas(reglamento)
    reglas = {k: v for k, v in compiladas.items() if k != "dudas"}
    errores = motor.validar_reglas(reglas)
    g = e.docs.crear("grupos", {
        "nombre": nombre, "descripcion": "Natillera administrada por Pulso", "moneda": "COLt", "tipo": "natillera", "custodio_belotag": perfil.get("belotag"),
        "reglas": {"aporte_minimo": str(reglas["cuota"]["monto"]), "frecuencia": "mensual" if reglas["cuota"]["periodicidad"] == "mensual" else "mensual",
                   "dia_aporte": reglas["cuota"]["fechas_limite"][0] if reglas["cuota"].get("fechas_limite") else 5, "aprobacion_retiros": "mayoria",
                   "retiro_maximo_pct": "0", "penalidad_salida_pct": "0", "permite_salida": True},
        "miembros": [yo, *otros], "invitaciones": [], "metas": [], "aportes": [], "retiros": [], "estado": "activo",
        "natillera": {
            "reglamento_texto": reglamento, "reglas": reglas, "reglas_propuestas": reglas, "dudas": compiladas.get("dudas", []), "errores": errores,
            "reglas_estado": "confirmado" if confirmar and not errores else "propuesto", "version": 1 if confirmar else 0, "historial_reglas": [],
            "inicio": (inicio or h).isoformat(), "bancos": [b.lower() for b in bancos], "libro": [], "prestamos": [], "promesas": [], "senales": [], "votaciones": [],
            "por_identificar": [], "multas": [], "gastos": [], "ofertas": [], "urgencias": [], "acciones_hechas": [], "preferencias": {}, "ultimo_ciclo": None,
        },
    })
    auditar("persona", "natillera.creada", f"{nombre} con {len(otros) + 1} miembros", {"tipo": "grupo", "id": g["id"]})
    return g


def _cuenta_gmail() -> str | None:
    from ..stack import gmail

    return (gmail._leer(gmail._dir() / "token.json") or {}).get("cuenta")


async def _compilar(texto: str) -> tuple[dict, str]:
    sistema = ("Compilas el reglamento de una natillera colombiana a reglas estructuradas. Montos en pesos enteros, tasa mensual como fracción en texto "
               "(«2%» → «0.02»). Si algo es ambiguo, usa el valor más común y escribe la pregunta en «dudas». No inventes reglas que el texto no dice.")
    try:
        return await e.ia.estructurado(sistema, [bloque_texto(texto)], motor.ESQUEMA_REGLAMENTO), "ia"
    except (IANoDisponible, ErrorIA):
        return motor.compilar_reglas(texto), "reglas"


@router.post("", status_code=201, summary="Crear una natillera (el reglamento se compila y queda por confirmar)")
async def crear_natillera(datos: NatilleraEntrada):
    compiladas, fuente = await _compilar(datos.reglamento)
    g = crear(datos.nombre, datos.reglamento, [m.model_dump() for m in datos.miembros], datos.bancos, compiladas=compiladas, correo_tesorero=datos.correo_tesorero)
    return {**vista(g), "compilado_con": fuente}


class Reglamento(BaseModel):
    texto: str


@router.post("/{gid}/reglamento", summary="Proponer un reglamento nuevo (no se aplica hasta confirmarlo)")
async def proponer_reglamento(gid: str, datos: Reglamento):
    g = servicio.obtener(gid)
    compiladas, fuente = await _compilar(datos.texto)
    n = g["natillera"]
    reglas = {k: v for k, v in compiladas.items() if k != "dudas"}
    n.update({"reglamento_propuesto_texto": datos.texto, "reglas_propuestas": reglas, "dudas": compiladas.get("dudas", []), "errores": motor.validar_reglas(reglas)})
    servicio.guardar(g)
    return {"reglas_propuestas": reglas, "dudas": n["dudas"], "errores": n["errores"], "compilado_con": fuente}


class Confirmar(BaseModel):
    reglas: dict | None = Field(None, description="Si quieres corregir algo antes de confirmar")


@router.post("/{gid}/reglamento/confirmar", summary="Confirmar las reglas: crea una versión nueva y desde ahí se aplican")
async def confirmar_reglamento(gid: str, datos: Confirmar | None = None):
    g = servicio.obtener(gid)
    n = g["natillera"]
    reglas = (datos.reglas if datos and datos.reglas else None) or n["reglas_propuestas"]
    if errores := motor.validar_reglas(reglas):
        raise HTTPException(422, {"error": "reglas_invalidas", "mensaje": " ".join(errores)})
    if n["reglas_estado"] == "confirmado":
        n["historial_reglas"].append({"version": n["version"], "reglas": n["reglas"], "texto": n["reglamento_texto"], "hasta": ahora_iso()})
    n.update({"reglas": reglas, "reglas_estado": "confirmado", "version": n["version"] + 1, "reglamento_texto": n.get("reglamento_propuesto_texto") or n["reglamento_texto"],
              "dudas": [], "errores": []})
    auditar("persona", "natillera.reglamento", f"Versión {n['version']} confirmada", {"tipo": "grupo", "id": gid})
    return vista(servicio.guardar(g))


# ---------- vistas ----------


def vista(g: dict) -> dict:
    n = g["natillera"]
    h = hoy()
    proxima = motor.proxima_fecha_limite(n["reglas"], h) if n["reglas_estado"] == "confirmado" else None
    miembros = []
    for m in g["miembros"]:
        cuotas = motor.estado_cuotas(n, m, h) if n["reglas_estado"] == "confirmado" else []
        miembros.append({"id": m["id"], "nombre": m["nombre"], "belotag": m.get("belotag"), "correo": m.get("correo"), "tesorero": bool(m.get("es_yo")),
                         "estado": m["estado"], "ahorro": motor.aportes_de(n, m["id"]), "cuotas_pendientes": sum(1 for c in cuotas if not c["pagada"] and c["limite"] < h),
                         "multas_pendientes": motor.multas_pendientes(n, m["id"]), "deuda_prestamos": motor.saldo_prestamos(n, m["id"]),
                         "memoria": servicio.memoria(g, m, h) if n["reglas_estado"] == "confirmado" else None})
    caja = motor.caja(n)
    return {
        "id": g["id"], "nombre": g["nombre"], "moneda": "COP", "caja": caja, "disponible_para_prestar": max(0, caja - motor.comprometido_en_prestamos(n)),
        "reglamento": {"texto": n["reglamento_texto"], "reglas": n["reglas"], "estado": n["reglas_estado"], "version": n["version"], "dudas": n["dudas"],
                       "errores": n.get("errores", []), "propuestas": n["reglas_propuestas"] if n["reglas_estado"] != "confirmado" else None},
        "proxima_fecha_limite": proxima.isoformat() if proxima else None, "miembros": miembros,
        "prestamos": [{k: v for k, v in p.items() if k not in ("correo_id",)} for p in n["prestamos"]],
        "votaciones": [{**{k: v for k, v in v.items() if k != "votos"}, "votos_si": sum(1 for x in v["votos"].values() if x["voto"] == "si"),
                        "votos_no": sum(1 for x in v["votos"].values() if x["voto"] == "no"), "votaron": list(v["votos"])} for v in n["votaciones"]],
        "senales": [s for s in reversed(n["senales"]) if "tesorero" in s["visible_para"]][:50],
        "por_identificar": [p for p in n["por_identificar"] if p["estado"] == "pendiente"],
        "multas_propuestas": [x for x in n["multas"] if x["estado"] == "propuesta"], "gastos_propuestos": [x for x in n["gastos"] if x["estado"] == "propuesto"],
        "promesas": [{k: v for k, v in p.items() if k != "correo_id"} for p in n["promesas"]], "ultimo_ciclo": n.get("ultimo_ciclo"),
        "movimientos": len(n["libro"]), "usura": {"ea": ajustes().natillera_usura_ea, "vigencia": ajustes().natillera_usura_vigencia},
    }


@router.get("", summary="Mis natilleras")
async def listar():
    return [vista(g) for g in servicio.natilleras()]


@router.get("/{gid}", summary="Estado de la natillera: caja, miembros, préstamos, votaciones y señales (nunca razones privadas)")
async def ver(gid: str):
    return vista(servicio.obtener(gid))


@router.get("/{gid}/libro", summary="Libro de solo agregar")
async def libro(gid: str, miembro_id: str | None = None, tipo: str | None = None):
    n = servicio.obtener(gid)["natillera"]
    return [m for m in n["libro"] if (not miembro_id or m["miembro_id"] == miembro_id) and (not tipo or m["tipo"] == tipo)]


class Ajuste(BaseModel):
    monto: int = Field(description="Pesos enteros; negativo si resta de la caja")
    concepto: str
    miembro_id: str | None = None


@router.post("/{gid}/libro/ajuste", status_code=201, summary="Corregir con un AJUSTE (el libro nunca se edita)")
async def ajuste(gid: str, datos: Ajuste):
    g = servicio.obtener(gid)
    mov = motor.movimiento(g["natillera"], "AJUSTE", datos.monto, hoy(), datos.miembro_id, datos.concepto, {"tipo": "aprobacion", "por": "tesorero"})
    servicio.guardar(g)
    auditar("persona", "natillera.ajuste", f"{motor.fmt_pesos(datos.monto)}: {datos.concepto}", {"tipo": "grupo", "id": gid})
    return mov


@router.get("/{gid}/explicar", summary="¿De dónde sale esta cifra? (RF-27)")
async def explicar(gid: str, miembro_id: str):
    g = servicio.obtener(gid)
    n = g["natillera"]
    m = servicio.miembro(g, miembro_id)
    movs = [x for x in n["libro"] if x["miembro_id"] == miembro_id]
    multas = [x for x in movs if x["tipo"] == "MULTA"]
    cuotas = motor.estado_cuotas(n, m, hoy())
    return {
        "miembro": m["nombre"], "ahorro": motor.aportes_de(n, miembro_id), "cuotas_vencidas": sum(1 for c in cuotas if c["limite"] < hoy()),
        "cuotas_pagadas": sum(1 for c in cuotas if c["pagada"]),
        "multas": [{"monto": x["monto"], "fecha": x["fecha"], "por": x["concepto"], "regla": x["regla"]} for x in multas],
        "explicacion": (f"{m['nombre']} ha aportado {motor.fmt_pesos(motor.aportes_de(n, miembro_id))} en {sum(1 for x in movs if x['tipo'] == 'APORTE')} pagos. "
                        f"La cuota es de {motor.fmt_pesos(n['reglas']['cuota']['monto'])} con fechas límite los días {', '.join(map(str, n['reglas']['cuota']['fechas_limite']))}. "
                        + (f"Tiene {len(multas)} multa(s) por un total de {motor.fmt_pesos(sum(x['monto'] for x in multas))}: la regla es "
                           f"{motor.fmt_pesos(n['reglas']['multa_mora']['monto'])} por {n['reglas']['multa_mora']['por']} de atraso, igual para todos." if multas else "No tiene multas.")),
        "movimientos": movs,
    }


# ---------- conciliación ----------


@router.post("/{gid}/conciliar", summary="Conciliar ya con los movimientos de Belo")
async def conciliar(gid: str):
    r = await servicio.conciliar_belo(servicio.obtener(gid))
    return {**r, "natillera": vista(servicio.obtener(gid))}


class Asignar(BaseModel):
    miembro_id: str


@router.post("/{gid}/pagos/{pid}/asignar", summary="Decir de quién era un pago sin identificar (el alias queda aprendido)")
async def asignar(gid: str, pid: str, datos: Asignar):
    return vista(servicio.asignar(servicio.obtener(gid), pid, datos.miembro_id))


class Pago(BaseModel):
    miembro_id: str
    monto: int = Field(gt=0, description="Pesos enteros")
    fecha: date | None = None
    nota: str | None = Field(None, examples=["Transferencia por belotag"])


@router.post("/{gid}/pagos", status_code=201, summary="Registrar un pago que viste en tu cuenta (la natillera no lee Belo)")
async def registrar_pago(gid: str, datos: Pago):
    r = servicio.registrar_pago(servicio.obtener(gid), datos.miembro_id, datos.monto, datos.fecha or hoy(), datos.nota)
    return {**r, "natillera": vista(servicio.obtener(gid))}


class Importar(BaseModel):
    eml: str = Field(max_length=2_000_000)


@router.post("/{gid}/correos/importar", status_code=201, summary="Procesar un correo (.eml) sin pasar por Gmail")
async def importar(gid: str, datos: Importar):
    servicio.obtener(gid)
    from ..stack.radar import abrir_correo

    crudo = datos.eml.encode("utf-8", "surrogateescape")
    doc = await correo.procesar(abrir_correo(crudo), "manual-" + hashlib.sha256(crudo).hexdigest()[:20])
    return _correo_publico(doc)


def _correo_publico(d: dict) -> dict:
    """Lo que el tesorero ve de un correo: quién, qué clase, la señal y lo que hizo el agente. Nunca el texto."""
    return {k: d.get(k) for k in ("gmail_id", "asunto", "miembro_id", "fecha_correo", "clase", "senal", "fuente", "acciones", "leido")}


@router.get("/{gid}/correos", summary="Correos que leyó el agente (sin su texto)")
async def correos(gid: str):
    return [_correo_publico(d) for d in e.docs.listar("natillera_correos", lambda d: d["grupo_id"] == gid, recientes_primero=True)]


@router.get("/{gid}/salida", summary="Lo que escribió el agente (los mensajes privados, sin su contenido)")
async def salida(gid: str):
    return [{k: (v if k != "cuerpo" or d["tipo"] != "privado" else None) for k, v in d.items()}
            for d in e.docs.listar("natillera_salida", lambda d: d["grupo_id"] == gid, recientes_primero=True)]


# ---------- préstamos, votos, multas y gastos ----------


class Prestamo(BaseModel):
    miembro_id: str
    monto: int
    meses: int = 0


@router.post("/{gid}/prestamos", status_code=201, summary="Solicitar un préstamo (se evalúa contra el reglamento y la usura)")
async def prestamo(gid: str, datos: Prestamo):
    g = servicio.obtener(gid)
    p = servicio.solicitar_prestamo(g, datos.miembro_id, datos.monto, datos.meses, None)
    servicio.guardar(g)
    return p


class Desembolso(BaseModel):
    via: Literal["belo", "manual"] = Field("belo", description="belo: Pulso prepara la transferencia y la firmas en tu app; manual: ya la hiciste por tu banco")


@router.post("/{gid}/prestamos/{pid}/desembolsar", summary="Desembolsar un préstamo aprobado (nivel 2: lo hace el tesorero)")
async def desembolsar(gid: str, pid: str, datos: Desembolso | None = None):
    async with servicio.CANDADO:
        r = await servicio.desembolsar(servicio.obtener(gid), pid, (datos or Desembolso()).via)
    return r if isinstance(r, dict) and "operacion" in r else vista(r)


class Voto(BaseModel):
    miembro_id: str
    voto: Literal["si", "no"]


@router.post("/{gid}/votaciones/{vid}/votar", summary="Registrar un voto (también se vota respondiendo SÍ/NO al correo)")
async def votar(gid: str, vid: str, datos: Voto):
    g = servicio.obtener(gid)
    v = servicio.votar(g, vid, datos.miembro_id, datos.voto, "api")
    servicio.guardar(g)
    return v


class Decision(BaseModel):
    aprobar: bool


@router.post("/{gid}/multas/{mid}", summary="Aprobar o rechazar una multa propuesta")
async def multa(gid: str, mid: str, datos: Decision):
    return vista(servicio.decidir_multa(servicio.obtener(gid), mid, datos.aprobar))


@router.post("/{gid}/gastos/{xid}", summary="Aprobar o rechazar un gasto propuesto")
async def gasto(gid: str, xid: str, datos: Decision):
    g = servicio.obtener(gid)
    x = next((y for y in g["natillera"]["gastos"] if y["id"] == xid and y["estado"] == "propuesto"), None)
    if not x:
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Ese gasto ya no está propuesto."})
    x["estado"] = "aprobado" if datos.aprobar else "rechazado"
    if datos.aprobar:
        motor.movimiento(g["natillera"], "GASTO", x["monto"], hoy(), None, x["detalle"], {"tipo": "aprobacion", "por": "tesorero", "correo": x.get("correo_id")})
    return vista(servicio.guardar(g))


# ---------- ciclo, resumen y feedback ----------


@router.post("/{gid}/ciclo", summary="Correr el ciclo nocturno ahora")
async def correr_ciclo(gid: str, enviar: bool = False):
    g = servicio.obtener(gid)
    if g["natillera"]["reglas_estado"] != "confirmado":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Primero confirma el reglamento: ninguna regla se aplica sin confirmación."})
    r = await ciclo.ciclo_nocturno(g)
    if enviar:
        r = ciclo.enviar_resumen(servicio.obtener(gid), r)
    return r


@router.get("/{gid}/resumen", summary="El último resumen del tesorero")
async def resumen(gid: str):
    rid = (servicio.obtener(gid)["natillera"].get("ultimo_ciclo") or {}).get("resumen_id")
    if not rid:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": "Todavía no corrió el ciclo nocturno."})
    r = e.docs.obtener("natillera_resumenes", rid)
    return {k: v for k, v in r.items() if k != "personales"}


@router.post("/{gid}/resumen/enviar", summary="Enviar ya el último resumen")
async def enviar_resumen(gid: str):
    g = servicio.obtener(gid)
    rid = (g["natillera"].get("ultimo_ciclo") or {}).get("resumen_id")
    if not rid:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": "Todavía no corrió el ciclo nocturno."})
    return ciclo.enviar_resumen(g, e.docs.obtener("natillera_resumenes", rid))


class Feedback(BaseModel):
    tipo: Literal["CAJA", "CONCILIADOS", "POR_IDENTIFICAR", "APROBACION", "RIESGO", "VOTACION", "HITO", "PROYECCION"]
    reaccion: Literal["util", "no_util", "ocultar", "neutral"]


@router.post("/{gid}/tarjetas/feedback", summary="«Útil», «no útil» o «no me muestres esto» (ajusta el orden del día siguiente)")
async def feedback(gid: str, datos: Feedback):
    g = servicio.obtener(gid)
    pref = g["natillera"]["preferencias"]
    if datos.reaccion == "neutral":
        pref.pop(datos.tipo, None)
    else:
        pref[datos.tipo] = datos.reaccion
    servicio.guardar(g)
    return {"preferencias": pref, "nota": "Las tarjetas de aprobación y de riesgo (niveles 1 y 2) no se ocultan ni bajan."}


# ---------- cierre ----------


@router.get("/{gid}/preliquidacion", summary="Liquidación proyectada (RF-23)")
async def preliquidacion(gid: str):
    g = servicio.obtener(gid)
    return motor.liquidacion(g["natillera"], servicio.activos(g))


class Liquidar(BaseModel):
    registrar_pagos: bool = Field(False, description="true cuando el tesorero ya hizo las transferencias: se registran como LIQUIDACION y la caja queda en cero")


@router.post("/{gid}/liquidar", summary="Liquidación final: detalle por miembro, lote de transferencias y acta (RF-24, RF-25)")
async def liquidar(gid: str, datos: Liquidar | None = None):
    g = servicio.obtener(gid)
    n = g["natillera"]
    liq = motor.liquidacion(n, servicio.activos(g))
    if not liq["cuadra"]:
        raise HTTPException(409, {"error": "no_cuadra", "mensaje": "La suma de la liquidación no es igual a la caja. No se liquida."})
    transferencias = [{"para": d["nombre"], "belotag": d["belotag"], "monto": d["recibe"]} for d in liq["detalle"] if d["recibe"] > 0]
    acta = (f"Acta de cierre · {g['nombre']} · {hoy().isoformat()}\n\nCaja: {motor.fmt_pesos(liq['caja'])}. Utilidades: {motor.fmt_pesos(liq['utilidades']['total'])} "
            f"(intereses {motor.fmt_pesos(liq['utilidades']['intereses'])}, multas {motor.fmt_pesos(liq['utilidades']['multas'])}, rifas {motor.fmt_pesos(liq['utilidades']['rifas'])}, "
            f"gastos {motor.fmt_pesos(liq['utilidades']['gastos'])}), repartidas {liq['criterio'].replace('_', ' ')}.\n\n"
            + "\n".join(f"- {d['nombre']}: aportó {motor.fmt_pesos(d['aportes'])}, utilidades {motor.fmt_pesos(d['utilidades'])}, recibe {motor.fmt_pesos(d['recibe'])}." for d in liq["detalle"])
            + "\n\nLa suma cuadra con la caja peso a peso.")
    if datos and datos.registrar_pagos:
        for d in liq["detalle"]:
            if d["recibe"] > 0:
                motor.movimiento(n, "LIQUIDACION", d["recibe"], hoy(), d["miembro_id"], "Liquidación de cierre", {"tipo": "aprobacion", "por": "tesorero"})
        n["cerrada"] = ahora_iso()
        for m in servicio.activos(g):
            servicio.enviar(g, m["id"], f"[pulso resumen] Acta de cierre de {g['nombre']}", acta, "acta")
        servicio.guardar(g)
        auditar("persona", "natillera.liquidada", f"Caja {motor.fmt_pesos(liq['caja'])} repartida entre {len(transferencias)}", {"tipo": "grupo", "id": gid})
    return {**liq, "transferencias": transferencias, "acta": acta, "registrada": bool(datos and datos.registrar_pagos)}


# ---------- demostración ----------


@router.post("/demo/sembrar", summary="Crear la natillera de demostración «Los Amigos» (10 meses de historia)")
async def sembrar_demo():
    from . import demo

    return vista(demo.sembrar())


class CorreoDemo(BaseModel):
    caso: Literal["guion", "votos", "acepta_oferta"] = "guion"
    por_gmail: bool = Field(True, description="true: se envía a la bandeja y el radar lo lee; false: se procesa aquí mismo")


@router.post("/{gid}/demo/correos", summary="Mandar los correos del guion de la demo (solo modo simulado)")
async def correos_demo(gid: str, datos: CorreoDemo | None = None):
    if ajustes().modo != "simulado":
        raise HTTPException(404, {"error": "solo_simulado", "mensaje": "Solo en modo simulado."})
    from ..stack.radar import abrir_correo
    from . import demo

    datos = datos or CorreoDemo()
    g = servicio.obtener(gid)
    abierta = next((v["id"] for v in g["natillera"]["votaciones"] if v["estado"] == "abierta"), None)
    if datos.caso == "votos" and not abierta:
        raise HTTPException(409, {"error": "conflicto", "mensaje": "No hay una votación abierta."})
    mensajes = [demo.respuesta_oferta(hoy())] if datos.caso == "acepta_oferta" else [
        m for m, esp in demo.correos_guion(hoy(), abierta if datos.caso == "votos" else None) if (datos.caso == "votos") == esp["caso"].startswith("voto_")]
    enviados = []
    if datos.por_gmail:
        from ..stack import gmail

        cliente = gmail.Gmail()
        for m in mensajes:
            enviados.append({"asunto": m["Subject"], "gmail_id": cliente.enviar(m)})
        if e.radar:
            import asyncio

            asyncio.create_task(e.radar.revisar())
    else:
        for m in mensajes:
            crudo = bytes(m)
            doc = await correo.procesar(abrir_correo(crudo), "demo-" + hashlib.sha256(crudo).hexdigest()[:16])
            enviados.append(_correo_publico(doc))
    return {"enviados": enviados}


_ = Decimal
