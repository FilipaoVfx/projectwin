"""Ajustes de la API intermedia. Todo se lee de variables PULSO_* o del archivo .env."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PULSO_", extra="ignore")

    # "simulado" imita el MCP de Belo con las mismas herramientas; "real" habla con Belo (dinero real).
    modo: Literal["simulado", "real"] = "simulado"
    belo_mcp_url: str = "https://b2b.belo.app/mcp"

    # URL pública de esta API: Belo redirige aquí después del login (…/auth/callback).
    url_publica: str = "http://localhost:8760"
    # A dónde volver después de conectar la cuenta (la interfaz).
    url_ui: str = "http://localhost:5173"

    # Clave compartida con la interfaz (cabecera X-Pulso-Clave o ?clave=). Vacía = sin protección, solo en local.
    clave_api: str = ""
    cors_origenes: str = "*"

    # Fuera del repositorio: tokens, registro OAuth, pacto y operaciones.
    dir_datos: Path = Path("var")

    # Vacío = los permisos que publica Belo + offline_access (para renovar el token sin volver a entrar).
    scopes: str = ""

    # Si al aprobar la cotización cambió más que esto, se vuelve a pedir el OK.
    max_desvio_precio: Decimal = Decimal("0.02")
    intervalo_sondeo_s: float = 20
    simulado_demora_s: float = 2.0


@lru_cache
def ajustes() -> Ajustes:
    a = Ajustes()
    a.dir_datos.mkdir(parents=True, exist_ok=True)
    return a
