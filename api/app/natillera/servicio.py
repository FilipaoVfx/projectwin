"""La natillera sobre un grupo: estado, conciliación, promesas, señal/razón, préstamos, votaciones, multas y correo de salida.

Una natillera es un grupo (`tipo: natillera`) cuyo custodio es el tesorero: la caja es su cuenta Belo y Pulso no
custodia nada. Lo propio de la natillera vive en `grupo["natillera"]`. Las **notas privadas** (las razones que un
miembro le cuenta al agente) viven aparte, en la colección `natillera_notas`, y ninguna vista ni mensaje para otra
persona las lee: la discreción es de construcción, no solo de prueba (P6, RF-13).
"""

from __future__ import annotations

import asyncio
import re
import secrets
import unicodedata
from datetime import date, timedelta
from decimal import Decimal
from email.message import EmailMessage

from fastapi import HTTPException

from ..config import ajustes
from ..economia import fecha
from ..estado import auditar, e, hoy
from ..formato import ahora_iso
from . import motor

# ---------- acceso ----------

# Los correos se leen en paralelo, pero los cambios a una natillera se aplican de a uno (leer, cambiar, guardar).
CANDADO = asyncio.Lock()



def natilleras() -> list[dict]:
    return e.docs.listar("grupos", lambda g: g.get("tipo") == "natillera", recientes_primero=True)


def obtener(gid: str) -> dict:
    g = e.docs.obtener("grupos", gid)
    if g.get("tipo") != "natillera":
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": f"El grupo {gid} no es una natillera."})
    return g


def guardar(g: dict) -> dict:
    g = e.docs.guardar("grupos", g)
    e.bus.publicar("natillera", {"id": g["id"], "nombre": g["nombre"], "caja": motor.caja(g["natillera"])})
    return g


def miembro(g: dict, mid: str) -> dict:
    m = next((m for m in g["miembros"] if m["id"] == mid), None)
    if not m:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": f"No existe el miembro {mid}."})
    return m


def tesorero(g: dict) -> dict:
    return next(m for m in g["miembros"] if m.get("es_yo"))


def activos(g: dict) -> list[dict]:
    return [m for m in g["miembros"] if m["estado"] == "activo"]


def normal(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def correo_de(direccion: str | None) -> str:
    m = re.search(r"[\w.+-]+@[\w.-]+", direccion or "")
    return m[0].lower() if m else ""


def por_correo(g: dict, direccion: str) -> dict | None:
    d = correo_de(direccion)
    return next((m for m in g["miembros"] if d and (m.get("correo") or "").lower() == d), None)


def por_alias(g: dict, nombre: str) -> list[dict]:
    """Miembros cuyo nombre, belotag o alias bancario coincide. Más de uno o ninguno = no se adivina."""
    n = normal(nombre)
    if not n:
        return []
    return [m for m in activos(g) if n in {normal(x) for x in [m["nombre"], m.get("belotag") or "", *m.get("alias_bancarios", [])] if x}]


def senal(g: dict, tipo: str, texto: str, miembro_id: str | None = None, visible_para: list[str] | None = None, fuente: str | None = None) -> dict:
    s = {"id": "sen_" + secrets.token_hex(4), "tipo": tipo, "miembro_id": miembro_id, "texto": texto, "visible_para": visible_para or ["tesorero"],
         "fuente": fuente, "fecha": hoy().isoformat(), "creada": ahora_iso()}
    g["natillera"]["senales"].append(s)
    return s


def nota_privada(g: dict, miembro_id: str, contenido: str, correo_id: str | None) -> None:
    """La razón queda solo para el agente. No se expone por ninguna ruta ni entra a mensajes para otras personas."""
    if contenido and contenido.strip():
        e.docs.crear("natillera_notas", {"grupo_id": g["id"], "miembro_id": miembro_id, "contenido": contenido.strip()[:2000], "correo_id": correo_id,
                                         "solo_agente": True})


def notas_de(grupo_id: str, miembro_id: str) -> list[str]:
    return [n["contenido"] for n in e.docs.listar("natillera_notas", lambda d: d["grupo_id"] == grupo_id and d["miembro_id"] == miembro_id)]


# ---------- pagos y conciliación ----------


def aplicar_pago(g: dict, m: dict, monto: int, f: date, fuente: dict) -> list[dict]:
    """Un pago de un miembro: cuota de préstamo, cuota de natillera, ambas, o multas. Determinista."""
    n = g["natillera"]
    cuota_nat = n["reglas"]["cuota"]["monto"]
    prestamo = next((p for p in n["prestamos"] if p["miembro_id"] == m["id"] and p["estado"] in ("desembolsado", "al_dia", "atrasado")), None)
    cuota_pre = next((c["cuota"] for c in prestamo["plan"] if not c.get("pagada")), None) if prestamo else None
    movs: list[dict] = []
    pendiente_multa = motor.multas_pendientes(n, m["id"])
    if cuota_pre and monto == cuota_pre:
        movs += motor.registrar_pago_prestamo(n, prestamo, monto, f, fuente)
    elif cuota_pre and monto == cuota_pre + cuota_nat:
        movs += motor.registrar_pago_prestamo(n, prestamo, cuota_pre, f, fuente)
        movs.append(_aporte(g, m, cuota_nat, f, fuente))
    elif pendiente_multa and monto == pendiente_multa:
        movs.append(motor.movimiento(n, "MULTA_PAGO", monto, f, m["id"], "Pago de multas", fuente, "multa_mora"))
    else:
        movs.append(_aporte(g, m, monto, f, fuente, parcial=monto % cuota_nat != 0))
    for p in n["promesas"]:
        if p["miembro_id"] == m["id"] and p["estado"] == "pendiente":
            p["estado"], p["cumplida_el"] = "cumplida", f.isoformat()
    return movs


def _aporte(g: dict, m: dict, monto: int, f: date, fuente: dict, parcial: bool = False) -> dict:
    mov = motor.movimiento(g["natillera"], "APORTE", monto, f, m["id"], "Aporte" + (" parcial o con excedente" if parcial else ""), fuente, "cuota")
    # El grupo ve el aporte en su vista de siempre (saldo, al día).
    g["aportes"].append({"id": mov["id"], "miembro_id": m["id"], "monto": str(monto), "estado": "completado", "fecha": f.isoformat(),
                         "verificado": fuente.get("tipo"), "nota": mov["concepto"]})
    return mov


def ya_registrado(n: dict, tipo_fuente: str, fuente_id: str) -> bool:
    return any(m["fuente"].get("tipo") == tipo_fuente and m["fuente"].get("id") == fuente_id for m in n["libro"]) or any(
        p.get("fuente", {}).get("id") == fuente_id for p in n["por_identificar"])


async def conciliar_belo(g: dict) -> dict:
    """RF-06 con Belo: las entradas por belotag a la cuenta del tesorero se asignan solas si hay una sola coincidencia."""
    n = g["natillera"]
    if not ajustes().mcp_lectura_funciones_propias:
        # La natillera no existe en la app oficial de Belo: no lee el MCP. Los pagos llegan por alertas reenviadas o los registra el tesorero.
        return {"conciliados": 0, "por_identificar": 0, "desactivado": "La natillera no lee Belo; solo pide aprobaciones."}
    try:
        crudo = await e.belo.llamar("belo_list_transactions", {"limit": 100})
    except Exception as err:  # noqa: BLE001
        return {"conciliados": 0, "por_identificar": 0, "error": str(err)}
    from ..belo import normalizar_movimiento

    conciliados = identificar = 0
    for mov in (normalizar_movimiento(x) for x in crudo.get("data", [])):
        if mov["tipo"] not in ("deposit", "transfer") or mov["estado"] != "success" or mov["moneda"] != g["moneda"] or ya_registrado(n, "belo", mov["id"]) \
                or mov["id"] in n.get("belo_ignorados", []):
            continue
        if not mov.get("contraparte"):
            continue
        monto = int(Decimal(str(mov["monto"])))
        f = fecha((mov.get("creado") or hoy().isoformat())[:10]) or hoy()
        coincide = por_alias(g, mov["contraparte"])
        fuente = {"tipo": "belo", "id": mov["id"], "contraparte": mov["contraparte"]}
        if len(coincide) == 1:
            aplicar_pago(g, coincide[0], monto, f, fuente)
            conciliados += 1
        elif not coincide and not parece_de_natillera(n, monto):
            # La caja es la cuenta personal del tesorero: lo que no se parece a un pago de la natillera es suyo y no se toca.
            n.setdefault("belo_ignorados", []).append(mov["id"])
        else:
            n["por_identificar"].append({"id": "pid_" + secrets.token_hex(4), "monto": monto, "nombre": mov["contraparte"], "fecha": f.isoformat(),
                                         "fuente": fuente, "estado": "pendiente", "candidatos": [m["id"] for m in coincide]})
            identificar += 1
    if conciliados or identificar:
        guardar(g)
        auditar("sistema", "natillera.conciliacion", f"{conciliados} pagos conciliados con Belo, {identificar} por identificar", {"tipo": "grupo", "id": g["id"]})
    return {"conciliados": conciliados, "por_identificar": identificar}


def registrar_pago(g: dict, miembro_id: str, monto: int, f: date, nota: str | None) -> dict:
    """El tesorero registra un pago que vio en su cuenta (por belotag, banco o efectivo)."""
    m = miembro(g, miembro_id)
    movs = aplicar_pago(g, m, monto, f, {"tipo": "tesorero", "nota": nota})
    auditar("persona", "natillera.pago_registrado", f"{motor.fmt_pesos(monto)} de {m['nombre']}", {"tipo": "grupo", "id": g["id"]})
    guardar(g)
    return {"movimientos": movs}


def parece_de_natillera(n: dict, monto: int) -> bool:
    """Un monto que es múltiplo de la cuota o de media cuota, o igual a una cuota de préstamo pendiente."""
    cuota = n["reglas"]["cuota"]["monto"]
    cuotas_pre = {c["cuota"] for p in n["prestamos"] for c in p.get("plan", []) if not c.get("pagada")}
    return monto > 0 and (monto % (cuota // 2 or 1) == 0 and monto <= cuota * 6 or monto in cuotas_pre)


def asignar(g: dict, pid: str, miembro_id: str, por: str = "persona") -> dict:
    """El tesorero dice de quién era un pago: se registra y el nombre queda aprendido como alias (no vuelve a preguntar)."""
    n = g["natillera"]
    p = next((x for x in n["por_identificar"] if x["id"] == pid), None)
    if not p or p["estado"] != "pendiente":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Ese pago ya no está por identificar."})
    m = miembro(g, miembro_id)
    aplicar_pago(g, m, p["monto"], fecha(p["fecha"]), {**p["fuente"], "asignado_por": por})
    if normal(p["nombre"]) not in {normal(a) for a in m.get("alias_bancarios", [])}:
        m.setdefault("alias_bancarios", []).append(p["nombre"])
    p.update({"estado": "asignado", "miembro_id": miembro_id, "asignado": ahora_iso()})
    auditar(por, "natillera.pago_asignado", f"{motor.fmt_pesos(p['monto'])} de «{p['nombre']}» → {m['nombre']} (alias aprendido)", {"tipo": "grupo", "id": g["id"]})
    return guardar(g)


# ---------- préstamos y votaciones ----------


def solicitar_prestamo(g: dict, miembro_id: str, monto: int, meses: int, motivo_privado: str | None, correo_id: str | None = None) -> dict:
    a = ajustes()
    n = g["natillera"]
    ev = motor.evaluar_prestamo(n, miembro_id, monto, meses, hoy(), Decimal(a.natillera_usura_ea), Decimal(a.natillera_tarjeta_ea))
    p = {"id": "pre_" + secrets.token_hex(4), "miembro_id": miembro_id, "solicitado": monto, "propuesto": ev["propuesto"], "capital": ev["propuesto"],
         "plazo_meses": ev["plazo_meses"], "tasa_mensual": ev["tasa_mensual"], "plan": ev["plan"], "evaluacion": {k: v for k, v in ev.items() if k != "plan"},
         "estado": "en_votacion" if ev["dentro_de_reglas"] else ("propuesta_alternativa" if ev["propuesto"] else "rechazado"), "creado": ahora_iso(),
         "votacion_id": None, "correo_id": correo_id}
    n["prestamos"].append(p)
    if motivo_privado:
        nota_privada(g, miembro_id, f"Motivo del préstamo: {motivo_privado}", correo_id)
    m = miembro(g, miembro_id)
    senal(g, "solicitud_prestamo", f"{m['nombre']} pidió un préstamo de {motor.fmt_pesos(monto)} a {ev['plazo_meses']} meses.", miembro_id, ["tesorero"], correo_id)
    if p["estado"] == "en_votacion":
        abrir_votacion(g, p)
    return p


def abrir_votacion(g: dict, p: dict) -> dict:
    n = g["natillera"]
    cierre = hoy() + timedelta(days=3)
    v = {"id": "vot_" + secrets.token_hex(3), "prestamo_id": p["id"], "tema": f"Préstamo de {motor.fmt_pesos(p['propuesto'])} a {p['plazo_meses']} meses",
         "votos": {}, "cierre": cierre.isoformat(), "estado": "abierta", "regla": n["reglas"]["prestamos"]["aprobacion"], "creada": ahora_iso()}
    n["votaciones"].append(v)
    p["votacion_id"], p["estado"] = v["id"], "en_votacion"
    cuota = p["plan"][0]["cuota"] if p["plan"] else 0
    # RF-17: la votación va a todos SIN el motivo (salvo que el solicitante lo autorice).
    for m in activos(g):
        enviar(g, m["id"], f"[pulso voto #{v['id']}] {v['tema']}",
               f"Hola {m['nombre'].split()[0]}.\n\nUn miembro pidió un préstamo a la natillera:\n\n"
               f"- Monto: {motor.fmt_pesos(p['propuesto'])}\n- Plazo: {p['plazo_meses']} meses\n- Tasa: {Decimal(p['tasa_mensual']) * 100:.1f} % mensual (la del reglamento)\n"
               f"- Cuota: {motor.fmt_pesos(cuota)} al mes\n\nResponde este correo con SÍ o NO. La votación cierra el {cierre.isoformat()}.\n"
               f"El motivo es privado de quien lo pidió.", "voto", hilo=v["id"])
    return v


def votar(g: dict, vid: str, miembro_id: str, voto: str, fuente: str | None = None) -> dict:
    n = g["natillera"]
    v = next((x for x in n["votaciones"] if x["id"] == vid), None)
    if not v:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": f"No existe la votación {vid}."})
    if v["estado"] != "abierta":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "La votación ya cerró."})
    v["votos"][miembro_id] = {"voto": voto, "fecha": ahora_iso(), "fuente": fuente}  # un voto por miembro; gana el último
    cerrar_si_corresponde(g, v)
    return v


def cerrar_si_corresponde(g: dict, v: dict, h: date | None = None) -> dict:
    total = len(activos(g))
    si = sum(1 for x in v["votos"].values() if x["voto"] == "si")
    no = sum(1 for x in v["votos"].values() if x["voto"] == "no")
    necesarios = total if v["regla"] == "unanimidad" else total // 2 + 1
    vencida = (h or hoy()) > fecha(v["cierre"])
    if si >= necesarios:
        v["estado"] = "aprobada"
    elif no > total - necesarios or (vencida and si < necesarios):
        v["estado"] = "rechazada"
    if v["estado"] != "abierta":
        v["cerrada"] = ahora_iso()
        p = next(p for p in g["natillera"]["prestamos"] if p["id"] == v["prestamo_id"])
        p["estado"] = "por_desembolsar" if v["estado"] == "aprobada" else "rechazado"
        for m in activos(g):
            enviar(g, m["id"], f"[pulso voto #{v['id']}] Resultado: {'aprobado' if v['estado'] == 'aprobada' else 'no aprobado'}",
                   f"La votación «{v['tema']}» cerró: {si} sí y {no} no de {total} miembros. "
                   + ("El tesorero recibirá la instrucción de desembolso." if v["estado"] == "aprobada" else "El préstamo no se hará."), "voto", hilo=v["id"])
        auditar("sistema", "natillera.votacion", f"{v['tema']}: {v['estado']} ({si} sí, {no} no)", {"tipo": "grupo", "id": g["id"]})
    return v


async def desembolsar(g: dict, pid: str, via: str) -> dict:
    """RF-18: con la votación aprobada, el desembolso lo hace el tesorero. Por Belo, Pulso lo prepara y el tesorero lo firma en su app."""
    n = g["natillera"]
    p = next((x for x in n["prestamos"] if x["id"] == pid), None)
    if not p or p["estado"] != "por_desembolsar":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Ese préstamo no está aprobado por desembolsar."})
    m = miembro(g, p["miembro_id"])
    if via == "manual":
        registrar_desembolso(g, p, hoy(), {"tipo": "aprobacion", "por": "tesorero", "via": "manual"})
        return guardar(g)
    if not m.get("belotag"):
        raise HTTPException(422, {"error": "sin_belotag", "mensaje": f"{m['nombre']} no tiene belotag: desembolsa por tu banco y regístralo como manual."})
    op = await e.flujo.crear({"tipo": "transferencia", "destino": m["belotag"], "tipo_destino": "BELOTAG", "moneda": g["moneda"], "monto": str(p["propuesto"]),
                              "motivo": f"Desembolso del préstamo aprobado por la natillera {g['nombre']}", "agente": "natillera",
                              "referencia": {"tipo": "natillera_desembolso", "id": f"{g['id']}:{p['id']}"}})
    p.update({"estado": "desembolsando", "operacion_id": op["id"]})
    guardar(g)
    return {"prestamo": p, "operacion": op}


def registrar_desembolso(g: dict, p: dict, f: date, fuente: dict) -> None:
    n = g["natillera"]
    p["plan"] = motor.plan_cuotas(p["propuesto"], Decimal(p["tasa_mensual"]), p["plazo_meses"], f)
    p["estado"], p["desembolsado_el"] = "desembolsado", f.isoformat()
    motor.movimiento(n, "PRESTAMO_DESEMBOLSO", p["propuesto"], f, p["miembro_id"], f"Desembolso del préstamo {p['id']}", fuente, "prestamos", prestamo_id=p["id"])


def al_cambiar_operacion(op: dict) -> None:
    """Oyente del flujo: cuando Belo completa un desembolso, queda en el libro y nace el plan de cuotas."""
    ref = op.get("referencia") or (op.get("solicitud") or {}).get("referencia") or {}
    if ref.get("tipo") != "natillera_desembolso" or op.get("estado") not in ("completada", "fallida", "rechazada", "rechazada_en_belo", "vencida", "bloqueada"):
        return
    gid, pid = ref["id"].split(":")
    g = e.docs.buscar("grupos", gid)
    p = next((x for x in (g or {}).get("natillera", {}).get("prestamos", []) if x["id"] == pid), None)
    if not p or p["estado"] != "desembolsando":
        return
    if op["estado"] == "completada":
        registrar_desembolso(g, p, hoy(), {"tipo": "belo", "id": op["id"]})
    else:
        p["estado"] = "por_desembolsar"
    guardar(g)


# ---------- multas ----------


def proponer_multas(g: dict, h: date) -> list[dict]:
    """RF-12: cuotas pagadas tarde → multa propuesta (nivel 2: la aprueba el tesorero). Igual para todos, incluido el tesorero."""
    n = g["natillera"]
    hechas = {(x["miembro_id"], x["limite"]) for x in n["multas"]}
    nuevas = []
    for m in activos(g):
        for c in motor.estado_cuotas(n, m, h):
            if not c["pagada"] or (m["id"], c["limite"].isoformat()) in hechas:
                continue
            monto = motor.multa_por(n["reglas"], c["dias_tarde"])
            if monto:
                x = {"id": "mul_" + secrets.token_hex(4), "miembro_id": m["id"], "limite": c["limite"].isoformat(), "dias_tarde": c["dias_tarde"], "monto": monto,
                     "estado": "propuesta", "regla": f"multa_mora: {motor.fmt_pesos(n['reglas']['multa_mora']['monto'])} por {n['reglas']['multa_mora']['por']}"}
                n["multas"].append(x)
                nuevas.append(x)
    return nuevas


def decidir_multa(g: dict, mid: str, aprobar: bool) -> dict:
    n = g["natillera"]
    x = next((y for y in n["multas"] if y["id"] == mid), None)
    if not x or x["estado"] != "propuesta":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Esa multa ya no está propuesta."})
    x["estado"] = "aprobada" if aprobar else "rechazada"
    if aprobar:
        motor.movimiento(n, "MULTA", x["monto"], hoy(), x["miembro_id"], f"Multa por {x['dias_tarde']} días de atraso de la cuota del {x['limite']}",
                         {"tipo": "aprobacion", "por": "tesorero", "multa_id": x["id"]}, x["regla"])
    auditar("persona", "natillera.multa", f"{'Aprobada' if aprobar else 'Rechazada'}: {motor.fmt_pesos(x['monto'])} ({x['limite']})", {"tipo": "grupo", "id": g["id"]})
    return guardar(g)


# ---------- memoria por miembro (P4) ----------


def memoria(g: dict, m: dict, h: date) -> dict:
    n = g["natillera"]
    cuotas = [c for c in motor.estado_cuotas(n, m, h) if c["pagada"]][-12:]
    tarde = [c["dias_tarde"] for c in cuotas if c["dias_tarde"] > 0]
    promesas = [p for p in n["promesas"] if p["miembro_id"] == m["id"]]
    return {"cuotas_pagadas": len(cuotas), "a_tiempo_pct": round(100 * (len(cuotas) - len(tarde)) / len(cuotas)) if cuotas else None,
            "atraso_promedio_dias": round(sum(tarde) / len(tarde), 1) if tarde else 0,
            "promesas_cumplidas": sum(1 for p in promesas if p["estado"] == "cumplida"), "promesas_incumplidas": sum(1 for p in promesas if p["estado"] == "incumplida"),
            "hora_preferida": m.get("preferencias", {}).get("hora", "08:00"), "trato": m.get("preferencias", {}).get("trato", "tu")}


# ---------- correo de salida ----------


def _fuga(g: dict, destinatario_id: str | None, cuerpo: str) -> str | None:
    """Defensa en profundidad del P6: ningún mensaje lleva texto de la nota privada de OTRO miembro."""
    for nota in e.docs.listar("natillera_notas", lambda d: d["grupo_id"] == g["id"] and d["miembro_id"] != destinatario_id):
        for frase in re.split(r"[.,;:\n]", nota["contenido"]):
            frase = frase.strip()
            if len(frase) >= 12 and normal(frase) and normal(frase) in normal(cuerpo):
                return frase
    return None


def enviar(g: dict, destinatario_id: str | None, asunto: str, cuerpo: str, tipo: str, hilo: str | None = None, correo: str | None = None) -> dict:
    """Escribe un correo de la natillera. Siempre queda en la bandeja de salida; sale por Gmail si está conectado y habilitado."""
    para = correo or (miembro(g, destinatario_id).get("correo") if destinatario_id else tesorero(g).get("correo"))
    if fuga := _fuga(g, destinatario_id, cuerpo):
        auditar("sistema", "natillera.fuga_bloqueada", f"Se bloqueó un mensaje que contenía una razón privada ({len(fuga)} caracteres)", {"tipo": "grupo", "id": g["id"]})
        raise RuntimeError("El mensaje contenía texto de una nota privada de otra persona y no se envió.")
    doc = e.docs.crear("natillera_salida", {"grupo_id": g["id"], "para_miembro": destinatario_id, "para": para, "asunto": asunto, "cuerpo": cuerpo,
                                            "tipo": tipo, "hilo": hilo, "estado": "pendiente", "creado": ahora_iso()})
    if para and ajustes().natillera_enviar:
        try:
            from ..stack import gmail

            if (gmail._dir() / "token.json").exists():
                msg = EmailMessage()
                buzon = (tesorero(g).get("correo") or "")
                msg["From"] = f"Pulso · {g['nombre']} <{buzon}>"
                msg["To"] = para
                msg["Subject"] = asunto
                msg["X-Pulso-Salida"] = "1"
                if hilo:
                    msg["X-Pulso-Hilo"] = hilo
                msg.set_content(cuerpo + "\n\n—\nPulso, el agente de la natillera. Nada se cobra ni se mueve sin aprobación.\n")
                doc["gmail_id"] = gmail.Gmail().enviar(msg)
                doc["estado"] = "enviado"
        except Exception as err:  # noqa: BLE001 — el envío falla sin romper el flujo; queda pendiente
            doc["estado"], doc["error"] = "pendiente", str(err)[:200]
        e.docs.guardar("natillera_salida", doc)
    return doc
