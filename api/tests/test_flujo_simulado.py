"""Recorre el flujo completo contra el Belo simulado: cobro → propuesta → tu OK → firma en Belo → listo."""

import os
import tempfile

os.environ.update(
    PULSO_MODO="simulado",
    PULSO_DIR_DATOS=tempfile.mkdtemp(prefix="pulso-test-"),
    PULSO_SIMULADO_DEMORA_S="0",
    PULSO_INTERVALO_SONDEO_S="3600",
    PULSO_CLAVE_API="clave-de-prueba",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.belo import parsear_error  # noqa: E402
from app.formato import fmt  # noqa: E402
from app.main import app  # noqa: E402

CLAVE = {"X-Pulso-Clave": "clave-de-prueba"}


@pytest.fixture(scope="module")
def api():
    with TestClient(app) as c:
        yield c


def saldo(api, moneda):
    return next(s for s in api.get("/cuenta/saldos", headers=CLAVE).json() if s["moneda"] == moneda)["disponible"]


def test_pide_clave(api):
    assert api.get("/cuenta/saldos").status_code == 401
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
