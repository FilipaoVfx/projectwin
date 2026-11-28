"""Eventos en vivo para la interfaz (Server-Sent Events) y el vigía que detecta movimientos nuevos.

Belo no tiene webhooks en el MCP: el vigía consulta movimientos y saldos cada cierto tiempo y
avisa cuando aparece algo nuevo (por ejemplo, entró un cobro). Eso alimenta el feed vivo.
"""

import asyncio
import logging
from typing import Any

from .formato import ahora_iso

log = logging.getLogger("pulso.eventos")


class Bus:
    def __init__(self) -> None:
        self._colas: set[asyncio.Queue] = set()

    def suscribir(self) -> asyncio.Queue:
        cola: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._colas.add(cola)
        return cola

    def cancelar(self, cola: asyncio.Queue) -> None:
        self._colas.discard(cola)

    def publicar(self, tipo: str, datos: Any) -> None:
        evento = {"tipo": tipo, "momento": ahora_iso(), "datos": datos}
        for cola in list(self._colas):
            try:
                cola.put_nowait(evento)
            except asyncio.QueueFull:
                pass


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
