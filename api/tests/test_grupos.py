"""Ahorro grupal: libro del grupo, custodia, verificación de aportes, retiros por mayoría y salidas."""

from decimal import Decimal

import pytest

from conftest import arrancar


@pytest.fixture(scope="module")
def api():
    with arrancar(sembrar=True) as c:
        yield c


def grupo_demo(api):
    return next(g for g in api.get("/grupos").json() if g["nombre"] == "Vaca para Cartagena")


def test_saldo_y_quien_va_al_dia(api):
    g = grupo_demo(api)
    assert g["saldo"] == "350.00"  # 3×50 apartados míos + 3×50 de Ana + 50 de Camilo
    estado = {m["nombre"]: m for m in g["miembros"]}
    assert estado["Ana Restrepo"]["al_dia"] is True
    assert estado["Camilo Duque"]["al_dia"] is False
    assert estado["Sofía Gómez"]["estado"] == "invitado"
    assert g["custodio_soy_yo"] is True and g["metas"][0]["progreso_pct"] == "17.5"


def test_aceptar_invitacion(api):
    g = grupo_demo(api)
    g = api.post(f"/grupos/{g['id']}/aceptar", json={"token": "demo-sofia"}).json()
    assert next(m for m in g["miembros"] if m["nombre"] == "Sofía Gómez")["estado"] == "activo"
    assert api.post(f"/grupos/{g['id']}/aceptar", json={"token": "demo-sofia"}).status_code == 404


def test_aporte_de_otro_no_lee_belo_y_lo_confirma_el_administrador(api):
    """El ahorro grupal no existe en la app oficial de Belo: no lee el MCP; el aporte lo confirma el administrador."""
    g = grupo_demo(api)
    a = api.post(f"/grupos/{g['id']}/aportes", json={"miembro_id": "cam01", "monto": "50"}).json()["aporte"]
    assert a["estado"] == "por_verificar"
    api.post("/simulado/deposito", json={"moneda": "USDT", "monto": "50", "de": "camilo.demo"})
    aportes = {x["id"]: x for x in api.get(f"/grupos/{g['id']}/aportes").json()}
    assert aportes[a["id"]]["estado"] == "por_verificar"
    api.post(f"/grupos/{g['id']}/aportes/{a['id']}/confirmar").raise_for_status()
    aportes = {x["id"]: x for x in api.get(f"/grupos/{g['id']}/aportes").json()}
    assert aportes[a["id"]]["estado"] == "completado"


def test_mi_aporte_con_custodio_ajeno_es_una_operacion_real():
    with arrancar(sembrar=True) as api:
        g = api.post("/grupos", json={"nombre": "Regalo", "moneda": "USDT", "custodio_belotag": "ana.demo"}).json()
        r = api.post(f"/grupos/{g['id']}/aportes", json={"monto": "15"}).json()
        op_id = r["aporte"]["operacion_id"]
        assert r["aporte"]["estado"] == "esperando_tu_ok" and op_id
        op = api.post(f"/operaciones/{op_id}/aprobar").json()
        api.post(f"/simulado/transacciones/{op['belo']['transaction_id']}/aprobar")
        aporte = api.get(f"/grupos/{g['id']}/aportes").json()[0]
        assert aporte["estado"] == "completado"
        assert api.get(f"/grupos/{g['id']}").json()["saldo"] == "15.00"


def test_retiro_por_mayoria_prepara_la_transferencia(api):
    g = grupo_demo(api)
    assert api.post(f"/grupos/{g['id']}/retiros", json={"miembro_id": "ana01", "monto": "500", "motivo": "x"}).status_code == 422
    r = api.post(f"/grupos/{g['id']}/retiros", json={"miembro_id": "ana01", "monto": "40", "motivo": "Emergencia"}).json()
    assert r["estado"] == "pendiente_aprobacion"
    api.post(f"/grupos/{g['id']}/retiros/{r['id']}/votar", json={"miembro_id": "yo", "aprueba": True})
    r = api.post(f"/grupos/{g['id']}/retiros/{r['id']}/votar", json={"miembro_id": "cam01", "aprueba": True}).json()
    # Soy el custodio y Ana tiene belotag: se prepara la transferencia, que igual espera mi OK.
    assert r["estado"] == "esperando_tu_ok" and r["operacion_id"]


def test_optimizar_y_proyeccion(api):
    g = grupo_demo(api)
    plan = api.post(f"/grupos/{g['id']}/optimizar", json={}).json()
    assert Decimal(plan["requerido_por_periodo"]) > 0 and plan["plan"]
    fuentes = {p["nombre"]: p["fuente_capacidad"] for p in plan["plan"]}
    assert fuentes["Ana Restrepo"] == "declarada" and fuentes["Valentina Ríos"] == "gemelo"
    cuotas = {p["nombre"]: Decimal(p["aporte_por_periodo"]) for p in plan["plan"]}
    assert cuotas["Valentina Ríos"] - min(cuotas.values()) < Decimal(1) or any(p["al_tope"] for p in plan["plan"])
    assert sum(cuotas.values()) == pytest.approx(Decimal(plan["requerido_por_periodo"]), abs=Decimal("0.05")) or not plan["viable"]
    p = api.get(f"/grupos/{g['id']}/proyeccion").json()
    assert p["serie"] and isinstance(p["cumple"], bool) and p["explicacion"]


def test_salida_con_penalidad(api):
    g = grupo_demo(api)
    neto_ana = Decimal(next(m for m in api.get(f"/grupos/{g['id']}/miembros").json() if m["id"] == "ana01")["neto"])
    r = api.post(f"/grupos/{g['id']}/salir", json={"miembro_id": "ana01"}).json()
    assert Decimal(r["liquidacion"]) == neto_ana * Decimal("0.9")  # penalidad del 10 %
    assert r["miembro"]["estado"] == "saliendo" and r["retiro"]["estado"] == "pendiente_aprobacion"


def test_reglas_y_salida_prohibida(api):
    g = api.post("/grupos", json={"nombre": "Fijo", "moneda": "USDT"}).json()
    reglas = api.put(f"/grupos/{g['id']}/reglas", json={"aporte_minimo": "10", "frecuencia": "quincenal", "permite_salida": False}).json()
    assert reglas["frecuencia"] == "quincenal"
    r = api.post(f"/grupos/{g['id']}/salir", json={})
    assert r.status_code == 409 and r.json()["error"] == "salida_no_permitida"
