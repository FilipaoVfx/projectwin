"""Ciclo nocturno y resumen finito (P1, P2, P3).

Cada noche se cruza todo con el libro, el reglamento y la memoria de cada miembro, y se arma un resumen que se termina:
máximo 7 tarjetas para el tesorero y 3 para cada miembro, cerrado con «Eso es todo por hoy». Si nada lo amerita, no se
envía nada: el silencio también es una función.

Las acciones de nivel 3 (recordatorios privados, seguimiento de promesas, cierre de votaciones) se hacen solas y se
reportan. Las de nivel 2 (multas, desembolsos, gastos) quedan como tarjeta para aprobar. Nada que mueva plata o
imponga un costo es nivel 3. El ciclo es reanudable: cada acción tiene una clave y no se repite.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ..config import ajustes
from ..economia import fecha
from ..estado import auditar, e, hoy
from ..formato import ahora_iso
from . import motor, servicio

LOG = logging.getLogger("pulso.natillera")
PRIORIDAD = {"APROBACION": 1, "RIESGO": 2, "POR_IDENTIFICAR": 3, "VOTACION": 4, "HITO": 5, "CAJA": 6, "CONCILIADOS": 6, "PROYECCION": 7}
ICONO = {"APROBACION": "✋", "RIESGO": "⚠️", "POR_IDENTIFICAR": "❓", "VOTACION": "🗳️", "HITO": "📅", "CAJA": "💰", "CONCILIADOS": "✅", "PROYECCION": "📈"}
MAX_TESORERO, MAX_MIEMBRO = 7, 3
DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _una_vez(n: dict, clave: str) -> bool:
    """True la primera vez que se pide hacer una acción con esta clave (idempotencia del ciclo, RF-19)."""
    if clave in n["acciones_hechas"]:
        return False
    n["acciones_hechas"].append(clave)
    return True


def tarjeta(tipo: str, texto: str, accion: dict | None = None, detalle: str | None = None) -> dict:
    return {"tipo": tipo, "prioridad": PRIORIDAD[tipo], "texto": texto, "accion": accion, "detalle": detalle}


def _ajustar_por_feedback(n: dict, t: dict) -> dict | None:
    """P4: «no útil» baja un nivel, «útil» sube uno, «no me muestres esto» la quita. Los niveles 1 y 2 no se tocan."""
    if t["prioridad"] <= 2:
        return t
    pref = n["preferencias"].get(t["tipo"])
    if pref == "ocultar":
        return None
    if pref == "no_util":
        t["prioridad"] += 1
    elif pref == "util":
        t["prioridad"] = max(3, t["prioridad"] - 1)
    return t


async def ciclo_nocturno(g: dict, h: date | None = None) -> dict:
    async with servicio.CANDADO:
        return await _ciclo(servicio.obtener(g["id"]), h)


async def _ciclo(g: dict, h: date | None = None) -> dict:
    h = h or hoy()
    n = g["natillera"]
    reglas = n["reglas"]
    cuota = reglas["cuota"]["monto"]
    candidatos: list[dict] = []
    hechas: list[str] = []
    tesorero = servicio.tesorero(g)

    # 1. Cerrar el día: lo que llegó por Belo.
    conc = await servicio.conciliar_belo(g)
    g = servicio.obtener(g["id"])
    n = g["natillera"]
    ayer = (h - timedelta(days=1)).isoformat()
    entradas = [m for m in n["libro"] if m["tipo"] == "APORTE" and m["fecha"] >= ayer]
    if entradas:
        candidatos.append(tarjeta("CONCILIADOS", f"{'Entraron' if len(entradas) != 1 else 'Entró'} {len(entradas)} aporte{'s' if len(entradas) != 1 else ''} por {motor.fmt_pesos(sum(x['monto'] for x in entradas))}."))
    pendientes_id = [p for p in n["por_identificar"] if p["estado"] == "pendiente"]
    for p in pendientes_id:
        candidatos.append(tarjeta("POR_IDENTIFICAR", f"Pago sin identificar: {motor.fmt_pesos(p['monto'])} de «{p['nombre']}».",
                                  {"tipo": "asignar", "id": p["id"], "candidatos": p.get("candidatos", [])}))

    # 2 y 3. Aportes, promesas y mora (primero en privado).
    proxima = motor.proxima_fecha_limite(reglas, h)
    escalar = reglas["privacidad"]["escalar_mora_al_tesorero_tras_dias"]
    vencidas_promesa = 0
    en_mora = []
    for m in servicio.activos(g):
        mem = servicio.memoria(g, m, h)
        m["memoria"] = mem
        cuotas = motor.estado_cuotas(n, m, h)
        sin_pagar = [c for c in cuotas if not c["pagada"] and c["limite"] < h]
        promesa = next((p for p in n["promesas"] if p["miembro_id"] == m["id"] and p["estado"] == "pendiente"), None)
        if promesa and promesa.get("fecha_prometida") and fecha(promesa["fecha_prometida"]) < h:
            promesa["estado"] = "incumplida"
            vencidas_promesa += 1
            oferta = _oferta_pago_dividido(g, m, h)
            if _una_vez(n, f"seguimiento:{promesa['id']}"):
                cuerpo = f"Hola {m['nombre'].split()[0]}, no me ha llegado el aporte que mencionaste para el {promesa['fecha_prometida']}."
                if oferta:
                    cuerpo += (f" Si te sirve, puedes pagar {motor.fmt_pesos(oferta['partes'][0]['monto'])} hoy y {motor.fmt_pesos(oferta['partes'][1]['monto'])} "
                               f"el {oferta['partes'][1]['fecha']} sin multa (el reglamento lo permite {reglas['pago_dividido']['permitido_veces_por_anio']} vez al año). "
                               "¿Te lo dejo así? Responde SÍ.")
                    oferta["estado"] = "enviada"
                    n["ofertas"].append(oferta)
                servicio.enviar(g, m["id"], "[pulso privado] Sobre tu aporte", cuerpo, "privado")
                hechas.append("Seguimiento privado de una promesa vencida")
        elif sin_pagar and not promesa:
            dias = (h - sin_pagar[0]["limite"]).days
            # Si ya se le escribió por una promesa incumplida de esta cuota, no se le vuelve a escribir.
            contactado = any(p["miembro_id"] == m["id"] and p["estado"] == "incumplida" and f"seguimiento:{p['id']}" in n["acciones_hechas"] for p in n["promesas"])
            if not contactado and _una_vez(n, f"recordatorio_mora:{m['id']}:{sin_pagar[0]['limite']}"):
                servicio.enviar(g, m["id"], "[pulso privado] Tu aporte", f"Hola {m['nombre'].split()[0]}, tu aporte de {motor.fmt_pesos(cuota)} del "
                                f"{sin_pagar[0]['limite']} todavía no aparece. Si ya lo hiciste, ignora este mensaje. Si necesitas unos días, respóndeme y lo acordamos.",
                                "privado")
                hechas.append("Recordatorio privado de un aporte atrasado")
            if dias >= escalar:
                en_mora.append((m, dias, len(sin_pagar)))
        elif not sin_pagar and (proxima - h).days <= 3 and mem["atraso_promedio_dias"] >= 2 and not any(c["limite"] == proxima and c["pagada"] for c in cuotas):
            # 4. Riesgo de mora (RF-11): aviso anticipado y personal, a quien suele pagar tarde.
            if _una_vez(n, f"anticipado:{m['id']}:{proxima}"):
                servicio.enviar(g, m["id"], "[pulso privado] Se acerca tu aporte", f"Hola {m['nombre'].split()[0]}, tu aporte de {motor.fmt_pesos(cuota)} vence el "
                                f"{DIAS_ES[proxima.weekday()]} {proxima.day}. Te aviso con tiempo para que no te toque multa.", "privado")
                hechas.append("Recordatorio anticipado a quien suele pagar tarde")
    if vencidas_promesa:
        candidatos.append(tarjeta("RIESGO", f"{vencidas_promesa} promesa{'s' if vencidas_promesa > 1 else ''} de pago vencida{'s' if vencidas_promesa > 1 else ''}; "
                                            "ya contacté en privado."))
    for m, dias, k in en_mora:
        # Con nombre solo cuando pasó el plazo de escalar del reglamento. Nunca la razón.
        candidatos.append(tarjeta("RIESGO", f"{m['nombre']} lleva {dias} días con {k} cuota{'s' if k > 1 else ''} pendiente{'s' if k > 1 else ''} (ya se le escribió en privado)."))

    # 5. Préstamos: cuotas en los próximos 3 días.
    for p in n["prestamos"]:
        if p["estado"] != "desembolsado":
            continue
        c = next((c for c in p["plan"] if not c.get("pagada")), None)
        if c and 0 <= (fecha(c["vence"]) - h).days <= 3 and _una_vez(n, f"cuota:{p['id']}:{c['n']}"):
            servicio.enviar(g, p["miembro_id"], "[pulso privado] Tu cuota del préstamo", f"Tu cuota {c['n']} de {motor.fmt_pesos(c['cuota'])} vence el {c['vence']}. "
                            f"Te quedan {sum(1 for x in p['plan'] if not x.get('pagada'))}.", "privado")
            hechas.append("Recordatorio privado de cuota de préstamo")
        if c and fecha(c["vence"]) < h:
            candidatos.append(tarjeta("RIESGO", f"Una cuota de préstamo de {motor.fmt_pesos(c['cuota'])} está atrasada desde el {c['vence']}."))
        if p["estado"] == "desembolsado" and all(x.get("pagada") for x in p["plan"]):
            p["estado"] = "pagado"

    # 6. Votaciones.
    for v in n["votaciones"]:
        if v["estado"] != "abierta":
            continue
        servicio.cerrar_si_corresponde(g, v, h)
        if v["estado"] == "abierta":
            faltan = [m for m in servicio.activos(g) if m["id"] not in v["votos"]]
            si = sum(1 for x in v["votos"].values() if x["voto"] == "si")
            candidatos.append(tarjeta("VOTACION", f"{v['tema']}: {len(v['votos'])} de {len(servicio.activos(g))} votos ({si} sí). Cierra el {v['cierre']}.",
                                      {"tipo": "recordar_voto", "id": v["id"]}))
            if faltan and (fecha(v["cierre"]) - h).days <= 1 and _una_vez(n, f"recordar_voto:{v['id']}"):
                for m in faltan:
                    servicio.enviar(g, m["id"], f"[pulso voto #{v['id']}] Falta tu voto", f"La votación «{v['tema']}» cierra el {v['cierre']}. Responde SÍ o NO.", "voto", hilo=v["id"])
                hechas.append(f"Recordatorio de voto a {len(faltan)} miembros")
    for p in n["prestamos"]:
        if p["estado"] == "por_desembolsar":
            candidatos.append(tarjeta("APROBACION", f"Préstamo aprobado por votación: desembolsar {motor.fmt_pesos(p['propuesto'])} a "
                                                    f"{servicio.miembro(g, p['miembro_id'])['nombre']}.", {"tipo": "desembolsar", "id": p["id"]}))

    # 7. Caja.
    caja = motor.caja(n)
    disponible = caja - motor.comprometido_en_prestamos(n)
    candidatos.append(tarjeta("CAJA", f"Caja {motor.fmt_pesos(caja)} (disponible para prestar: {motor.fmt_pesos(max(disponible, 0))})."))

    # 8. Reglamento: multas (se proponen, no se aplican solas) y gastos por aprobar.
    for x in servicio.proponer_multas(g, h) + [y for y in n["multas"] if y["estado"] == "propuesta"]:
        if not any(t.get("accion", {}) and t["accion"].get("id") == x["id"] for t in candidatos):
            candidatos.append(tarjeta("APROBACION", f"Multa de {motor.fmt_pesos(x['monto'])} a {servicio.miembro(g, x['miembro_id'])['nombre']} por {x['dias_tarde']} días de "
                                                    f"atraso (cuota del {x['limite']}). Aplica igual para todos.", {"tipo": "multa", "id": x["id"]}))
    for x in n["gastos"]:
        if x["estado"] == "propuesto":
            candidatos.append(tarjeta("APROBACION", f"Gasto por aprobar: {motor.fmt_pesos(x['monto'])} ({x['detalle']}).", {"tipo": "gasto", "id": x["id"]}))
    for u in n["urgencias"]:
        if not u.get("reportada"):
            u["reportada"] = True
            candidatos.append(tarjeta("RIESGO", u["texto"]))
    for s in n["senales"]:
        if s["tipo"] == "intento_instruccion" and _una_vez(n, f"reporte:{s['id']}"):
            candidatos.append(tarjeta("RIESGO", s["texto"]))

    # 9. Calendario: el cierre.
    cierre = date(h.year, reglas["liquidacion"]["mes"], int(reglas["liquidacion"].get("dia", 15)))
    faltan_dias = (cierre - h).days
    if 0 < faltan_dias <= 14:
        candidatos.append(tarjeta("HITO", f"Faltan {faltan_dias} días para el cierre ({cierre.day} de {['', 'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'][reglas['liquidacion']['mes']]}).",
                                  {"tipo": "preliquidar"}))

    # 10–11. Priorizar y recortar al límite finito.
    ajustadas = [t for t in (_ajustar_por_feedback(n, dict(t)) for t in candidatos) if t]
    ajustadas.sort(key=lambda t: t["prioridad"])
    tarjetas_t = ajustadas[:MAX_TESORERO]
    descartadas = len(ajustadas) - len(tarjetas_t)
    importa = any(t["prioridad"] <= 5 for t in tarjetas_t)
    for i, t in enumerate(tarjetas_t, 1):
        t["id"] = f"t{i}"

    # Resúmenes de miembros (máx. 3, solo si les toca).
    personales = {}
    for m in servicio.activos(g):
        mt = []
        if not any(c["limite"] == proxima and c["pagada"] for c in motor.estado_cuotas(n, m, proxima)) and (proxima - h).days <= 3:
            mt.append(tarjeta("RIESGO", f"Tu aporte de {motor.fmt_pesos(cuota)} vence el {proxima.day}."))
        for v in n["votaciones"]:
            if v["estado"] == "abierta" and m["id"] not in v["votos"]:
                mt.append(tarjeta("VOTACION", f"Hay una votación abierta: {v['tema']}. Responde SÍ o NO al correo de la votación."))
        if 0 < faltan_dias <= 14:
            proy = next((d for d in motor.liquidacion(n, servicio.activos(g))["detalle"] if d["miembro_id"] == m["id"]), None)
            if proy:
                mt.append(tarjeta("PROYECCION", f"Si todo sigue así, en el cierre recibes aprox. {motor.fmt_pesos(proy['recibe'])}."))
        if mt and not m.get("es_yo"):
            personales[m["id"]] = mt[:MAX_MIEMBRO]

    # 12. Redactar.
    texto = redactar(g, tesorero, tarjetas_t, h) if importa else None
    resumen = e.docs.crear("natillera_resumenes", {
        "grupo_id": g["id"], "fecha": h.isoformat(), "tarjetas": tarjetas_t, "descartadas": descartadas, "se_envia": importa, "texto": texto,
        "acciones_automaticas": hechas, "conciliacion": conc, "personales": {k: [t["texto"] for t in v] for k, v in personales.items()}, "enviado": False, "generado": ahora_iso(),
    })
    n["ultimo_ciclo"] = {"fecha": h.isoformat(), "resumen_id": resumen["id"], "tarjetas": len(tarjetas_t), "se_envia": importa}
    servicio.guardar(g)
    auditar("agente", "natillera.ciclo", f"{len(tarjetas_t)} tarjetas ({'se envía' if importa else 'silencio: todo en orden'}), {len(hechas)} acciones automáticas",
            {"tipo": "grupo", "id": g["id"]})
    return resumen


def _oferta_pago_dividido(g: dict, m: dict, h: date) -> dict | None:
    n = g["natillera"]
    permitido = n["reglas"]["pago_dividido"]["permitido_veces_por_anio"]
    usadas = sum(1 for o in n["ofertas"] if o["miembro_id"] == m["id"] and o["estado"] == "aceptada" and o["creada"][:4] == str(h.year))
    if usadas >= permitido:
        return None
    cuota = n["reglas"]["cuota"]["monto"]
    siguiente = motor.proxima_fecha_limite(n["reglas"], h + timedelta(days=1))
    return {"id": "ofe_" + m["id"] + h.strftime("%m%d"), "miembro_id": m["id"], "partes": [{"monto": cuota // 2, "fecha": h.isoformat()},
            {"monto": cuota - cuota // 2, "fecha": siguiente.isoformat()}], "estado": "borrador", "creada": ahora_iso()}


def redactar(g: dict, tesorero: dict, tarjetas_t: list[dict], h: date) -> str:
    """Formato de §9.4: corto, numerado y con cierre explícito."""
    cosas = len(tarjetas_t)
    lineas = [f"Buenos días, {tesorero['nombre'].split()[0]}.", ""]
    for i, t in enumerate(tarjetas_t, 1):
        lineas.append(f"{i}. {ICONO[t['tipo']]} {t['texto']}")
    lineas += ["", "Eso es todo por hoy.", "", "Responde «útil», «no útil» o «no me muestres X» para ajustar lo que te llega."]
    return f"{g['nombre']} · {DIAS_ES[h.weekday()]} {h.day} {MESES_ES[h.month - 1]} · {cosas} cosa{'s' if cosas != 1 else ''}\n\n" + "\n".join(lineas)


def enviar_resumen(g: dict, resumen: dict) -> dict:
    if not resumen["se_envia"] or resumen["enviado"]:
        return resumen
    asunto, cuerpo = resumen["texto"].split("\n\n", 1)
    servicio.enviar(g, servicio.tesorero(g)["id"], f"[pulso resumen] {asunto}", cuerpo, "resumen")
    for mid, textos in resumen["personales"].items():
        m = servicio.miembro(g, mid)
        servicio.enviar(g, mid, "[pulso privado] Tu natillera hoy", f"Hola {m['nombre'].split()[0]}.\n\n" + "\n".join(f"- {t}" for t in textos) + "\n\nEso es todo por hoy.", "privado")
    resumen["enviado"] = ahora_iso()
    return e.docs.guardar("natillera_resumenes", resumen)


# ---------- programador: 2:00 ciclo, 7:00 resumen (hora de Colombia) ----------


class Programador:
    def __init__(self) -> None:
        self._tarea: asyncio.Task | None = None

    def iniciar(self) -> None:
        if self._tarea is None:
            self._tarea = asyncio.create_task(self._bucle())

    async def detener(self) -> None:
        if self._tarea:
            self._tarea.cancel()
            self._tarea = None

    async def _bucle(self) -> None:
        a = ajustes()
        while True:
            try:
                ahora = datetime.now(ZoneInfo(a.zona_horaria))
                hhmm = ahora.strftime("%H:%M")
                for g in servicio.natilleras():
                    n = g["natillera"]
                    if n.get("reglas_estado") != "confirmado":
                        continue
                    await servicio.conciliar_belo(g)  # la conciliación con Belo corre cada minuto: llega un pago y aparece
                    g = servicio.obtener(g["id"])
                    n = g["natillera"]
                    if hhmm >= a.natillera_hora_ciclo and (n.get("ultimo_ciclo") or {}).get("fecha") != ahora.date().isoformat():
                        await ciclo_nocturno(g, ahora.date())
                    g = servicio.obtener(g["id"])
                    rid = (g["natillera"].get("ultimo_ciclo") or {}).get("resumen_id")
                    if rid and hhmm >= a.natillera_hora_resumen:
                        r = e.docs.buscar("natillera_resumenes", rid)
                        if r and r["fecha"] == ahora.date().isoformat() and not r["enviado"]:
                            enviar_resumen(g, r)
            except Exception:  # noqa: BLE001
                LOG.exception("natillera: el programador falló en esta vuelta")
            await asyncio.sleep(60)
