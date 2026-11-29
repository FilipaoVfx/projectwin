"""API intermedia de Pulso: la interfaz habla con esta API y esta API habla con el MCP de Belo.

Documentación interactiva en /docs (Swagger) y /redoc. Guías en api/docs/.
"""

import asyncio
import os
import json
import logging
from contextlib import asynccontextmanager
from typing import Annotated, Literal, Union

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import agente as modulo_agente
from . import captura as modulo_captura
from . import economia as modulo_economia
from . import grupos as modulo_grupos
from .agente import Agente, al_cambiar_operacion
from .almacen import Docs, NoEncontrado
from .belo import SOLO_LECTURA, BeloReal, ErrorBelo, normalizar_movimiento, normalizar_saldos
from .config import ajustes
from .economia import Gemelo
from .estado import auditar, e
from .eventos import Bus, Vigia
from .ia import IA
from .oauth import NoConectado, OAuthBelo
from .operaciones import Almacen, Conflicto, Flujo, NoEncontrada
from .pacto import Pacto
from .simulado import BeloSimulado
from .stack import rutas as rutas_stack
from .natillera import rutas as rutas_natillera
from .tasas import Tasas

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

MONTO = r"^\d+(\.\d+)?$"
VERSION = "0.2.0"


@asynccontextmanager
async def vida(_: FastAPI):
    a = ajustes()
    e.oauth = OAuthBelo()
    e.belo = BeloSimulado(a.url_publica, a.simulado_demora_s) if a.modo == "simulado" else BeloReal(e.oauth, a.belo_mcp_url)
    e.bus = Bus()
    e.pacto = Pacto(a.dir_datos / "pacto.json")
    e.docs = Docs(a.dir_datos / "documentos.db")
    e.tasas = Tasas(e.belo if a.modo == "simulado" else None)
    e.ia = IA(a.ia_proveedor, a.ia_modelo, a.ia_esfuerzo, a.ia_timeout_s)
    e.flujo = Flujo(e.belo, Almacen(a.dir_datos / "pulso.db"), e.pacto, e.bus, a.max_desvio_precio, pausa_vigilancia_s=1 if a.modo == "simulado" else 3)
    e.flujo.oyentes.append(al_cambiar_operacion)
    from .natillera import servicio as natillera_servicio

    e.flujo.oyentes.append(natillera_servicio.al_cambiar_operacion)
    e.flujo.al_cotizar = e.tasas.observar
    e.gemelo = Gemelo(e.docs, e.belo, e.tasas)
    e.agente = Agente(e.docs, e.gemelo, e.flujo, e.pacto, e.ia)
    if a.modo == "simulado" and a.sembrar_demo:
        from .demo import sembrar

        sembrar()
    e.vigia = Vigia(e.belo, e.bus, a.intervalo_sondeo_s)
    e.vigia.iniciar()
    from .stack.radar import Radar

    e.radar = Radar()
    if a.radar_activo:
        e.radar.iniciar()
    from .natillera.ciclo import Programador

    programador = Programador()
    programador.iniciar()

    async def pulso_diario():
        # El Pulso personal corre solo a su hora (America/Bogota) una vez al día.
        from datetime import datetime
        from zoneinfo import ZoneInfo

        while True:
            try:
                ahora = datetime.now(ZoneInfo(a.zona_horaria))
                if ahora.strftime("%H:%M") >= a.agente_hora_pulso and not e.docs.listar("pulso", lambda d: d["fecha"] == ahora.date().isoformat()):
                    await e.agente.pulso()
                    if os.environ.get("OPENAI_API_KEY"):
                        # El análisis con IA (crítico → motor → explicador) corre después, de fondo; el Pulso lo muestra al terminar.
                        from .cerebro import analizar

                        try:
                            await analizar()
                        except Exception:  # noqa: BLE001
                            logging.getLogger("pulso").exception("Pulso diario: el análisis con IA falló; el Pulso sigue sin él")
            except Exception:  # noqa: BLE001
                logging.getLogger("pulso").exception("Pulso diario: falló esta vuelta")
            await asyncio.sleep(60)

    tarea_pulso = asyncio.create_task(pulso_diario()) if a.agente_pulso_activo else asyncio.create_task(asyncio.sleep(0))
    yield
    tarea_pulso.cancel()
    await programador.detener()
    await e.radar.detener()
    e.vigia.detener()
    e.flujo.detener()


DESCRIPCION = """
API intermedia entre la interfaz de **Pulso** y el **MCP de Belo**: login con Belo, autorización explícita
de cada operación, un pacto de reglas que la IA no puede saltarse, un gemelo digital económico, un agente que
recomienda y explica, captura inteligente (facturas, textos, correos, calendario), inflación personal y ahorro grupal.

- **Montos siempre como texto** (`"1250.50"`), nunca como número.
- **Errores** como `{error, mensaje}`; `mensaje` está listo para mostrarse a la persona.
- **Autenticación**: cabecera `X-Pulso-Clave` (o `?clave=`) si `PULSO_CLAVE_API` está definida.
- **Nada mueve plata sin tu OK**, y en modo real Belo pide además tu firma.

Guías completas en `api/docs/` del repositorio.
"""

ETIQUETAS = [
    {"name": "estado", "description": "Salud del servicio."},
    {"name": "conexión", "description": "Login con Belo (OAuth con registro dinámico y PKCE)."},
    {"name": "cuenta", "description": "Lectura directa de Belo: saldos, movimientos, contactos, redes."},
    {"name": "pacto", "description": "Reglas deterministas que frenan operaciones antes de llegar a Belo."},
    {"name": "operaciones", "description": "Cotizar → tu OK → firma en Belo → resultado."},
    {"name": "agente económico", "description": "Recomienda, propone, explica y deja rastro de cada decisión."},
    {"name": "gemelo digital económico", "description": "Resumen, proyección, obligaciones, ingresos, metas, escenarios, disponibilidad y optimización."},
    {"name": "captura inteligente e inflación personal", "description": "Facturas, textos, correos y calendario → datos; cesta e inflación propia."},
    {"name": "ahorro grupal", "description": "Grupos con reglas, aportes trazables, retiros con aprobación y proyección de metas."},
    {"name": "eventos", "description": "Server-Sent Events para la interfaz en vivo."},
    {"name": "exploración", "description": "Herramientas del MCP de Belo (solo lectura)."},
    {"name": "simulado", "description": "Solo en modo simulado: cobros y firmas de Belo de mentira para la demo."},
]

app = FastAPI(title="Pulso · API intermedia con Belo", version=VERSION, description=DESCRIPCION, openapi_tags=ETIQUETAS, lifespan=vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in ajustes().cors_origenes.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


def con_clave(x_pulso_clave: Annotated[str | None, Header()] = None, clave: str | None = Query(None, include_in_schema=False)) -> None:
    esperada = ajustes().clave_api
    if esperada and esperada not in (x_pulso_clave, clave):
        raise HTTPException(401, {"error": "clave_invalida", "mensaje": "Falta la clave de la API (X-Pulso-Clave)."})


Protegido = Depends(con_clave)
for modulo in (modulo_agente, modulo_economia, modulo_captura, modulo_grupos):
    app.include_router(modulo.router, dependencies=[Protegido])
app.include_router(rutas_stack.router, dependencies=[Protegido])
app.include_router(rutas_natillera.router, dependencies=[Protegido])


# ---------- errores con mensajes para la persona ----------


@app.exception_handler(HTTPException)
async def _http(_: Request, exc: HTTPException):
    detalle = exc.detail if isinstance(exc.detail, dict) else {"error": "error", "mensaje": str(exc.detail)}
    return JSONResponse(detalle, status_code=exc.status_code)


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
    return JSONResponse({"error": "no_encontrado", "mensaje": f"No existe la operación {exc}."}, status_code=404)


@app.exception_handler(NoEncontrado)
async def _no_encontrado(_: Request, exc: NoEncontrado):
    nombres = {"obligaciones": "la obligación", "ingresos_esperados": "el ingreso esperado", "metas": "la meta", "grupos": "el grupo",
               "recomendaciones": "la recomendación", "decisiones": "la decisión", "facturas": "la factura",
               "stack_suscripciones": "la suscripción", "stack_correos": "el correo"}
    return JSONResponse({"error": "no_encontrado", "mensaje": f"No existe {nombres.get(exc.coleccion, exc.coleccion)} {exc.doc_id}."}, status_code=404)


# ---------- estado y conexión con Belo ----------


@app.get("/salud", tags=["estado"], summary="¿Está viva la API?")
async def salud():
    a = ajustes()
    return {"ok": True, "version": VERSION, "modo": a.modo, "conectado": e.belo.conectado(), "ia": e.ia.describir()}


@app.get("/auth/estado", tags=["conexión"], dependencies=[Protegido], summary="¿Hay una cuenta Belo conectada?")
async def auth_estado():
    if ajustes().modo == "simulado":
        return {"conectado": True, "modo": "simulado"}
    return {**e.oauth.estado(), "modo": "real"}


@app.get("/gmail/conectar", tags=["conexión"], summary="Enlace corto a la autorización de Gmail (radar del stack)")
async def gmail_conectar():
    """Redirige a la autorización de Google (leer y enviar correos) de la cuenta configurada en `PULSO_GMAIL_CUENTA`.

    Solo **inicia** la autorización: Google vuelve a `http://localhost:8765/gmail/callback` y esa dirección se completa
    con `python -m app.stack.gmail completar`, que verifica la cuenta antes de guardar el token.
    """
    from .stack import gmail

    try:
        return RedirectResponse(gmail.enlace(), status_code=302)
    except gmail.ErrorGmail as err:
        raise HTTPException(503, {"error": "gmail_no_configurado", "mensaje": str(err)}) from None


@app.get("/conectar", tags=["conexión"], summary="Enlace corto al login de Belo (sin clave)")
async def conectar_corto():
    """Redirige a un login de Belo recién generado. Es para compartir a mano un enlace corto que no se rompa al copiarlo.

    No pide la clave porque solo **inicia** el login: completarlo (`/auth/completar`, `/auth/pegar`) sí la pide.
    """
    if ajustes().modo == "simulado":
        raise HTTPException(400, {"error": "modo_simulado", "mensaje": "En modo simulado no hace falta conectar."})
    return RedirectResponse(await e.oauth.url_autorizacion(ajustes().url_ui), status_code=302)


@app.get("/auth/conectar", tags=["conexión"], dependencies=[Protegido], summary="Abrir el login de Belo")
async def auth_conectar(volver: str | None = None, formato: Literal["redirigir", "json"] = "redirigir"):
    """La persona inicia sesión en la página de Belo y elige permisos (Consultar u Operar). El enlace vale 30 minutos."""
    if ajustes().modo == "simulado":
        raise HTTPException(400, {"error": "modo_simulado", "mensaje": "En modo simulado no hace falta conectar."})
    url = await e.oauth.url_autorizacion(volver or ajustes().url_ui)
    if formato == "redirigir":
        return RedirectResponse(url)
    externo = not e.oauth.redirect_uri.startswith(ajustes().url_publica.rstrip("/"))
    return {
        "url": url,
        "redirect_uri": e.oauth.redirect_uri,
        "siguiente_paso": (
            "Abre la URL, entra con tu cuenta Belo y autoriza. El navegador terminará en "
            f"{e.oauth.redirect_uri}?code=… (puede decir que no carga: es normal). Copia esa dirección completa y "
            "pégala en POST /auth/completar {\"url\": \"…\"} o en la página /auth/pegar."
        ) if externo else "Abre la URL, entra con tu cuenta Belo y autoriza: volverás solo a la API.",
        "vigencia_minutos": 30,
    }


class Completar(BaseModel):
    url: str = Field(description="La dirección completa en la que terminó el navegador después del login (…/auth/callback?code=…&state=…)")


@app.post("/auth/completar", tags=["conexión"], dependencies=[Protegido], summary="Completar el login pegando la dirección de retorno")
async def auth_completar(datos: Completar):
    """Para cuando Belo no puede volver directo a la API (solo acepta localhost o dominios que autoriza)."""
    import html
    from urllib.parse import parse_qs, urlsplit

    texto = datos.url.strip()
    for _ in range(3):  # tolera direcciones copiadas desde HTML (&amp;)
        texto = html.unescape(texto)
    q = parse_qs(urlsplit(texto).query)
    if "error" in q:
        raise HTTPException(400, {"error": "belo_rechazo", "mensaje": f"Belo devolvió un error: {q['error'][0]}"})
    if not q.get("code") or not q.get("state"):
        raise HTTPException(422, {"error": "url_invalida", "mensaje": "La dirección no trae «code» y «state». Copia la dirección completa de la barra del navegador."})
    try:
        await e.oauth.completar(q["code"][0], q["state"][0])
    except ValueError as exc:
        raise HTTPException(409, {"error": "login_vencido", "mensaje": str(exc)}) from exc
    except RuntimeError as exc:
        raise HTTPException(502, {"error": "canje_fallido", "mensaje": str(exc)}) from exc
    e.bus.publicar("conexion", {"conectado": True})
    auditar("persona", "belo.conectado", "Cuenta Belo conectada (dirección pegada)", {"tipo": "conexion"})
    return e.oauth.estado()


@app.get("/auth/pegar", tags=["conexión"], response_class=HTMLResponse, summary="Página para pegar la dirección de retorno del login")
async def auth_pegar():
    return """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Conectar Belo</title><body style="font-family:system-ui;max-width:560px;margin:40px auto;padding:0 16px">
<h2>Conectar tu cuenta Belo</h2>
<ol><li>Abre el enlace de login que te dio <code>/auth/conectar</code> y autoriza en Belo.</li>
<li>El navegador terminará en <code>localhost…/auth/callback?code=…</code> y dirá que no carga: es normal.</li>
<li>Copia esa dirección completa y pégala aquí.</li></ol>
<textarea id=u rows=5 style="width:100%" placeholder="http://localhost:8760/auth/callback?code=...&state=..."></textarea>
<p><button onclick="enviar()" style="padding:10px 18px">Conectar</button></p><pre id=r></pre>
<script>
const clave = new URLSearchParams(location.search).get('clave') || '';
async function enviar(){
  const r = await fetch('/auth/completar', {method:'POST', headers:{'Content-Type':'application/json','X-Pulso-Clave':clave}, body: JSON.stringify({url: document.getElementById('u').value})});
  const j = await r.json(); document.getElementById('r').textContent = r.ok ? '¡Conectado! ' + JSON.stringify(j) : (j.mensaje || JSON.stringify(j));
}
</script>"""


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
    auditar("persona", "belo.conectado", "Cuenta Belo conectada", {"tipo": "conexion"})
    return RedirectResponse(f"{volver or destino}?belo=conectado")


@app.post("/auth/desconectar", tags=["conexión"], dependencies=[Protegido], summary="Olvidar el token de Belo")
async def auth_desconectar():
    e.oauth.desconectar()
    e.bus.publicar("conexion", {"conectado": False})
    auditar("persona", "belo.desconectado", "Token de Belo borrado", {"tipo": "conexion"})
    return {"conectado": False}


# ---------- cuenta (solo lectura) ----------


@app.get("/cuenta/saldos", tags=["cuenta"], dependencies=[Protegido], summary="Saldos por moneda con su rendimiento")
async def saldos():
    return normalizar_saldos(await e.belo.llamar("belo_get_balances"))


@app.get("/cuenta/movimientos", tags=["cuenta"], dependencies=[Protegido], summary="Movimientos de Belo")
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


@app.get("/cuenta/movimientos/{transaccion_id}", tags=["cuenta"], dependencies=[Protegido], summary="Un movimiento con su recibo")
async def movimiento(transaccion_id: str):
    return normalizar_movimiento(await e.belo.llamar("belo_get_transaction", {"transactionId": transaccion_id}))


@app.get("/cuenta/contactos", tags=["cuenta"], dependencies=[Protegido], summary="Agenda de Belo")
async def contactos(buscar: str | None = None):
    crudo = await e.belo.llamar("belo_list_contacts", {"search": buscar} if buscar else {})
    return crudo.get("data", [])


@app.get("/cuenta/redes/{moneda}", tags=["cuenta"], dependencies=[Protegido], summary="Redes de envío con mínimo y comisión")
async def redes(moneda: str):
    return await e.belo.llamar("belo_get_transfer_networks", {"currency": moneda})


# ---------- pacto ----------


class PactoEntrada(BaseModel):
    pausado: bool = False
    topes_por_operacion: dict[str, str] = Field(default_factory=dict, examples=[{"USDT": "20", "COLt": "80000"}])
    monedas_protegidas: list[str] = Field(default_factory=list)
    destinos_permitidos: list[str] = Field(default_factory=list)
    tipos_permitidos: list[Literal["conversion", "transferencia"]] = Field(default_factory=lambda: ["conversion", "transferencia"])


@app.get("/pacto", tags=["pacto"], dependencies=[Protegido], summary="Leer el pacto")
async def leer_pacto():
    return e.pacto.datos


@app.put("/pacto", tags=["pacto"], dependencies=[Protegido], summary="Cambiar el pacto (todo de una vez)")
async def cambiar_pacto(nuevo: PactoEntrada):
    datos = e.pacto.guardar(nuevo.model_dump())
    e.bus.publicar("pacto", datos)
    auditar("persona", "pacto.actualizado", json.dumps(datos, ensure_ascii=False), {"tipo": "pacto"})
    return datos


# ---------- operaciones: cotizar → tu OK → firma en Belo → resultado ----------


class Referencia(BaseModel):
    tipo: Literal["obligacion", "aporte", "retiro", "recomendacion", "otro"]
    id: str
    fecha: str | None = None
    grupo_id: str | None = None


class Conversion(BaseModel):
    tipo: Literal["conversion"]
    par: str = Field(pattern=r"^[^/]+/[^/]+$", examples=["USDC/COLt"], description="BASE/COTIZA, la cripto primero")
    lado: Literal["BUY", "SELL"] = Field(description="BUY compra la base pagando con la otra; SELL la vende")
    moneda_monto: str = Field(examples=["USDC"], description="En qué moneda va el monto")
    monto: str = Field(pattern=MONTO, examples=["5"])
    motivo: str | None = Field(None, examples=["Pagar el arriendo del 5 de diciembre"])
    agente: str | None = Field(None, examples=["ruteador"], description="Qué agente de Pulso la propone (vacío = la persona)")
    referencia: Referencia | None = None


class Transferencia(BaseModel):
    tipo: Literal["transferencia"]
    destino: str = Field(examples=["ana.demo"], description="Belotag, correo, CVU/alias o dirección")
    tipo_destino: str = Field("BELOTAG", examples=["BELOTAG"])
    moneda: str = Field(examples=["USDT"])
    monto: str = Field(pattern=MONTO, examples=["1"])
    moneda_monto: str | None = None
    motivo: str | None = None
    agente: str | None = None
    referencia: Referencia | None = None


Solicitud = Annotated[Union[Conversion, Transferencia], Field(discriminator="tipo")]


@app.post("/operaciones", tags=["operaciones"], dependencies=[Protegido], status_code=201, summary="Proponer una operación")
async def crear_operacion(solicitud: Solicitud):
    """Cotiza en Belo y evalúa el pacto. No mueve dinero: queda en `esperando_tu_ok` o `bloqueada`."""
    return await e.flujo.crear(solicitud.model_dump())


@app.get("/operaciones", tags=["operaciones"], dependencies=[Protegido], summary="Historial de operaciones")
async def listar_operaciones(limite: int = Query(50, ge=1, le=200)):
    return e.flujo.almacen.listar(limite)


@app.get("/operaciones/{op_id}", tags=["operaciones"], dependencies=[Protegido], summary="Ver (y sincronizar) una operación")
async def ver_operacion(op_id: str):
    return await e.flujo.sincronizar(op_id)


@app.post("/operaciones/{op_id}/aprobar", tags=["operaciones"], dependencies=[Protegido], summary="Tu OK")
async def aprobar_operacion(op_id: str):
    """Si la cotización venció, se recotiza; si el precio cambió más del 2 %, vuelve a pedir tu OK."""
    return await e.flujo.aprobar(op_id)


@app.post("/operaciones/{op_id}/rechazar", tags=["operaciones"], dependencies=[Protegido], summary="Rechazar")
async def rechazar_operacion(op_id: str):
    return await e.flujo.rechazar(op_id)


# ---------- eventos en vivo ----------


@app.get("/eventos", tags=["eventos"], dependencies=[Protegido], summary="Eventos en vivo (SSE)")
async def eventos(request: Request):
    """`operacion`, `movimiento`, `saldos`, `pacto`, `conexion`, `decision`, `evaluacion`, `agente`,
    `evento_economico`, `grupo`, `auditoria`. EventSource no envía cabeceras: usa `/eventos?clave=…`."""
    cola = e.bus.suscribir()

    async def emitir():
        try:
            # Relleno inicial: algunos proxies (p. ej. túneles de Cloudflare) retienen los primeros KB.
            yield ":" + " " * 2048 + "\n\nretry: 3000\n\n"
            while not await request.is_disconnected():
                try:
                    ev = await asyncio.wait_for(cola.get(), timeout=15)
                except TimeoutError:
                    yield ": latido\n\n"
                    continue
                yield f"event: {ev['tipo']}\ndata: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
        finally:
            e.bus.cancelar(cola)

    # Content-Type exacto (sin «; charset»): así los proxies lo reconocen como SSE y no lo retienen.
    return StreamingResponse(
        emitir(),
        headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@app.get("/eventos/recientes", tags=["eventos"], dependencies=[Protegido], summary="Eventos por consulta con espera (funciona detrás de cualquier proxy)")
async def eventos_recientes(desde: int = Query(0, ge=0, description="Último `id` de evento que ya tienes (0 = los recientes)"),
                            espera: int = Query(25, ge=0, le=50, description="Segundos a esperar si no hay nada nuevo")):
    """Alternativa a SSE para entornos que no permiten streaming (como los túneles rápidos de Cloudflare).
    Bucle de la interfaz: `cursor = 0` → `GET /eventos/recientes?desde=cursor` → procesar `eventos` → `cursor = respuesta.cursor` → repetir."""
    if desde > e.bus.cursor:  # la API se reinició: empezar de nuevo
        desde = 0
    eventos = await e.bus.esperar(desde, espera)
    return {"eventos": eventos, "cursor": eventos[-1]["id"] if eventos else (desde or e.bus.cursor)}


@app.post("/vigia/ahora", tags=["eventos"], dependencies=[Protegido], summary="Consultar Belo ya")
async def vigia_ahora():
    await e.vigia.ciclo()
    return {"ok": True}


# ---------- exploración del MCP ----------


@app.get("/belo/herramientas", tags=["exploración"], dependencies=[Protegido], summary="Herramientas del MCP de Belo")
async def herramientas():
    return await e.belo.herramientas()


@app.post("/belo/consultar/{herramienta}", tags=["exploración"], dependencies=[Protegido], summary="Llamar una herramienta de solo lectura")
async def consultar(herramienta: str, argumentos: dict | None = None):
    """Confirmar nunca pasa por aquí: para mover plata usa /operaciones."""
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


@app.post("/simulado/deposito", tags=["simulado"], dependencies=[Protegido], summary="Simular que entra un cobro")
async def simular_deposito(dep: Deposito):
    tx = _solo_simulado().depositar(dep.moneda, dep.monto, dep.de)
    await e.vigia.ciclo()
    from .natillera import servicio as natillera_servicio

    for g in natillera_servicio.natilleras():
        if g["natillera"]["reglas_estado"] == "confirmado":
            await natillera_servicio.conciliar_belo(g)
    return tx


@app.post("/simulado/sembrar", tags=["simulado"], dependencies=[Protegido], summary="Sembrar los datos de demostración")
async def simular_sembrar():
    _solo_simulado()
    from .demo import sembrar

    return {"sembrado": sembrar(), "mensaje": "Si ya había perfil, no se toca nada."}


@app.post("/simulado/transacciones/{transaccion_id}/{decision}", tags=["simulado"], summary="Hacer de la app de Belo")
async def simular_firma(transaccion_id: str, decision: Literal["aprobar", "rechazar"]):
    tx = _solo_simulado().resolver_aprobacion(transaccion_id, decision == "aprobar")
    for op in e.flujo.almacen.listar(200):
        if (op.get("belo") or {}).get("transaction_id") == transaccion_id:
            await e.flujo.sincronizar(op["id"])
    return tx


@app.get("/simulado/aprobar/{transaccion_id}", tags=["simulado"], response_class=HTMLResponse, summary="Página que imita el enlace de aprobación de Belo")
async def pagina_firma(transaccion_id: str):
    _solo_simulado()
    return f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Aprobar operación (simulado)</title>
<body style="font-family:system-ui;max-width:420px;margin:40px auto;padding:0 16px">
<h2>Aprobar operación</h2><p>Simulación del enlace de aprobación. Operación <code>{transaccion_id}</code>.</p>
<button onclick="f('aprobar')" style="padding:12px 20px">Aprobar</button>
<button onclick="f('rechazar')" style="padding:12px 20px">Rechazar</button><p id=r></p>
<script>async function f(d){{const r=await fetch('/simulado/transacciones/{transaccion_id}/'+d,{{method:'POST'}});
document.getElementById('r').textContent=r.ok?'Listo: '+d:'No se pudo ('+r.status+')'}}</script>"""
