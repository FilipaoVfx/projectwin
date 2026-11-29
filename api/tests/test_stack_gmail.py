"""Autorización de Gmail del radar: enlace con PKCE y los dos permisos, y validaciones al completar (sin red)."""

import json
from urllib.parse import parse_qs, urlparse

import pytest

from app.stack import gmail


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    cliente = tmp_path / "cliente.json"
    cliente.write_text(json.dumps({"web": {"client_id": "id-de-prueba", "client_secret": "secreto"}}))
    monkeypatch.setenv("PULSO_GMAIL_CLIENTE", str(cliente))
    monkeypatch.setenv("PULSO_GMAIL_CUENTA", "persona@ejemplo.com")
    monkeypatch.setenv("PULSO_DIR_DATOS", str(tmp_path))
    return tmp_path


def test_enlace_pide_leer_y_enviar_con_pkce_y_admite_varios_logins(entorno):
    q = parse_qs(urlparse(gmail.enlace()).query)
    assert set(q["scope"][0].split()) == {gmail.LEER, gmail.ENVIAR}
    assert q["redirect_uri"] == [gmail.REDIRECCION] and q["code_challenge_method"] == ["S256"]
    assert q["access_type"] == ["offline"] and q["login_hint"] == ["persona@ejemplo.com"]
    gmail.enlace()
    pendientes = json.loads((entorno / "gmail" / "pendiente.json").read_text())
    assert len(pendientes) == 2 and q["state"][0] in pendientes
    assert oct((entorno / "gmail" / "pendiente.json").stat().st_mode)[-3:] == "600"


def test_completar_rechaza_direcciones_incompletas_o_ajenas(entorno):
    gmail.enlace()
    with pytest.raises(gmail.ErrorGmail, match="code y state"):
        gmail.completar("http://localhost:8765/gmail/callback?state=x")
    with pytest.raises(gmail.ErrorGmail, match="no corresponde"):
        gmail.completar("http://localhost:8765/gmail/callback?state=otro&code=abc")
    with pytest.raises(gmail.ErrorGmail, match="access_denied"):
        gmail.completar("http://localhost:8765/gmail/callback?error=access_denied")


def test_sin_cliente_configurado_da_un_error_claro(tmp_path, monkeypatch):
    monkeypatch.setenv("PULSO_GMAIL_CLIENTE", str(tmp_path / "no-existe.json"))
    monkeypatch.setenv("PULSO_DIR_DATOS", str(tmp_path))
    with pytest.raises(gmail.ErrorGmail, match="cliente OAuth"):
        gmail.enlace()


def test_simular_envio_no_toca_gmail(entorno):
    from datetime import date

    salida = gmail.enviar_recibos(date(2026, 11, 29), escenario="pago_fallido", simular=True)
    assert [x["enviado"] for x in salida] == [False] and "VPS" in salida[0]["asunto"]
