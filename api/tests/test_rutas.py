"""Calidad del planificador de rutas: propiedades que siempre se cumplen y casos con la ruta óptima conocida."""

import random
from datetime import date, timedelta
from decimal import Decimal as D

from app import rutas

H = date(2026, 11, 29)
POR_DOLAR = {"COLt": D(4000), "USDT": D(1), "USDC": D(1), "BTC": D("0.00001")}
TASAS = {"USDT": D("0.10"), "USDC": D("0.08"), "COLt": D("0.0"), "BTC": D("0.0")}


def convertir(monto, de, a):
    return D(monto) / POR_DOLAR[de] * POR_DOLAR[a]


def ob(i, monto, moneda, dias, prioridad="media"):
    return {"id": f"o{i}", "nombre": f"Pago {i}", "monto": D(monto), "moneda": moneda, "fecha": H + timedelta(days=dias), "prioridad": prioridad}


def plan(saldos, obligaciones):
    return rutas.planear({k: D(v) for k, v in saldos.items()}, TASAS, obligaciones, convertir, "COLt", H)


# ---------- casos con respuesta conocida ----------


def test_gasta_primero_el_dolar_que_menos_rinde():
    p = plan({"USDT": 1000, "USDC": 1000, "COLt": 0}, [ob(1, 400000, "COLt", 3)])
    assert [t["origen"] for t in p["pasos"][0]["tramos"]] == ["USDC"]  # 8 % < 10 %
    assert p["pasos"][0]["convertir_el"] == H + timedelta(days=2)  # justo a tiempo


def test_entre_dolares_tambien_es_una_ruta():
    p = plan({"USDT": 1450, "USDC": 200}, [ob(1, 1600, "USDT", 4)])
    t = p["pasos"][0]["tramos"]
    assert not p["sin_cubrir"] and t[0]["origen"] == "USDC" and t[0]["solicitud"]["par"] == "USDC/USDT" and t[0]["solicitud"]["lado"] == "SELL"


def test_combina_fuentes_si_una_no_alcanza():
    p = plan({"USDT": 300, "USDC": 50, "COLt": 0}, [ob(1, 1000000, "COLt", 5)])
    assert {t["origen"] for t in p["pasos"][0]["tramos"]} == {"USDT", "USDC"} and not p["sin_cubrir"]


def test_sin_volatiles_y_lo_dice():
    p = plan({"BTC": 1, "COLt": 0}, [ob(1, 100000, "COLt", 2)])
    assert p["sin_cubrir"] and p["volatiles_no_usadas"] == ["BTC"]


def test_si_no_alcanza_prioriza_lo_esencial():
    obls = [ob(1, 500, "USDT", 1, "media"), ob(2, 2000000, "COLt", 5, "alta")]
    p = plan({"USDT": 520, "COLt": 0}, obls)
    assert p["criterio"] == "prioridad" and [x["obligacion_id"] for x in p["sin_cubrir"]] == ["o1"]


# ---------- propiedades (escenarios al azar) ----------


def _escenario(rnd):
    saldos = {m: D(str(round(rnd.uniform(0, top), 2))) for m, top in (("USDT", 2000), ("USDC", 800), ("COLt", 3000000))}
    obls = [ob(i, D(str(round(rnd.uniform(10, 900), 2))) if m != "COLt" else D(rnd.randint(20000, 1500000)), m, rnd.randint(0, 14), rnd.choice(["alta", "media", "baja"]))
            for i, m in enumerate(rnd.choice(["USDT", "USDC", "COLt"]) for _ in range(rnd.randint(1, 6)))]
    return saldos, obls


def test_propiedades_en_300_escenarios():
    rnd = random.Random(7)
    for _ in range(300):
        saldos, obls = _escenario(rnd)
        p = plan(saldos, obls)
        gastado = {m: D(0) for m in saldos}
        for paso in p["pasos"]:
            gastado[paso["obligacion"]["moneda"]] += paso["propio"]
            for t in paso["tramos"]:
                gastado[t["origen"]] += t["paga"]
        # 1. Nunca se usa más de lo que hay (nada se cuenta dos veces).
        assert all(gastado[m] <= saldos[m] + D("0.000001") for m in saldos), (saldos, gastado)
        # 2. Si en total alcanza, no se declara faltante.
        valor = sum(convertir(v, m, "USDT") for m, v in saldos.items())
        necesidad = sum(convertir(o["monto"], o["moneda"], "USDT") for o in obls)
        if valor >= necesidad * D("1.02"):  # margen por los diferenciales
            assert not p["sin_cubrir"], (saldos, obls)
        # 3. Lo cubierto más lo faltante es exactamente lo pedido.
        for paso in p["pasos"]:
            recibido = paso["propio"] + sum((t["recibe"] for t in paso["tramos"]), D(0))
            falta = next((x["falta"] for x in p["sin_cubrir"] if x["obligacion_id"] == paso["obligacion"]["id"]), D(0))
            assert abs(recibido + falta - paso["obligacion"]["monto"]) < D("0.01")
        # 4. La ruta elegida nunca es más cara que otra que cubra todo sola.
        for paso in p["pasos"]:
            if len(paso["tramos"]) == 1:
                elegida = next(r for r in paso["evaluadas"] if r["origen"] == paso["tramos"][0]["origen"])
                for r in paso["evaluadas"]:
                    if r["cubre_todo"] and r is not elegida:
                        assert elegida["costo_total_base"] <= r["costo_total_base"] + D("0.000001")


def test_pulso_personal_finito_y_feedback():
    from datetime import timedelta as td

    from app.estado import hoy
    from conftest import arrancar

    with arrancar(sembrar=True) as c:
        c.post("/economia/obligaciones", json={"nombre": "Matrícula", "monto": "900000", "moneda": "COLt", "vence": (hoy() + td(days=3)).isoformat(), "prioridad": "alta"})
        p = c.get("/agente/pulso").json()
        assert 1 <= len(p["tarjetas"]) <= 5 and p["cierre"] == "Eso es todo por hoy."
        assert [t["nivel"] for t in p["tarjetas"]] == sorted(t["nivel"] for t in p["tarjetas"])
        assert c.get("/agente/pulso").json()["id"] == p["id"]  # uno al día
        plan = c.get("/agente/rutas").json()
        assert any(t["origen"] == "USDC" for paso in plan["pasos"] for t in paso["tramos"])  # el dólar que menos rinde primero
        c.post("/agente/pulso/feedback", json={"tipo": "meta_atrasada", "reaccion": "ocultar"})
        p2 = c.post("/agente/pulso").json()
        assert all(t["tipo"] != "meta_atrasada" for t in p2["tarjetas"])
