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
    # Dirección de retorno del login de Belo. Belo solo acepta http en localhost o dominios https que él autoriza;
    # si la API vive en otro dominio, usar http://localhost:<puerto>/auth/callback y completar con /auth/pegar.
    oauth_redirect: str = ""

    # Clave compartida con la interfaz (cabecera X-Pulso-Clave o ?clave=). Vacía = sin protección, solo en local.
    clave_api: str = ""
    cors_origenes: str = "*"

    # Fuera del repositorio: tokens, registro OAuth, pacto y operaciones.
    dir_datos: Path = Path("var")

    # Permisos que se piden a Belo. Van en el registro del cliente y en el login: Belo rechaza
    # («La aplicación envió un pedido que no es válido») si se piden permisos que el cliente no
    # registró, o los que una cuenta personal no puede dar (tarjetas, alcancías, usuarios finales).
    # Con «todos» se piden los que publica Belo.
    scopes: str = (
        "account:read transactions:read contacts:read transfers:read "
        "transfers:initiate swaps:execute offline_access"
    )

    # Si al aprobar la cotización cambió más que esto, se vuelve a pedir el OK.
    max_desvio_precio: Decimal = Decimal("0.02")
    intervalo_sondeo_s: float = 20
    simulado_demora_s: float = 2.0

    # Fechas de vencimientos, proyecciones y metas.
    zona_horaria: str = "America/Bogota"

    # IA: ninguna | api (API de Claude, ANTHROPIC_API_KEY) | cli (suscripción de Claude Code en la máquina).
    ia_proveedor: Literal["ninguna", "api", "cli"] = "ninguna"
    ia_modelo: str = "claude-opus-5-5"
    ia_esfuerzo: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    ia_timeout_s: float = 180

    # Sembrar datos de demostración (persona, obligaciones, facturas, un grupo) al arrancar en modo simulado.
    sembrar_demo: bool = True

    # Radar del stack: lee de Gmail los correos de cobro de servicios (ver app/stack y docs/stack.md).
    radar_activo: bool = True  # escucha solo si hay un token de Gmail en <dir_datos>/gmail
    radar_intervalo_s: float = 60
    radar_consulta: str = 'in:inbox (subject:"[pulso demo]" OR subject:"[parche]" OR subject:"pulso voto" OR subject:"pulso privado")'
    radar_lector: Literal["auto", "ia", "reglas"] = "auto"  # auto: IA y, si no hay, reglas

    # Funciones que NO existen en la app oficial de Belo (natillera, grupos, radar del stack): no leen el MCP. Su única
    # interacción con Belo es pedir una aprobación (cotizar + confirmar), que llega como notificación a la app oficial.
    # Con true, además concilian leyendo los movimientos de Belo (no recomendado: evita conflictos con la app oficial).
    mcp_lectura_funciones_propias: bool = False

    # Planificador de rutas de pago (app/rutas.py). Diferenciales estimados: Belo incluye su comisión en el precio.
    rutas_spread_local: str = "0.008"  # pesos ↔ dólar digital
    rutas_spread_estables: str = "0.002"  # USDT ↔ USDC
    rutas_horizonte_dias: int = 14
    agente_hora_pulso: str = "07:00"  # el Pulso personal del día (hora de Colombia)
    agente_pulso_activo: bool = True

    # Cerebro (app/cerebro.py): crítico + explicador con OpenAI. La clave va en OPENAI_API_KEY (fuera de git).
    cerebro_modelo: str = "gpt-5.5"
    cerebro_esfuerzo_critico: str = "medium"
    cerebro_esfuerzo_explicador: str = "low"
    cerebro_timeout_s: float = 180

    # Natillera (ver app/natillera y docs/natillera.md).
    natillera_enviar: bool = True  # escribir de verdad por Gmail (si está conectado); si no, queda en la bandeja de salida
    natillera_usura_ea: str = "0.2834"  # tasa de usura (E.A.) certificada por la Superfinanciera; actualizar cada mes
    natillera_usura_vigencia: str = "2026-11"
    natillera_tarjeta_ea: str = "0.2834"  # referencia aproximada de una tarjeta de crédito (al tope de usura), solo informativa
    natillera_hora_ciclo: str = "02:00"  # ciclo nocturno, hora de Colombia
    natillera_hora_resumen: str = "07:00"


@lru_cache
def ajustes() -> Ajustes:
    a = Ajustes()
    a.dir_datos.mkdir(parents=True, exist_ok=True)
    return a
