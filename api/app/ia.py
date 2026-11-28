"""Capa de IA: interpreta (facturas, textos, correos, calendarios) y conversa. No decide ni mueve plata.

Principio de diseño: **la IA interpreta y explica; las reglas deciden.** Todo lo que sale de aquí
es una propuesta estructurada que después pasa por el pacto y por el OK de la persona.

Proveedores (`PULSO_IA_PROVEEDOR`):
- `ninguna`: sin IA. Las rutas que la necesitan responden 503 `ia_no_configurada` o usan su
  intérprete de respaldo (reglas simples) cuando lo tienen.
- `api`: API de Claude con el SDK oficial (`anthropic`). Usa `ANTHROPIC_API_KEY` o un perfil de
  `ant auth login`. Activa el respaldo del servidor ante rechazos (`fallbacks: "default"`).
- `cli`: el CLI de Claude Code con la suscripción de la máquina (`claude --print`), sin herramientas,
  sin MCP y sin sesión persistente. Útil para la demo cuando no hay clave de API.

Ambos devuelven JSON validado contra un esquema (salida estructurada).
"""

import asyncio
import json
import logging
import os
import shutil
import tempfile

log = logging.getLogger("pulso.ia")


class IANoDisponible(Exception):
    """No hay proveedor de IA configurado."""


class ErrorIA(Exception):
    """La IA no pudo responder (red, cuota, rechazo o respuesta inválida)."""


def bloque_texto(texto: str) -> dict:
    return {"type": "text", "text": texto}


def bloque_archivo(tipo_mime: str, datos_b64: str) -> dict:
    """Imagen (png, jpeg, webp, gif) o PDF, en base64 sin saltos de línea."""
    if tipo_mime == "application/pdf":
        return {"type": "document", "source": {"type": "base64", "media_type": tipo_mime, "data": datos_b64}}
    return {"type": "image", "source": {"type": "base64", "media_type": tipo_mime, "data": datos_b64}}


class IA:
    def __init__(self, proveedor: str, modelo: str, esfuerzo: str, timeout_s: float) -> None:
        self.proveedor = proveedor
        self.modelo = modelo
        self.esfuerzo = esfuerzo
        self.timeout_s = timeout_s

    @property
    def disponible(self) -> bool:
        if self.proveedor == "api":
            return True
        if self.proveedor == "cli":
            return shutil.which("claude") is not None
        return False

    def describir(self) -> dict:
        return {"proveedor": self.proveedor, "modelo": self.modelo if self.disponible else None, "disponible": self.disponible}

    async def estructurado(self, sistema: str, bloques: list[dict], esquema: dict) -> dict:
        """Una llamada: instrucciones + contenido (texto, imágenes o PDF) → JSON que cumple `esquema`."""
        if not self.disponible:
            raise IANoDisponible()
        if self.proveedor == "api":
            return await self._api(sistema, bloques, esquema)
        return await self._cli(sistema, bloques, esquema)

    # ---------- API de Claude ----------

    async def _api(self, sistema: str, bloques: list[dict], esquema: dict) -> dict:
        import anthropic

        cliente = anthropic.AsyncAnthropic(timeout=self.timeout_s)
        try:
            respuesta = await cliente.beta.messages.create(
                model=self.modelo,
                max_tokens=16000,
                system=sistema,
                messages=[{"role": "user", "content": bloques}],
                output_config={"effort": self.esfuerzo, "format": {"type": "json_schema", "schema": esquema}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as e:
            raise ErrorIA("La clave de la API de Claude no es válida.") from e
        except anthropic.RateLimitError as e:
            raise ErrorIA("La API de Claude pidió esperar (límite de uso). Intenta en un momento.") from e
        except anthropic.APIStatusError as e:
            raise ErrorIA(f"La API de Claude respondió {e.status_code}.") from e
        except anthropic.APIConnectionError as e:
            raise ErrorIA("No hubo conexión con la API de Claude.") from e
        if respuesta.stop_reason == "refusal":
            raise ErrorIA("La IA declinó procesar este contenido.")
        if respuesta.stop_reason == "max_tokens":
            raise ErrorIA("La respuesta de la IA quedó incompleta.")
        texto = next((b.text for b in respuesta.content if b.type == "text"), "")
        try:
            return json.loads(texto)
        except json.JSONDecodeError as e:
            raise ErrorIA("La IA devolvió un JSON inválido.") from e

    # ---------- CLI de Claude Code (suscripción) ----------

    async def _cli(self, sistema: str, bloques: list[dict], esquema: dict) -> dict:
        comando = [
            "claude", "--print",
            "--model", self.modelo,
            "--effort", self.esfuerzo,
            "--input-format", "stream-json",
            "--output-format", "stream-json", "--verbose",
            "--system-prompt", sistema,
            "--exclude-dynamic-system-prompt-sections",
            "--allowed-tools", "",
            "--setting-sources", "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--json-schema", json.dumps(esquema),
        ]
        # La suscripción, no una clave de API; y sin heredar marcas de una sesión de Claude Code que la llame.
        entorno = {k: v for k, v in os.environ.items() if k not in {"ANTHROPIC_API_KEY", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"}}
        entrada = json.dumps({"type": "user", "message": {"role": "user", "content": bloques}}) + "\n"
        with tempfile.TemporaryDirectory(prefix="pulso-ia-") as carpeta:
            proceso = await asyncio.create_subprocess_exec(
                *comando,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=entorno,
                cwd=carpeta,
            )
            try:
                salida, errores = await asyncio.wait_for(proceso.communicate(entrada.encode()), self.timeout_s)
            except TimeoutError as e:
                proceso.kill()
                raise ErrorIA(f"La IA tardó más de {int(self.timeout_s)} s.") from e
        return self._leer_stream(salida.decode(errors="replace"), errores.decode(errors="replace"))

    @staticmethod
    def _leer_stream(salida: str, errores: str) -> dict:
        textos: list[str] = []
        resultado: dict | None = None
        for linea in salida.splitlines():
            try:
                evento = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if evento.get("type") == "assistant":
                for bloque in evento.get("message", {}).get("content", []):
                    if bloque.get("type") == "text":
                        textos.append(bloque["text"])
            elif evento.get("type") == "result":
                resultado = evento
        if resultado is None:
            log.warning("CLI sin evento result. stderr: %s", errores[-500:])
            raise ErrorIA("La IA no respondió.")
        if resultado.get("is_error"):
            raise ErrorIA(f"La IA respondió con error: {str(resultado.get('result'))[:200]}")
        if isinstance(resultado.get("structured_output"), dict):
            return resultado["structured_output"]
        for candidato in (resultado.get("result"), "".join(textos)):
            if isinstance(candidato, str) and candidato.strip():
                texto = candidato.strip().removeprefix("```json").removesuffix("```").strip()
                try:
                    return json.loads(texto)
                except json.JSONDecodeError:
                    continue
        raise ErrorIA("La IA devolvió un JSON inválido.")
