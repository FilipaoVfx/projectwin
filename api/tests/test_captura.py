"""Captura inteligente (con y sin IA) e inflación personal."""

import base64
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.ia import IA
from conftest import arrancar


@pytest.fixture(scope="module")
def api():
    with arrancar(sembrar=True) as c:
        yield c


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def test_factura_manual_registra_precios_y_obligacion(api):
    vence = (date.today() + timedelta(days=12)).isoformat()
    r = api.post("/captura/factura", json={"datos": {
        "emisor": "EPM", "fecha": date.today().isoformat(), "vencimiento": vence, "moneda": "COP", "total": "185400",
        "categoria": "servicios", "es_cuenta_por_pagar": True, "referencia_pago": "778899",
        "items": [{"descripcion": "Energía", "producto_normalizado": "energia", "cantidad": "1", "unidad": "mes", "precio_unitario": "185400", "total": "185400"}]}})
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    assert cuerpo["factura"]["moneda"] == "COLt"  # COP → COLt
    assert cuerpo["precios_registrados"] == 1
    assert cuerpo["obligacion"]["vence"] == vence and cuerpo["obligacion"]["prioridad"] == "alta"


def test_factura_sin_ia_pide_configurarla(api):
    r = api.post("/captura/factura", json={"archivo_base64": base64.b64encode(PNG).decode(), "tipo_mime": "image/png"})
    assert r.status_code == 503 and r.json()["error"] == "ia_no_configurada"
    r = api.post("/captura/factura", files={"archivo": ("f.png", PNG, "image/png")})
    assert r.status_code == 503
    r = api.post("/captura/factura", files={"archivo": ("f.txt", b"hola", "text/plain")})
    assert r.status_code == 415


def test_factura_con_ia_simulada(api, monkeypatch):
    from app.estado import e

    async def falsa(sistema, bloques, esquema):
        assert bloques[0]["type"] == "image" and bloques[0]["source"]["media_type"] == "image/png"
        return {"emisor": "Tienda D1", "identificacion_emisor": None, "fecha": date.today().isoformat(), "vencimiento": None, "moneda": "COP", "total": "9300",
                "referencia_pago": None, "categoria": "supermercado", "es_cuenta_por_pagar": False, "notas": None,
                "items": [{"descripcion": "LECHE ENTERA 1L", "producto_normalizado": "leche entera", "cantidad": "2", "unidad": "un", "precio_unitario": "4650", "total": "9300"}]}

    monkeypatch.setattr(e.ia, "estructurado", falsa)
    r = api.post("/captura/factura", files={"archivo": ("d1.png", PNG, "image/png")}).json()
    assert r["factura"]["origen"] == "captura_factura_ia" and r["obligacion"] is None
    assert r["factura"]["archivo"]["sha256"]


def test_texto_actualiza_el_arriendo(api):
    r = api.post("/captura/texto", json={"texto": "El arriendo sube a 1.250.000 desde enero. Me pagan 500 USD el 18/12/2026."}).json()
    assert r["fuente"] == "reglas"
    descripciones = " | ".join(a["descripcion"] for a in r["aplicados"])
    assert "1.200.000 → 1.250.000" in descripciones and "500 USDT" in descripciones


def test_texto_incompleto_queda_pendiente(api):
    r = api.post("/captura/texto", json={"texto": "Tengo que pagar la matrícula"}).json()
    assert r["aplicados"] == [] and r["pendientes_de_confirmar"][0]["falta"]


def test_correo(api):
    r = api.post("/captura/correo", json={"asunto": "Tu factura", "remitente": "isp@x.com", "cuerpo": "Debes pagar $89.900 el 10/12/2026"}).json()
    assert any("89.900" in a["descripcion"] for a in r["aplicados"])


def test_calendario_ics(api):
    dia = (date.today() + timedelta(days=20)).strftime("%Y%m%d")
    ics = f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Renovación SOAT\nDTSTART;VALUE=DATE:{dia}\nEND:VEVENT\nBEGIN:VEVENT\nSUMMARY:Reunión de equipo\nDTSTART:{dia}T150000Z\nEND:VEVENT\nEND:VCALENDAR"
    r = api.post("/captura/calendario", json={"ics": ics}).json()
    tipos = {ev["titulo"]: ev["tipo"] for ev in r["eventos"]}
    assert tipos["Renovación SOAT"] == "renovacion" and tipos["Reunión de equipo"] == "ninguno"
    assert r["pendientes_de_confirmar"][0]["falta"] == ["monto"]


def test_inflacion_personal_coincide_con_laspeyres(api):
    precios = api.get("/consumo/precios").json()["productos"]
    cesta = api.get("/consumo/cesta", params={"meses": 6}).json()
    assert sum(Decimal(i["peso"]) for i in cesta["items"]) == pytest.approx(Decimal(1), abs=Decimal("0.001"))
    inflacion = api.get("/consumo/inflacion", params={"meses": 6}).json()
    pesos = {i["producto"]: Decimal(i["peso"]) for i in cesta["items"]}
    relativos = {p["producto"]: Decimal(p["ultimo_precio"]) / Decimal(p["primer_precio"]) for p in precios if p["observaciones"] > 1}
    cubierto = sum(pesos[p] for p in relativos)
    esperado = sum(pesos[p] * r for p, r in relativos.items()) / cubierto
    assert Decimal(inflacion["variacion_pct"]) == pytest.approx((esperado - 1) * 100, abs=Decimal("0.01"))
    assert Decimal(inflacion["variacion_pct"]) > 0 and inflacion["explicacion"].startswith("Lo que compras subió")


def test_productos_y_facturas(api):
    productos = {p["producto"]: p for p in api.get("/consumo/productos").json()}
    assert productos["huevos"]["veces"] == 4
    serie = api.get("/consumo/precios", params={"producto": "Huevos"}).json()["serie"]
    assert [s["precio_unitario"] for s in serie] == ["16500.00", "17200.00", "17900.00", "18500.00"]
    facturas = api.get("/consumo/facturas").json()
    assert facturas == sorted(facturas, key=lambda f: f["fecha"], reverse=True)


def test_lectura_del_stream_del_cli():
    salida = '{"type":"assistant","message":{"content":[{"type":"text","text":"{\\"a\\": 1}"}]}}\n{"type":"result","is_error":false,"result":"","structured_output":{"a":2}}\n'
    assert IA._leer_stream(salida, "") == {"a": 2}
    sin_estructura = '{"type":"assistant","message":{"content":[{"type":"text","text":"{\\"a\\": "}]}}\n{"type":"assistant","message":{"content":[{"type":"text","text":"3}"}]}}\n{"type":"result","is_error":false,"result":""}\n'
    assert IA._leer_stream(sin_estructura, "") == {"a": 3}


def test_agrupacion_por_moneda_no_mezcla(api):
    agrupado = defaultdict(set)
    for p in api.get("/consumo/productos").json():
        agrupado[p["producto"]].add(p["moneda"])
    assert all(len(m) == 1 for m in agrupado.values())
