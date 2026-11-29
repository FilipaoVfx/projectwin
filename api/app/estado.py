"""Piezas compartidas de la API, creadas una vez al arrancar (ver `main.vida`).

Los routers importan `e` y usan sus atributos; así no hay importaciones circulares.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from .config import ajustes


class Estado:
    oauth = None  # OAuthBelo
    belo = None  # BeloReal | BeloSimulado
    bus = None  # Bus de eventos (SSE)
    flujo = None  # Flujo de operaciones
    pacto = None  # Pacto
    vigia = None  # Vigía de movimientos
    docs = None  # Almacén de documentos
    tasas = None  # Tasas de cambio
    ia = None  # Capa de IA
    gemelo = None  # Gemelo digital económico
    agente = None  # Agente económico
    radar = None  # Radar del stack (lector de correos de cobro)
    auditor = None  # Registro de auditoría


e = Estado()


def hoy() -> date:
    return datetime.now(ZoneInfo(ajustes().zona_horaria)).date()


def auditar(actor: str, accion: str, detalle: str, referencia: dict | None = None) -> None:
    """Deja rastro de toda acción relevante: quién (persona, agente, sistema, belo), qué y sobre qué."""
    if e.docs is None:
        return
    entrada = e.docs.crear("auditoria", {"actor": actor, "accion": accion, "detalle": detalle, "referencia": referencia})
    if e.bus is not None:
        e.bus.publicar("auditoria", entrada)
