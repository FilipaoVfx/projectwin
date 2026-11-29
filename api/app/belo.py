"""Cliente del MCP de Belo y traducción de sus respuestas al idioma de nuestra API.

Las formas de las respuestas siguen el outputSchema real de las 18 herramientas `belo_*`.
Los montos llegan como texto decimal y se tratan siempre con Decimal, nunca con float.
"""

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from .oauth import NoConectado, OAuthBelo

# Herramientas que se pueden llamar directo desde /belo/consultar: solo lectura, nunca confirmar.
SOLO_LECTURA = {
    "belo_get_balances",
    "belo_list_transactions",
    "belo_get_transaction",
    "belo_get_transfer_networks",
    "belo_list_contacts",
    "belo_get_contact",
    "belo_get_deposit_addresses",
    "belo_list_vaults",
    "belo_get_vault",
    "belo_get_pix_payout_price",
}

MENSAJES = {
    "insufficient_funds": "No te alcanza el saldo para esta operación.",
    "unsupported_currency": "Belo no opera esa moneda o ese par.",
    "quote_expired": "La cotización venció. Pide una nueva.",
    "not_found": "Belo no encontró esa operación.",
}


class ErrorBelo(Exception):
    def __init__(self, codigo: str, mensaje: str, pista: str | None = None) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.pista = pista

    @property
    def para_persona(self) -> str:
        return MENSAJES.get(self.codigo, "Belo no pudo hacer esta operación.")


def parsear_error(texto: str) -> ErrorBelo:
    """Belo responde errores en texto plano: 'mensaje\\nHint: …\\ncode: insufficient_funds'."""
    codigo = re.search(r"code:\s*([A-Za-z_]+)", texto)
    pista = re.search(r"Hint:\s*(.+)", texto)
    primera = texto.strip().splitlines()[0] if texto.strip() else "Error sin detalle"
    return ErrorBelo(codigo.group(1).lower() if codigo else "desconocido", primera, pista.group(1).strip() if pista else None)


class ClienteBelo(Protocol):
    async def llamar(self, herramienta: str, argumentos: dict | None = None) -> Any: ...
    async def llamar_varias(self, llamadas: list[tuple[str, dict]]) -> list[Any]: ...
    async def herramientas(self) -> list[dict]: ...
    def conectado(self) -> bool: ...


def _es_401(exc: BaseException) -> bool:
    pendientes = [exc]
    while pendientes:
        e = pendientes.pop()
        if isinstance(e, BaseExceptionGroup):
            pendientes.extend(e.exceptions)
        respuesta = getattr(e, "response", None)
        if getattr(respuesta, "status_code", None) == 401:
            return True
        for sig in (e.__cause__, e.__context__):
            if sig is not None:
                pendientes.append(sig)
    return False


def _buscar(exc: BaseException, tipo: type) -> BaseException | None:
    """Encuentra una excepción de `tipo` dentro de grupos de excepciones (anyio/MCP las anidan)."""
    pendientes = [exc]
    while pendientes:
        x = pendientes.pop()
        if isinstance(x, tipo):
            return x
        if isinstance(x, BaseExceptionGroup):
            pendientes.extend(x.exceptions)
    return None


def _resultado(res: Any) -> Any:
    textos = "\n".join(c.text for c in res.content if getattr(c, "type", None) == "text")
    if res.is_error:
        raise parsear_error(textos)
    if res.structured_content is not None:
        return res.structured_content
    try:
        return json.loads(textos)
    except (json.JSONDecodeError, TypeError):
        return {"texto": textos}


class BeloReal:
    """Abre una sesión MCP por pedido (con el token vigente) y ejecuta una o varias herramientas."""

    def __init__(self, oauth: OAuthBelo, url: str) -> None:
        self.oauth = oauth
        self.url = url

    def conectado(self) -> bool:
        return self.oauth.estado()["conectado"]

    async def _con_sesion(self, trabajo):
        from mcp import Client
        from mcp.client.streamable_http import streamable_http_client
        from mcp.shared._httpx_utils import create_mcp_http_client
        from mcp.types import Implementation

        token = await self.oauth.token()
        http = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
        # El SDK convierte un 401 en un error genérico: se anota el estado HTTP para reconocerlo.
        vio_401 = False

        async def anotar(respuesta) -> None:
            nonlocal vio_401
            if respuesta.status_code == 401:
                vio_401 = True

        http.event_hooks = {"request": [], "response": [anotar]}
        try:
            async with http:
                transporte = streamable_http_client(self.url, http_client=http)
                async with Client(
                    transporte,
                    mode="legacy",
                    read_timeout_seconds=45,
                    client_info=Implementation(name="pulso-api", version="0.1.0"),
                ) as cliente:
                    return await trabajo(cliente)
        except ErrorBelo:
            raise
        except BaseException as e:  # el SDK envuelve los errores (HTTP y de las herramientas) en grupos de excepciones
            if vio_401 or _es_401(e):
                raise NoConectado() from e
            interno = _buscar(e, ErrorBelo)
            if interno is not None:
                raise interno from None
            raise

    async def llamar(self, herramienta: str, argumentos: dict | None = None) -> Any:
        return (await self.llamar_varias([(herramienta, argumentos or {})]))[0]

    async def llamar_varias(self, llamadas: list[tuple[str, dict]]) -> list[Any]:
        async def trabajo(cliente):
            return [_resultado(await cliente.call_tool(n, a)) for n, a in llamadas]

        return await self._con_sesion(trabajo)

    async def herramientas(self) -> list[dict]:
        async def trabajo(cliente):
            res = await cliente.list_tools()
            return [
                {"nombre": t.name, "descripcion": t.description, "entrada": t.input_schema, "salida": t.output_schema}
                for t in res.tools
            ]

        return await self._con_sesion(trabajo)


# ---------- normalizadores: de la forma de Belo a la de nuestra API ----------


def tasa_anual(valor: Any) -> str | None:
    """Rendimiento como fracción en texto. Belo lo da como porcentaje («3.32%»); el simulado, igual."""
    if valor in (None, ""):
        return None
    texto = str(valor).strip()
    try:
        if texto.endswith("%"):
            return str((Decimal(texto[:-1].strip()) / 100).normalize())
        return str(Decimal(texto).normalize())
    except InvalidOperation:
        return None


def normalizar_saldos(crudo: dict) -> list[dict]:
    salida = []
    for s in crudo.get("data", []):
        rendimiento = s.get("yield") or {}
        salida.append(
            {
                "moneda": s.get("currencyCode"),
                "nombre": s.get("name"),
                "tipo": s.get("type"),
                "disponible": s.get("available"),
                # totalYield incluye el rendimiento extra que Belo paga en algunas monedas (USDT): es lo que de verdad rinde.
                "rendimiento_anual": tasa_anual(rendimiento.get("totalYield") or rendimiento.get("rate")),
                "rendimiento_base": tasa_anual(rendimiento.get("rate")),
                "rendimiento_extra": tasa_anual(rendimiento.get("extraYield")),
                "ganado": s.get("earned"),
            }
        )
    return salida


def normalizar_movimiento(m: dict) -> dict:
    recibo = m.get("receipt") or {}
    contraparte = recibo.get("counterparty") or {}
    return {
        "id": m.get("id"),
        "tipo": m.get("type"),
        "estado": m.get("status"),
        "monto": m.get("amount"),
        "moneda": m.get("currency"),
        "contraparte": contraparte.get("name") or contraparte.get("belotag"),
        "comision": recibo.get("fee"),
        "conversion": recibo.get("conversion"),
        "creado": m.get("createdAt"),
        "crudo": m,
    }


def buscar_enlace(datos: Any) -> str | None:
    """Belo devuelve un enlace de aprobación cuando la cuenta no es la de quien conectó."""
    if isinstance(datos, str):
        return datos if datos.startswith("https://") or datos.startswith("http://") else None
    if isinstance(datos, dict):
        for v in datos.values():
            if (enlace := buscar_enlace(v)) is not None:
                return enlace
    if isinstance(datos, list):
        for v in datos:
            if (enlace := buscar_enlace(v)) is not None:
                return enlace
    return None


def dec(valor: Any) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else Decimal(0)
