"""Rutas del radar del stack: resumen, suscripciones, recibos leídos del correo y control del lector."""

from __future__ import annotations

import asyncio
import hashlib
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..config import ajustes
from ..estado import e, hoy
from .generador import correo, en_vivo as generar_en_vivo

router = APIRouter(prefix="/stack", tags=["radar del stack"])


class Decision(BaseModel):
    decision: Literal["mantener", "dejar_vencer", "cancelada", "recuperar"]


class EnVivo(BaseModel):
    caso: Literal["recarga_openai", "dominio_por_vencer", "pago_fallido_vps", "subida_vercel"] = "recarga_openai"


def _radar():
    if e.radar is None:
        raise HTTPException(503, {"error": "radar_inactivo", "mensaje": "El radar del stack no está activo en esta instancia."})
    return e.radar


@router.get("/resumen", summary="Costo del stack, próximos cobros, alertas y estado del lector")
async def resumen():
    return _radar().resumen()


@router.get("/suscripciones", summary="Servicios detectados en el correo")
async def suscripciones(estado: Literal["activa", "por_renovar", "pago_fallido", "vencida", "dejar_vencer", "cancelada", "todas"] = "todas"):
    r = _radar()
    subs = e.docs.listar("stack_suscripciones", None if estado == "todas" else lambda d: d["estado"] == estado)
    orden = {"pago_fallido": 0, "vencida": 1, "por_renovar": 2, "activa": 3, "dejar_vencer": 4, "cancelada": 5}
    return [r.vista(s) for s in sorted(subs, key=lambda s: (orden.get(s["estado"], 9), -float(s.get("costo_mensual") or 0)))]


@router.get("/suscripciones/{sus_id}", summary="Una suscripción con su historial y sus correos")
async def suscripcion(sus_id: str):
    r = _radar()
    s = e.docs.obtener("stack_suscripciones", sus_id)
    correos = e.docs.listar("stack_correos", lambda d: d.get("suscripcion_id") == sus_id)
    return {**r.vista(s), "historial": list(reversed(s["historial"])),
            "recibos": [r.vista_correo(c) for c in sorted(correos, key=lambda c: (c.get("lectura") or {}).get("fecha") or "", reverse=True)]}


@router.post("/suscripciones/{sus_id}/decision", summary="Decidir sobre una suscripción (mantener, dejar vencer, cancelada, recuperar)")
async def decidir(sus_id: str, datos: Decision):
    s = _radar().decidir(sus_id, datos.decision)
    asyncio.create_task(e.agente.evaluar())
    return s


@router.get("/recibos", summary="Correos de cobro leídos por el radar")
async def recibos(servicio: str | None = None, tipo: str | None = None, estado: Literal["procesado", "ignorado", "error", "todos"] = "procesado",
                  limite: int = Query(100, ge=1, le=500)):
    r = _radar()

    def filtro(d: dict) -> bool:
        l = d.get("lectura") or {}
        return (estado == "todos" or d["estado"] == estado) and (not servicio or l.get("servicio") == servicio) and (not tipo or l.get("tipo") == tipo)

    correos = sorted(e.docs.listar("stack_correos", filtro), key=lambda c: ((c.get("lectura") or {}).get("fecha") or "", c.get("fecha_correo") or ""), reverse=True)
    return [r.vista_correo(c) for c in correos[:limite]]


@router.get("/recibos/{correo_id}", summary="Un correo con lo que entendió el radar")
async def recibo(correo_id: str):
    return _radar().vista_correo(e.docs.obtener("stack_correos", correo_id), completo=True)


PELIGROSO = re.compile(r"<(script|iframe|object|embed|form|link|meta|base)\b[^>]*>.*?</\1>|<(script|iframe|object|embed|form|link|meta|base)\b[^>]*/?>", re.I | re.S)
EVENTOS = re.compile(r"\s(on\w+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
JS = re.compile(r"(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", re.I)


def sanear(html: str) -> str:
    """Quita scripts, marcos, formularios, manejadores de eventos y enlaces javascript:. La interfaz además lo muestra en un iframe aislado."""
    return JS.sub(r'\1="#"', EVENTOS.sub("", PELIGROSO.sub("", html)))


@router.get("/recibos/{correo_id}/original", summary="El correo tal como llegó (HTML saneado y texto)")
async def original(correo_id: str):
    _radar()
    c = e.docs.obtener("stack_correos", correo_id)
    return {"id": c["id"], "asunto": c["asunto"], "remitente": c["remitente"], "fecha_correo": c.get("fecha_correo"),
            "html": sanear(c["html"]) if c.get("html") else None, "texto": c.get("texto")}


class Importar(BaseModel):
    eml: str = Field(description="El correo completo (RFC 822), por ejemplo el contenido de un archivo .eml", max_length=2_000_000)


@router.post("/recibos/importar", status_code=201, summary="Importar un correo (.eml) sin pasar por Gmail")
async def importar(datos: Importar):
    """Sirve para reenviar a mano un recibo que no llegó por Gmail, o para probar el radar sin cuenta de correo."""
    crudo = datos.eml.encode("utf-8", "surrogateescape")
    doc = await _radar().procesar(crudo, "manual-" + hashlib.sha256(crudo).hexdigest()[:20])
    if "clase" in doc or doc.get("estado") == "propio":  # el buzón lo mandó a la natillera, o es un correo de Pulso
        return {k: doc.get(k) for k in ("gmail_id", "clase", "senal", "acciones", "estado")}
    if doc["estado"] == "procesado":
        asyncio.create_task(e.agente.evaluar())
    return _radar().vista_correo(doc, completo=True)


@router.get("/lector", summary="Estado del lector de correo")
async def lector():
    return _radar().estado()


@router.post("/lector/revisar", summary="Revisar el correo ahora")
async def revisar():
    r = _radar()
    resultado = await r.revisar()
    return {**resultado, "lector": r.estado()}


@router.post("/lector/reconstruir", summary="Rearmar suscripciones y obligaciones con los correos ya leídos")
async def reconstruir():
    r = _radar().reconstruir()
    asyncio.create_task(e.agente.evaluar())
    return r


@router.post("/demo/en-vivo", summary="Enviar al correo un recibo de demostración con fecha de hoy (solo modo simulado)")
async def en_vivo(datos: EnVivo | None = None):
    """Para la demo: manda a la bandeja un correo nuevo y, a los pocos segundos, el radar lo lee y la app lo muestra."""
    if ajustes().modo != "simulado":
        raise HTTPException(404, {"error": "solo_simulado", "mensaje": "Solo en modo simulado."})
    r = _radar()
    from . import gmail

    caso = (datos or EnVivo()).caso
    recibo = generar_en_vivo(caso, hoy())
    try:
        g = gmail.Gmail()
        yo = (await asyncio.to_thread(g.perfil))["emailAddress"]
        gid = await asyncio.to_thread(g.enviar, correo(recibo, para=yo, de=f"Pulso demo · {recibo.info['proveedor']} <{yo}>"))
    except gmail.ErrorGmail as err:
        raise HTTPException(503, {"error": "gmail", "mensaje": str(err)}) from None

    async def leer_pronto():
        for espera in (4, 8, 15):
            await asyncio.sleep(espera)
            if e.docs.buscar("stack_correos", gid):
                return
            await r.revisar()

    asyncio.create_task(leer_pronto())
    return {"enviado": True, "gmail_id": gid, "caso": caso, "mensaje": "Correo enviado. El radar lo va a leer en unos segundos."}

