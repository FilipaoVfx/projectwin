"""Recorre el flujo completo contra el Belo simulado: cobro → propuesta → tu OK → firma en Belo → listo."""

import pytest

from app.belo import parsear_error
from app.formato import fmt
from conftest import CLAVE, arrancar


@pytest.fixture(scope="module")
def api():
    with arrancar(sembrar=False) as c:
        yield c


def saldo(api, moneda):
    return next(s for s in api.get("/cuenta/saldos", headers=CLAVE).json() if s["moneda"] == moneda)["disponible"]


def test_pide_clave(api):
    assert api.get("/cuenta/saldos", headers={"X-Pulso-Clave": "otra"}).status_code == 401
    assert api.get("/salud").json()["modo"] == "simulado"


def test_transferencia_de_punta_a_punta(api):
    antes = saldo(api, "USDT")
    r = api.post(
        "/operaciones",
        headers=CLAVE,
        json={"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "3", "motivo": "Mitad del hosting"},
    )
    assert r.status_code == 201, r.text
    op = r.json()
    assert op["estado"] == "esperando_tu_ok"
    assert "Enviar 3 USDT a ana.demo por belotag" in op["explicacion"]
    assert saldo(api, "USDT") == antes  # cotizar no mueve dinero

    op = api.post(f"/operaciones/{op['id']}/aprobar", headers=CLAVE).json()
    assert op["estado"] == "esperando_belo"
    assert op["belo"]["enlace_aprobacion"].endswith(op["belo"]["transaction_id"])
    assert saldo(api, "USDT") == antes  # tu OK tampoco: falta la firma en Belo

    api.post(f"/simulado/transacciones/{op['belo']['transaction_id']}/aprobar")
    op = api.get(f"/operaciones/{op['id']}", headers=CLAVE).json()
    assert op["estado"] == "completada", op["historial"]
    assert float(saldo(api, "USDT")) == pytest.approx(float(antes) - 3)


def test_conversion_y_explicacion(api):
    r = api.post(
        "/operaciones",
        headers=CLAVE,
        json={"tipo": "conversion", "par": "USDC/COLt", "lado": "SELL", "moneda_monto": "USDC", "monto": "2", "agente": "ruteador"},
    )
    op = r.json()
    assert op["estado"] == "esperando_tu_ok", op
    assert op["cotizacion"]["sale"] == [{"moneda": "USDC", "monto": "2.000000"}]
    assert op["cotizacion"]["entra"]["moneda"] == "COLt"
    assert op["explicacion"].startswith("Convertir 2 USDC en ")


def test_el_pacto_frena_lo_que_pasa_el_tope(api):
    op = api.post(
        "/operaciones",
        headers=CLAVE,
        json={"tipo": "transferencia", "destino": "desconocido", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "21"},
    ).json()
    assert op["estado"] == "bloqueada"
    assert "tope por operación es 20 USDT" in op["explicacion"]
    assert api.post(f"/operaciones/{op['id']}/aprobar", headers=CLAVE).status_code == 409


def test_sin_saldo_da_mensaje_claro(api):
    r = api.post(
        "/operaciones",
        headers=CLAVE,
        json={"tipo": "conversion", "par": "USDT/ARGt", "lado": "BUY", "moneda_monto": "ARGt", "monto": "1000"},
    )
    assert r.status_code == 422
    assert r.json()["mensaje"] == "No te alcanza el saldo para esta operación."


def test_rechazar_y_firma_rechazada_en_belo(api):
    cuerpo = {"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "1"}
    op = api.post("/operaciones", headers=CLAVE, json=cuerpo).json()
    assert api.post(f"/operaciones/{op['id']}/rechazar", headers=CLAVE).json()["estado"] == "rechazada"

    op = api.post("/operaciones", headers=CLAVE, json=cuerpo).json()
    op = api.post(f"/operaciones/{op['id']}/aprobar", headers=CLAVE).json()
    api.post(f"/simulado/transacciones/{op['belo']['transaction_id']}/rechazar")
    assert api.get(f"/operaciones/{op['id']}", headers=CLAVE).json()["estado"] == "rechazada_en_belo"


def test_consulta_directa_solo_lectura(api):
    assert api.post("/belo/consultar/belo_get_balances", headers=CLAVE, json={}).status_code == 200
    assert api.post("/belo/consultar/belo_confirm_transfer", headers=CLAVE, json={}).status_code == 403


def test_deposito_simulado_aparece_en_movimientos(api):
    api.post("/simulado/deposito", headers=CLAVE, json={"moneda": "USDT", "monto": "10", "de": "Cliente Miami LLC"})
    movs = api.get("/cuenta/movimientos", headers=CLAVE, params={"limite": 1}).json()["movimientos"]
    assert movs[0]["tipo"] == "deposit" and movs[0]["contraparte"] == "Cliente Miami LLC"


def test_errores_y_formato():
    err = parsear_error("Insufficient balance for this operation\nHint: Deposit funds\ncode: insufficient_funds")
    assert err.codigo == "insufficient_funds" and err.pista == "Deposit funds"
    assert fmt("1234567.891") == "1.234.568"
    assert fmt("19.9166") == "19,92"
    assert fmt("0.004183") == "0,004183"


def test_eventos_por_consulta_con_espera(api):
    cursor = api.get("/eventos/recientes", params={"desde": 0, "espera": 0}).json()["cursor"]
    api.post("/simulado/deposito", headers=CLAVE, json={"moneda": "USDT", "monto": "3", "de": "Prueba"})
    r = api.get("/eventos/recientes", params={"desde": cursor, "espera": 2}).json()
    assert any(ev["tipo"] == "movimiento" for ev in r["eventos"]) and r["cursor"] > cursor
    vacio = api.get("/eventos/recientes", params={"desde": r["cursor"], "espera": 0}).json()
    assert vacio["eventos"] == [] and vacio["cursor"] == r["cursor"]


def test_completar_login_valida_la_direccion(api):
    sin_codigo = api.post("/auth/completar", headers=CLAVE, json={"url": "http://localhost:8760/auth/callback"})
    assert sin_codigo.status_code == 422 and sin_codigo.json()["error"] == "url_invalida"
    vencido = api.post("/auth/completar", headers=CLAVE, json={"url": "http://localhost:8760/auth/callback?code=abc&amp;state=xyz"})
    assert vencido.status_code == 409 and vencido.json()["error"] == "login_vencido"
    assert "Conectar tu cuenta Belo" in api.get("/auth/pegar").text


def test_conectar_corto_no_pide_clave_y_en_simulado_no_aplica():
    with arrancar(sembrar=False) as c:
        r = c.get("/conectar", headers={"X-Pulso-Clave": ""}, follow_redirects=False)
        assert r.status_code == 400
        assert r.json()["error"] == "modo_simulado"


def test_saldos_con_la_forma_real_de_belo():
    from app.belo import normalizar_saldos, tasa_anual

    assert tasa_anual("3.32%") == "0.0332"
    assert tasa_anual("0.10") == "0.1"
    assert tasa_anual(None) is None and tasa_anual("n/d") is None
    # Forma observada el 28 nov 2026 con una cuenta real (valores en cero).
    crudo = {"data": [{"currencyCode": "USDT", "name": "Tether USD", "type": "stablecoin", "decimals": 6, "available": "0.000000",
                       "earned": {"total": "0.000000", "today": "0.000000", "month": "0.000000"},
                       "yield": {"rate": "3.32%", "extraYield": "6.67%", "totalYield": "10.00%"}}]}
    s = normalizar_saldos(crudo)[0]
    assert (s["rendimiento_anual"], s["rendimiento_base"], s["rendimiento_extra"]) == ("0.1", "0.0332", "0.0667")


def test_error_de_belo_dentro_de_grupos_de_excepciones():
    from app.belo import ErrorBelo, _buscar

    err = ErrorBelo("insufficient_funds", "Insufficient balance for this operation", None)
    grupo = BaseExceptionGroup("tarea", [BaseExceptionGroup("sesion", [err])])
    assert _buscar(grupo, ErrorBelo) is err and _buscar(ValueError("x"), ErrorBelo) is None
