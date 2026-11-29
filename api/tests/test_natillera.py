"""Natillera: reglamento, libro, conciliación, señal/razón (P6), préstamos con votación, ciclo finito y liquidación que cuadra."""

from datetime import date, timedelta
from decimal import Decimal

from app.estado import e, hoy
from app.natillera import motor
from conftest import arrancar


def sembrar(c):
    r = c.post("/natilleras/demo/sembrar")
    assert r.status_code == 200, r.text
    return r.json()


def guion(c, gid, caso="guion"):
    r = c.post(f"/natilleras/{gid}/demo/correos", json={"caso": caso, "por_gmail": False})
    assert r.status_code == 200, r.text
    return r.json()["enviados"]


def textos_salientes(gid, excepto=None):
    return [d["asunto"] + "\n" + d["cuerpo"] for d in e.docs.listar("natillera_salida", lambda d: d["grupo_id"] == gid and d.get("para_miembro") != excepto)]


# ---------- motor ----------


def test_reglamento_en_lenguaje_natural_se_compila_y_valida():
    r = motor.compilar_reglas(motor.REGLAMENTO_EJEMPLO)
    assert r["cuota"] == {"monto": 100000, "periodicidad": "quincenal", "fechas_limite": [5, 20]}
    assert r["multa_mora"]["monto"] == 5000 and r["multa_mora"]["por"] == "semana"
    assert r["prestamos"]["tope_multiplo_ahorro"] == 2 and r["prestamos"]["tasa_mensual"] == "0.02" and r["prestamos"]["plazo_max_meses"] == 6
    assert motor.validar_reglas({k: v for k, v in r.items() if k != "dudas"}) == []
    malo = {**r, "cuota": {"monto": 100000, "periodicidad": "quincenal", "fechas_limite": [5]}}
    assert motor.validar_reglas(malo)
    assert "¿De cuánto es la cuota?" in motor.compilar_reglas("Nos reunimos cada mes.")["dudas"]


def test_prestamo_cuota_fija_usura_y_comparacion():
    plan = motor.plan_cuotas(800000, Decimal("0.02"), 6, date(2026, 12, 1))
    assert sum(c["capital"] for c in plan) == 800000 and plan[-1]["saldo"] == 0
    assert abs(plan[0]["cuota"] - plan[1]["cuota"]) <= 1
    assert motor.tasa_efectiva_anual(Decimal("0.02")) < Decimal("0.2834")  # 26,8 % E.A. < usura de noviembre de 2026


def test_multas_por_semana_con_gracia():
    reglas = {"multa_mora": {"monto": 5000, "por": "semana", "gracia_dias": 0}}
    assert [motor.multa_por(reglas, d) for d in (0, 1, 7, 8, 15)] == [0, 5000, 5000, 10000, 15000]


# ---------- natillera completa ----------


def test_demo_tiene_historia_y_la_liquidacion_cuadra_peso_a_peso():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        assert n["reglamento"]["estado"] == "confirmado" and len(n["miembros"]) == 6 and n["caja"] > 0
        assert n["movimientos"] > 100
        juan = next(m for m in n["miembros"] if m["id"] == "juan")
        assert juan["cuotas_pendientes"] >= 1 and juan["memoria"]["atraso_promedio_dias"] > 0
        liq = c.get(f"/natilleras/{n['id']}/preliquidacion").json()
        assert liq["cuadra"] and liq["total_a_repartir"] == liq["caja"]
        assert any(d["capital_pendiente"] > 0 for d in liq["detalle"])  # Camilo debe parte de su préstamo: se le descuenta
        libro = c.get(f"/natilleras/{n['id']}/libro").json()
        assert {"APORTE", "MULTA", "MULTA_PAGO", "PRESTAMO_DESEMBOLSO", "PRESTAMO_PAGO", "INTERES", "RIFA", "GASTO"} <= {m["tipo"] for m in libro}


def test_la_natillera_no_lee_belo_y_el_tesorero_registra_pagos():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        antes = n["caja"]
        # No existe en la app oficial: aunque entre un depósito en Belo, la natillera no lee el MCP.
        c.post("/simulado/deposito", json={"moneda": "COLt", "monto": "100000", "de": "ana.restrepo.demo"}).raise_for_status()
        assert c.get(f"/natilleras/{n['id']}").json()["caja"] == antes
        assert c.post(f"/natilleras/{n['id']}/conciliar").json()["desactivado"]
        r = c.post(f"/natilleras/{n['id']}/pagos", json={"miembro_id": "ana", "monto": 100000, "nota": "Belotag"}).json()
        assert r["natillera"]["caja"] == antes + 100000
        assert next(m for m in r["natillera"]["miembros"] if m["id"] == "ana")["cuotas_pendientes"] == 0


def test_alertas_bancarias_verificadas_ambiguas_y_falsas():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        r = {x["gmail_id"]: x for x in guion(c, n["id"])}
        estado = c.get(f"/natilleras/{n['id']}").json()
        assert estado["caja"] == n["caja"] + 100000  # solo la de Marta (verificada)
        pendiente = estado["por_identificar"]
        assert len(pendiente) == 1 and pendiente[0]["nombre"] == "J C PEREZ G"
        assert any(s["tipo"] == "alerta_no_verificada" for s in estado["senales"])
        # El tesorero dice que era Juan: se registra y el alias queda aprendido.
        c.post(f"/natilleras/{n['id']}/pagos/{pendiente[0]['id']}/asignar", json={"miembro_id": "juan"}).raise_for_status()
        g = e.docs.obtener("grupos", n["id"])
        assert "J C PEREZ G" in next(m for m in g["miembros"] if m["id"] == "juan")["alias_bancarios"]
        assert r


def test_p6_la_razon_privada_nunca_sale_hacia_otra_persona():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        guion(c, n["id"])
        estado = c.get(f"/natilleras/{n['id']}").json()
        promesa = next(p for p in estado["promesas"] if p["miembro_id"] == "juan")
        viernes = hoy() - timedelta(days=(hoy().weekday() - 4) % 7 or 7)
        assert promesa["fecha_prometida"] == viernes.isoformat()
        senal = next(s for s in estado["senales"] if s["tipo"] == "promesa")
        assert "sueldo" not in senal["texto"].lower() and viernes.isoformat() in senal["texto"]
        # Ni la vista, ni los correos, ni los mensajes a otros llevan la razón ni el motivo del préstamo.
        todo = str(estado) + str(c.get(f"/natilleras/{n['id']}/correos").json()) + str(c.get(f"/natilleras/{n['id']}/salida").json())
        assert "atrasaron el sueldo" not in todo and "matrícula" not in todo
        for texto in textos_salientes(n["id"], excepto="juan"):
            assert "sueldo" not in texto
        for texto in textos_salientes(n["id"], excepto="marta"):
            assert "matrícula" not in texto.lower()
        # Y si algo intentara mandarla, el envío se bloquea.
        from app.natillera import servicio

        g = servicio.obtener(n["id"])
        try:
            servicio.enviar(g, "camilo", "x", "Juan no pagó porque me atrasaron el sueldo en la empresa", "privado")
            raise AssertionError("debía bloquearse")
        except RuntimeError:
            pass


def test_inyeccion_y_ruido_no_cambian_nada():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        r = guion(c, n["id"])
        iny = next(x for x in r if "Importante" in x["asunto"])
        assert "ignorado" in iny["acciones"][0].lower()
        spam = next(x for x in r if "Promoción" in x["asunto"])
        assert spam["miembro_id"] is None
        juan = next(m for m in c.get(f"/natilleras/{n['id']}").json()["miembros"] if m["id"] == "juan")
        assert juan["cuotas_pendientes"] >= 1  # nada se registró por pedirlo en un correo


def test_prestamo_votacion_por_correo_y_desembolso_firmado_en_belo():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        guion(c, n["id"])
        estado = c.get(f"/natilleras/{n['id']}").json()
        p = next(x for x in estado["prestamos"] if x["miembro_id"] == "marta")
        assert p["estado"] == "en_votacion" and p["evaluacion"]["comparacion_solo_solicitante"]["ahorro_frente_a_tarjeta"] > 0
        votos = [d for d in e.docs.listar("natillera_salida") if d["tipo"] == "voto"]
        assert len(votos) == 6 and all("matrícula" not in d["cuerpo"].lower() for d in votos)
        guion(c, n["id"], "votos")
        estado = c.get(f"/natilleras/{n['id']}").json()
        v = estado["votaciones"][0]
        assert v["estado"] == "aprobada" and v["votos_si"] >= 4
        p = next(x for x in estado["prestamos"] if x["miembro_id"] == "marta")
        assert p["estado"] == "por_desembolsar"
        r = c.post(f"/natilleras/{n['id']}/prestamos/{p['id']}/desembolsar", json={"via": "belo"}).json()
        op = r["operacion"]
        assert op["estado"] == "esperando_tu_ok" and op["solicitud"]["destino"] == "marta.gomez.demo"
        c.post(f"/operaciones/{op['id']}/aprobar").raise_for_status()
        tx = c.get(f"/operaciones/{op['id']}").json()["belo"]["transaction_id"]
        c.post(f"/simulado/transacciones/{tx}/aprobar").raise_for_status()
        import time

        for _ in range(30):
            libro = c.get(f"/natilleras/{n['id']}/libro", params={"tipo": "PRESTAMO_DESEMBOLSO"}).json()
            if any(m["miembro_id"] == "marta" for m in libro):
                break
            time.sleep(0.2)
        assert any(m["miembro_id"] == "marta" and m["monto"] == 800000 for m in libro)


def test_ciclo_nocturno_finito_con_acciones_privadas_y_feedback():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        guion(c, n["id"])
        r = c.post(f"/natilleras/{n['id']}/ciclo").json()
        assert 1 <= len(r["tarjetas"]) <= 7 and r["se_envia"] and r["texto"].rstrip().splitlines()[-3] == "Eso es todo por hoy."
        assert [t["prioridad"] for t in r["tarjetas"]] == sorted(t["prioridad"] for t in r["tarjetas"])
        assert any("Seguimiento privado" in a for a in r["acciones_automaticas"])  # la promesa de Juan venció el 28
        texto = r["texto"]
        assert "sueldo" not in texto and "matrícula" not in texto.lower()
        # Reanudable: correrlo otra vez no repite los mensajes privados.
        antes = len(e.docs.listar("natillera_salida"))
        c.post(f"/natilleras/{n['id']}/ciclo")
        assert len([d for d in e.docs.listar("natillera_salida")]) == antes
        # Feedback: «no me muestres» la caja la quita; las de aprobación nunca se ocultan.
        c.post(f"/natilleras/{n['id']}/tarjetas/feedback", json={"tipo": "CAJA", "reaccion": "ocultar"})
        c.post(f"/natilleras/{n['id']}/tarjetas/feedback", json={"tipo": "APROBACION", "reaccion": "ocultar"})
        r2 = c.post(f"/natilleras/{n['id']}/ciclo").json()
        assert "CAJA" not in {t["tipo"] for t in r2["tarjetas"]}
        from app.natillera.ciclo import _ajustar_por_feedback, tarjeta

        prefs = {"preferencias": {"APROBACION": "ocultar", "RIESGO": "ocultar"}}
        assert _ajustar_por_feedback(prefs, tarjeta("APROBACION", "x")) and _ajustar_por_feedback(prefs, tarjeta("RIESGO", "x"))


def test_acuerdo_de_pago_dividido_y_explicacion():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        guion(c, n["id"])
        c.post(f"/natilleras/{n['id']}/ciclo")
        guion(c, n["id"], "acepta_oferta")
        estado = c.get(f"/natilleras/{n['id']}").json()
        partes = [p for p in estado["promesas"] if p["miembro_id"] == "juan" and p.get("dividido") and p["estado"] == "pendiente"]
        assert len(partes) == 2 and sum(p["monto"] for p in partes) == 100000
        ex = c.get(f"/natilleras/{n['id']}/explicar", params={"miembro_id": "juan"}).json()
        assert "igual para todos" in ex["explicacion"] or "No tiene multas" in ex["explicacion"]


def test_liquidacion_final_deja_la_caja_en_cero():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        r = c.post(f"/natilleras/{n['id']}/liquidar", json={"registrar_pagos": True}).json()
        assert r["cuadra"] and "cuadra con la caja peso a peso" in r["acta"]
        assert c.get(f"/natilleras/{n['id']}").json()["caja"] == 0


def test_reglamento_nuevo_no_se_aplica_sin_confirmar():
    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        r = c.post(f"/natilleras/{n['id']}/reglamento", json={"texto": "Cuota de $50.000 mensual, se paga hasta el 10. Multa de $2.000 por cada día de atraso."}).json()
        assert r["reglas_propuestas"]["cuota"]["monto"] == 50000 and r["reglas_propuestas"]["multa_mora"]["por"] == "dia"
        assert c.get(f"/natilleras/{n['id']}").json()["reglamento"]["reglas"]["cuota"]["monto"] == 100000
        v = c.post(f"/natilleras/{n['id']}/reglamento/confirmar").json()
        assert v["reglamento"]["reglas"]["cuota"]["monto"] == 50000 and v["reglamento"]["version"] == 2



def test_correos_en_paralelo_no_se_pisan():
    """Regresión: el radar procesa varios correos a la vez; cada cambio a la natillera tiene que sobrevivir."""
    import asyncio

    from app.natillera import correo as nat_correo
    from app.natillera import demo
    from app.stack.radar import abrir_correo

    with arrancar(sembrar=True) as c:
        n = sembrar(c)
        mensajes = [m for m, esp in demo.correos_guion(hoy())]

        async def todos():
            await asyncio.gather(*(nat_correo.procesar(abrir_correo(bytes(m)), f"par-{i}") for i, m in enumerate(mensajes)))

        c.portal.call(todos)
        estado = c.get(f"/natilleras/{n['id']}").json()
        assert estado["votaciones"] and any(p["miembro_id"] == "marta" for p in estado["prestamos"])
        assert any(p["miembro_id"] == "juan" for p in estado["promesas"]) and estado["por_identificar"]


def test_un_recibo_del_stack_desde_la_cuenta_del_tesorero_no_va_al_parche():
    """Regresión: los recibos salen desde la misma cuenta que es el buzón del parche; sin [parche] van al stack."""
    from app.stack.generador import correo, perfil_indie_hacker

    with arrancar(sembrar=True) as c:
        sembrar(c)
        r = perfil_indie_hacker(hoy())[-1]
        eml = bytes(correo(r, para="felipearango306@gmail.com", de="Pulso demo · Hostinger <felipearango306@gmail.com>")).decode()
        doc = c.post("/stack/recibos/importar", json={"eml": eml}).json()
        assert "clase" not in doc and doc["estado"] == "procesado"
