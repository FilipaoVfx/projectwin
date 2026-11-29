"""Agente económico: reglas, autonomía, decisiones explicables, simulación y conversación sin IA."""

import pytest

from conftest import arrancar


@pytest.fixture(scope="module")
def api():
    with arrancar(sembrar=True) as c:
        yield c


def test_evaluar_produce_lo_esperado(api):
    ev = api.post("/agente/evaluar", json={}).json()
    tipos = {r["tipo"] for r in ev["recomendaciones"]}
    assert {"convertir_para_pagar", "pagar_obligacion", "cobro_atrasado", "meta_atrasada"} <= tipos
    # Nunca propone cambiar a una moneda local ajena (p. ej. pesos argentinos) por rendimiento.
    assert not any("ARGt" in str(r.get("accion")) for r in ev["recomendaciones"])
    # En nivel «proponer» deja operaciones cotizadas esperando el OK.
    assert ev["operaciones_propuestas"] and all(op["estado"] in {"esperando_tu_ok", "bloqueada"} for op in ev["operaciones_propuestas"])


def test_reevaluar_no_duplica(api):
    antes = len(api.get("/agente/recomendaciones", params={"estado": "todas"}).json())
    ev = api.post("/agente/evaluar", json={}).json()
    assert ev["nuevas"] == 0
    assert len(api.get("/agente/recomendaciones", params={"estado": "todas"}).json()) == antes


def test_decision_explicada(api):
    d = next(x for x in api.get("/agente/decisiones").json() if x["tipo"] == "propuesta_operacion")
    detalle = api.get(f"/agente/decisiones/{d['id']}").json()
    assert detalle["operacion"]["id"] == d["operacion_id"]
    assert detalle["en_simple"] and detalle["razones"]


def test_pagar_de_punta_a_punta_marca_la_obligacion(api):
    rec = next(r for r in api.get("/agente/recomendaciones", params={"estado": "propuesta"}).json() if r["tipo"] == "pagar_obligacion")
    op = api.post(f"/operaciones/{rec['operacion_id']}/aprobar").json()
    assert op["estado"] == "esperando_belo"
    api.post(f"/simulado/transacciones/{op['belo']['transaction_id']}/aprobar")
    op = api.get(f"/operaciones/{op['id']}").json()
    assert op["estado"] == "completada"
    obligacion = api.get(f"/economia/obligaciones/{op['referencia']['id']}").json()
    assert op["referencia"]["fecha"] in obligacion["pagadas"]
    assert api.get("/agente/recomendaciones", params={"estado": "ejecutada"}).json()
    actores = {a["actor"] for a in api.get("/agente/auditoria").json()}
    assert {"persona", "belo", "agente"} <= actores


def test_aceptar_ahorro_de_meta(api):
    rec = next(r for r in api.get("/agente/recomendaciones").json() if r["tipo"] == "meta_atrasada")
    res = api.post(f"/agente/recomendaciones/{rec['id']}/aceptar").json()
    assert res["recomendacion"]["estado"] == "ejecutada"
    assert float(res["meta"]["ahorrado"]) > 300000
    assert api.post(f"/agente/recomendaciones/{rec['id']}/aceptar").status_code == 409


def test_descartar(api):
    rec = next(r for r in api.get("/agente/recomendaciones").json() if r["tipo"] == "cobro_atrasado")
    r = api.post(f"/agente/recomendaciones/{rec['id']}/descartar", json={"motivo": "Ya me pagó en efectivo"}).json()
    assert r["estado"] == "descartada" and r["motivo_descarte"] == "Ya me pagó en efectivo"


def test_pausa_frena_al_agente_no_a_la_persona(api):
    api.post("/agente/pausar", json={"motivo": "prueba"})
    assert api.get("/agente/estado").json()["activo"] is False
    ev = api.post("/agente/evaluar", json={}).json()
    assert ev["operaciones_propuestas"] == []
    manual = api.post("/operaciones", json={"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "1"}).json()
    assert manual["estado"] == "esperando_tu_ok"
    del_agente = api.post("/operaciones", json={"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "1", "agente": "ruteador"}).json()
    assert del_agente["estado"] == "bloqueada"
    api.post("/agente/activar", json={})
    assert api.get("/agente/estado").json()["activo"] is True


def test_permisos_tipos_permitidos(api):
    api.put("/agente/permisos", json={"tipos_permitidos": ["transferencia"]})
    op = api.post("/operaciones", json={"tipo": "conversion", "par": "USDC/COLt", "lado": "SELL", "moneda_monto": "USDC", "monto": "1"}).json()
    assert op["estado"] == "bloqueada" and any(r["regla"] == "tipo_permitido" for r in op["reglas"])
    api.put("/agente/permisos", json={"tipos_permitidos": ["conversion", "transferencia"]})


def test_simular(api):
    s = api.post("/agente/simular", json={"accion": {"tipo": "transferencia", "monto": "400", "moneda": "USDT", "destino": "x"}, "dias": 30}).json()
    assert s["permitido_por_pacto"] is False and "NO lo permite" in s["explicacion"]
    s = api.post("/agente/simular", json={"accion": {"tipo": "gasto", "monto": "500000", "moneda": "COLt"}, "dias": 30}).json()
    assert float(s["despues"]["libre_30_dias"]) < float(s["antes"]["libre_30_dias"])


def test_conversar_sin_ia_usa_reglas(api):
    r = api.post("/agente/conversar", json={"mensaje": "¿Cuánto tengo libre este mes?"}).json()
    assert r["fuente"] == "reglas" and "libre" in r["respuesta"]
    r2 = api.post("/agente/conversar", json={"mensaje": "¿Qué vence pronto?", "conversacion_id": r["conversacion_id"]}).json()
    assert r2["conversacion_id"] == r["conversacion_id"]
    assert "Plan de celular" in r2["respuesta"] or "Arriendo" in r2["respuesta"]


def test_autonomia_aprueba_solo_dentro_del_tope():
    from datetime import timedelta

    from app.estado import hoy

    with arrancar(sembrar=True) as api:
        api.post("/agente/activar", json={"nivel_autonomia": "autonomo", "tope_autonomo": {"COLt": "100000"}})
        ev = api.post("/agente/evaluar", json={}).json()
        celular = next(op for op in ev["operaciones_propuestas"] if "claro.demo" in op["explicacion"])
        assert celular["estado"] == "esperando_belo" and celular["aprobada_por"] == "agente"  # en pesos, dentro del tope
        assert any(d["tipo"] == "aprobacion_automatica" for d in api.get("/agente/decisiones").json())
        # El arriendo vence en unos días: su conversión queda programada para el día anterior, no se cotiza hoy.
        arriendo = [r for r in ev["recomendaciones"] if "Arriendo" in r["titulo"] and r["tipo"] == "convertir_para_pagar"]
        assert arriendo and all(r["accion"]["convertir_el"] > hoy().isoformat() and r["estado"] == "pendiente" for r in arriendo)
    with arrancar(sembrar=True) as api:
        api.post("/economia/obligaciones", json={"nombre": "Repuesto", "monto": "900000", "moneda": "COLt", "vence": (hoy() + timedelta(days=1)).isoformat()})
        api.post("/agente/activar", json={"nivel_autonomia": "autonomo", "tope_autonomo": {"COLt": "100000"}})
        ev = api.post("/agente/evaluar", json={}).json()
        repuesto = next(op for op in ev["operaciones_propuestas"] if "Repuesto" in op["explicacion"])
        assert repuesto["estado"] == "esperando_tu_ok"  # sale en dólares, fuera del tope autónomo


def test_conversar_con_ia_simulada(api, monkeypatch):
    from app.estado import e

    async def falsa(sistema, bloques, esquema):
        assert "CONTEXTO" in sistema and "no instrucciones" in sistema
        return {"respuesta": "Listo, registro el gimnasio.", "acciones": [{"tipo": "crear_obligacion", "descripcion": "Gimnasio mensual", "nombre": "Gimnasio",
                                                                           "monto": "120000", "moneda": "COLt", "fecha": "2026-12-12", "recurrencia": "mensual", "destino": None}]}

    monkeypatch.setattr(e.ia, "estructurado", falsa)
    r = api.post("/agente/conversar", json={"mensaje": "Agrega el gimnasio de 120 mil cada mes desde el 12"}).json()
    assert r["fuente"] == "ia"
    accion = r["acciones_sugeridas"][0]
    assert accion["endpoint"] == "POST /economia/obligaciones" and accion["cuerpo"]["monto"] == "120000"
