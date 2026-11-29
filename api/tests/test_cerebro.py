"""Cerebro (crítico → motor → explicador) sin red: OpenAI simulado; se prueba la orquestación y la verificación de cifras."""

from app import cerebro
from conftest import arrancar


def test_critico_motor_explicador_y_cifras_verificadas(monkeypatch):
    llamadas = []

    async def falso(sistema, datos, esquema, nombre, esfuerzo):
        llamadas.append(nombre)
        if nombre == "critica":
            ing = datos["ingresos_esperados"][0]["ingreso_id"]
            return {"diagnostico": "ok", "riesgos": [], "preguntas_al_usuario": [],
                    "escenarios": [{"nombre": "Sin el cobro", "pregunta": "¿y si no llega?", "por_que": "x",
                                    "cambios": [{"tipo": "quitar_ingreso", "monto": None, "moneda": None, "fecha": None, "nombre": None, "obligacion_id": None, "ingreso_id": ing, "meta_id": None}]},
                                   {"nombre": "Inválido", "pregunta": "?", "por_que": "x",
                                    "cambios": [{"tipo": "gasto_unico", "monto": "abc", "moneda": None, "fecha": None, "nombre": None, "obligacion_id": None, "ingreso_id": None, "meta_id": None}]}]}
        assert datos["escenarios_simulados_por_el_motor"]["escenarios"][1]["nombre"] == "Sin el cobro"  # el motor la calculó
        # Primera vez inventa una cifra; tras la corrección, no.
        cifra = "777.777 COLt" if "correccion" not in datos else "una cifra menor"
        return {"titular": "t", "resumen": f"Faltan {cifra}.", "plan_explicado": [], "escenarios": [], "riesgos": [], "supuestos": [],
                "recomendacion": {"accion": "a", "por_que": "b", "compromiso": "c"}, "que_cambiaria_la_decision": [], "datos_faltantes": []}

    monkeypatch.setattr(cerebro, "_llamar", falso)
    with arrancar(sembrar=True) as c:
        r = c.post("/agente/analisis").json()
        assert llamadas == ["critica", "explicacion", "explicacion"] and r["reintento"] and r["verificado"]
        assert [x["nombre"] for x in r["escenarios_descartados"]] == ["Inválido"]
        assert c.get("/agente/analisis").json()["id"] == r["id"]


def test_el_contexto_no_lleva_datos_personales():
    import asyncio

    with arrancar(sembrar=True) as c:
        datos = c.portal.call(cerebro.contexto)
        texto = str(datos)
        for privado in ("claro.demo", "arriendo.demo", "@", "Cliente Miami LLC", "valen.rios"):
            assert privado not in texto, privado
        assert datos["plan"]["pasos"]
    _ = asyncio


def test_verificacion_de_cifras():
    datos = {"a": "865000", "b": "0.08", "c": [{"d": "20.74"}]}
    assert cerebro.no_verificadas({"t": "Faltan 865.000 COLt, rinde 8 % y son 20,74 USDT el 4 de diciembre"}, datos) == []
    assert cerebro.no_verificadas({"t": "Ahorras 123.456 COLt"}, datos) == ["123.456"]


def test_el_contexto_marca_que_ingresos_cuentan_en_la_proyeccion():
    with arrancar(sembrar=True) as c:
        ingresos = {i["concepto"]: i for i in c.portal.call(cerebro.contexto)["ingresos_esperados"]}
        atrasado = ingresos["Cliente Bogotá (logo)"]
        assert atrasado["atrasado"] and atrasado["contado_en_la_proyeccion"] is False
        assert ingresos["Pago cliente Miami"]["contado_en_la_proyeccion"] is True
