"""Gemelo digital económico con la persona de la demo (Valentina, moneda base COLt)."""

from datetime import date
from decimal import Decimal

import pytest

from app.economia import ocurrencias, sumar_meses
from conftest import arrancar


@pytest.fixture(scope="module")
def api():
    with arrancar(sembrar=True) as c:
        yield c


def D(x):
    return Decimal(str(x))


def test_recurrencias():
    assert sumar_meses(date(2027, 1, 31), 1) == date(2027, 2, 28)
    mensual = ocurrencias(date(2026, 12, 5), "mensual", date(2026, 12, 1), date(2027, 2, 28))
    assert mensual == [date(2026, 12, 5), date(2027, 1, 5), date(2027, 2, 5)]
    assert ocurrencias(date(2026, 12, 1), "quincenal", date(2026, 12, 1), date(2026, 12, 31)) == [date(2026, 12, 1), date(2026, 12, 16), date(2026, 12, 31)]
    assert ocurrencias(date(2026, 12, 5), "unica", date(2027, 1, 1), date(2027, 2, 1)) == []


def test_resumen_consolida_en_moneda_base(api):
    r = api.get("/economia/resumen").json()
    assert r["moneda_base"] == "COLt"
    assert r["obligaciones_30_dias"]["proxima"]["concepto"] == "Plan de celular"
    assert {s["moneda"] for s in r["saldos"]} >= {"USDT", "USDC", "COLt"}
    assert isinstance(r["total"], str)  # los montos viajan como texto


def test_disponibilidad_cuadra(api):
    d = api.get("/economia/disponibilidad", params={"dias": 30}).json()
    comprometido = sum(D(v) for v in d["comprometido"].values())
    assert D(d["libre"]) - D(d["faltante"]) == pytest.approx(D(d["total"]) - comprometido, abs=Decimal("0.05"))
    assert "Lo realmente libre" in d["explicacion"] or "Te faltan" in d["explicacion"]


def test_proyeccion_serie_completa(api):
    p = api.get("/economia/proyeccion", params={"dias": 20}).json()
    assert len(p["serie"]) == 21
    assert p["resumen"]["saldo_final"] == p["serie"][-1]["saldo"]


def test_escenarios_recomienda_el_menos_riesgoso(api):
    r = api.post("/economia/escenarios", json={"dias": 30, "escenarios": [
        {"nombre": "Portátil carísimo", "cambios": [{"tipo": "gasto_unico", "monto": "20000000", "moneda": "COLt", "fecha": date.today().isoformat()}]},
        {"nombre": "Audífonos", "cambios": [{"tipo": "gasto_unico", "monto": "200000", "moneda": "COLt", "fecha": date.today().isoformat()}]},
    ]}).json()
    assert r["escenarios"][0]["nombre"].startswith("Actual")
    assert r["recomendado"] == "Audífonos"
    caro = next(x for x in r["escenarios"] if x["nombre"] == "Portátil carísimo")
    assert caro["resumen"]["dias_en_negativo"] > 0 and caro["alertas"]


def test_optimizar_reparte_todo_en_orden(api):
    r = api.post("/economia/optimizar", json={"monto": "1200", "moneda": "USDT"}).json()
    tipos = [a["tipo"] for a in r["asignaciones"]]
    assert tipos.index("obligacion") < tipos.index("colchon") < tipos.index("meta")
    total = sum(D(a["monto_base"]) for a in r["asignaciones"])
    assert total == pytest.approx(D(r["recursos"]), abs=Decimal("0.05"))
    assert any(s["tipo"] == "conversion_justo_a_tiempo" for s in r["sugerencias"]) or r["cubre_todo"]


def test_crud_obligacion(api):
    o = api.post("/economia/obligaciones", json={"nombre": "Gimnasio", "monto": "120000", "moneda": "COLt", "vence": "2026-12-12", "recurrencia": "mensual"}).json()
    assert o["estado"] == "pendiente" and o["origen"] == "manual"
    o = api.put(f"/economia/obligaciones/{o['id']}", json={"monto": "130000"}).json()
    assert o["monto"] == "130000"
    o = api.post(f"/economia/obligaciones/{o['id']}/pagada", params={"fecha": "2026-12-12"}).json()
    assert "2026-12-12" in o["pagadas"] and o["estado"] == "pendiente"  # recurrente: sigue viva
    assert api.delete(f"/economia/obligaciones/{o['id']}").status_code == 204
    falta = api.get(f"/economia/obligaciones/{o['id']}")
    assert falta.status_code == 404 and falta.json()["mensaje"].startswith("No existe la obligación")


def test_metas_y_eventos(api):
    m = api.post("/economia/metas", json={"nombre": "Portátil", "monto_objetivo": "1200", "moneda": "USDT", "fecha_objetivo": "2027-06-01"}).json()
    assert m["progreso"]["progreso_pct"] == "0.0" and D(m["progreso"]["aporte_mensual_requerido"]) > 0
    ev = api.post("/economia/eventos", json={"tipo": "gasto", "descripcion": "Almuerzo con cliente", "monto": "60000", "moneda": "COLt"}).json()
    lista = api.get("/economia/eventos").json()
    assert any(x["id"] == ev["id"] for x in lista)
    assert any(x["fuente"] == "belo" for x in lista)  # también trae movimientos de Belo


def test_validacion_de_montos(api):
    r = api.post("/economia/obligaciones", json={"nombre": "X", "monto": "12,5", "moneda": "COLt", "vence": "2026-12-01"})
    assert r.status_code == 422
