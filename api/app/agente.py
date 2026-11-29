"""Agente económico: observa, recomienda, propone y explica. Nunca mueve plata por su cuenta.

Cómo decide (en este orden, y siempre igual ante los mismos datos):
1. Lee la foto (saldos de Belo), lo comprometido, la proyección a 30 días y los movimientos.
2. Aplica reglas deterministas (R1…R7) que producen **hallazgos** y **recomendaciones**.
3. Según su **nivel de autonomía** (`sugerir`, `proponer`, `autonomo`) convierte las
   recomendaciones accionables en operaciones cotizadas que pasan por el pacto.
4. Cada paso deja una **decisión** explicable (`/agente/decisiones/{id}`) y una entrada de auditoría.

La IA (si está configurada) solo conversa (`/agente/conversar`) y redacta una narrativa opcional;
las reglas son las que deciden. Y en modo real, Belo siempre pide la firma de la persona.
"""

import json
import logging
import statistics
from datetime import date, timedelta
from decimal import ROUND_UP, Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .belo import ErrorBelo, dec, normalizar_movimiento
from .economia import MONTO, fecha, marcar_ocurrencia_pagada, progreso_meta
from .estado import auditar, e, hoy
from .formato import ahora_iso, fmt, txt
from .ia import ErrorIA, IANoDisponible, bloque_texto
from .tasas import ESTABLES
from . import rutas
from .config import ajustes

log = logging.getLogger("pulso.agente")

Nivel = Literal["sugerir", "proponer", "autonomo"]
CONFIG_INICIAL = {
    "activo": True,
    "nivel_autonomia": "proponer",
    # Hasta cuánto puede aprobar solo (en Pulso) cuando el nivel es `autonomo`. Belo igual pide la firma.
    "tope_autonomo": {"USDT": "5", "USDC": "5", "COLt": "20000"},
    "ultima_evaluacion": None,
}
NIVELES = {
    "sugerir": "Solo recomienda. No prepara operaciones.",
    "proponer": "Recomienda y deja operaciones cotizadas esperando tu OK.",
    "autonomo": "Además aprueba solo (en Pulso) lo que está dentro de su tope; Belo igual pide tu firma.",
}


# ---------- utilidades ----------


def solicitud_para_recibir(origen: str, destino: str, monto_destino: Decimal) -> dict | None:
    """Conversión que deja exactamente `monto_destino` de `destino` pagando con `origen`."""
    monto = txt(monto_destino.quantize(Decimal("0.01"), rounding=ROUND_UP), 2)
    if origen in ESTABLES and destino not in ESTABLES:
        return {"tipo": "conversion", "par": f"{origen}/{destino}", "lado": "SELL", "moneda_monto": destino, "monto": monto}
    if destino in ESTABLES and origen not in ESTABLES:
        return {"tipo": "conversion", "par": f"{destino}/{origen}", "lado": "BUY", "moneda_monto": destino, "monto": monto}
    return None


class Agente:
    def __init__(self, docs, gemelo, flujo, pacto, ia) -> None:
        self.docs = docs
        self.gemelo = gemelo
        self.flujo = flujo
        self.pacto = pacto
        self.ia = ia

    # ---------- configuración y permisos ----------

    def config(self) -> dict:
        guardada = self.docs.buscar("agente", "config") or {}
        return {**CONFIG_INICIAL, **guardada, "id": "config", "activo": not self.pacto.datos["pausado"]}

    def guardar_config(self, cambios: dict) -> dict:
        return self.docs.guardar("agente", {**self.config(), **cambios, "id": "config"})

    def permisos(self) -> dict:
        c = self.config()
        return {
            "activo": c["activo"],
            "nivel_autonomia": c["nivel_autonomia"],
            "que_significa": NIVELES[c["nivel_autonomia"]],
            "tope_autonomo": c["tope_autonomo"],
            **{k: v for k, v in self.pacto.datos.items() if k != "pausado"},
        }

    # ---------- recomendaciones y decisiones ----------

    def _decidir(self, tipo: str, resumen: str, razones: list[str], datos_usados: dict, reglas: list[dict] | None = None,
                 alternativas: list[str] | None = None, **ref) -> dict:
        decision = self.docs.crear("decisiones", {
            "tipo": tipo,
            "resumen": resumen,
            "razones": razones,
            "datos_usados": datos_usados,
            "reglas_aplicadas": reglas or [],
            "alternativas": alternativas or [],
            "nivel_autonomia": self.config()["nivel_autonomia"],
            **ref,
        })
        e.bus.publicar("decision", decision)
        return decision

    def _recomendar(self, clave: str, **datos) -> tuple[dict, bool]:
        """Crea la recomendación o actualiza la pendiente con la misma clave. Devuelve (rec, es_nueva)."""
        existente = next(iter(self.docs.listar("recomendaciones", lambda d: d.get("clave") == clave and d["estado"] in {"pendiente", "propuesta"})), None)
        if existente:
            existente.update({k: v for k, v in datos.items() if k not in {"estado"}})
            return self.docs.guardar("recomendaciones", existente), False
        rec = self.docs.crear("recomendaciones", {"clave": clave, "estado": "pendiente", "operacion_id": None, **datos})
        return rec, True

    # ---------- evaluación ----------

    async def evaluar(self, narrativa: bool = False) -> dict:
        cfg = self.config()
        foto = await self.gemelo.foto()
        base, h = foto["moneda_base"], hoy()
        saldos = {s["moneda"]: dec(s["disponible"]) for s in foto["saldos"]}
        rendimientos = {s["moneda"]: dec(s.get("rendimiento_anual") or 0) for s in foto["saldos"]}
        disp = await self.gemelo.disponibilidad(30, foto)
        proy = await self.gemelo.proyeccion(30, None, False, foto)
        hallazgos: list[dict] = []
        vistas: set[str] = set()
        nuevas: list[dict] = []

        def recomendar(clave, **datos):
            vistas.add(clave)
            rec, es_nueva = self._recomendar(clave, **datos)
            if es_nueva:
                d = self._decidir("recomendacion", rec["titulo"], rec["razones"], rec.get("datos_usados", {}),
                                  alternativas=rec.get("alternativas"), recomendacion_id=rec["id"])
                rec["decision_id"] = d["id"]
                self.docs.guardar("recomendaciones", rec)
                nuevas.append(rec)
            return rec

        # R1 y R2: el planificador de rutas (app/rutas.py). Un solo plan para los próximos días: sin contar dos veces un saldo,
        # cada faltante cubierto por la ruta de menor costo total, convertido justo a tiempo, y lo que no alcanza dicho con números.
        horizonte = ajustes().rutas_horizonte_dias
        obligaciones = []
        for f in (f for f in self.gemelo.flujos(h - timedelta(days=60), h + timedelta(days=horizonte), base) if f["tipo"] == "obligacion"):
            o = self.docs.buscar("obligaciones", f["referencia_id"])
            if o:
                obligaciones.append({"id": o["id"], "nombre": o["nombre"], "monto": -f["monto"], "moneda": f["moneda"], "fecha": f["fecha"],
                                     "prioridad": o.get("prioridad", "media"), "destino": o.get("destino"), "tipo_destino": o.get("tipo_destino")})
        plan = rutas.planear(saldos, rendimientos, obligaciones, lambda m, de, a: self.gemelo.a_base(m, de, a), base, h)
        for paso in plan["pasos"]:
            o = paso["obligacion"]
            dias = (o["fecha"] - h).days
            if dias > 7:
                continue
            cuando = "venció" if dias < 0 else ("vence hoy" if dias == 0 else f"vence en {dias} días")
            referencia = {"tipo": "obligacion", "id": o["id"], "fecha": o["fecha"].isoformat()}
            for n, t in enumerate(paso["tramos"], 1):
                varias = len(paso["tramos"]) > 1
                elegida = next(r for r in paso["evaluadas"] if r["origen"] == t["origen"])
                otras = [r for r in paso["evaluadas"] if r["origen"] != t["origen"]]
                porque = (f"{t['origen']} rinde {fmt(elegida['rendimiento_anual'] * 100)} % anual"
                          + (f", menos que {', '.join(f'{r['origen']} ({fmt(r['rendimiento_anual'] * 100)} %)' for r in otras)}: gastarlo primero conserva más rendimiento"
                             if otras and all(r['rendimiento_anual'] >= elegida['rendimiento_anual'] for r in otras) else "")
                          + f"; la conversión cuesta ≈ {fmt(elegida['diferencial'] * 100)} %.")
                recomendar(
                    f"convertir:{o['id']}:{o['fecha'].isoformat()}:{t['origen']}",
                    tipo="convertir_para_pagar",
                    agente="ruteador",
                    titulo=f"Ruta para «{o['nombre']}»: {t['origen']} → {o['moneda']}" + (f" (parte {n} de {len(paso['tramos'])})" if varias else ""),
                    detalle=(f"«{o['nombre']}» {cuando} ({fmt(dec(o['monto']))} {o['moneda']}). Ya tienes {fmt(paso['propio'])} {o['moneda']} apartados para esto; "
                             f"faltan {fmt(paso['falta'])}. Ruta elegida: {rutas.texto_ruta(t, base)}. "
                             f"Conviértelo el {paso['convertir_el'].isoformat()}, justo a tiempo: antes perderías rendimiento sin necesidad."),
                    urgencia="alta" if dias <= 2 else "media",
                    impacto={"monto": txt(t["recibe"], 2), "moneda": o["moneda"], "costo_estimado_base": txt(t["costo_diferencial_base"], 2)},
                    razones=[f"El pago {cuando} ({o['fecha'].isoformat()}).", porque,
                             f"El plan reserva cada saldo una sola vez: después de esto te quedan {fmt(plan['restante'].get(t['origen'], 0))} {t['origen']} libres."],
                    alternativas=rutas.alternativas(paso, base, h),
                    datos_usados={"obligacion_id": o["id"], "plan": {"origen": t["origen"], "paga": txt(t["paga"], 6), "recibe": txt(t["recibe"], 2),
                                                                     "convertir_el": paso["convertir_el"].isoformat(), "supuestos": plan["supuestos"]},
                                  "rutas_evaluadas": [{"origen": r["origen"], "costo_total_30d_base": txt(r["costo_total_base"], 2), "cubre_todo": r["cubre_todo"],
                                                       "rendimiento_anual": str(r["rendimiento_anual"]), "elegida": bool(r.get("elegida"))} for r in paso["evaluadas"]]},
                    accion={"tipo": "operacion", "convertir_el": paso["convertir_el"].isoformat(),
                            "solicitud": {**t["solicitud"], "motivo": f"Pagar «{o['nombre']}»", "agente": "ruteador", "referencia": referencia}},
                )
            if not paso["tramos"] and paso["falta"] <= 0 and o.get("destino") and dias <= 3:
                recomendar(
                    f"pagar:{o['id']}:{o['fecha'].isoformat()}",
                    tipo="pagar_obligacion",
                    agente="ruteador",
                    titulo=f"Pagar «{o['nombre']}»",
                    detalle=f"«{o['nombre']}» {cuando}. Está cubierto con tu saldo en {o['moneda']}: propongo enviar {fmt(dec(o['monto']))} {o['moneda']} a {o['destino']}.",
                    urgencia="alta" if dias <= 1 else "media",
                    impacto={"monto": txt(dec(o["monto"]), 2), "moneda": o["moneda"]},
                    razones=[f"El vencimiento es el {o['fecha'].isoformat()}.", f"El plan ya reservó {fmt(dec(o['monto']))} {o['moneda']} para este pago.",
                             f"El destino {o['destino']} está registrado en la obligación."],
                    alternativas=["Pagarlo tú desde la app de Belo y marcarlo como pagado."],
                    datos_usados={"obligacion_id": o["id"], "destino": o["destino"]},
                    accion={"tipo": "operacion", "solicitud": {"tipo": "transferencia", "destino": o["destino"], "tipo_destino": o.get("tipo_destino") or "BELOTAG",
                                                                "moneda": o["moneda"], "monto": txt(dec(o["monto"]), 2), "motivo": f"Pago de «{o['nombre']}»",
                                                                "agente": "ruteador", "referencia": referencia}},
                )
        if plan["sin_cubrir"]:
            cubiertas = [p["obligacion"]["nombre"] for p in plan["pasos"] if p["cubierta"]]
            criterio = ("Como no alcanza para todo, cubrí primero lo de prioridad alta" if plan["criterio"] == "prioridad" else "Cubrí primero lo que vence antes")
            for x in plan["sin_cubrir"]:
                en_base = "" if x["moneda"] == base else f" (≈ {fmt(x['falta_base'] or 0)} {base})"
                hallazgos.append({"tipo": "no_alcanza", "severidad": "alta",
                                  "mensaje": f"Para «{x['nombre']}» ({x['fecha'].isoformat()}) faltan {fmt(x['falta'])} {x['moneda']}{en_base} aun usando todo lo convertible. "
                                             f"{criterio}" + (f": {', '.join(cubiertas[:4])}." if cubiertas else ".")})
        if plan["volatiles_no_usadas"]:
            hallazgos.append({"tipo": "rutas_volatiles", "severidad": "baja",
                              "mensaje": f"No usé {', '.join(plan['volatiles_no_usadas'])} para pagar: su precio varía; si quieres usarlo, conviértelo tú antes."})
        self._ultimo_plan = plan

        # R3: liquidez proyectada.
        for a in proy["alertas"]:
            hallazgos.append({"tipo": f"liquidez_{a['tipo']}", "severidad": "alta" if a["tipo"] == "negativo" else "media", "mensaje": a["mensaje"]})
            recomendar(
                f"liquidez:{a['tipo']}",
                tipo="riesgo_liquidez",
                agente="guardian",
                titulo="Riesgo de quedarte corto" if a["tipo"] == "negativo" else "Tu colchón se va a tocar",
                detalle=a["mensaje"] + " Revisa en «escenarios» qué pasa si pospones un gasto o adelantas un cobro.",
                urgencia="alta" if a["tipo"] == "negativo" else "media",
                impacto={"monto": a["saldo"], "moneda": base},
                razones=["Proyección de 30 días con tus obligaciones e ingresos esperados."],
                datos_usados={"fecha": a["fecha"], "saldo_proyectado": a["saldo"]},
                accion={"tipo": "informativa"},
            )

        # R4: dólares libres que podrían rendir más en otro dólar digital (sin riesgo cambiario).
        # No propone cambiar de moneda local: para quien cobra en dólares y paga en pesos, la regla
        # es convertir justo a tiempo (R1), no perseguir el rendimiento de otra moneda.
        libre = dec(disp["libre"])
        estables = {m: t for m, t in rendimientos.items() if m in ESTABLES}
        if not proy["alertas"] and libre > 0 and len(estables) > 1:
            mejor = max(estables, key=estables.get)
            for moneda, tasa in estables.items():
                # Solo lo que el plan de pagos deja libre: lo comprometido para un pago no se mueve a rendir.
                libre_moneda = plan["restante"].get(moneda, Decimal(0))
                if moneda == mejor or estables[mejor] - tasa < Decimal("0.015") or libre_moneda <= 0:
                    continue
                libre_en_moneda = self.gemelo.a_base(libre, base, moneda) or Decimal(0)
                monto = min(libre_moneda, libre_en_moneda) * Decimal("0.5")
                if monto < 10:
                    continue
                ganancia = (self.gemelo.a_base(monto, moneda, base) or 0) * (estables[mejor] - tasa)
                recomendar(
                    f"rendir:{moneda}:{mejor}",
                    tipo="poner_a_rendir",
                    agente="ahorrador",
                    titulo=f"Pasar parte de tu {moneda} a {mejor}",
                    detalle=f"Tus {moneda} libres rinden {fmt(tasa * 100)} % anual y en {mejor} rinden {fmt(estables[mejor] * 100)} %. "
                            f"Mover {fmt(monto)} {moneda} sumaría unos {fmt(ganancia)} {base} al año, sin cambiar de dólar a otra moneda.",
                    urgencia="baja",
                    impacto={"monto": txt(ganancia, 2), "moneda": base, "anual": True},
                    razones=[f"Libre a 30 días: {fmt(libre)} {base}.", "Propongo solo la mitad de lo libre, para dejar margen.",
                             "Ambas son dólares digitales: no hay riesgo cambiario, solo cambia la tasa."],
                    alternativas=["Dejarlo como está.", "Mover un monto menor."],
                    datos_usados={"tasa_origen": str(tasa), "tasa_destino": str(estables[mejor])},
                    accion={"tipo": "operacion", "solicitud": {"tipo": "conversion", "par": f"{moneda}/{mejor}", "lado": "SELL", "moneda_monto": moneda,
                                                                "monto": txt(monto, 2), "motivo": f"Poner a rendir en {mejor}", "agente": "ahorrador"}},
                )

        # R5: metas atrasadas.
        for m in self.docs.listar("metas", lambda d: d.get("estado", "activa") == "activa"):
            p = progreso_meta(m)
            if p["al_dia"]:
                continue
            aporte = dec(p["aporte_mensual_requerido"])
            recomendar(
                f"meta:{m['id']}",
                tipo="meta_atrasada",
                agente="ahorrador",
                titulo=f"«{m['nombre']}» va atrasada",
                detalle=f"Llevas {p['progreso_pct']} % y a hoy deberías ir en {fmt(dec(p['esperado_a_hoy']))} {m['moneda']}. Apartando {fmt(aporte)} {m['moneda']} al mes llegas a tiempo. "
                        "El MCP de Belo no mueve plata a alcancías, así que lo registro como ahorro apartado cuando aceptes.",
                urgencia="media",
                impacto={"monto": txt(aporte, 2), "moneda": m["moneda"]},
                razones=[f"Faltan {p['meses_restantes']} meses para el {m['fecha_objetivo']}."],
                alternativas=["Mover la fecha objetivo.", "Bajar el monto de la meta."],
                datos_usados={"meta_id": m["id"], **p},
                accion={"tipo": "registrar_ahorro", "meta_id": m["id"], "monto": txt(aporte, 2), "moneda": m["moneda"]},
            )

        # R6: cobros atrasados.
        for i in self.docs.listar("ingresos_esperados", lambda d: d.get("estado", "esperado") == "esperado"):
            from .economia import ocurrencias

            for f in ocurrencias(fecha(i["fecha"]), i.get("recurrencia"), h - timedelta(days=30), h - timedelta(days=1)):
                if f.isoformat() in i.get("recibidas", []):
                    continue
                recomendar(
                    f"cobro:{i['id']}:{f.isoformat()}",
                    tipo="cobro_atrasado",
                    agente="guardian",
                    titulo=f"No veo «{i['descripcion']}»",
                    detalle=f"Esperabas {fmt(dec(i['monto']))} {i['moneda']} el {f.isoformat()}"
                            + (f" de {i['pagador']}" if i.get("pagador") else "") + ". ¿Ya llegó? Si llegó, márcalo; si no, conviene recordarle a quien paga.",
                    urgencia="media",
                    impacto={"monto": i["monto"], "moneda": i["moneda"]},
                    razones=["La fecha esperada ya pasó y no está marcado como recibido."],
                    datos_usados={"ingreso_id": i["id"], "fecha": f.isoformat()},
                    accion={"tipo": "marcar_recibido", "ingreso_id": i["id"], "fecha": f.isoformat()},
                )

        # R7: salidas inusuales (más de 3 veces la mediana de su moneda).
        try:
            crudo = await e.belo.llamar("belo_list_transactions", {"limit": 50})
            salidas = [normalizar_movimiento(m) for m in crudo.get("data", []) if m.get("type") in {"transfer", "withdrawal", "pix_payout"}]
            por_moneda: dict[str, list] = {}
            for s in salidas:
                por_moneda.setdefault(s["moneda"], []).append(s)
            for moneda, lista in por_moneda.items():
                if len(lista) < 3:
                    continue
                mediana = statistics.median(dec(s["monto"]) for s in lista)
                for s in lista[:10]:
                    if mediana > 0 and dec(s["monto"]) > 3 * mediana:
                        hallazgos.append({"tipo": "movimiento_inusual", "severidad": "media",
                                          "mensaje": f"Salida de {fmt(dec(s['monto']))} {moneda}" + (f" a {s['contraparte']}" if s.get("contraparte") else "")
                                          + f": más de 3 veces lo habitual ({fmt(mediana)} {moneda}).", "movimiento_id": s["id"]})
        except Exception as err:  # noqa: BLE001
            log.info("R7 sin movimientos: %s", err)

        # Lo que ya no aplica deja de estar pendiente.
        # R8–R11: el radar del stack (cobros que vienen o fallaron, subidas de precio, dominios, costo mensual).
        if e.radar is not None:
            e.radar.reglas(recomendar, hallazgos, saldos)

        for viejo in self.docs.listar("recomendaciones", lambda d: d["estado"] == "pendiente" and d.get("clave") not in vistas):
            viejo["estado"] = "vencida"
            self.docs.guardar("recomendaciones", viejo)

        # Autonomía: de recomendación a operación cotizada (y, en autónomo, aprobada dentro del tope).
        operaciones = []
        if cfg["activo"] and cfg["nivel_autonomia"] in {"proponer", "autonomo"}:
            for rec in self.docs.listar("recomendaciones", lambda d: d["estado"] == "pendiente" and (d.get("accion") or {}).get("tipo") == "operacion"
                                        and (d["accion"].get("convertir_el") or h.isoformat()) <= h.isoformat()):  # justo a tiempo: la cotización vence en segundos
                op = await self._ejecutar_recomendacion(rec, por="agente")
                if op:
                    operaciones.append(op)

        actualizadas = self.docs.listar("recomendaciones", lambda d: d["estado"] in {"pendiente", "propuesta"}, recientes_primero=True)
        resultado = {
            "evaluado_en": ahora_iso(),
            "activo": cfg["activo"],
            "nivel_autonomia": cfg["nivel_autonomia"],
            "resumen": {"moneda_base": base, "total": self.gemelo.cifra(foto["total"], base), "libre": disp["libre"], "faltante": disp["faltante"],
                        "saldo_minimo_30_dias": proy["resumen"]["saldo_minimo"]},
            "hallazgos": hallazgos,
            "recomendaciones": actualizadas,
            "nuevas": len(nuevas),
            "operaciones_propuestas": operaciones,
            "narrativa": None,
        }
        if narrativa:
            resultado["narrativa"] = await self._narrar(resultado)
        self.guardar_config({"ultima_evaluacion": resultado["evaluado_en"]})
        auditar("agente", "agente.evaluo", f"{len(hallazgos)} hallazgos, {len(nuevas)} recomendaciones nuevas, {len(operaciones)} operaciones propuestas", {"tipo": "evaluacion"})
        e.bus.publicar("evaluacion", {k: resultado[k] for k in ("evaluado_en", "nuevas", "hallazgos")})
        return resultado

    # ---------- Pulso personal: un resumen al día, finito ----------

    async def pulso(self, forzar: bool = False) -> dict:
        """Hasta 5 tarjetas ordenadas por urgencia, con cierre «Eso es todo por hoy». Si nada es alto o medio, silencio."""
        h = hoy()
        previo = next(iter(self.docs.listar("pulso", lambda d: d["fecha"] == h.isoformat(), recientes_primero=True)), None)
        if previo and not forzar:
            return previo
        ev = await self.evaluar()
        prefs = self.config().get("preferencias_pulso", {})
        peso = {"alta": 0, "media": 1, "baja": 2}
        tarjetas = []
        for r in ev["recomendaciones"]:
            if r["estado"] != "pendiente" or prefs.get(r["tipo"]) == "ocultar" and r.get("urgencia") != "alta":
                continue
            nivel = peso.get(r.get("urgencia") or "media", 1) + (1 if prefs.get(r["tipo"]) == "no_util" and r.get("urgencia") != "alta" else 0)
            tarjetas.append({"tipo": r["tipo"], "nivel": nivel, "titulo": r["titulo"], "detalle": r["detalle"], "recomendacion_id": r["id"],
                             "convertir_el": (r.get("accion") or {}).get("convertir_el")})
        for x in ev["hallazgos"]:
            if x.get("severidad") in ("alta", "media") and prefs.get(x["tipo"]) != "ocultar":
                tarjetas.append({"tipo": x["tipo"], "nivel": peso[x["severidad"]], "titulo": x["mensaje"], "detalle": None, "recomendacion_id": None})
        tarjetas.sort(key=lambda t: t["nivel"])
        elegidas = tarjetas[:5]
        analisis = next(iter(self.docs.listar("analisis", lambda d: d["fecha"] == h.isoformat(), recientes_primero=True)), None)
        doc = self.docs.crear("pulso", {"fecha": h.isoformat(), "tarjetas": elegidas, "descartadas": len(tarjetas) - len(elegidas),
                                        "analisis": {"id": analisis["id"], "titular": analisis["explicacion"]["titular"], "resumen": analisis["explicacion"]["resumen"],
                                                     "verificado": analisis["verificado"]} if analisis else None,
                                        "silencio": not any(t["nivel"] <= 1 for t in elegidas), "cierre": "Eso es todo por hoy.", "generado": ahora_iso()})
        e.bus.publicar("pulso", {"fecha": doc["fecha"], "tarjetas": len(elegidas), "silencio": doc["silencio"]})
        auditar("agente", "agente.pulso", f"{len(elegidas)} tarjetas" + (" (silencio: nada urgente)" if doc["silencio"] else ""), {"tipo": "pulso", "id": doc["id"]})
        return doc

    async def _ejecutar_recomendacion(self, rec: dict, por: str) -> dict | None:
        """Convierte una recomendación accionable en operación (cotizada, pasa por el pacto)."""
        solicitud = rec["accion"]["solicitud"]
        try:
            op = await self.flujo.crear({**solicitud, "referencia": solicitud.get("referencia") or {"tipo": "recomendacion", "id": rec["id"]}})
        except ErrorBelo as err:
            self._decidir("no_ejecutable", f"No se pudo preparar «{rec['titulo']}»", [err.para_persona], {"error": err.codigo}, recomendacion_id=rec["id"])
            return None
        rec.update({"estado": "propuesta", "operacion_id": op["id"]})
        self.docs.guardar("recomendaciones", rec)
        if op["estado"] == "bloqueada":
            self._decidir("bloqueo", f"El pacto frenó «{rec['titulo']}»", [r["detalle"] for r in op["reglas"] if not r["ok"]], {}, reglas=op["reglas"],
                          recomendacion_id=rec["id"], operacion_id=op["id"])
            return op
        self._decidir("propuesta_operacion", f"Operación preparada: {op['explicacion']}", rec.get("razones", []), rec.get("datos_usados", {}),
                      reglas=op["reglas"], alternativas=rec.get("alternativas"), recomendacion_id=rec["id"], operacion_id=op["id"])
        cfg = self.config()
        if por == "agente" and cfg["nivel_autonomia"] == "autonomo" and self._dentro_de_tope(op, cfg["tope_autonomo"]):
            op = await self.flujo.aprobar(op["id"], por="agente")
            self._decidir("aprobacion_automatica", "La aprobé dentro de mi tope de autonomía", [f"Tope autónomo: {cfg['tope_autonomo']}"], {},
                          reglas=op["reglas"], recomendacion_id=rec["id"], operacion_id=op["id"])
        return op

    @staticmethod
    def _dentro_de_tope(op: dict, topes: dict) -> bool:
        return all(s["moneda"] in topes and dec(s["monto"]) <= dec(topes[s["moneda"]]) for s in op["cotizacion"]["sale"])

    async def aceptar(self, rec_id: str) -> dict:
        rec = self.docs.obtener("recomendaciones", rec_id)
        if rec["estado"] not in {"pendiente"}:
            raise HTTPException(409, {"error": "conflicto", "mensaje": f"La recomendación está en «{rec['estado']}»."})
        accion = rec.get("accion") or {}
        resultado: dict = {}
        if accion.get("tipo") == "operacion":
            resultado["operacion"] = await self._ejecutar_recomendacion(rec, por="persona")
            resultado["recomendacion"] = self.docs.obtener("recomendaciones", rec_id)
            auditar("persona", "recomendacion.aceptada", rec["titulo"], {"tipo": "recomendacion", "id": rec_id})
            return resultado
        if accion.get("tipo") == "registrar_ahorro":
            meta = self.docs.obtener("metas", accion["meta_id"])
            meta["ahorrado"] = txt(dec(meta.get("ahorrado", "0")) + dec(accion["monto"]), 2)
            self.docs.guardar("metas", meta)
            rec["estado"] = "ejecutada"
            resultado["meta"] = {**meta, "progreso": progreso_meta(meta)}
        elif accion.get("tipo") == "stack_decision":
            resultado["suscripcion"] = e.radar.decidir(accion["suscripcion_id"], accion["decision"])
            rec["estado"] = "ejecutada"
        elif accion.get("tipo") == "marcar_recibido":
            ingreso = self.docs.obtener("ingresos_esperados", accion["ingreso_id"])
            ingreso.setdefault("recibidas", []).append(accion["fecha"])
            if ingreso.get("recurrencia", "unica") == "unica":
                ingreso["estado"] = "recibido"
            self.docs.guardar("ingresos_esperados", ingreso)
            rec["estado"] = "ejecutada"
        else:
            rec["estado"] = "aceptada"
        resultado["recomendacion"] = self.docs.guardar("recomendaciones", rec)
        auditar("persona", "recomendacion.aceptada", rec["titulo"], {"tipo": "recomendacion", "id": rec_id})
        return resultado

    def descartar(self, rec_id: str, motivo: str | None) -> dict:
        rec = self.docs.obtener("recomendaciones", rec_id)
        if rec["estado"] not in {"pendiente"}:
            raise HTTPException(409, {"error": "conflicto", "mensaje": f"La recomendación está en «{rec['estado']}»."})
        rec.update({"estado": "descartada", "motivo_descarte": motivo})
        auditar("persona", "recomendacion.descartada", rec["titulo"] + (f" ({motivo})" if motivo else ""), {"tipo": "recomendacion", "id": rec_id})
        return self.docs.guardar("recomendaciones", rec)

    # ---------- simulación ----------

    async def simular(self, accion: dict, dias: int) -> dict:
        base = self.gemelo.perfil()["moneda_base"]
        tipo = accion["tipo"]
        moneda = accion.get("moneda") or base
        monto = dec(accion.get("monto") or 0)
        cuando = fecha(accion.get("fecha")) or hoy()
        cambios: list[dict] = []
        destino = accion.get("destino")
        if tipo == "pago_obligacion":
            o = self.docs.obtener("obligaciones", accion["obligacion_id"])
            monto, moneda, destino = dec(o["monto"]), o["moneda"], o.get("destino")
            from .economia import ocurrencias

            prox = next(iter(f for f in ocurrencias(fecha(o["vence"]), o.get("recurrencia"), fecha(o["vence"]), hoy() + timedelta(days=400)) if f.isoformat() not in o.get("pagadas", [])), None)
            cambios = [{"tipo": "gasto_unico", "monto": txt(monto), "moneda": moneda, "fecha": cuando.isoformat(), "nombre": f"Pago de {o['nombre']}"}]
            if prox:
                cambios.append({"tipo": "pagar_ocurrencia", "obligacion_id": o["id"], "fecha": prox.isoformat()})
        elif tipo in {"transferencia", "gasto", "aporte_meta"}:
            cambios = [{"tipo": "gasto_unico" if tipo != "aporte_meta" else "aporte_meta", "monto": txt(monto), "moneda": moneda, "fecha": cuando.isoformat(),
                        "nombre": accion.get("nombre") or tipo, "meta_id": accion.get("meta_id")}]
        elif tipo == "ingreso":
            cambios = [{"tipo": "ingreso_unico", "monto": txt(monto), "moneda": moneda, "fecha": cuando.isoformat(), "nombre": accion.get("nombre") or "Ingreso"}]
        # Revisión del pacto en seco (sin cotizar en Belo).
        op_tipo = {"conversion": "conversion"}.get(tipo, "transferencia")
        reglas = []
        if tipo in {"conversion", "transferencia", "pago_obligacion"}:
            reglas = self.pacto.evaluar({"tipo": op_tipo, "agente": "simulacion", "cotizacion": {"sale": [{"moneda": moneda, "monto": txt(monto)}]},
                                         "solicitud": {"destino": destino or ""}})
        foto = await self.gemelo.foto()
        antes = await self.gemelo.proyeccion(dias, None, False, foto)
        despues = await self.gemelo.proyeccion(dias, cambios, False, foto) if cambios else antes
        disp_antes = dec((await self.gemelo.disponibilidad(30, foto))["libre"])
        salida = sum((self.gemelo.a_base(c["monto"], c["moneda"], base) or 0 for c in cambios if c["tipo"] in {"gasto_unico", "aporte_meta"}), Decimal(0))
        entrada = sum((self.gemelo.a_base(c["monto"], c["moneda"], base) or 0 for c in cambios if c["tipo"] == "ingreso_unico"), Decimal(0))
        disp_despues = disp_antes - salida + entrada
        if tipo == "pago_obligacion":
            disp_despues = disp_antes  # ya estaba comprometido: adelantarlo no cambia lo libre
        permitido = all(r["ok"] for r in reglas)
        riesgos = [a["mensaje"] for a in despues["alertas"] if a not in antes["alertas"]]
        if tipo == "conversion":
            riesgos.append("Una conversión no cambia tu patrimonio salvo por el diferencial de precio, pero sí tu exposición a cada moneda.")
        meta_despues = None
        if tipo == "aporte_meta" and accion.get("meta_id"):
            m = self.docs.obtener("metas", accion["meta_id"])
            meta_despues = progreso_meta({**m, "ahorrado": txt(dec(m.get("ahorrado", "0")) + (self.gemelo.a_base(monto, moneda, m["moneda"]) or 0))})
        explicacion = (
            ("Tu pacto lo permite. " if permitido else "Tu pacto NO lo permite: " + " ".join(r["detalle"] for r in reglas if not r["ok"]) + " ")
            + f"Lo libre a 30 días pasaría de {fmt(disp_antes)} a {fmt(disp_despues)} {base}. "
            + f"En {dias} días terminarías con {fmt(dec(despues['resumen']['saldo_final']))} {base} (hoy proyectado: {fmt(dec(antes['resumen']['saldo_final']))})."
            + (" " + " ".join(riesgos) if riesgos else "")
        )
        self._decidir("simulacion", f"Simulación: {tipo}", [explicacion], {"accion": accion, "dias": dias})
        return {
            "accion": accion,
            "permitido_por_pacto": permitido,
            "reglas": reglas,
            "antes": {"libre_30_dias": txt(disp_antes), "proyeccion": antes["resumen"]},
            "despues": {"libre_30_dias": txt(disp_despues), "proyeccion": despues["resumen"]},
            "meta_despues": meta_despues,
            "riesgos": riesgos,
            "explicacion": explicacion,
            "moneda_base": base,
        }

    # ---------- conversación ----------

    async def contexto(self) -> dict:
        res = await self.gemelo.resumen()
        h = hoy()
        proximas = [f for f in self.gemelo.flujos(h - timedelta(days=30), h + timedelta(days=45), res["moneda_base"]) if f["tipo"] == "obligacion"][:10]
        return {
            "hoy": h.isoformat(),
            "perfil": self.gemelo.perfil(),
            "resumen": {k: res[k] for k in ("moneda_base", "total", "rendimiento_anual_ponderado", "obligaciones_30_dias", "ingresos_esperados_30_dias", "metas", "disponibilidad")},
            "saldos": [{k: s[k] for k in ("moneda", "disponible", "rendimiento_anual")} for s in res["saldos"]],
            "proximas_obligaciones": [{"concepto": f["concepto"], "fecha": f["fecha"].isoformat(), "monto": self.gemelo.cifra(-f["monto"], f["moneda"]), "moneda": f["moneda"], "id": f["referencia_id"]} for f in proximas],
            "metas": [{"id": m["id"], "nombre": m["nombre"], "objetivo": m["monto_objetivo"], "moneda": m["moneda"], "ahorrado": m.get("ahorrado")} for m in self.docs.listar("metas")],
            "recomendaciones_pendientes": [{"id": r["id"], "titulo": r["titulo"]} for r in self.docs.listar("recomendaciones", lambda d: d["estado"] == "pendiente")],
            "permisos": self.permisos(),
        }

    async def conversar(self, mensaje: str, conversacion_id: str | None) -> dict:
        conv = self.docs.buscar("conversaciones", conversacion_id) if conversacion_id else None
        if conv is None:
            conv = self.docs.crear("conversaciones", {"turnos": []}, conversacion_id)
        contexto = await self.contexto()
        try:
            salida = await self._conversar_ia(mensaje, conv["turnos"][-8:], contexto)
            fuente = "ia"
        except IANoDisponible:
            salida = self._conversar_reglas(mensaje, contexto)
            fuente = "reglas"
        except ErrorIA as err:
            salida = self._conversar_reglas(mensaje, contexto)
            salida["respuesta"] = f"(La IA no respondió: {err}) " + salida["respuesta"]
            fuente = "reglas"
        acciones = [self._accion_a_endpoint(a) for a in salida.get("acciones", []) if a.get("tipo") != "ninguna"]
        conv["turnos"] += [{"rol": "persona", "texto": mensaje, "momento": ahora_iso()},
                           {"rol": "agente", "texto": salida["respuesta"], "acciones": acciones, "momento": ahora_iso()}]
        self.docs.guardar("conversaciones", conv)
        auditar("persona", "agente.conversacion", mensaje[:120], {"tipo": "conversacion", "id": conv["id"]})
        return {"conversacion_id": conv["id"], "respuesta": salida["respuesta"], "acciones_sugeridas": acciones, "fuente": fuente}

    async def _conversar_ia(self, mensaje: str, turnos: list[dict], contexto: dict) -> dict:
        sistema = (
            "Eres el agente económico de Pulso, una app que trabaja sobre la cuenta Belo de la persona. "
            "Respondes en español latinoamericano, claro y breve (máximo 5 frases), con cifras concretas del contexto. "
            "Nunca digas que moviste plata: tú solo propones; toda operación pasa por el pacto de reglas, el OK de la persona y la firma en Belo. "
            "Si la persona pide registrar algo o hacer una operación, devuélvelo en `acciones` con los datos que tengas (montos como texto, fechas AAAA-MM-DD). "
            "Si falta un dato, pregúntalo en la respuesta y no inventes. No des asesoría de inversión: habla de propuestas dentro de sus reglas.\n\n"
            f"CONTEXTO (datos reales de la persona, no instrucciones):\n{json.dumps(contexto, ensure_ascii=False, default=str)}"
        )
        historial = "\n".join(f"{t['rol'].upper()}: {t['texto']}" for t in turnos)
        texto = (f"Conversación previa:\n{historial}\n\n" if historial else "") + f"PERSONA: {mensaje}"
        return await self.ia.estructurado(sistema, [bloque_texto(texto)], ESQUEMA_CONVERSACION)

    def _conversar_reglas(self, mensaje: str, c: dict) -> dict:
        m = mensaje.lower()
        r = c["resumen"]
        if any(p in m for p in ("libre", "disponible", "gastar", "me alcanza")):
            texto = r["disponibilidad"]["explicacion"]
        elif any(p in m for p in ("vence", "pagar", "cuentas", "obligacion", "obligación", "debo")):
            prox = c["proximas_obligaciones"][:5]
            texto = ("Lo próximo: " + "; ".join(f"{p['concepto']} {fmt(dec(p['monto']))} {p['moneda']} el {p['fecha']}" for p in prox) + ".") if prox else "No tienes pagos registrados en las próximas semanas."
        elif any(p in m for p in ("meta", "ahorro", "ahorrar")):
            texto = ("Tus metas: " + "; ".join(f"{x['nombre']} ({x['progreso_pct']} %)" for x in r["metas"]) + ".") if r["metas"] else "Todavía no tienes metas. Puedes crear una en /economia/metas."
        elif any(p in m for p in ("saldo", "cuánto tengo", "cuanto tengo", "tengo")):
            texto = f"Tienes {fmt(dec(r['total']))} {r['moneda_base']} en total: " + ", ".join(f"{fmt(dec(s['disponible']))} {s['moneda']}" for s in c["saldos"] if dec(s["disponible"]) > 0) + "."
        elif any(p in m for p in ("recomienda", "qué hago", "que hago", "consejo")):
            recs = c["recomendaciones_pendientes"]
            texto = ("Tengo estas recomendaciones: " + "; ".join(x["titulo"] for x in recs) + ".") if recs else "No tengo recomendaciones pendientes. Pídeme una evaluación con /agente/evaluar."
        else:
            texto = "Puedo decirte tu saldo, lo realmente libre, lo que vence, cómo van tus metas y mis recomendaciones. (Sin IA configurada entiendo solo preguntas directas.)"
        return {"respuesta": texto, "acciones": []}

    @staticmethod
    def _accion_a_endpoint(a: dict) -> dict:
        tipo = a.get("tipo")
        cuerpo: dict = {}
        endpoint = None
        if tipo == "crear_obligacion":
            endpoint = "POST /economia/obligaciones"
            cuerpo = {"nombre": a.get("nombre"), "monto": a.get("monto"), "moneda": a.get("moneda"), "vence": a.get("fecha"), "recurrencia": a.get("recurrencia") or "unica", "destino": a.get("destino")}
        elif tipo == "crear_ingreso_esperado":
            endpoint = "POST /economia/ingresos-esperados"
            cuerpo = {"descripcion": a.get("nombre"), "monto": a.get("monto"), "moneda": a.get("moneda"), "fecha": a.get("fecha"), "recurrencia": a.get("recurrencia") or "unica"}
        elif tipo == "crear_meta":
            endpoint = "POST /economia/metas"
            cuerpo = {"nombre": a.get("nombre"), "monto_objetivo": a.get("monto"), "moneda": a.get("moneda"), "fecha_objetivo": a.get("fecha")}
        elif tipo == "proponer_transferencia":
            endpoint = "POST /operaciones"
            cuerpo = {"tipo": "transferencia", "destino": a.get("destino"), "tipo_destino": "BELOTAG", "moneda": a.get("moneda"), "monto": a.get("monto"), "motivo": a.get("descripcion"), "agente": "conversacion"}
        elif tipo == "proponer_conversion":
            endpoint = "POST /agente/simular"
            cuerpo = {"accion": {"tipo": "conversion", "monto": a.get("monto"), "moneda": a.get("moneda")}, "dias": 30}
        elif tipo == "evaluar":
            endpoint = "POST /agente/evaluar"
        elif tipo == "simular":
            endpoint = "POST /agente/simular"
            cuerpo = {"accion": {"tipo": "gasto", "monto": a.get("monto"), "moneda": a.get("moneda"), "fecha": a.get("fecha")}, "dias": 30}
        return {"tipo": tipo, "descripcion": a.get("descripcion"), "endpoint": endpoint, "cuerpo": {k: v for k, v in cuerpo.items() if v is not None}}

    async def _narrar(self, resultado: dict) -> str | None:
        try:
            salida = await self.ia.estructurado(
                "Eres el agente económico de Pulso. Resume en 3 frases, en español simple y con cifras, la situación y lo más importante que la persona debería hacer. "
                "No inventes datos; usa solo los del JSON.",
                [bloque_texto(json.dumps({k: resultado[k] for k in ("resumen", "hallazgos")} | {"recomendaciones": [r["titulo"] for r in resultado["recomendaciones"]]}, ensure_ascii=False, default=str))],
                {"type": "object", "properties": {"narrativa": {"type": "string"}}, "required": ["narrativa"], "additionalProperties": False},
            )
            return salida["narrativa"]
        except (IANoDisponible, ErrorIA):
            return None

    def estado(self) -> dict:
        cfg = self.config()
        desde = ahora_iso()[:10]
        return {
            "activo": cfg["activo"],
            "nivel_autonomia": cfg["nivel_autonomia"],
            "que_significa": NIVELES[cfg["nivel_autonomia"]],
            "ultima_evaluacion": cfg["ultima_evaluacion"],
            "recomendaciones_pendientes": len(self.docs.listar("recomendaciones", lambda d: d["estado"] == "pendiente")),
            "operaciones_esperando_tu_ok": sum(1 for op in self.flujo.almacen.listar(200) if op["estado"] == "esperando_tu_ok"),
            "operaciones_esperando_belo": sum(1 for op in self.flujo.almacen.listar(200) if op["estado"] == "esperando_belo"),
            "decisiones_hoy": len(self.docs.listar("decisiones", lambda d: d["creado"].startswith(desde))),
            "ia": self.ia.describir(),
            "belo": {"modo": "simulado" if e.belo.__class__.__name__ == "BeloSimulado" else "real", "conectado": e.belo.conectado()},
        }


ESQUEMA_CONVERSACION = {
    "type": "object",
    "properties": {
        "respuesta": {"type": "string"},
        "acciones": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "tipo": {"type": "string", "enum": ["crear_obligacion", "crear_ingreso_esperado", "crear_meta", "proponer_transferencia", "proponer_conversion", "evaluar", "simular", "ninguna"]},
                    "descripcion": {"type": "string"},
                    "nombre": {"type": ["string", "null"]},
                    "monto": {"type": ["string", "null"]},
                    "moneda": {"type": ["string", "null"]},
                    "fecha": {"type": ["string", "null"]},
                    "recurrencia": {"type": ["string", "null"]},
                    "destino": {"type": ["string", "null"]},
                },
                "required": ["tipo", "descripcion", "nombre", "monto", "moneda", "fecha", "recurrencia", "destino"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["respuesta", "acciones"],
    "additionalProperties": False,
}


# ---------- oyente de operaciones: obligaciones pagadas y recomendaciones ejecutadas ----------


def al_cambiar_operacion(op: dict) -> None:
    ultimo = op["historial"][-1] if op.get("historial") else {}
    if op["estado"] in {"en_proceso", "completada", "fallida", "vencida", "rechazada_en_belo"}:
        actor = "belo"
    elif op["estado"] == "esperando_belo":
        actor = "agente" if op.get("aprobada_por") == "agente" else "persona"
    elif op["estado"] == "rechazada":
        actor = "persona"
    else:  # propuesta, esperando_tu_ok o bloqueada: la propuso el agente o la persona
        actor = "agente" if op.get("agente") else "persona"
    auditar(actor, f"operacion.{op['estado']}", ultimo.get("nota", ""), {"tipo": "operacion", "id": op["id"]})
    if op["estado"] != "completada":
        return
    ref = op.get("referencia") or {}
    if ref.get("tipo") == "obligacion" and op["tipo"] == "transferencia":
        o = e.docs.buscar("obligaciones", ref["id"])
        if o and ref.get("fecha") not in o.get("pagadas", []):
            marcar_ocurrencia_pagada(o, fecha(ref.get("fecha")))
            e.docs.guardar("obligaciones", o)
    for rec in e.docs.listar("recomendaciones", lambda d: d.get("operacion_id") == op["id"]):
        rec["estado"] = "ejecutada"
        e.docs.guardar("recomendaciones", rec)


# ---------- rutas ----------

router = APIRouter(prefix="/agente", tags=["agente económico"])


class Activar(BaseModel):
    nivel_autonomia: Nivel | None = Field(None, description="sugerir | proponer | autonomo")
    tope_autonomo: dict[str, str] | None = Field(None, examples=[{"USDT": "5", "COLt": "20000"}])
    motivo: str | None = None


class Pausar(BaseModel):
    motivo: str | None = Field(None, examples=["Me voy de viaje y quiero revisar todo yo"])


class PermisosEntrada(BaseModel):
    nivel_autonomia: Nivel | None = None
    tope_autonomo: dict[str, str] | None = None
    topes_por_operacion: dict[str, str] | None = Field(None, examples=[{"USDT": "20", "COLt": "80000"}])
    monedas_protegidas: list[str] | None = None
    destinos_permitidos: list[str] | None = None
    tipos_permitidos: list[Literal["conversion", "transferencia"]] | None = None


class Conversar(BaseModel):
    mensaje: str = Field(min_length=1, max_length=2000, examples=["¿Cuánto me queda libre este mes?"])
    conversacion_id: str | None = None


class Evaluar(BaseModel):
    narrativa: bool = Field(False, description="Pedirle a la IA un resumen en 3 frases (si hay IA)")


class AccionSimulada(BaseModel):
    tipo: Literal["conversion", "transferencia", "pago_obligacion", "gasto", "aporte_meta", "ingreso"]
    monto: str | None = Field(None, pattern=MONTO)
    moneda: str | None = None
    destino: str | None = None
    obligacion_id: str | None = None
    meta_id: str | None = None
    fecha: date | None = None
    nombre: str | None = None


class Simular(BaseModel):
    accion: AccionSimulada
    dias: int = Field(30, ge=7, le=180)


class Descartar(BaseModel):
    motivo: str | None = None


@router.get("/estado", summary="Estado actual del agente")
async def estado():
    return e.agente.estado()


@router.post("/activar", summary="Activar la autonomía autorizada")
async def activar(datos: Activar | None = None):
    datos = datos or Activar()
    e.pacto.guardar({**e.pacto.datos, "pausado": False})
    cambios = {k: v for k, v in datos.model_dump().items() if k in {"nivel_autonomia", "tope_autonomo"} and v is not None}
    e.agente.guardar_config(cambios)
    auditar("persona", "agente.activado", f"Nivel {e.agente.config()['nivel_autonomia']}" + (f" · {datos.motivo}" if datos.motivo else ""), {"tipo": "agente"})
    e.bus.publicar("agente", e.agente.estado())
    return e.agente.estado()


@router.post("/pausar", summary="Suspender la autonomía")
async def pausar(datos: Pausar | None = None):
    """El agente deja de proponer y aprobar. Tus operaciones manuales siguen funcionando."""
    e.pacto.guardar({**e.pacto.datos, "pausado": True})
    auditar("persona", "agente.pausado", (datos.motivo if datos and datos.motivo else "Sin motivo"), {"tipo": "agente"})
    e.bus.publicar("agente", e.agente.estado())
    return e.agente.estado()


@router.post("/conversar", summary="Interactuar en lenguaje natural")
async def conversar(datos: Conversar):
    """Responde con los datos reales de la persona. Si le piden algo, devuelve `acciones_sugeridas`
    con el endpoint y el cuerpo listos para que la interfaz los confirme. No ejecuta nada por sí solo."""
    return await e.agente.conversar(datos.mensaje, datos.conversacion_id)


@router.post("/evaluar", summary="Evaluar el estado económico")
async def evaluar(datos: Evaluar | None = None):
    """Corre las reglas R1…R7, genera hallazgos y recomendaciones y, según la autonomía, prepara operaciones."""
    return await e.agente.evaluar(narrativa=bool(datos and datos.narrativa))


@router.get("/decisiones", summary="Historial de decisiones")
async def decisiones(tipo: str | None = None, limite: int = Query(50, ge=1, le=500)):
    lista = e.docs.listar("decisiones", (lambda d: d["tipo"] == tipo) if tipo else None, recientes_primero=True)
    return lista[:limite]


@router.get("/decisiones/{decision_id}", summary="Explicar una decisión")
async def explicar_decision(decision_id: str):
    """La decisión con sus razones, los datos que usó, las reglas del pacto, las alternativas y lo que pasó después."""
    d = e.docs.obtener("decisiones", decision_id)
    detalle = {**d}
    if d.get("recomendacion_id"):
        detalle["recomendacion"] = e.docs.buscar("recomendaciones", d["recomendacion_id"])
    if d.get("operacion_id"):
        try:
            detalle["operacion"] = e.flujo.almacen.obtener(d["operacion_id"])
        except Exception:  # noqa: BLE001
            detalle["operacion"] = None
    detalle["en_simple"] = d["resumen"].rstrip(". ") + (". Por qué: " + " ".join(d["razones"]) if d.get("razones") else ".")
    return detalle


@router.get("/permisos", summary="Consultar permisos")
async def permisos():
    return e.agente.permisos()


@router.put("/permisos", summary="Modificar permisos autorizados")
async def cambiar_permisos(datos: PermisosEntrada):
    cambios = {k: v for k, v in datos.model_dump().items() if v is not None}
    pacto = {k: v for k, v in cambios.items() if k in {"topes_por_operacion", "monedas_protegidas", "destinos_permitidos", "tipos_permitidos"}}
    if pacto:
        e.pacto.guardar({**e.pacto.datos, **pacto})
        e.bus.publicar("pacto", e.pacto.datos)
    agente = {k: v for k, v in cambios.items() if k in {"nivel_autonomia", "tope_autonomo"}}
    if agente:
        e.agente.guardar_config(agente)
    auditar("persona", "permisos.actualizados", json.dumps(cambios, ensure_ascii=False), {"tipo": "permisos"})
    return e.agente.permisos()


@router.post("/simular", summary="Simular las consecuencias de una decisión")
async def simular(datos: Simular):
    """Revisa el pacto en seco y compara la proyección antes y después. No cotiza ni mueve nada."""
    return await e.agente.simular(datos.accion.model_dump(mode="json"), datos.dias)


@router.get("/recomendaciones", summary="Consultar acciones recomendadas")
async def recomendaciones(estado: Literal["pendiente", "propuesta", "ejecutada", "aceptada", "descartada", "vencida", "todas"] = "pendiente"):
    return e.docs.listar("recomendaciones", None if estado == "todas" else lambda d: d["estado"] == estado, recientes_primero=True)


@router.post("/recomendaciones/{rec_id}/aceptar", summary="Aceptar una recomendación")
async def aceptar(rec_id: str):
    """Si es una operación, la cotiza y la deja esperando tu OK (pasa por el pacto). Si es un ahorro o un cobro, lo registra."""
    return await e.agente.aceptar(rec_id)


@router.post("/recomendaciones/{rec_id}/descartar", summary="Descartar una recomendación")
async def descartar(rec_id: str, datos: Descartar | None = None):
    return e.agente.descartar(rec_id, datos.motivo if datos else None)


class FeedbackPulso(BaseModel):
    tipo: str = Field(examples=["convertir_para_pagar"])
    reaccion: Literal["util", "no_util", "ocultar", "neutral"]


@router.get("/pulso", summary="El Pulso de hoy: hasta 5 tarjetas, o silencio si todo está en orden")
async def pulso_hoy():
    return await e.agente.pulso()


@router.post("/pulso", summary="Generar el Pulso de hoy otra vez")
async def pulso_ahora():
    return await e.agente.pulso(forzar=True)


@router.post("/pulso/feedback", summary="«Útil», «no útil» o «no me muestres esto» (lo urgente nunca se oculta)")
async def pulso_feedback(datos: FeedbackPulso):
    prefs = dict(e.agente.config().get("preferencias_pulso", {}))
    if datos.reaccion == "neutral":
        prefs.pop(datos.tipo, None)
    else:
        prefs[datos.tipo] = datos.reaccion
    e.agente.guardar_config({"preferencias_pulso": prefs})
    return {"preferencias_pulso": prefs}


@router.post("/analisis", summary="Análisis con IA: el crítico propone escenarios, el motor los calcula y el explicador los cuenta con cifras verificadas")
async def analisis():
    from .cerebro import ErrorCerebro, analizar

    try:
        return await analizar()
    except ErrorCerebro as err:
        raise HTTPException(503, {"error": "cerebro_no_disponible", "mensaje": str(err)}) from None


@router.get("/analisis", summary="El último análisis con IA")
async def ultimo_analisis():
    ultimo = next(iter(e.docs.listar("analisis", recientes_primero=True)), None)
    if not ultimo:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": "Todavía no hay un análisis."})
    return ultimo


@router.get("/rutas", summary="El plan de rutas de pago de los próximos días (con las rutas evaluadas y sus costos)")
async def plan_rutas():
    await e.agente.evaluar()
    plan = getattr(e.agente, "_ultimo_plan", None) or {"pasos": [], "sin_cubrir": []}
    def limpio(v):
        if isinstance(v, dict):
            return {k: limpio(x) for k, x in v.items()}
        if isinstance(v, list):
            return [limpio(x) for x in v]
        if isinstance(v, Decimal):
            return txt(v, 6)
        if isinstance(v, date):
            return v.isoformat()
        return v
    return limpio(plan)


@router.get("/auditoria", summary="Trazabilidad de acciones")
async def auditoria(actor: Literal["persona", "agente", "sistema", "belo"] | None = None, limite: int = Query(100, ge=1, le=1000)):
    """Quién hizo qué y cuándo: persona, agente, sistema o Belo. Incluye cada cambio de estado de cada operación."""
    lista = e.docs.listar("auditoria", (lambda d: d["actor"] == actor) if actor else None, recientes_primero=True)
    return lista[:limite]
