"""Gmail para el radar del stack: autorización (leer y enviar) y envío de los recibos de demostración a la misma cuenta.

La autorización usa el cliente OAuth «web» del proyecto de Google Cloud del equipo. Google solo vuelve a las
direcciones registradas en ese cliente; la de Pulso es `http://localhost:8765/gmail/callback`, que no carga: se copia
la dirección completa y se pega en `completar` (igual que el login de Belo).

Uso:
    python -m app.stack.gmail conectar                 # imprime el enlace de autorización (vale 30 min)
    python -m app.stack.gmail completar "<dirección>"  # guarda el token (permisos 600)
    python -m app.stack.gmail estado
    python -m app.stack.gmail enviar [--hoy AAAA-MM-DD] [--servicio supabase] [--escenario pago_fallido] [--limite 3] [--repetir] [--simular]

Variables: PULSO_GMAIL_CLIENTE (JSON del cliente OAuth), PULSO_GMAIL_CUENTA (cuenta esperada), PULSO_DIR_DATOS.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from .generador import PERFILES, asunto, correo

LEER = "https://www.googleapis.com/auth/gmail.readonly"
ENVIAR = "https://www.googleapis.com/auth/gmail.send"
REDIRECCION = "http://localhost:8765/gmail/callback"
AUTORIZAR = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"  # fija: un archivo no puede desviar el refresh token a otro servidor
API = "https://gmail.googleapis.com/gmail/v1/users/me"
VIDA_PENDIENTE_S = 1800


class ErrorGmail(RuntimeError):
    """Mensaje para la persona, sin tokens ni cuerpos de respuesta."""


def _dir() -> Path:
    d = Path(os.environ.get("PULSO_GMAIL_DIR") or Path(os.environ.get("PULSO_DIR_DATOS", "var")) / "gmail")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def _guardar(ruta: Path, datos: dict) -> None:
    tmp = ruta.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(datos, f, indent=2)
    tmp.replace(ruta)


def _leer(ruta: Path) -> dict | None:
    return json.loads(ruta.read_text()) if ruta.exists() else None


def cliente() -> dict:
    ruta = Path(os.environ.get("PULSO_GMAIL_CLIENTE", str(_dir() / "cliente.json")))
    try:
        c = json.loads(ruta.read_text())
        c = c.get("web") or c.get("installed") or c
        return {"client_id": c["client_id"], "client_secret": c["client_secret"]}
    except (OSError, KeyError, ValueError):
        raise ErrorGmail(f"Falta el cliente OAuth de Google en {ruta} (PULSO_GMAIL_CLIENTE).") from None


def cuenta_esperada() -> str:
    return os.environ.get("PULSO_GMAIL_CUENTA", "").strip().lower()


# ---------- autorización ----------


def enlace() -> str:
    c = cliente()
    verificador = secrets.token_urlsafe(64)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    estado = secrets.token_urlsafe(24)
    # Varios logins pueden estar abiertos a la vez (por ejemplo, si una vista previa abrió el enlace antes): se guardan todos.
    ahora = time.time()
    pendientes = {k: v for k, v in (_leer(_dir() / "pendiente.json") or {}).items() if isinstance(v, dict) and ahora - v.get("t", 0) < VIDA_PENDIENTE_S}
    pendientes[estado] = {"verificador": verificador, "t": ahora}
    _guardar(_dir() / "pendiente.json", pendientes)
    params = {
        "client_id": c["client_id"], "redirect_uri": REDIRECCION, "response_type": "code", "scope": f"{LEER} {ENVIAR}",
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "false",
        "code_challenge": reto, "code_challenge_method": "S256", "state": estado,
    }
    if cuenta_esperada():
        params["login_hint"] = cuenta_esperada()
    return f"{AUTORIZAR}?{urlencode(params)}"


def completar(direccion: str) -> dict:
    q = parse_qs(urlparse(direccion.strip()).query)
    if q.get("error"):
        raise ErrorGmail(f"Google no autorizó: {q['error'][0]}.")
    codigo, estado = (q.get("code") or [""])[0], (q.get("state") or [""])[0]
    if not codigo or not estado:
        raise ErrorGmail("La dirección no trae code y state: copia la dirección completa de la barra.")
    p = (_leer(_dir() / "pendiente.json") or {}).get(estado)
    if not isinstance(p, dict) or time.time() - p["t"] > VIDA_PENDIENTE_S:
        raise ErrorGmail("Ese login no corresponde al último enlace o venció. Pide uno nuevo con «conectar».")
    c = cliente()
    r = httpx.post(TOKEN, data={**c, "code": codigo, "code_verifier": p["verificador"], "grant_type": "authorization_code",
                                "redirect_uri": REDIRECCION}, timeout=20)
    if r.status_code != 200:
        raise ErrorGmail(f"Google no entregó el token ({r.status_code}). Pide un enlace nuevo.")
    t = r.json()
    otorgados = set(t.get("scope", "").split())
    if not t.get("refresh_token") or not {LEER, ENVIAR} <= otorgados:
        raise ErrorGmail("Faltan permisos: hay que aceptar leer y enviar correos.")
    # Se verifica la cuenta ANTES de guardar: un login con otra cuenta no deja token.
    perfil = httpx.get(API + "/profile", headers={"Authorization": f"Bearer {t['access_token']}"}, timeout=20).json()
    cuenta = perfil.get("emailAddress", "").lower()
    if cuenta_esperada() and cuenta != cuenta_esperada():
        raise ErrorGmail("Autorizaste otra cuenta de Gmail. No se guardó nada.")
    _guardar(_dir() / "token.json", {"refresh_token": t["refresh_token"], "scope": t["scope"], "cuenta": cuenta, "creado": time.time()})
    (_dir() / "pendiente.json").unlink(missing_ok=True)
    return {"cuenta": cuenta, "permisos": sorted(otorgados)}


# ---------- cliente ----------


class Gmail:
    def __init__(self) -> None:
        self._acceso, self._vence = "", 0.0

    def _token(self) -> str:
        if self._acceso and time.monotonic() < self._vence:
            return self._acceso
        guardado = _leer(_dir() / "token.json")
        if not guardado:
            raise ErrorGmail("Gmail no está conectado. Usa «conectar» y «completar».")
        r = httpx.post(TOKEN, data={**cliente(), "refresh_token": guardado["refresh_token"], "grant_type": "refresh_token"}, timeout=20)
        if r.status_code != 200:
            raise ErrorGmail("Google rechazó la renovación del token. Vuelve a conectar Gmail.")
        t = r.json()
        self._acceso, self._vence = t["access_token"], time.monotonic() + int(t.get("expires_in", 3600)) - 60
        return self._acceso

    def _pedir(self, metodo: str, ruta: str, **kw) -> dict:
        r = httpx.request(metodo, API + ruta, headers={"Authorization": f"Bearer {self._token()}"}, timeout=30, **kw)
        if r.status_code == 401:
            self._acceso = ""
            raise ErrorGmail("Gmail pide volver a autorizar.")
        if r.status_code == 403:
            raise ErrorGmail("Google denegó el acceso: revisa que la API de Gmail esté activa y los permisos concedidos.")
        if r.status_code >= 400:
            raise ErrorGmail(f"Gmail respondió {r.status_code}.")
        return r.json()

    def perfil(self) -> dict:
        p = self._pedir("GET", "/profile")
        esperada = cuenta_esperada()
        if esperada and p.get("emailAddress", "").lower() != esperada:
            raise ErrorGmail("El token es de otra cuenta. No se envió ni leyó nada.")
        return p

    def original(self, mensaje_id: str) -> bytes:
        crudo = self._pedir("GET", f"/messages/{mensaje_id}", params={"format": "raw"}).get("raw", "")
        if not crudo:
            raise ErrorGmail("Gmail no devolvió el correo original.")
        return base64.urlsafe_b64decode(crudo + "=" * (-len(crudo) % 4))

    def enviar(self, mensaje) -> str:
        crudo = base64.urlsafe_b64encode(bytes(mensaje)).decode()
        return self._pedir("POST", "/messages/send", json={"raw": crudo})["id"]


# ---------- envío de los recibos de demostración ----------


def enviar_recibos(hoy: date, perfil: str = "indie_hacker", servicio: str | None = None, escenario: str | None = None,
                   limite: int | None = None, repetir: bool = False, simular: bool = False) -> list[dict]:
    """Envía los recibos del perfil a la propia cuenta. Recuerda los ya enviados para no duplicarlos."""
    recibos = [r for r in PERFILES[perfil](hoy) if (not servicio or r.servicio == servicio) and (not escenario or r.escenario == escenario)]
    ruta = _dir() / "enviados.json"
    enviados = _leer(ruta) or {}
    pendientes = [r for r in recibos if repetir or r.id not in enviados][: limite or None]
    if simular:
        return [{"id": r.id, "asunto": asunto(r), "enviado": False} for r in pendientes]
    g = Gmail()
    yo = g.perfil()["emailAddress"]
    salida = []
    for r in pendientes:
        mensaje = correo(r, para=yo, de=f"Pulso demo · {r.info['proveedor']} <{yo}>")
        gid = g.enviar(mensaje)
        enviados[r.id] = {"gmail_id": gid, "asunto": asunto(r), "enviado": time.time()}
        _guardar(ruta, enviados)
        salida.append({"id": r.id, "asunto": asunto(r), "gmail_id": gid, "enviado": True})
        time.sleep(0.4)
    return salida


def main() -> None:
    a = argparse.ArgumentParser(description="Gmail del radar del stack.")
    sub = a.add_subparsers(dest="cmd", required=True)
    sub.add_parser("conectar")
    c = sub.add_parser("completar")
    c.add_argument("direccion")
    sub.add_parser("estado")
    e = sub.add_parser("enviar")
    e.add_argument("--hoy", default=date.today().isoformat())
    e.add_argument("--perfil", default="indie_hacker", choices=sorted(PERFILES))
    e.add_argument("--servicio")
    e.add_argument("--escenario")
    e.add_argument("--limite", type=int)
    e.add_argument("--repetir", action="store_true")
    e.add_argument("--simular", action="store_true", help="Muestra qué enviaría, sin enviar")
    args = a.parse_args()
    try:
        if args.cmd == "conectar":
            print(enlace())
        elif args.cmd == "completar":
            print(json.dumps(completar(args.direccion), ensure_ascii=False))
        elif args.cmd == "estado":
            p = Gmail().perfil()
            print(json.dumps({"cuenta": p["emailAddress"], "mensajes": p.get("messagesTotal"),
                              "enviados_demo": len(_leer(_dir() / "enviados.json") or {})}, ensure_ascii=False))
        else:
            for x in enviar_recibos(date.fromisoformat(args.hoy), args.perfil, args.servicio, args.escenario, args.limite, args.repetir, args.simular):
                print(("enviado  " if x["enviado"] else "simulado ") + x["asunto"])
    except ErrorGmail as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
