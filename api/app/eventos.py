"""Eventos en vivo para la interfaz (Server-Sent Events) y el vigía que detecta movimientos nuevos.

Belo no tiene webhooks en el MCP: el vigía consulta movimientos y saldos cada cierto tiempo y
avisa cuando aparece algo nuevo (por ejemplo, entró un cobro). Eso alimenta el feed vivo.
"""

import asyncio
import logging
from collections import deque
from typing import Any

from .formato import ahora_iso

log = logging.getLogger("pulso.eventos")


class Bus:
    """Publica eventos a los suscriptores SSE y guarda los últimos 500 para la consulta con espera."""

    def __init__(self) -> None:
        self._colas: set[asyncio.Queue] = set()
        self._historial: deque = deque(maxlen=500)
        self._secuencia = 0
        self._hay_nuevos: asyncio.Event | None = None

    def suscribir(self) -> asyncio.Queue:
        cola: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._colas.add(cola)
        return cola

    def cancelar(self, cola: asyncio.Queue) -> None:
        self._colas.discard(cola)

    def publicar(self, tipo: str, datos: Any) -> None:
        self._secuencia += 1
        evento = {"id": self._secuencia, "tipo": tipo, "momento": ahora_iso(), "datos": datos}
        self._historial.append(evento)
        for cola in list(self._colas):
            try:
                cola.put_nowait(evento)
            except asyncio.QueueFull:
                pass
        if self._hay_nuevos is not None:
            self._hay_nuevos.set()

    @property
    def cursor(self) -> int:
        return self._secuencia

    def desde(self, cursor: int, limite: int = 200) -> list[dict]:
        return [ev for ev in self._historial if ev["id"] > cursor][:limite]

    async def esperar(self, cursor: int, segundos: float) -> list[dict]:
        """Devuelve los eventos posteriores a `cursor`; si no hay, espera hasta `segundos` a que llegue alguno."""
        nuevos = self.desde(cursor)
        if nuevos or segundos <= 0:
            return nuevos
        if self._hay_nuevos is None:
            self._hay_nuevos = asyncio.Event()
        self._hay_nuevos.clear()
        try:
            await asyncio.wait_for(self._hay_nuevos.wait(), timeout=segundos)
        except TimeoutError:
            pass
        return self.desde(cursor)


class Vigia:
    def __init__(self, belo, bus: Bus, intervalo_s: float) -> None:
        from .belo import normalizar_movimiento, normalizar_saldos

        self.belo = belo
        self.bus = bus
        self.intervalo_s = intervalo_s
        self._normalizar_movimiento = normalizar_movimiento
        self._normalizar_saldos = normalizar_saldos
        self._vistos: set[str] | None = None
        self._saldos: list | None = None
        self._tarea: asyncio.Task | None = None

    async def ciclo(self) -> None:
        movimientos, saldos = await self.belo.llamar_varias(
            [("belo_list_transactions", {"limit": 15}), ("belo_get_balances", {})]
        )
        datos = movimientos.get("data", [])
        ids = {m["id"] for m in datos}
        if self._vistos is None:
            self._vistos = ids
        else:
            for m in reversed(datos):
                if m["id"] not in self._vistos:
                    self._vistos.add(m["id"])
                    self.bus.publicar("movimiento", self._normalizar_movimiento(m))
        normalizados = self._normalizar_saldos(saldos)
        if self._saldos is not None and normalizados != self._saldos:
            self.bus.publicar("saldos", normalizados)
        self._saldos = normalizados

    async def _bucle(self) -> None:
        from .oauth import NoConectado

        while True:
            try:
                if self.belo.conectado():
                    await self.ciclo()
            except NoConectado:
                pass
            except Exception as e:  # noqa: BLE001 — el vigía no debe caerse
                log.warning("El vigía no pudo consultar Belo: %s", e)
            await asyncio.sleep(self.intervalo_s)

    def iniciar(self) -> None:
        self._tarea = asyncio.create_task(self._bucle())

    def detener(self) -> None:
        if self._tarea:
            self._tarea.cancel()
