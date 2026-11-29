"""Ahorro grupal: una «vaca», natillera o tanda con reglas claras, aportes trazables y retiros con aprobación.

**Modelo de custodia (importante).** Belo no tiene cuentas compartidas ni deja mover plata a
alcancías desde el MCP. Por eso el fondo del grupo vive en la cuenta Belo de un **custodio**
(por defecto quien crea el grupo), y Pulso lleva el libro del grupo:

- Mi aporte, si el custodio es otra persona → transferencia por belotag al custodio
  (operación real: cotiza, pasa por el pacto, espera mi OK y la firma en Belo).
- Mi aporte, si el custodio soy yo → queda **apartado** en mi cuenta (no se mueve plata).
- Aporte de otro integrante → queda **por verificar** hasta que aparezca en mis movimientos de Belo
  una entrada suya por ese monto (si soy el custodio), o lo confirma el administrador.
- Retiro aprobado a otra persona, si el custodio soy yo → transferencia real al beneficiario.

Esta API corre con **una cuenta Belo** (la de quien la usa); los demás integrantes se identifican por
su belotag. Las invitaciones y aceptaciones están modeladas para cuando cada integrante tenga su sesión.
"""

import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .belo import ErrorBelo, dec, normalizar_movimiento
from .config import ajustes
from .economia import MONTO, fecha, sumar_meses
from .estado import auditar, e, hoy
from .formato import fmt, txt

Frecuencia = Literal["semanal", "quincenal", "mensual"]
Aprobacion = Literal["automatica", "administrador", "mayoria"]
DIAS_PERIODO = {"semanal": 7, "quincenal": 15, "mensual": 30}
REGLAS_INICIALES = {
    "aporte_minimo": "0",
    "frecuencia": "mensual",
    "dia_aporte": 5,
    "aprobacion_retiros": "mayoria",
    "retiro_maximo_pct": "100",
    "penalidad_salida_pct": "0",
    "permite_salida": True,
}


# ---------- entradas ----------


class Reglas(BaseModel):
    aporte_minimo: str = Field("0", pattern=MONTO, description="Por integrante y por período")
    frecuencia: Frecuencia = "mensual"
    dia_aporte: int = Field(5, ge=1, le=28)
    aprobacion_retiros: Aprobacion = Field("mayoria", description="automatica | administrador | mayoria de integrantes activos")
    retiro_maximo_pct: str = Field("100", pattern=MONTO, description="Máximo retirable, en % de lo que aportó neto cada integrante")
    penalidad_salida_pct: str = Field("0", pattern=MONTO, description="% que se descuenta al salir antes de cumplir la meta")
    permite_salida: bool = True


class GrupoEntrada(BaseModel):
    nombre: str = Field(examples=["Viaje a Cartagena"])
    descripcion: str | None = Field(None, examples=["Ahorro de los cuatro para el viaje de julio"])
    moneda: str = Field("USDT", examples=["USDT"])
    custodio_belotag: str | None = Field(None, description="Belotag de quien guarda el fondo. Por defecto, yo")
    reglas: Reglas | None = None
    meta: dict | None = Field(None, examples=[{"nombre": "Viaje", "monto_objetivo": "2000", "fecha_objetivo": "2027-07-01"}])


class GrupoCambio(BaseModel):
    nombre: str | None = None
    descripcion: str | None = None
    custodio_belotag: str | None = None


class Invitacion(BaseModel):
    nombre: str = Field(examples=["Ana Restrepo"])
    belotag: str | None = Field(None, examples=["ana.demo"])
    correo: str | None = None
    capacidad_mensual: str | None = Field(None, pattern=MONTO, description="Cuánto dice poder aportar al mes (para optimizar)")


class Aceptar(BaseModel):
    token: str


class MetaGrupal(BaseModel):
    nombre: str = Field(examples=["Viaje a Cartagena"])
    monto_objetivo: str = Field(pattern=MONTO, examples=["2000"])
    fecha_objetivo: date = Field(examples=["2027-07-01"])


class Aporte(BaseModel):
    miembro_id: str | None = Field(None, description="Por defecto, yo")
    monto: str = Field(pattern=MONTO, examples=["50"])
    nota: str | None = None


class Retiro(BaseModel):
    miembro_id: str | None = Field(None, description="Por defecto, yo")
    monto: str = Field(pattern=MONTO, examples=["100"])
    motivo: str = Field(examples=["Emergencia médica"])


class Voto(BaseModel):
    miembro_id: str
    aprueba: bool


class Salida(BaseModel):
    miembro_id: str | None = Field(None, description="Por defecto, yo")


class Optimizar(BaseModel):
    meta_id: str | None = None
    capacidades: dict[str, str] | None = Field(None, description="miembro_id → cuánto puede aportar al mes (reemplaza lo declarado)")


# ---------- libro del grupo ----------


def _obtener(grupo_id: str) -> dict:
    return e.docs.obtener("grupos", grupo_id)


def _guardar(g: dict) -> dict:
    g = e.docs.guardar("grupos", g)
    e.bus.publicar("grupo", {"id": g["id"], "nombre": g["nombre"]})
    return g


def _miembro(g: dict, miembro_id: str | None) -> dict:
    mid = miembro_id or next(m["id"] for m in g["miembros"] if m.get("es_yo"))
    m = next((m for m in g["miembros"] if m["id"] == mid), None)
    if not m:
        raise HTTPException(404, {"error": "no_encontrado", "mensaje": f"No existe el integrante {mid} en este grupo."})
    return m


def _yo_custodio(g: dict) -> bool:
    yo = next(m for m in g["miembros"] if m.get("es_yo"))
    return not g.get("custodio_belotag") or g["custodio_belotag"] == yo.get("belotag")


def _sincronizar(g: dict) -> dict:
    """Pone al día aportes y retiros que dependen de una operación de Belo."""
    finales = {"completado", "pagado", "fallido", "cancelado", "rechazado", "liberado"}
    estados_op = {"esperando_tu_ok": "esperando_tu_ok", "esperando_belo": "esperando_belo", "en_proceso": "esperando_belo", "bloqueada": "fallido",
                  "fallida": "fallido", "rechazada": "cancelado", "rechazada_en_belo": "cancelado", "vencida": "cancelado"}
    cambio = False
    for registros, completado in ((g["aportes"], "completado"), (g["retiros"], "pagado")):
        for r in registros:
            if not r.get("operacion_id") or r["estado"] in finales:
                continue
            try:
                op = e.flujo.almacen.obtener(r["operacion_id"])
            except Exception:  # noqa: BLE001
                continue
            nuevo = completado if op["estado"] == "completada" else estados_op.get(op["estado"], r["estado"])
            if nuevo != r["estado"]:
                r["estado"] = nuevo
                cambio = True
    for m in g["miembros"]:
        if m["estado"] == "saliendo" and any(r["miembro_id"] == m["id"] and r["motivo"] == "Salida del grupo" and r["estado"] in {"pagado", "liberado"} for r in g["retiros"]):
            m["estado"] = "retirado"
            cambio = True
    return _guardar(g) if cambio else g


async def _verificar_aportes(g: dict) -> dict:
    """Si soy el custodio, busco en Belo las entradas de los integrantes que respaldan sus aportes."""
    pendientes = [a for a in g["aportes"] if a["estado"] == "por_verificar"]
    if not pendientes or not _yo_custodio(g) or not ajustes().mcp_lectura_funciones_propias:
        # El ahorro grupal no existe en la app oficial de Belo: no lee el MCP (los confirma el administrador).
        return g
    try:
        crudo = await e.belo.llamar("belo_list_transactions", {"limit": 50})
    except Exception:  # noqa: BLE001
        return g
    usados = {a.get("movimiento_id") for a in g["aportes"] if a.get("movimiento_id")}
    entradas = [normalizar_movimiento(m) for m in crudo.get("data", []) if m.get("type") in {"deposit", "transfer"} and m.get("status") == "success"]
    cambio = False
    for a in pendientes:
        m = _miembro(g, a["miembro_id"])
        claves = {x.lower() for x in (m.get("belotag"), m.get("nombre")) if x}
        for mov in entradas:
            if mov["id"] in usados or mov["moneda"] != g["moneda"] or dec(mov["monto"]) != dec(a["monto"]):
                continue
            if (mov.get("contraparte") or "").lower() in claves:
                a.update({"estado": "completado", "movimiento_id": mov["id"], "verificado": "belo"})
                usados.add(mov["id"])
                cambio = True
                break
    return _guardar(g) if cambio else g


def _cuentas(g: dict) -> dict:
    aportes = [a for a in g["aportes"] if a["estado"] in {"completado", "apartado"}]
    retiros = [r for r in g["retiros"] if r["estado"] in {"pagado", "liberado"}]
    por_miembro = {}
    for m in g["miembros"]:
        aportado = sum((dec(a["monto"]) for a in aportes if a["miembro_id"] == m["id"]), Decimal(0))
        retirado = sum((dec(r["monto"]) for r in retiros if r["miembro_id"] == m["id"]), Decimal(0))
        por_miembro[m["id"]] = {"aportado": aportado, "retirado": retirado, "neto": aportado - retirado}
    saldo = sum((v["neto"] for v in por_miembro.values()), Decimal(0))
    return {"saldo": saldo, "por_miembro": por_miembro}


def _periodos_desde(inicio: date, frecuencia: str, hasta: date) -> int:
    if frecuencia == "mensual":
        return max((hasta.year - inicio.year) * 12 + hasta.month - inicio.month, 0) + 1
    return max((hasta - inicio).days // DIAS_PERIODO[frecuencia], 0) + 1


def _aportes_debidos(desde: date, reglas: dict, hasta: date) -> int:
    """Cuántas fechas de aporte cayeron entre `desde` y `hasta` (inclusive) según las reglas."""
    if reglas["frecuencia"] == "mensual":
        cuenta, mes = 0, desde.replace(day=1)
        while mes <= hasta:
            vence = mes.replace(day=reglas["dia_aporte"])
            if desde <= vence <= hasta:
                cuenta += 1
            mes = sumar_meses(mes, 1)
        return cuenta
    return (hasta - desde).days // DIAS_PERIODO[reglas["frecuencia"]] + 1 if hasta >= desde else 0


def _proximo_aporte(reglas: dict) -> date:
    h = hoy()
    if reglas["frecuencia"] == "mensual":
        d = date(h.year, h.month, reglas["dia_aporte"])
        return d if d >= h else sumar_meses(d, 1)
    return h + timedelta(days=DIAS_PERIODO[reglas["frecuencia"]] - (h.toordinal() % DIAS_PERIODO[reglas["frecuencia"]]))


def vista(g: dict) -> dict:
    cuentas = _cuentas(g)
    saldo = cuentas["saldo"]
    reglas = g["reglas"]
    minimo = dec(reglas["aporte_minimo"])
    restante_para_metas = saldo
    metas = []
    for meta in sorted(g["metas"], key=lambda x: x["fecha_objetivo"]):
        objetivo = dec(meta["monto_objetivo"])
        asignado = min(max(restante_para_metas, Decimal(0)), objetivo)
        restante_para_metas -= asignado
        metas.append({**meta, "asignado": txt(asignado, 2), "progreso_pct": txt(asignado / objetivo * 100 if objetivo else 0, 1), "cumplida": asignado >= objetivo})
    miembros = []
    for m in g["miembros"]:
        c = cuentas["por_miembro"][m["id"]]
        esperado = minimo * _aportes_debidos(fecha(m.get("desde") or g["creado"][:10]), reglas, hoy()) if m["estado"] == "activo" else Decimal(0)
        miembros.append({**{k: v for k, v in m.items() if k != "token"}, "aportado": txt(c["aportado"], 2), "retirado": txt(c["retirado"], 2), "neto": txt(c["neto"], 2),
                         "al_dia": c["aportado"] >= esperado, "esperado_a_hoy": txt(esperado, 2)})
    return {
        **{k: v for k, v in g.items() if k not in {"miembros", "invitaciones"}},
        "saldo": txt(saldo, 2),
        "miembros": miembros,
        "metas": metas,
        "activos": sum(1 for m in g["miembros"] if m["estado"] == "activo"),
        "proximo_aporte": _proximo_aporte(reglas).isoformat(),
        "custodio_soy_yo": _yo_custodio(g),
        "invitaciones_pendientes": sum(1 for i in g.get("invitaciones", []) if i["estado"] == "pendiente"),
    }


# ---------- rutas ----------

router = APIRouter(prefix="/grupos", tags=["ahorro grupal"])


@router.post("", status_code=201, summary="Crear un grupo")
async def crear_grupo(datos: GrupoEntrada):
    perfil = e.gemelo.perfil()
    yo = {"id": "yo", "nombre": perfil.get("nombre") or "Yo", "belotag": perfil.get("belotag"), "rol": "administrador", "estado": "activo",
          "es_yo": True, "desde": hoy().isoformat(), "capacidad_mensual": None}
    reglas = {**REGLAS_INICIALES, **(datos.reglas.model_dump() if datos.reglas else {})}
    metas = []
    if datos.meta:
        meta = MetaGrupal.model_validate(datos.meta)
        metas.append({"id": secrets.token_hex(4), **meta.model_dump(mode="json"), "creada": hoy().isoformat()})
    g = e.docs.crear("grupos", {
        "nombre": datos.nombre, "descripcion": datos.descripcion, "moneda": datos.moneda,
        "custodio_belotag": datos.custodio_belotag or perfil.get("belotag"), "reglas": reglas,
        "miembros": [yo], "invitaciones": [], "metas": metas, "aportes": [], "retiros": [], "estado": "activo",
    })
    auditar("persona", "grupo.creado", g["nombre"], {"tipo": "grupo", "id": g["id"]})
    return vista(g)


@router.get("", summary="Consultar mis grupos")
async def mis_grupos():
    return [vista(_sincronizar(g)) for g in e.docs.listar("grupos", recientes_primero=True)]


@router.get("/{grupo_id}", summary="Consultar saldo y progreso grupal")
async def ver_grupo(grupo_id: str):
    g = await _verificar_aportes(_sincronizar(_obtener(grupo_id)))
    return vista(g)


@router.put("/{grupo_id}", summary="Modificar condiciones del grupo")
async def cambiar_grupo(grupo_id: str, cambio: GrupoCambio):
    g = _obtener(grupo_id)
    g.update({k: v for k, v in cambio.model_dump().items() if v is not None})
    auditar("persona", "grupo.actualizado", g["nombre"], {"tipo": "grupo", "id": grupo_id})
    return vista(_guardar(g))


@router.post("/{grupo_id}/invitar", status_code=201, summary="Invitar integrantes")
async def invitar(grupo_id: str, datos: Invitacion):
    g = _obtener(grupo_id)
    token = secrets.token_urlsafe(9)
    miembro = {"id": secrets.token_hex(4), "nombre": datos.nombre, "belotag": datos.belotag, "correo": datos.correo, "rol": "integrante",
               "estado": "invitado", "es_yo": False, "desde": None, "capacidad_mensual": datos.capacidad_mensual}
    g["miembros"].append(miembro)
    g.setdefault("invitaciones", []).append({"token": token, "miembro_id": miembro["id"], "estado": "pendiente", "creada": hoy().isoformat()})
    _guardar(g)
    auditar("persona", "grupo.invitacion", f"{datos.nombre} a {g['nombre']}", {"tipo": "grupo", "id": grupo_id})
    return {"miembro": miembro, "token": token, "enlace": f"{ajustes().url_ui.rstrip('/')}/grupos/unirse?token={token}"}


@router.post("/{grupo_id}/aceptar", summary="Aceptar invitación")
async def aceptar(grupo_id: str, datos: Aceptar):
    g = _obtener(grupo_id)
    inv = next((i for i in g.get("invitaciones", []) if i["token"] == datos.token), None)
    if not inv or inv["estado"] != "pendiente":
        raise HTTPException(404, {"error": "invitacion_invalida", "mensaje": "La invitación no existe o ya se usó."})
    inv["estado"] = "aceptada"
    m = _miembro(g, inv["miembro_id"])
    m.update({"estado": "activo", "desde": hoy().isoformat()})
    _guardar(g)
    auditar("persona", "grupo.aceptado", f"{m['nombre']} se unió a {g['nombre']}", {"tipo": "grupo", "id": grupo_id})
    return vista(g)


@router.get("/{grupo_id}/miembros", summary="Consultar integrantes")
async def miembros(grupo_id: str):
    return vista(_sincronizar(_obtener(grupo_id)))["miembros"]


@router.post("/{grupo_id}/metas", status_code=201, summary="Crear una meta de ahorro")
async def crear_meta(grupo_id: str, datos: MetaGrupal):
    g = _obtener(grupo_id)
    meta = {"id": secrets.token_hex(4), **datos.model_dump(mode="json"), "creada": hoy().isoformat()}
    g["metas"].append(meta)
    _guardar(g)
    auditar("persona", "grupo.meta", f"{meta['nombre']}: {meta['monto_objetivo']} {g['moneda']}", {"tipo": "grupo", "id": grupo_id})
    return next(m for m in vista(g)["metas"] if m["id"] == meta["id"])


@router.get("/{grupo_id}/aportes", summary="Consultar aportes realizados")
async def aportes(grupo_id: str):
    g = await _verificar_aportes(_sincronizar(_obtener(grupo_id)))
    nombres = {m["id"]: m["nombre"] for m in g["miembros"]}
    return [{**a, "miembro": nombres.get(a["miembro_id"])} for a in sorted(g["aportes"], key=lambda a: a["fecha"], reverse=True)]


@router.post("/{grupo_id}/aportes", status_code=201, summary="Iniciar un aporte individual")
async def aportar(grupo_id: str, datos: Aporte):
    """Mi aporte con custodio ajeno → operación real (cotiza, pacto, tu OK, firma en Belo).
    Mi aporte siendo custodio → apartado. Aporte de otro → por verificar contra los movimientos de Belo."""
    g = _obtener(grupo_id)
    m = _miembro(g, datos.miembro_id)
    if m["estado"] != "activo":
        raise HTTPException(409, {"error": "conflicto", "mensaje": f"{m['nombre']} no está activo en el grupo."})
    aporte = {"id": secrets.token_hex(4), "miembro_id": m["id"], "monto": txt(dec(datos.monto), 2), "fecha": hoy().isoformat(), "nota": datos.nota, "operacion_id": None}
    if m.get("es_yo") and not _yo_custodio(g):
        try:
            op = await e.flujo.crear({"tipo": "transferencia", "destino": g["custodio_belotag"], "tipo_destino": "BELOTAG", "moneda": g["moneda"], "monto": aporte["monto"],
                                      "motivo": f"Aporte a «{g['nombre']}»", "agente": None, "referencia": {"tipo": "aporte", "id": aporte["id"], "grupo_id": g["id"]}})
        except ErrorBelo as err:
            raise HTTPException(422, {"error": err.codigo, "mensaje": err.para_persona}) from err
        aporte.update({"estado": "fallido" if op["estado"] == "bloqueada" else "esperando_tu_ok", "operacion_id": op["id"]})
        mensaje = f"Prepara una transferencia de {fmt(dec(aporte['monto']))} {g['moneda']} a {g['custodio_belotag']}: apruébala en /operaciones/{op['id']}/aprobar y fírmala en Belo."
    elif m.get("es_yo"):
        aporte["estado"] = "apartado"
        mensaje = "Eres el custodio: el aporte queda apartado en tu cuenta (no se mueve plata)."
    else:
        aporte["estado"] = "por_verificar"
        mensaje = f"Quedó por verificar: se confirma cuando llegue a la cuenta del custodio una entrada de {m['nombre']} por ese monto."
    g["aportes"].append(aporte)
    _guardar(g)
    auditar("persona", "grupo.aporte", f"{m['nombre']}: {aporte['monto']} {g['moneda']} ({aporte['estado']})", {"tipo": "grupo", "id": grupo_id})
    return {"aporte": aporte, "mensaje": mensaje}


@router.post("/{grupo_id}/aportes/{aporte_id}/confirmar", summary="Confirmar a mano un aporte (administrador)")
async def confirmar_aporte(grupo_id: str, aporte_id: str):
    g = _obtener(grupo_id)
    a = next((a for a in g["aportes"] if a["id"] == aporte_id), None)
    if not a or a["estado"] != "por_verificar":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Ese aporte no está por verificar."})
    a.update({"estado": "completado", "verificado": "administrador"})
    _guardar(g)
    auditar("persona", "grupo.aporte_confirmado", f"{a['monto']} {g['moneda']}", {"tipo": "grupo", "id": grupo_id})
    return a


@router.put("/{grupo_id}/reglas", summary="Configurar condiciones grupales")
async def reglas(grupo_id: str, datos: Reglas):
    g = _obtener(grupo_id)
    g["reglas"] = datos.model_dump()
    _guardar(g)
    auditar("persona", "grupo.reglas", str(g["reglas"]), {"tipo": "grupo", "id": grupo_id})
    return g["reglas"]


@router.post("/{grupo_id}/optimizar", summary="Calcular aportes económicamente viables")
async def optimizar(grupo_id: str, datos: Optimizar | None = None):
    """Reparte lo que falta para la meta entre los integrantes según su capacidad. Mi capacidad sale de
    lo realmente libre en mi gemelo económico; la de los demás, de lo que declararon (o se reparte igual)."""
    datos = datos or Optimizar()
    g = _sincronizar(_obtener(grupo_id))
    v = vista(g)
    pendientes = [m for m in v["metas"] if not m["cumplida"]]
    meta = next((m for m in pendientes if m["id"] == datos.meta_id), pendientes[0] if pendientes else None)
    if not meta:
        return {"mensaje": "No hay metas pendientes.", "plan": []}
    frecuencia = g["reglas"]["frecuencia"]
    limite = fecha(meta["fecha_objetivo"])
    periodos = max(_periodos_desde(hoy(), frecuencia, limite) - 1, 1)
    falta = dec(meta["monto_objetivo"]) - dec(meta["asignado"])
    requerido = falta / periodos
    activos = [m for m in g["miembros"] if m["estado"] == "activo"]
    capacidades: dict[str, Decimal | None] = {}
    for m in activos:
        declarado = (datos.capacidades or {}).get(m["id"]) or m.get("capacidad_mensual")
        if declarado:
            capacidades[m["id"]] = dec(declarado) * Decimal(DIAS_PERIODO[frecuencia]) / 30
        elif m.get("es_yo"):
            disp = await e.gemelo.disponibilidad(30)
            libre = e.gemelo.a_base(disp["libre"], disp["moneda_base"], g["moneda"]) or Decimal(0)
            capacidades[m["id"]] = libre * Decimal(DIAS_PERIODO[frecuencia]) / 30
        else:
            capacidades[m["id"]] = None
    # Partes iguales con tope en la capacidad de cada uno; lo que alguien no alcanza se reparte entre los demás.
    cuotas: dict[str, Decimal] = {}
    pendientes = [m["id"] for m in activos]
    restante = requerido
    while restante > Decimal("0.005") and pendientes:
        parte = restante / len(pendientes)
        topados = [mid for mid in pendientes if capacidades[mid] is not None and capacidades[mid] < parte]
        if not topados:
            for mid in pendientes:
                cuotas[mid] = parte
            restante = Decimal(0)
            break
        for mid in topados:
            cuotas[mid] = capacidades[mid]
            restante -= capacidades[mid]
            pendientes.remove(mid)
    plan, asignado = [], Decimal(0)
    for m in activos:
        cuota = cuotas.get(m["id"], Decimal(0))
        cap = capacidades[m["id"]]
        asignado += cuota
        plan.append({"miembro_id": m["id"], "nombre": m["nombre"], "aporte_por_periodo": txt(cuota, 2), "capacidad_estimada": txt(cap, 2) if cap is not None else None,
                     "al_tope": cap is not None and cuota >= cap,
                     "fuente_capacidad": "declarada" if (datos.capacidades or {}).get(m["id"]) or m.get("capacidad_mensual") else ("gemelo" if m.get("es_yo") else "sin_dato")})
    viable = asignado + Decimal("0.01") >= requerido
    sugerencia = None
    if not viable and asignado > 0:
        periodos_necesarios = int((falta / asignado).to_integral_value(rounding="ROUND_CEILING"))
        nueva = sumar_meses(hoy(), periodos_necesarios) if frecuencia == "mensual" else hoy() + timedelta(days=periodos_necesarios * DIAS_PERIODO[frecuencia])
        sugerencia = f"Con lo que pueden aportar, la meta se cumpliría hacia el {nueva.isoformat()}. O bajen la meta a {fmt(asignado * periodos + dec(meta['asignado']))} {g['moneda']}."
    return {
        "meta": {"id": meta["id"], "nombre": meta["nombre"], "falta": txt(falta, 2), "fecha_objetivo": meta["fecha_objetivo"]},
        "frecuencia": frecuencia,
        "periodos_restantes": periodos,
        "requerido_por_periodo": txt(requerido, 2),
        "plan": plan,
        "viable": viable,
        "sugerencia": sugerencia,
        "moneda": g["moneda"],
    }


@router.get("/{grupo_id}/proyeccion", summary="Proyectar cumplimiento de la meta")
async def proyeccion(grupo_id: str, meta_id: str | None = None):
    g = _sincronizar(_obtener(grupo_id))
    v = vista(g)
    meta = next((m for m in v["metas"] if m["id"] == meta_id), None) if meta_id else next((m for m in v["metas"] if not m["cumplida"]), None)
    if not meta:
        return {"mensaje": "No hay metas pendientes."}
    frecuencia = g["reglas"]["frecuencia"]
    inicio = fecha(g["creado"][:10])
    transcurridos = max(_periodos_desde(inicio, frecuencia, hoy()), 1)
    aportado = sum((dec(a["monto"]) for a in g["aportes"] if a["estado"] in {"completado", "apartado"}), Decimal(0))
    ritmo_historico = aportado / transcurridos
    ritmo_reglas = dec(g["reglas"]["aporte_minimo"]) * v["activos"]
    ritmo = max(ritmo_historico, ritmo_reglas)
    falta = dec(meta["monto_objetivo"]) - dec(meta["asignado"])
    serie, saldo, d = [], dec(meta["asignado"]), hoy()
    periodos = 0
    while saldo < dec(meta["monto_objetivo"]) and periodos < 120 and ritmo > 0:
        periodos += 1
        d = sumar_meses(d, 1) if frecuencia == "mensual" else d + timedelta(days=DIAS_PERIODO[frecuencia])
        saldo += ritmo
        serie.append({"fecha": d.isoformat(), "saldo_proyectado": txt(min(saldo, dec(meta["monto_objetivo"])), 2)})
    estimada = serie[-1]["fecha"] if serie and saldo >= dec(meta["monto_objetivo"]) else None
    cumple = bool(estimada) and fecha(estimada) <= fecha(meta["fecha_objetivo"])
    return {
        "meta": {"id": meta["id"], "nombre": meta["nombre"], "objetivo": meta["monto_objetivo"], "asignado": meta["asignado"], "fecha_objetivo": meta["fecha_objetivo"]},
        "ritmo_por_periodo": txt(ritmo, 2),
        "fuente_ritmo": "historico" if ritmo_historico >= ritmo_reglas else "reglas",
        "fecha_estimada": estimada,
        "cumple": cumple,
        "falta": txt(falta, 2),
        "serie": serie,
        "explicacion": (f"Al ritmo de {fmt(ritmo)} {g['moneda']} por período, la meta se cumple el {estimada}" + (" a tiempo." if cumple else f", después del {meta['fecha_objetivo']}.")) if estimada
        else "Sin aportes ni aporte mínimo no se puede proyectar.",
        "moneda": g["moneda"],
    }


async def _resolver_retiro(g: dict, r: dict) -> None:
    """Ejecuta un retiro aprobado según quién custodia y quién recibe."""
    beneficiario = _miembro(g, r["miembro_id"])
    if not _yo_custodio(g):
        r["estado"] = "aprobado"
        r["nota"] = f"Aprobado: el custodio ({g['custodio_belotag']}) debe enviar la plata a {beneficiario['nombre']}."
    elif beneficiario.get("es_yo"):
        r["estado"] = "liberado"
        r["nota"] = "Liberado: la plata ya estaba en tu cuenta, deja de estar apartada para el grupo."
    elif not beneficiario.get("belotag"):
        r["estado"] = "aprobado"
        r["nota"] = f"Aprobado, pero {beneficiario['nombre']} no tiene belotag registrado para enviarle."
    else:
        try:
            op = await e.flujo.crear({"tipo": "transferencia", "destino": beneficiario["belotag"], "tipo_destino": "BELOTAG", "moneda": g["moneda"], "monto": r["monto"],
                                      "motivo": f"Retiro de «{g['nombre']}»: {r['motivo']}", "agente": None, "referencia": {"tipo": "retiro", "id": r["id"], "grupo_id": g["id"]}})
            r.update({"estado": "esperando_tu_ok", "operacion_id": op["id"], "nota": f"Transferencia preparada: apruébala en /operaciones/{op['id']}/aprobar."})
        except ErrorBelo as err:
            r.update({"estado": "aprobado", "nota": f"Aprobado, pero no se pudo preparar la transferencia: {err.para_persona}"})


def _necesarios(g: dict) -> int:
    activos = sum(1 for m in g["miembros"] if m["estado"] in {"activo", "saliendo"})
    return activos // 2 + 1


@router.post("/{grupo_id}/retiros", status_code=201, summary="Solicitar un retiro según las reglas")
async def retirar(grupo_id: str, datos: Retiro):
    g = _sincronizar(_obtener(grupo_id))
    m = _miembro(g, datos.miembro_id)
    neto = _cuentas(g)["por_miembro"][m["id"]]["neto"]
    maximo = neto * dec(g["reglas"]["retiro_maximo_pct"]) / 100
    if dec(datos.monto) > maximo:
        raise HTTPException(422, {"error": "supera_reglas", "mensaje": f"Según las reglas, {m['nombre']} puede retirar hasta {fmt(maximo)} {g['moneda']} ({g['reglas']['retiro_maximo_pct']} % de lo que aportó neto)."})
    r = {"id": secrets.token_hex(4), "miembro_id": m["id"], "monto": txt(dec(datos.monto), 2), "motivo": datos.motivo, "fecha": hoy().isoformat(), "votos": {}, "operacion_id": None}
    modo = g["reglas"]["aprobacion_retiros"]
    if modo == "automatica" or (modo == "administrador" and m["rol"] == "administrador" and m.get("es_yo")):
        await _resolver_retiro(g, r)
    else:
        r["estado"] = "pendiente_aprobacion"
        r["nota"] = "Lo aprueba el administrador." if modo == "administrador" else f"Necesita {_necesarios(g)} votos a favor."
    g["retiros"].append(r)
    _guardar(g)
    auditar("persona", "grupo.retiro", f"{m['nombre']}: {r['monto']} {g['moneda']} ({r['estado']})", {"tipo": "grupo", "id": grupo_id})
    return r


@router.post("/{grupo_id}/retiros/{retiro_id}/votar", summary="Votar un retiro pendiente")
async def votar(grupo_id: str, retiro_id: str, datos: Voto):
    g = _obtener(grupo_id)
    r = next((r for r in g["retiros"] if r["id"] == retiro_id), None)
    if not r or r["estado"] != "pendiente_aprobacion":
        raise HTTPException(409, {"error": "conflicto", "mensaje": "Ese retiro no está pendiente de aprobación."})
    votante = _miembro(g, datos.miembro_id)
    modo = g["reglas"]["aprobacion_retiros"]
    if modo == "administrador" and votante["rol"] != "administrador":
        raise HTTPException(403, {"error": "sin_permiso", "mensaje": "Solo el administrador aprueba retiros en este grupo."})
    r["votos"][votante["id"]] = datos.aprueba
    a_favor = sum(1 for v in r["votos"].values() if v)
    en_contra = sum(1 for v in r["votos"].values() if not v)
    necesarios = 1 if modo == "administrador" else _necesarios(g)
    if a_favor >= necesarios:
        await _resolver_retiro(g, r)
    elif (modo == "administrador" and en_contra) or en_contra >= necesarios:
        r.update({"estado": "rechazado", "nota": "Rechazado por el grupo."})
    _guardar(g)
    if r["estado"] != "pendiente_aprobacion":
        salida = next((m for m in g["miembros"] if m["id"] == r["miembro_id"] and m["estado"] == "saliendo"), None)
        if salida and r["estado"] in {"liberado", "pagado"}:
            salida["estado"] = "retirado"
            _guardar(g)
    auditar("persona", "grupo.voto", f"{votante['nombre']} {'aprueba' if datos.aprueba else 'rechaza'} retiro {retiro_id}", {"tipo": "grupo", "id": grupo_id})
    return r


@router.post("/{grupo_id}/salir", summary="Gestionar salida de un integrante")
async def salir(grupo_id: str, datos: Salida | None = None):
    """Liquida lo aportado neto menos la penalidad de salida y lo tramita como retiro según las reglas."""
    g = _sincronizar(_obtener(grupo_id))
    if not g["reglas"]["permite_salida"]:
        raise HTTPException(409, {"error": "salida_no_permitida", "mensaje": "Las reglas del grupo no permiten salir antes de cumplir la meta."})
    m = _miembro(g, datos.miembro_id if datos else None)
    if m["estado"] not in {"activo", "invitado"}:
        raise HTTPException(409, {"error": "conflicto", "mensaje": f"{m['nombre']} ya está {m['estado']}."})
    neto = _cuentas(g)["por_miembro"][m["id"]]["neto"]
    penalidad = neto * dec(g["reglas"]["penalidad_salida_pct"]) / 100
    liquidacion = neto - penalidad
    retiro = None
    if liquidacion > 0:
        m["estado"] = "saliendo"
        retiro = {"id": secrets.token_hex(4), "miembro_id": m["id"], "monto": txt(liquidacion, 2), "motivo": "Salida del grupo", "fecha": hoy().isoformat(), "votos": {},
                  "operacion_id": None}
        modo = g["reglas"]["aprobacion_retiros"]
        if modo == "automatica":
            await _resolver_retiro(g, retiro)
            if retiro["estado"] in {"liberado"}:
                m["estado"] = "retirado"
        else:
            retiro["estado"] = "pendiente_aprobacion"
            retiro["nota"] = "Liquidación de salida: necesita aprobación según las reglas."
        g["retiros"].append(retiro)
    else:
        m["estado"] = "retirado"
    _guardar(g)
    auditar("persona", "grupo.salida", f"{m['nombre']} sale de {g['nombre']} (liquidación {txt(liquidacion, 2)} {g['moneda']})", {"tipo": "grupo", "id": grupo_id})
    return {"miembro": {k: v for k, v in m.items() if k != "token"}, "aportado_neto": txt(neto, 2), "penalidad": txt(penalidad, 2), "liquidacion": txt(liquidacion, 2), "retiro": retiro}
