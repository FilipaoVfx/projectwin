"""Radar del stack: lectura de los 25 recibos (lector por reglas), suscripciones, obligaciones y reglas R8–R11 del agente."""

from app.estado import hoy
from app.stack.generador import correo, perfil_indie_hacker
from app.stack.rutas import sanear
from conftest import CLAVE, arrancar

CAMPOS = ("servicio", "tipo", "total", "fecha", "pagado", "vence", "proximo_cobro", "referencia")


def importar_todo(c):
    for r in perfil_indie_hacker(hoy()):
        resp = c.post("/stack/recibos/importar", json={"eml": bytes(correo(r)).decode()})
        assert resp.status_code == 201, resp.text


def test_lee_los_25_recibos_igual_que_la_respuesta_esperada():
    with arrancar(sembrar=True) as c:
        esperado = {r.id: r.esperado() for r in perfil_indie_hacker(hoy())}
        importar_todo(c)
        recibos = c.get("/stack/recibos", params={"limite": 100}).json()
        assert len(recibos) == 25 and all(r["fuente"] == "reglas" for r in recibos)
        errores = []
        for rec in recibos:
            det = c.get(f"/stack/recibos/{rec['id']}").json()
            esp, leido = esperado[det["demo_id"]], det["lectura"]
            errores += [(esp["servicio"], esp["escenario"], k, esp[k], leido.get(k)) for k in CAMPOS if esp[k] != leido.get(k)]
        assert errores == []


def test_arma_suscripciones_con_estado_subidas_y_obligaciones():
    with arrancar(sembrar=True) as c:
        importar_todo(c)
        subs = {s["id"]: s for s in c.get("/stack/suscripciones").json()}
        vps = subs["hostinger:kvm-2"]
        assert vps["estado"] == "pago_fallido" and vps["pendiente"]["total"] == "428.11"
        assert vps["subida"]["antes"] == "251.04" and vps["costo_mensual"] == "17.84"
        sb = subs["supabase:mi-saas"]
        assert sb["subida"]["antes"] == "29.75" and sb["subida"]["ahora"] == "47.01"
        assert any("project 2" in x for x in sb["subida"]["causas"])
        assert subs["godaddy:proyecto-viejo-com"]["estado"] == "por_renovar" and subs["godaddy:proyecto-viejo-com"]["renovacion_automatica"] is False
        assert subs["godaddy:idea-random-com"]["estado"] == "vencida"
        assert subs["openai:api"]["ciclo"] == "uso" and subs["openai:api"]["obligacion_id"] is None
        obligaciones = {o["id"]: o for o in c.get("/economia/obligaciones").json()}
        o = obligaciones[vps["obligacion_id"]]
        assert (o["monto"], o["moneda"], o["prioridad"], o["categoria"]) == ("428.11", "USDT", "alta", "stack")
        r = c.get("/stack/resumen").json()
        assert float(r["costo_mensual"]) > 200 and r["proximos_cobros"] and r["por_renovar"] != "0.00"


def test_el_agente_aplica_r8_a_r11_y_la_decision_cambia_el_plan():
    with arrancar(sembrar=True) as c:
        importar_todo(c)
        ev = c.post("/agente/evaluar", json={}).json()
        recs = {r["clave"].split(":")[0] + ":" + r["clave"].split(":")[1]: r for r in ev["recomendaciones"] if r["tipo"].startswith("stack_")}
        assert recs["stack_cobro:hostinger"]["urgencia"] == "alta"
        assert {"stack_subida:supabase", "stack_subida:vercel", "stack_dominio:godaddy", "stack_dominio_vencido:godaddy"} <= set(recs)
        assert any(h["tipo"] == "stack_costo" for h in ev["hallazgos"])
        dejar = next(r for r in ev["recomendaciones"] if r["tipo"] == "stack_dominio" and "proyecto-viejo" in r["titulo"])
        c.post(f"/agente/recomendaciones/{dejar['id']}/aceptar").raise_for_status()
        s = c.get("/stack/suscripciones/godaddy:proyecto-viejo-com").json()
        assert s["estado"] == "dejar_vencer" and s["costo_mensual"] == "0.00"
        assert s["recibos"] and s["historial"]


def test_importar_dos_veces_no_duplica_y_el_original_sale_saneado():
    with arrancar(sembrar=False) as c:
        r = perfil_indie_hacker(hoy())[1]
        eml = bytes(correo(r)).decode()
        a = c.post("/stack/recibos/importar", json={"eml": eml}).json()
        b = c.post("/stack/recibos/importar", json={"eml": eml}).json()
        assert a["id"] == b["id"] and len(c.get("/stack/recibos").json()) == 1
        orig = c.get(f"/stack/recibos/{a['id']}/original").json()
        assert "Synthetic demo receipt" in orig["texto"] and "<script" not in (orig["html"] or "")
        assert c.get("/stack/resumen", headers={"X-Pulso-Clave": "otra"}).status_code == 401
        assert c.get("/stack/lector").json()["conectado"] is False


def test_sanear_quita_lo_peligroso():
    html = '<p onclick="x()">Hola</p><script>alert(1)</script><a href="javascript:alert(1)">a</a><iframe src="x"></iframe><img src=x onerror=alert(1)>'
    limpio = sanear(html)
    for peligro in ("<script", "onclick", "javascript:", "<iframe", "onerror"):
        assert peligro not in limpio
    assert "Hola" in limpio


_ = CLAVE


def test_variantes_de_la_ia_caen_en_la_misma_suscripcion():
    from app.stack.radar import clave_suscripcion, concepto, limpiar

    base = {"proveedor": "Hostinger", "producto": "VPS", "categoria": "infraestructura", "tipo": "pago_fallido", "total": "428.11", "lineas": []}
    a = limpiar({**base, "plan": "KVM 2", "referencia": "#8194-9955"})
    b = limpiar({**base, "plan": "VPS KVM 2", "referencia": None})
    assert clave_suscripcion(a) == clave_suscripcion(b) == "hostinger:kvm-2" and a["referencia"] is None
    assert limpiar({**base, "categoria": "dominio", "referencia": "Mi-Sitio.com"})["referencia"] == "mi-sitio.com"
    assert concepto("Pro Plan (Nov 6 – Dec 5, 2026)") == concepto("Pro Plan") == "pro plan"
    assert concepto("Compute Hours Micro — project 2") != concepto("Compute Hours Micro — project 1")
