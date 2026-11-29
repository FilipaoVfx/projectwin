"""Login con Belo: OAuth 2.1 con registro dinámico del cliente y PKCE.

Belo publica sus metadatos en https://b2b.belo.app/.well-known/oauth-protected-resource
(servidor de autorización: bifrost.belo.app). No hay client_id fijo: esta API se registra sola
con su URL de retorno y la persona inicia sesión en la página de Belo, nunca en la nuestra.
"""

import asyncio
import base64
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx

from .config import ajustes

VIDA_ESTADO_S = 1800  # el login en el celular puede tardar


class NoConectado(Exception):
    """No hay una cuenta Belo conectada (o el token ya no sirve)."""


def _leer(ruta: Path) -> dict | None:
    return json.loads(ruta.read_text()) if ruta.exists() else None


def _escribir_privado(ruta: Path, datos: dict) -> None:
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, indent=2))
    os.chmod(tmp, 0o600)
    tmp.replace(ruta)


class OAuthBelo:
    def __init__(self) -> None:
        a = ajustes()
        self.mcp_url = a.belo_mcp_url
        self.redirect_uri = a.oauth_redirect or a.url_publica.rstrip("/") + "/auth/callback"
        self.scopes_fijos = a.scopes.strip()
        self.ruta_cliente = a.dir_datos / "oauth_cliente.json"
        self.ruta_tokens = a.dir_datos / "oauth_tokens.json"
        self._pendientes: dict[str, dict] = {}
        self._meta: dict | None = None
        self._candado = asyncio.Lock()

    # ---------- descubrimiento y registro ----------

    async def metadatos(self) -> dict:
        if self._meta:
            return self._meta
        partes = urlsplit(self.mcp_url)
        origen = f"{partes.scheme}://{partes.netloc}"
        async with httpx.AsyncClient(timeout=15) as h:
            r = await h.get(f"{origen}/.well-known/oauth-protected-resource")
            r.raise_for_status()
            prm = r.json()
            emisor = prm["authorization_servers"][0].rstrip("/")
            r = await h.get(f"{emisor}/.well-known/oauth-authorization-server")
            r.raise_for_status()
            asm = r.json()
        self._meta = {
            "recurso": prm.get("resource", origen),
            "scopes_recurso": prm.get("scopes_supported", []),
            "scopes_as": asm.get("scopes_supported", []),
            "authorization_endpoint": asm["authorization_endpoint"],
            "token_endpoint": asm["token_endpoint"],
            "registration_endpoint": asm.get("registration_endpoint"),
        }
        return self._meta

    def _scopes(self, m: dict) -> str:
        if self.scopes_fijos and self.scopes_fijos != "todos":
            return self.scopes_fijos
        scopes = list(m["scopes_recurso"])
        if "offline_access" in m["scopes_as"]:
            scopes.append("offline_access")
        return " ".join(scopes)

    async def cliente(self) -> str:
        m = await self.metadatos()
        scope = self._scopes(m)
        guardado = _leer(self.ruta_cliente)
        # Si cambió la dirección de retorno o los permisos, el registro anterior no sirve.
        if guardado and guardado.get("redirect_uri") == self.redirect_uri and guardado.get("scope") == scope:
            return guardado["client_id"]
        if not m["registration_endpoint"]:
            raise RuntimeError("Belo no publica registro dinámico de clientes.")
        cuerpo = {
            "client_name": "Pulso · Hackathon 30X",
            "redirect_uris": [self.redirect_uri],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
            "scope": scope,
        }
        async with httpx.AsyncClient(timeout=15) as h:
            r = await h.post(m["registration_endpoint"], json=cuerpo)
        if r.status_code >= 400:
            raise RuntimeError(f"Belo rechazó el registro del cliente ({r.status_code}): {r.text[:300]}")
        datos = r.json()
        _escribir_privado(
            self.ruta_cliente,
            {"client_id": datos["client_id"], "redirect_uri": self.redirect_uri, "scope": scope, "registrado": time.time()},
        )
        return datos["client_id"]

    # ---------- flujo de autorización ----------

    async def url_autorizacion(self, volver: str | None = None) -> str:
        m = await self.metadatos()
        client_id = await self.cliente()
        verificador = secrets.token_urlsafe(64)
        reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
        estado = secrets.token_urlsafe(24)
        ahora = time.time()
        self._pendientes = {k: v for k, v in self._pendientes.items() if ahora - v["t"] < VIDA_ESTADO_S}
        self._pendientes[estado] = {"verificador": verificador, "t": ahora, "volver": volver}
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": self.redirect_uri,
            "code_challenge": reto,
            "code_challenge_method": "S256",
            "state": estado,
            "resource": m["recurso"],
        }
        scope = self._scopes(m)
        if scope:
            params["scope"] = scope
        return f"{m['authorization_endpoint']}?{urlencode(params)}"

    async def completar(self, codigo: str, estado: str) -> str | None:
        """Canjea el código por tokens. Devuelve la URL a la que hay que volver."""
        pendiente = self._pendientes.pop(estado, None)
        if not pendiente or time.time() - pendiente["t"] > VIDA_ESTADO_S:
            raise ValueError("La autorización no coincide o venció. Vuelve a conectar la cuenta.")
        m = await self.metadatos()
        await self._pedir_token(
            m,
            {
                "grant_type": "authorization_code",
                "code": codigo,
                "redirect_uri": self.redirect_uri,
                "client_id": await self.cliente(),
                "code_verifier": pendiente["verificador"],
                "resource": m["recurso"],
            },
        )
        return pendiente["volver"]

    async def _pedir_token(self, m: dict, datos: dict) -> dict:
        async with httpx.AsyncClient(timeout=15) as h:
            r = await h.post(m["token_endpoint"], data=datos)
        if r.status_code >= 400:
            raise RuntimeError(f"Belo no entregó el token ({r.status_code}): {r.text[:300]}")
        t = r.json()
        anterior = _leer(self.ruta_tokens) or {}
        guardar = {
            "access_token": t["access_token"],
            # Algunos servidores no repiten el refresh_token al renovar: se conserva el anterior.
            "refresh_token": t.get("refresh_token") or anterior.get("refresh_token"),
            "scope": t.get("scope") or anterior.get("scope"),
            "expira_en": time.time() + float(t["expires_in"]) if t.get("expires_in") else None,
            "obtenido": time.time(),
        }
        _escribir_privado(self.ruta_tokens, guardar)
        return guardar

    async def token(self) -> str:
        t = _leer(self.ruta_tokens)
        if not t:
            raise NoConectado()
        if t.get("expira_en") and t["expira_en"] - 60 < time.time():
            async with self._candado:
                t = _leer(self.ruta_tokens) or {}
                if t.get("expira_en") and t["expira_en"] - 60 < time.time():
                    if not t.get("refresh_token"):
                        raise NoConectado()
                    m = await self.metadatos()
                    try:
                        t = await self._pedir_token(
                            m,
                            {
                                "grant_type": "refresh_token",
                                "refresh_token": t["refresh_token"],
                                "client_id": await self.cliente(),
                                "resource": m["recurso"],
                            },
                        )
                    except RuntimeError as e:
                        raise NoConectado() from e
        return t["access_token"]

    def estado(self) -> dict:
        t = _leer(self.ruta_tokens)
        if not t:
            return {"conectado": False}
        return {
            "conectado": True,
            "scopes": (t.get("scope") or "").split(),
            "expira_en": t.get("expira_en"),
            "se_renueva_solo": bool(t.get("refresh_token")),
        }

    def desconectar(self) -> None:
        self.ruta_tokens.unlink(missing_ok=True)
