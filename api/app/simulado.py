"""Belo simulado: mismas herramientas, mismos nombres y misma forma de respuesta que el MCP real.

Sirve para desarrollar sin tocar dinero y como respaldo de la demo. Los precios se mueven un poco
en cada cotización para que la plataforma se sienta viva. Las cifras son inventadas.
"""

import random
import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_DOWN, Decimal
from typing import Any

from .belo import ErrorBelo, dec

# Moneda local por 1 dólar digital (aproximados, solo para simular).
PRECIOS_BASE = {
    "COLt": Decimal("3950"),
    "ARGt": Decimal("1450"),
    "MEXt": Decimal("19.92"),
    "BRAt": Decimal("5.45"),
    "CHLt": Decimal("940"),
    "PERt": Decimal("3.75"),
    "BOLt": Decimal("6.96"),
    "USDT": Decimal("1"),
    "USDC": Decimal("1"),
}
ESTABLES = {"USDT", "USDC"}
RENDIMIENTOS = {"COLt": "0.14", "USDT": "0.10", "USDC": "0.08", "ARGt": "0.25", "BRAt": "0.12", "MEXt": "0.09"}
NOMBRES = {
    "USDT": "Tether",
    "USDC": "USD Coin",
    "COLt": "Peso colombiano",
    "ARGt": "Peso argentino",
    "MEXt": "Peso mexicano",
    "BRAt": "Real brasileño",
}
VIGENCIA_COTIZACION_S = 30
VIGENCIA_APROBACION = timedelta(minutes=15)


def _iso(dt: datetime | None = None) -> str:
    return (dt or datetime.now(UTC)).isoformat().replace("+00:00", "Z")


def _texto(valor: Decimal, decimales: int = 6) -> str:
    return str(valor.quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_DOWN))


class BeloSimulado:
    def __init__(self, url_publica: str, demora_s: float = 2.0, semilla: int | None = None) -> None:
        self.url_publica = url_publica.rstrip("/")
        self.demora_s = demora_s
        self.azar = random.Random(semilla)
        self.precios = dict(PRECIOS_BASE)
        self.saldos: dict[str, Decimal] = {
            "USDT": Decimal("1450"),
            "USDC": Decimal("200"),
            "COLt": Decimal("380000"),
            "ARGt": Decimal("0"),
        }
        self.ganado: dict[str, Decimal] = {"USDT": Decimal("0.42"), "COLt": Decimal("1830")}
        self.cotizaciones: dict[str, dict] = {}
        self.transacciones: list[dict] = []
        self.contactos = [
            {
                "id": "64f0c0ffee0000000000a001",
                "name": "Ana Restrepo",
                "nickname": "Ana (socia)",
                "belotag": "ana.demo",
                "isFavorite": True,
                "tier": "favorite",
                "lastTransferAt": _iso(datetime.now(UTC) - timedelta(days=3)),
                "accounts": [
                    {
                        "currency": None,
                        "ownerName": "Ana Restrepo",
                        "addresses": [
                            {"addressType": "BELOTAG", "address": "ana.demo", "network": None, "country": None, "fields": []}
                        ],
                    }
                ],
            },
            {
                "id": "64f0c0ffee0000000000a002",
                "name": "Arriendo Laureles",
                "nickname": "Arriendo",
                "belotag": "arriendo.demo",
                "isFavorite": False,
                "tier": "recent",
                "lastTransferAt": _iso(datetime.now(UTC) - timedelta(days=28)),
                "accounts": [
                    {
                        "currency": "COLt",
                        "ownerName": "Inmobiliaria Laureles",
                        "addresses": [
                            {"addressType": "BELOTAG", "address": "arriendo.demo", "network": None, "country": None, "fields": []}
                        ],
                    }
                ],
            },
        ]
        self._historial_inicial()

    # ---------- utilidades ----------

    def conectado(self) -> bool:
        return True

    def _historial_inicial(self) -> None:
        hace = lambda dias: datetime.now(UTC) - timedelta(days=dias)  # noqa: E731
        self._registrar("deposit", "USDT", Decimal("300"), "success", {"name": "Cliente Miami LLC", "belotag": None}, hace(12))
        self._registrar("swap", "COLt", Decimal("400000"), "success", None, hace(11))
        self._registrar("transfer", "COLt", Decimal("1200000"), "success", {"name": "Inmobiliaria Laureles", "belotag": "arriendo.demo"}, hace(10))

    def _registrar(self, tipo, moneda, monto, estado, contraparte, cuando=None, extra=None) -> dict:
        tx = {
            "id": str(uuid.uuid4()),
            "type": tipo,
            "status": estado,
            "amount": _texto(monto),
            "currency": moneda,
            "metadata": {},
            "receipt": {
                "counterparty": (
                    {"name": None, "bank": None, "belotag": None, "account": None, "accountType": None} | contraparte
                    if contraparte
                    else None
                ),
                "debits": [],
                "netAmount": _texto(monto),
                "netCurrency": moneda,
                "fee": "0",
                "feeCurrency": moneda,
                "taxes": None,
                "taxCurrency": None,
                "conversion": None,
                "network": None,
                "transactionHash": None,
                "explorerUrl": None,
                "bankReference": None,
            },
            "approval": None,
            "createdAt": _iso(cuando),
            "updatedAt": _iso(cuando),
        }
        if extra:
            tx.update(extra)
        self.transacciones.insert(0, tx)
        return tx

    def _precio(self, base: str, cotiza: str) -> Decimal:
        """Moneda `cotiza` por 1 `base`, con un pequeño movimiento aleatorio."""
        for m in (base, cotiza):
            if m not in self.precios:
                raise ErrorBelo("unsupported_currency", "Unsupported currency", None)
        for m in self.precios:
            if m not in ESTABLES:
                self.precios[m] *= Decimal(str(1 + self.azar.uniform(-0.0025, 0.0025)))
        return self.precios[cotiza] / self.precios[base]

    def _exigir_saldo(self, moneda: str, monto: Decimal) -> None:
        if self.saldos.get(moneda, Decimal(0)) < monto:
            raise ErrorBelo("insufficient_funds", "Insufficient balance for this operation", "Deposit funds first")

    def _avanzar(self) -> None:
        """Liquida las operaciones aprobadas cuyo tiempo ya pasó y vence las aprobaciones viejas."""
        ahora = time.time()
        for tx in self.transacciones:
            sim = tx.get("_sim")
            if not sim:
                continue
            if tx["status"] == "awaiting_approval" and ahora > sim["aprobacion_vence"]:
                tx["status"] = "failed"
                tx["approval"] = {"status": "expired", "expiresAt": tx["approval"]["expiresAt"]}
            elif tx["status"] == "pending" and ahora >= sim["liquida_en"]:
                try:
                    for d in sim["debitos"]:
                        self._exigir_saldo(d["currency"], dec(d["amount"]))
                    for d in sim["debitos"]:
                        self.saldos[d["currency"]] -= dec(d["amount"])
                    for c in sim["creditos"]:
                        self.saldos[c["currency"]] = self.saldos.get(c["currency"], Decimal(0)) + dec(c["amount"])
                    tx["status"] = "success"
                except ErrorBelo:
                    tx["status"] = "failed"
                    tx["metadata"] = {"failureReason": "insufficient_funds"}
                tx["updatedAt"] = _iso()

    def _publica(self, tx: dict) -> dict:
        return {k: v for k, v in tx.items() if not k.startswith("_")}

    # ---------- interfaz igual al cliente real ----------

    async def llamar(self, herramienta: str, argumentos: dict | None = None) -> Any:
        self._avanzar()
        metodo = getattr(self, "_t_" + herramienta.removeprefix("belo_"), None)
        if metodo is None:
            raise ErrorBelo("unknown_tool", f"Tool {herramienta} not available in simulation")
        return metodo(**(argumentos or {}))

    async def llamar_varias(self, llamadas: list[tuple[str, dict]]) -> list[Any]:
        return [await self.llamar(n, a) for n, a in llamadas]

    async def herramientas(self) -> list[dict]:
        return [{"nombre": "belo_" + n.removeprefix("_t_"), "descripcion": "(simulada)"} for n in dir(self) if n.startswith("_t_")]

    # ---------- lectura ----------

    def _t_get_balances(self) -> dict:
        datos = []
        for moneda, disponible in self.saldos.items():
            datos.append(
                {
                    "currencyCode": moneda,
                    "name": NOMBRES.get(moneda, moneda),
                    "type": "crypto" if moneda in ESTABLES else "local",
                    "decimals": 6 if moneda in ESTABLES else 2,
                    "available": _texto(disponible),
                    "earned": {"total": _texto(self.ganado.get(moneda, Decimal(0))), "today": "0.000000", "month": "0.000000"},
                    "yield": {"rate": f"{Decimal(RENDIMIENTOS.get(moneda, '0')) * 100:.2f}%"},  # como Belo: «3.32%»
                }
            )
        return {"data": datos}

    def _t_list_transactions(self, currency=None, type=None, page=1, limit=20, **_) -> dict:  # noqa: A002
        filtradas = [t for t in self.transacciones if (not currency or t["currency"] == currency) and (not type or t["type"] == type)]
        inicio = (int(page) - 1) * int(limit)
        pagina = filtradas[inicio : inicio + int(limit)]
        siguiente = int(page) + 1 if inicio + int(limit) < len(filtradas) else None
        return {
            "data": [self._publica(t) for t in pagina],
            "pagination": {"total": len(filtradas), "limit": int(limit), "currentPage": int(page), "nextPage": siguiente, "prevPage": int(page) - 1 or None},
        }

    def _t_get_transaction(self, transactionId: str) -> dict:  # noqa: N803
        for t in self.transacciones:
            if t["id"] == transactionId:
                return self._publica(t)
        raise ErrorBelo("not_found", "Transaction not found")

    def _t_get_transfer_networks(self, currency: str) -> dict:
        redes = [{"addressType": "BELOTAG", "minAmount": "0", "maxAmount": "100000000", "fee": "0", "available": True}]
        if currency in ESTABLES:
            redes += [
                {"addressType": "TRON", "minAmount": "5", "maxAmount": "50000", "fee": "1", "available": True},
                {"addressType": "POLYGON", "minAmount": "1", "maxAmount": "50000", "fee": "0.1", "available": True},
                {"addressType": "BASE", "minAmount": "1", "maxAmount": "50000", "fee": "0.05", "available": True},
            ]
        return {"currency": currency, "networks": redes}

    def _t_list_contacts(self, search=None, addressType=None) -> dict:  # noqa: N803
        datos = self.contactos
        if search:
            datos = [c for c in datos if search.lower() in f"{c['name']} {c['nickname']} {c['belotag']}".lower()]
        return {"data": datos}

    def _t_list_vaults(self, currencyCode=None) -> dict:  # noqa: N803
        return {"data": [{"id": 1, "details": {"name": "Viaje a Brasil", "goal": "800"}, "balance": "120.000000", "currency": "USDT", "rate": "0.10", "isYieldActive": True}]}

    # ---------- cotizaciones ----------

    def _t_preview_swap(self, pairCode: str, quoteAmount: str, quoteCurrency: str, type: str) -> dict:  # noqa: N803, A002
        base, cotiza = pairCode.split("/")
        precio = self._precio(base, cotiza)
        monto = dec(quoteAmount)
        if quoteCurrency == cotiza:
            monto_cotiza, monto_base = monto, monto / precio
        elif quoteCurrency == base:
            monto_base, monto_cotiza = monto, monto * precio
        else:
            raise ErrorBelo("unsupported_currency", "quoteCurrency must be one side of the pair")
        if type == "BUY":
            sale, entra = (cotiza, monto_cotiza), (base, monto_base)
        else:
            sale, entra = (base, monto_base), (cotiza, monto_cotiza)
        self._exigir_saldo(*sale)
        cid = str(uuid.uuid4())
        vence = datetime.now(UTC) + timedelta(seconds=VIGENCIA_COTIZACION_S)
        self.cotizaciones[cid] = {
            "tipo": "swap",
            "vence": vence,
            "debitos": [{"currency": sale[0], "amount": _texto(sale[1])}],
            "creditos": [{"currency": entra[0], "amount": _texto(entra[1])}],
            "pairCode": pairCode,
            "type": type,
            "price": str(precio.quantize(Decimal("1e-18"))),
        }
        return {
            "id": cid,
            "status": "pending",
            "pairCode": pairCode,
            "type": type,
            "price": str(precio.quantize(Decimal("1e-18"))),
            "baseAmount": _texto(monto_base),
            "quoteAmount": _texto(monto_cotiza),
            "expiresAt": _iso(vence),
        }

    def _t_preview_transfer(self, address: str, addressType: str, currency: str, quoteAmount: str, quoteCurrency=None) -> dict:  # noqa: N803
        redes = {r["addressType"]: r for r in self._t_get_transfer_networks(currency)["networks"]}
        red = redes.get(addressType)
        if red is None:
            raise ErrorBelo("unsupported_network", f"Network {addressType} not available for {currency}")
        monto = dec(quoteAmount)
        if monto < dec(red["minAmount"]):
            raise ErrorBelo("amount_too_low", f"Minimum for {addressType} is {red['minAmount']}")
        total = monto + dec(red["fee"])
        self._exigir_saldo(currency, total)
        cid = str(uuid.uuid4())
        vence = datetime.now(UTC) + timedelta(seconds=VIGENCIA_COTIZACION_S)
        debitos = [{"currency": currency, "amount": _texto(total)}]
        self.cotizaciones[cid] = {"tipo": "transfer", "vence": vence, "debitos": debitos, "creditos": [], "destino": address, "red": addressType, "monto": monto, "fee": red["fee"], "moneda": currency}
        return {
            "id": cid,
            "status": "pending",
            "address": address,
            "addressType": addressType,
            "currency": currency,
            "amount": _texto(monto),
            "fee": red["fee"],
            "exchangeRate": None,
            "expiresAt": _iso(vence),
            "debits": debitos,
        }

    # ---------- confirmación (queda esperando la aprobación de la persona en "Belo") ----------

    def _confirmar(self, transactionId: str, tipo: str) -> dict:  # noqa: N803
        existente = next((t for t in self.transacciones if t["id"] == transactionId), None)
        if existente:  # idempotente como el real: devuelve la respuesta original
            return {"id": existente["id"], "status": "awaiting_approval", "approvalExpiresAt": existente["approval"]["expiresAt"]}
        cot = self.cotizaciones.get(transactionId)
        if not cot or cot["tipo"] != tipo:
            raise ErrorBelo("not_found", "Quote not found")
        if datetime.now(UTC) > cot["vence"]:
            raise ErrorBelo("quote_expired", "Quote expired")
        vence = datetime.now(UTC) + VIGENCIA_APROBACION
        if tipo == "swap":
            moneda, monto = cot["creditos"][0]["currency"], dec(cot["creditos"][0]["amount"])
            contraparte = None
            conversion = {"pairCode": cot["pairCode"], "type": cot["type"], "price": cot["price"], "baseAmount": None, "quoteAmount": None}
        else:
            moneda, monto = cot["moneda"], cot["monto"]
            contraparte = {"name": cot["destino"], "belotag": cot["destino"] if cot["red"] == "BELOTAG" else None}
            conversion = None
        tx = self._registrar(
            "swap" if tipo == "swap" else "transfer",
            moneda,
            monto,
            "awaiting_approval",
            contraparte,
            extra={
                "approval": {"status": "pending", "expiresAt": _iso(vence)},
                "_sim": {"aprobacion_vence": time.time() + VIGENCIA_APROBACION.total_seconds(), "debitos": cot["debitos"], "creditos": cot["creditos"], "liquida_en": None},
            },
        )
        tx["id"] = transactionId
        tx["receipt"]["debits"] = cot["debitos"]
        tx["receipt"]["conversion"] = conversion
        if tipo == "transfer":
            tx["receipt"]["fee"] = cot["fee"]
        return {
            "id": transactionId,
            "status": "awaiting_approval",
            "approvalExpiresAt": _iso(vence),
            "approvalUrl": f"{self.url_publica}/simulado/aprobar/{transactionId}",
        }

    def _t_confirm_swap(self, transactionId: str, waitForApproval: bool = False) -> dict:  # noqa: N803
        return self._confirmar(transactionId, "swap")

    def _t_confirm_transfer(self, transactionId: str, waitForApproval: bool = False) -> dict:  # noqa: N803
        return self._confirmar(transactionId, "transfer")

    # ---------- solo del simulador ----------

    def resolver_aprobacion(self, transaction_id: str, aprobar: bool) -> dict:
        self._avanzar()
        tx = next((t for t in self.transacciones if t["id"] == transaction_id), None)
        if tx is None or tx["status"] != "awaiting_approval":
            raise ErrorBelo("not_found", "No hay una aprobación pendiente con ese id")
        if aprobar:
            tx["status"] = "pending"
            tx["approval"]["status"] = "approved"
            tx["_sim"]["liquida_en"] = time.time() + self.demora_s
        else:
            tx["status"] = "failed"
            tx["approval"]["status"] = "rejected"
        tx["updatedAt"] = _iso()
        self._avanzar()
        return self._publica(tx)

    def depositar(self, moneda: str, monto: str, de: str) -> dict:
        cantidad = dec(monto)
        self.saldos[moneda] = self.saldos.get(moneda, Decimal(0)) + cantidad
        return self._publica(self._registrar("deposit", moneda, cantidad, "success", {"name": de}))
