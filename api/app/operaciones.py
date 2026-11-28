"""Ciclo de vida de una operación: nada se confirma en Belo sin el OK explícito de la persona.

    propuesta ─▶ bloqueada                    (el pacto la frena)
       │
       ▼
    esperando_tu_ok ─▶ rechazada              (la persona dice que no)
       │  POST /operaciones/{id}/aprobar
       ▼
    esperando_belo ─▶ vencida | rechazada_en_belo
       │  la persona firma en Belo (notificación en la app o enlace con código)
       ▼
    en_proceso ─▶ completada | fallida
"""

import asyncio
import json
import logging
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from .belo import ClienteBelo, buscar_enlace, dec
from .eventos import Bus
from .formato import ahora_iso, fmt, leer_iso
from .pacto import Pacto

log = logging.getLogger("pulso.operaciones")

FINALES = {"bloqueada", "rechazada", "vencida", "rechazada_en_belo", "completada", "fallida"}
VIGENCIA_COTIZACION_POR_DEFECTO = timedelta(seconds=25)
MARGEN_COTIZACION = timedelta(seconds=3)
VIGILANCIA_MAXIMA_S = 17 * 60


class Conflicto(Exception):
    pass


class NoEncontrada(Exception):
    pass


class Almacen:
    def __init__(self, ruta: Path) -> None:
        self.db = sqlite3.connect(ruta, check_same_thread=False)
        self.db.execute("create table if not exists operaciones (id text primary key, creada text, datos text)")
        self.db.commit()

    def guardar(self, op: dict) -> None:
        self.db.execute(
            "insert or replace into operaciones (id, creada, datos) values (?, ?, ?)",
            (op["id"], op["creada"], json.dumps(op, ensure_ascii=False, default=str)),
        )
        self.db.commit()

    def obtener(self, op_id: str) -> dict:
        fila = self.db.execute("select datos from operaciones where id = ?", (op_id,)).fetchone()
        if not fila:
            raise NoEncontrada(op_id)
        return json.loads(fila[0])

    def listar(self, limite: int = 50) -> list[dict]:
        filas = self.db.execute("select datos from operaciones order by creada desc limit ?", (limite,)).fetchall()
        return [json.loads(f[0]) for f in filas]


# ---------- cotizar y explicar ----------


def _herramientas(tipo: str) -> tuple[str, str]:
    return ("belo_preview_swap", "belo_confirm_swap") if tipo == "conversion" else ("belo_preview_transfer", "belo_confirm_transfer")


def _argumentos_cotizacion(sol: dict) -> dict:
    if sol["tipo"] == "conversion":
        return {"pairCode": sol["par"], "type": sol["lado"], "quoteCurrency": sol["moneda_monto"], "quoteAmount": sol["monto"]}
    args = {"address": sol["destino"], "addressType": sol["tipo_destino"], "currency": sol["moneda"], "quoteAmount": sol["monto"]}
    if sol.get("moneda_monto"):
        args["quoteCurrency"] = sol["moneda_monto"]
    return args


def _normalizar_cotizacion(sol: dict, previa: dict) -> dict:
    if sol["tipo"] == "conversion":
        base, cotiza = sol["par"].split("/")
        # Supuesto a confirmar con la primera cotización real: baseAmount va en la moneda base del par
        # y quoteAmount en la otra. Así se observó en un BUY real (USDC/MEXt).
        lado_base = {"moneda": base, "monto": previa.get("baseAmount")}
        lado_cotiza = {"moneda": cotiza, "monto": previa.get("quoteAmount")}
        sale, entra = (lado_cotiza, lado_base) if sol["lado"] == "BUY" else (lado_base, lado_cotiza)
        return {
            "id_belo": previa["id"],
            "sale": [sale],
            "entra": entra,
            "precio": previa.get("price"),
            "precio_texto": f"1 {base} = {fmt(dec(previa.get('price')))} {cotiza}" if previa.get("price") else None,
            "comision": None,
            "vence": previa.get("expiresAt"),
            "obtenida": ahora_iso(),
        }
    debitos = previa.get("debits") or [{"currency": previa.get("currency"), "amount": previa.get("amount")}]
    return {
        "id_belo": previa["id"],
        "sale": [{"moneda": d["currency"], "monto": d["amount"]} for d in debitos],
        "entra": {"moneda": previa.get("currency"), "monto": previa.get("amount"), "destino": previa.get("address"), "via": previa.get("addressType")},
        "precio": (previa.get("exchangeRate") or {}).get("rate"),
        "precio_texto": None,
        "comision": previa.get("fee"),
        "vence": previa.get("expiresAt"),
        "obtenida": ahora_iso(),
    }


def _total_sale(cot: dict) -> Decimal:
    return sum((dec(s["monto"]) for s in cot["sale"]), Decimal(0))


def explicar(op: dict) -> str:
    """Explicación en lenguaje simple, sin IA: qué, cuánto, a qué precio, por qué y qué reglas aplicaron."""
    sol, cot = op["solicitud"], op["cotizacion"]
    sale = " + ".join(f"{fmt(dec(s['monto']))} {s['moneda']}" for s in cot["sale"])
    if op["tipo"] == "conversion":
        texto = f"Convertir {sale} en {fmt(dec(cot['entra']['monto']))} {cot['entra']['moneda']}"
        if cot.get("precio_texto"):
            texto += f" ({cot['precio_texto']})"
    else:
        via = "por belotag, sin comisión" if sol["tipo_destino"] == "BELOTAG" else f"por {sol['tipo_destino']}"
        texto = f"Enviar {fmt(dec(cot['entra']['monto']))} {cot['entra']['moneda']} a {sol['destino']} {via}. Sale de tu saldo: {sale}"
        if cot.get("comision") and dec(cot["comision"]) > 0:
            texto += f" (comisión {fmt(dec(cot['comision']))} {cot['entra']['moneda']})"
    texto += "."
    if sol.get("motivo"):
        texto += f" Motivo: {sol['motivo']}."
    frenos = [r["detalle"] for r in op["reglas"] if not r["ok"]]
    if frenos:
        texto += " No se puede hacer: " + " ".join(frenos)
    else:
        texto += " Cumple tu pacto."
    return texto


# ---------- flujo ----------


class Flujo:
    def __init__(self, belo: ClienteBelo, almacen: Almacen, pacto: Pacto, bus: Bus, max_desvio: Decimal, pausa_vigilancia_s: float = 3) -> None:
        self.belo = belo
        self.almacen = almacen
        self.pacto = pacto
        self.bus = bus
        self.max_desvio = max_desvio
        self.pausa_vigilancia_s = pausa_vigilancia_s
        self._tareas: dict[str, asyncio.Task] = {}
        # Ganchos: se llaman con la operación cada vez que cambia (auditoría, obligaciones pagadas, aportes…).
        self.oyentes: list = []
        # Se llama con (par, precio) cada vez que Belo cotiza una conversión (alimenta las tasas de cambio).
        self.al_cotizar = None

    def _anotar(self, op: dict, nota: str) -> None:
        op["historial"].append({"momento": ahora_iso(), "estado": op["estado"], "nota": nota})
        op["actualizada"] = ahora_iso()

    def _guardar(self, op: dict) -> dict:
        self.almacen.guardar(op)
        self.bus.publicar("operacion", op)
        for oyente in self.oyentes:
            try:
                oyente(op)
            except Exception as e:  # noqa: BLE001 — un gancho roto no debe frenar la operación
                log.warning("Un oyente de operaciones falló: %s", e)
        return op

    async def _cotizar(self, op: dict) -> None:
        previa_tool, _ = _herramientas(op["tipo"])
        previa = await self.belo.llamar(previa_tool, _argumentos_cotizacion(op["solicitud"]))
        op["cotizacion"] = _normalizar_cotizacion(op["solicitud"], previa)
        if op["tipo"] == "conversion" and previa.get("price") and self.al_cotizar:
            self.al_cotizar(op["solicitud"]["par"], previa["price"])
        op["reglas"] = self.pacto.evaluar(op)
        op["explicacion"] = explicar(op)

    def _cotizacion_vencida(self, op: dict) -> bool:
        cot = op["cotizacion"]
        vence = leer_iso(cot.get("vence")) or (leer_iso(cot["obtenida"]) + VIGENCIA_COTIZACION_POR_DEFECTO)
        return datetime.now(UTC) >= vence - MARGEN_COTIZACION

    async def crear(self, solicitud: dict) -> dict:
        op = {
            "id": uuid.uuid4().hex[:12],
            "tipo": solicitud["tipo"],
            "estado": "propuesta",
            "solicitud": solicitud,
            "agente": solicitud.get("agente"),
            "referencia": solicitud.get("referencia"),
            "creada": ahora_iso(),
            "historial": [],
            "belo": None,
        }
        await self._cotizar(op)  # si Belo la rechaza (p. ej. sin saldo) el error sube sin guardar nada
        if any(not r["ok"] for r in op["reglas"]):
            op["estado"] = "bloqueada"
            self._anotar(op, "El pacto la frenó.")
        else:
            op["estado"] = "esperando_tu_ok"
            self._anotar(op, "Cotizada. Espera tu OK.")
        return self._guardar(op)

    async def aprobar(self, op_id: str, por: str = "persona") -> dict:
        op = self.almacen.obtener(op_id)
        if op["estado"] != "esperando_tu_ok":
            raise Conflicto(f"La operación está en «{op['estado']}» y no se puede aprobar.")
        if self._cotizacion_vencida(op):
            anterior = op["cotizacion"]
            await self._cotizar(op)
            if any(not r["ok"] for r in op["reglas"]):
                op["estado"] = "bloqueada"
                self._anotar(op, "Con el precio nuevo, el pacto la frena.")
                return self._guardar(op)
            previo, nuevo = _total_sale(anterior), _total_sale(op["cotizacion"])
            desvio = abs(nuevo - previo) / previo if previo else Decimal(0)
            if desvio > self.max_desvio:
                self._anotar(op, f"El precio cambió {fmt(desvio * 100)} %. Revisa el monto nuevo y aprueba otra vez.")
                return self._guardar(op)
        _, confirmar = _herramientas(op["tipo"])
        respuesta = await self.belo.llamar(confirmar, {"transactionId": op["cotizacion"]["id_belo"], "waitForApproval": False})
        op["belo"] = {
            "transaction_id": respuesta.get("id") or op["cotizacion"]["id_belo"],
            "estado_belo": respuesta.get("status"),
            "aprobacion_vence": respuesta.get("approvalExpiresAt"),
            "enlace_aprobacion": buscar_enlace(respuesta),
        }
        op["estado"] = "esperando_belo"
        op["aprobada_por"] = por
        self._anotar(
            op,
            "Aprobaste en Pulso. Falta tu firma en Belo (notificación en la app o enlace con código)."
            if por == "persona"
            else "El agente la aprobó dentro de su autonomía. Falta tu firma en Belo.",
        )
        self._guardar(op)
        self.vigilar(op["id"])
        return op

    async def rechazar(self, op_id: str) -> dict:
        op = self.almacen.obtener(op_id)
        if op["estado"] != "esperando_tu_ok":
            raise Conflicto(f"La operación está en «{op['estado']}» y no se puede rechazar.")
        op["estado"] = "rechazada"
        self._anotar(op, "La rechazaste. No se movió nada.")
        return self._guardar(op)

    async def sincronizar(self, op_id: str) -> dict:
        op = self.almacen.obtener(op_id)
        if op["estado"] not in {"esperando_belo", "en_proceso"}:
            return op
        tx = await self.belo.llamar("belo_get_transaction", {"transactionId": op["belo"]["transaction_id"]})
        aprobacion = (tx.get("approval") or {}).get("status")
        estado_belo = tx.get("status")
        if aprobacion == "expired":
            nuevo = "vencida"
        elif aprobacion in {"rejected", "denied", "declined"}:
            nuevo = "rechazada_en_belo"
        else:
            nuevo = {"awaiting_approval": "esperando_belo", "pending": "en_proceso", "success": "completada", "failed": "fallida"}.get(
                estado_belo, op["estado"]
            )
        if nuevo != op["estado"] or estado_belo != op["belo"]["estado_belo"]:
            op["belo"]["estado_belo"] = estado_belo
            op["belo"]["recibo"] = tx.get("receipt")
            op["estado"] = nuevo
            notas = {
                "en_proceso": "Firmaste en Belo. Belo la está procesando.",
                "completada": "Listo: Belo completó la operación.",
                "fallida": "Belo no pudo completarla. " + str((tx.get("metadata") or {}).get("failureReason") or ""),
                "vencida": "Pasaron 15 minutos sin tu firma en Belo. No se movió nada.",
                "rechazada_en_belo": "La rechazaste en Belo. No se movió nada.",
            }
            self._anotar(op, notas.get(nuevo, f"Belo informa: {estado_belo}"))
            self._guardar(op)
        return op

    def vigilar(self, op_id: str) -> None:
        if op_id in self._tareas and not self._tareas[op_id].done():
            return

        async def bucle():
            inicio = asyncio.get_running_loop().time()
            while asyncio.get_running_loop().time() - inicio < VIGILANCIA_MAXIMA_S:
                await asyncio.sleep(self.pausa_vigilancia_s)
                try:
                    op = await self.sincronizar(op_id)
                except Exception as e:  # noqa: BLE001 — se reintenta en la próxima vuelta
                    log.warning("No se pudo sincronizar %s: %s", op_id, e)
                    continue
                if op["estado"] in FINALES:
                    return

        self._tareas[op_id] = asyncio.create_task(bucle())

    def detener(self) -> None:
        for t in self._tareas.values():
            t.cancel()
