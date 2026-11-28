"""API intermedia de Pulso: la interfaz habla con esta API y esta API habla con el MCP de Belo.

Documentación interactiva en /docs. Contrato y ejemplos en api/README.md.
"""

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Annotated, Literal, Union

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from .belo import SOLO_LECTURA, BeloReal, ErrorBelo, normalizar_movimiento, normalizar_saldos
from .config import ajustes
from .eventos import Bus, Vigia
from .oauth import NoConectado, OAuthBelo
from .operaciones import Almacen, Conflicto, Flujo, NoEncontrada
from .pacto import Pacto
from .simulado import BeloSimulado

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

MONTO = r"^\d+(\.\d+)?$"


class Estado:
    """Piezas compartidas, creadas al arrancar."""

    oauth: OAuthBelo
    belo: BeloReal | BeloSimulado
    bus: Bus
    flujo: Flujo
    pacto: Pacto
    vigia: Vigia


e = Estado()


@asynccontextmanager
async def vida(_: FastAPI):
    a = ajustes()
    e.oauth = OAuthBelo()
    e.belo = BeloSimulado(a.url_publica, a.simulado_demora_s) if a.modo == "simulado" else BeloReal(e.oauth, a.belo_mcp_url)
    e.bus = Bus()
    e.pacto = Pacto(a.dir_datos / "pacto.json")
    e.flujo = Flujo(e.belo, Almacen(a.dir_datos / "pulso.db"), e.pacto, e.bus, a.max_desvio_precio, pausa_vigilancia_s=1 if a.modo == "simulado" else 3)
    e.vigia = Vigia(e.belo, e.bus, a.intervalo_sondeo_s)
    e.vigia.iniciar()
    yield
    e.vigia.detener()
    e.flujo.detener()


app = FastAPI(title="Pulso · API intermedia con Belo", version="0.1.0", lifespan=vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in ajustes().cors_origenes.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


def con_clave(x_pulso_clave: Annotated[str | None, Header()] = None, clave: str | None = Query(None)) -> None:
    esperada = ajustes().clave_api
    if esperada and esperada not in (x_pulso_clave, clave):
        raise HTTPException(401, {"error": "clave_invalida", "mensaje": "Falta la clave de la API (X-Pulso-Clave)."})


Protegido = Depends(con_clave)


# ---------- errores con mensajes para la persona ----------


@app.exception_handler(NoConectado)
async def _no_conectado(_: Request, __: NoConectado):
    return JSONResponse({"error": "no_conectado", "mensaje": "Conecta tu cuenta Belo primero.", "conectar": "/auth/conectar"}, status_code=401)


@app.exception_handler(ErrorBelo)
async def _error_belo(_: Request, exc: ErrorBelo):
    return JSONResponse({"error": exc.codigo, "mensaje": exc.para_persona, "detalle_belo": exc.mensaje, "pista": exc.pista}, status_code=422)


@app.exception_handler(Conflicto)
async def _conflicto(_: Request, exc: Conflicto):
    return JSONResponse({"error": "conflicto", "mensaje": str(exc)}, status_code=409)


@app.exception_handler(NoEncontrada)
async def _no_encontrada(_: Request, exc: NoEncontrada):
    return JSONResponse({"error": "no_encontrada", "mensaje": f"No existe la operación {exc}."}, status_code=404)


# ---------- estado y conexión con Belo ----------


@app.get("/salud", tags=["estado"])
async def salud():
    a = ajustes()
    return {"ok": True, "modo": a.modo, "conectado": e.belo.conectado()}


@app.get("/auth/estado", tags=["conexión"], dependencies=[Protegido])
async def auth_estado():
    if ajustes().modo == "simulado":
        return {"conectado": True, "modo": "simulado"}
    return {**e.oauth.estado(), "modo": "real"}


@app.get("/auth/conectar", tags=["conexión"], dependencies=[Protegido])
async def auth_conectar(volver: str | None = None, formato: Literal["redirigir", "json"] = "redirigir"):
    """Abre el login de Belo. La persona inicia sesión en Belo y elige permisos (Consultar u Operar)."""
    if ajustes().modo == "simulado":
        raise HTTPException(400, {"error": "modo_simulado", "mensaje": "En modo simulado no hace falta conectar."})
    url = await e.oauth.url_autorizacion(volver or ajustes().url_ui)
    return {"url": url} if formato == "json" else RedirectResponse(url)


@app.get("/auth/callback", tags=["conexión"], include_in_schema=False)
async def auth_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    destino = ajustes().url_ui
    if error or not code or not state:
        return RedirectResponse(f"{destino}?belo=error&motivo={error or 'sin_codigo'}")
    try:
        volver = await e.oauth.completar(code, state)
    except (ValueError, RuntimeError) as exc:
        logging.getLogger("pulso.auth").warning("Falló el canje del código: %s", exc)
        return RedirectResponse(f"{destino}?belo=error&motivo=canje")
    e.bus.publicar("conexion", {"conectado": True})
    return RedirectResponse(f"{volver or destino}?belo=conectado")


@app.post("/auth/desconectar", tags=["conexión"], dependencies=[Protegido])
async def auth_desconectar():
    e.oauth.desconectar()
    e.bus.publicar("conexion", {"conectado": False})
    return {"conectado": False}


# ---------- cuenta (solo lectura) ----------


@app.get("/cuenta/saldos", tags=["cuenta"], dependencies=[Protegido])
async def saldos():
    return normalizar_saldos(await e.belo.llamar("belo_get_balances"))


@app.get("/cuenta/movimientos", tags=["cuenta"], dependencies=[Protegido])
async def movimientos(
    moneda: str | None = None,
    tipo: Literal["deposit", "withdrawal", "swap", "transfer", "pix_payout"] | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    pagina: int = 1,
    limite: int = Query(20, ge=1, le=100),
):
    args = {"page": pagina, "limit": limite} | {k: v for k, v in {"currency": moneda, "type": tipo, "from": desde, "to": hasta}.items() if v}
    crudo = await e.belo.llamar("belo_list_transactions", args)
    return {"movimientos": [normalizar_movimiento(m) for m in crudo.get("data", [])], "paginacion": crudo.get("pagination")}


@app.get("/cuenta/movimientos/{transaccion_id}", tags=["cuenta"], dependencies=[Protegido])
async def movimiento(transaccion_id: str):
    return normalizar_movimiento(await e.belo.llamar("belo_get_transaction", {"transactionId": transaccion_id}))


@app.get("/cuenta/contactos", tags=["cuenta"], dependencies=[Protegido])
async def contactos(buscar: str | None = None):
    crudo = await e.belo.llamar("belo_list_contacts", {"search": buscar} if buscar else {})
    return crudo.get("data", [])


@app.get("/cuenta/redes/{moneda}", tags=["cuenta"], dependencies=[Protegido])
async def redes(moneda: str):
    """Redes para enviar una moneda, con mínimo y comisión. Base para comparar rutas."""
    return await e.belo.llamar("belo_get_transfer_networks", {"currency": moneda})


# ---------- pacto ----------


class PactoEntrada(BaseModel):
    pausado: bool = False
    topes_por_operacion: dict[str, str] = Field(default_factory=dict, examples=[{"USDT": "20", "COLt": "80000"}])
    monedas_protegidas: list[str] = Field(default_factory=list)
    destinos_permitidos: list[str] = Field(default_factory=list)


@app.get("/pacto", tags=["pacto"], dependencies=[Protegido])
async def leer_pacto():
    return e.pacto.datos


@app.put("/pacto", tags=["pacto"], dependencies=[Protegido])
async def cambiar_pacto(nuevo: PactoEntrada):
    datos = e.pacto.guardar(nuevo.model_dump())
    e.bus.publicar("pacto", datos)
    return datos


# ---------- operaciones: cotizar → tu OK → firma en Belo → resultado ----------


class Conversion(BaseModel):
    tipo: Literal["conversion"]
    par: str = Field(pattern=r"^[^/]+/[^/]+$", examples=["USDC/COLt"], description="BASE/COTIZA, la cripto primero")
    lado: Literal["BUY", "SELL"] = Field(description="BUY compra la base pagando con la otra; SELL la vende")
    moneda_monto: str = Field(examples=["USDC"], description="En qué moneda va el monto")
    monto: str = Field(pattern=MONTO, examples=["5"])
    motivo: str | None = Field(None, examples=["Pagar el arriendo del 5 de diciembre"])
    agente: str | None = Field(None, examples=["ruteador"], description="Qué agente de Pulso la propone")


class Transferencia(BaseModel):
    tipo: Literal["transferencia"]
    destino: str = Field(examples=["ana.demo"], description="Belotag, correo, CVU/alias o dirección")
    tipo_destino: str = Field("BELOTAG", examples=["BELOTAG"])
    moneda: str = Field(examples=["USDT"])
    monto: str = Field(pattern=MONTO, examples=["1"])
    moneda_monto: str | None = None
    motivo: str | None = None
    agente: str | None = None


Solicitud = Annotated[Union[Conversion, Transferencia], Field(discriminator="tipo")]


@app.post("/operaciones", tags=["operaciones"], dependencies=[Protegido], status_code=201)
async def crear_operacion(solicitud: Solicitud):
    """Cotiza en Belo y evalúa el pacto. No mueve dinero: queda en `esperando_tu_ok` o `bloqueada`."""
    return await e.flujo.crear(solicitud.model_dump())


@app.get("/operaciones", tags=["operaciones"], dependencies=[Protegido])
async def listar_operaciones(limite: int = Query(50, ge=1, le=200)):
    return e.flujo.almacen.listar(limite)


@app.get("/operaciones/{op_id}", tags=["operaciones"], dependencies=[Protegido])
async def ver_operacion(op_id: str):
    return await e.flujo.sincronizar(op_id)


@app.post("/operaciones/{op_id}/aprobar", tags=["operaciones"], dependencies=[Protegido])
async def aprobar_operacion(op_id: str):
    """Tu OK. Si la cotización venció, se recotiza; si el precio cambió más del 2 %, vuelve a pedir tu OK."""
    return await e.flujo.aprobar(op_id)


@app.post("/operaciones/{op_id}/rechazar", tags=["operaciones"], dependencies=[Protegido])
async def rechazar_operacion(op_id: str):
    return await e.flujo.rechazar(op_id)


# ---------- eventos en vivo ----------


@app.get("/eventos", tags=["eventos"], dependencies=[Protegido])
async def eventos(request: Request):
    """SSE: `operacion`, `movimiento` (entró o salió plata), `saldos`, `pacto`, `conexion`.
    EventSource no envía cabeceras: usa `/eventos?clave=…`."""
    cola = e.bus.suscribir()

    async def emitir():
        try:
            yield "retry: 3000\n\n"
            while not await request.is_disconnected():
                try:
                    ev = await asyncio.wait_for(cola.get(), timeout=15)
                except TimeoutError:
                    yield ": latido\n\n"
                    continue
                yield f"event: {ev['tipo']}\ndata: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
        finally:
            e.bus.cancelar(cola)

    return StreamingResponse(emitir(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/vigia/ahora", tags=["eventos"], dependencies=[Protegido])
async def vigia_ahora():
    """Fuerza una consulta a Belo ya (sin esperar el intervalo) y emite lo nuevo."""
    await e.vigia.ciclo()
    return {"ok": True}


# ---------- exploración del MCP ----------


@app.get("/belo/herramientas", tags=["exploración"], dependencies=[Protegido])
async def herramientas():
    return await e.belo.herramientas()


@app.post("/belo/consultar/{herramienta}", tags=["exploración"], dependencies=[Protegido])
async def consultar(herramienta: str, argumentos: dict | None = None):
    """Llama cualquier herramienta de SOLO LECTURA del MCP tal cual. Confirmar nunca pasa por aquí."""
    if herramienta not in SOLO_LECTURA:
        raise HTTPException(403, {"error": "no_permitida", "mensaje": "Solo herramientas de lectura. Para mover plata usa /operaciones."})
    return await e.belo.llamar(herramienta, argumentos or {})


# ---------- solo en modo simulado ----------


def _solo_simulado() -> BeloSimulado:
    if not isinstance(e.belo, BeloSimulado):
        raise HTTPException(404, {"error": "solo_simulado", "mensaje": "Solo existe en modo simulado."})
    return e.belo


class Deposito(BaseModel):
    moneda: str = Field("USDT", examples=["USDT"])
    monto: str = Field("10", pattern=MONTO)
    de: str = Field("Cliente Miami LLC")


@app.post("/simulado/deposito", tags=["simulado"], dependencies=[Protegido])
async def simular_deposito(dep: Deposito):
    """Simula que entra un cobro. El vigía lo detecta al instante y emite `movimiento`."""
    tx = _solo_simulado().depositar(dep.moneda, dep.monto, dep.de)
    await e.vigia.ciclo()
    return tx


@app.post("/simulado/transacciones/{transaccion_id}/{decision}", tags=["simulado"])
async def simular_firma(transaccion_id: str, decision: Literal["aprobar", "rechazar"]):
    """Hace de la app de Belo: firmar o rechazar la operación pendiente."""
    tx = _solo_simulado().resolver_aprobacion(transaccion_id, decision == "aprobar")
    for op in e.flujo.almacen.listar(200):
        if (op.get("belo") or {}).get("transaction_id") == transaccion_id:
            await e.flujo.sincronizar(op["id"])
    return tx


@app.get("/simulado/aprobar/{transaccion_id}", tags=["simulado"], response_class=HTMLResponse)
async def pagina_firma(transaccion_id: str):
    """Imita el enlace de aprobación de Belo (en el real llega un código al correo)."""
    _solo_simulado()
    return f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Aprobar operación (simulado)</title>
<body style="font-family:system-ui;max-width:420px;margin:40px auto;padding:0 16px">
<h2>Aprobar operación</h2><p>Simulación del enlace de aprobación. Operación <code>{transaccion_id}</code>.</p>
<button onclick="f('aprobar')" style="padding:12px 20px">Aprobar</button>
<button onclick="f('rechazar')" style="padding:12px 20px">Rechazar</button><p id=r></p>
<script>async function f(d){{const r=await fetch('/simulado/transacciones/{transaccion_id}/'+d,{{method:'POST'}});
document.getElementById('r').textContent=r.ok?'Listo: '+d:'No se pudo ('+r.status+')'}}</script>"""
