"""Arranque de la API para pruebas: siempre modo simulado, sin IA y con datos en una carpeta temporal."""

import os
import tempfile

from fastapi.testclient import TestClient

CLAVE = {"X-Pulso-Clave": "clave-de-prueba"}


def arrancar(sembrar: bool) -> TestClient:
    """Devuelve un cliente sobre una API recién creada (cada llamada empieza de cero)."""
    os.environ.update(
        PULSO_MODO="simulado",
        PULSO_DIR_DATOS=tempfile.mkdtemp(prefix="pulso-test-"),
        PULSO_SIMULADO_DEMORA_S="0",
        PULSO_INTERVALO_SONDEO_S="3600",
        PULSO_CLAVE_API="clave-de-prueba",
        PULSO_SEMBRAR_DEMO="true" if sembrar else "false",
        PULSO_IA_PROVEEDOR="ninguna",
        PULSO_AGENTE_PULSO_ACTIVO="false",
    )
    from app.config import ajustes

    ajustes.cache_clear()
    from app.main import app

    return TestClient(app, headers=CLAVE)
