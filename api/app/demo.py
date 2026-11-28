"""Datos de demostración (solo modo simulado): Valentina, diseñadora freelance en Medellín.

Cobra en dólares a un cliente de Miami, paga en pesos colombianos, ahorra para un viaje y arma
con amigos una «vaca» para Cartagena. Las fechas se calculan desde hoy para que la demo siempre
tenga algo que vencer en los próximos días.
"""

from datetime import timedelta

from .captura import registrar_factura
from .economia import sumar_meses
from .estado import e, hoy


def sembrar() -> bool:
    """Siembra una sola vez (si no hay perfil). Devuelve True si sembró."""
    if e.docs.buscar("perfil", "yo"):
        return False
    h = hoy()
    proximo = lambda dia: (h.replace(day=dia) if h.day <= dia else sumar_meses(h.replace(day=dia), 1)).isoformat()  # noqa: E731

    e.docs.guardar("perfil", {"id": "yo", "nombre": "Valentina Ríos", "belotag": "valen.rios", "moneda_base": "COLt",
                              "colchon_minimo": {"monto": "300000", "moneda": "COLt"}, "pais": "CO"})
    e.pacto.guardar({**e.pacto.datos, "topes_por_operacion": {"USDT": "300", "USDC": "300", "COLt": "1500000", "ARGt": "30000"}})

    obligaciones = [
        ("Arriendo", "1200000", "COLt", proximo(5) if h.day != 5 else h.isoformat(), "mensual", "vivienda", "alta", "arriendo.demo"),
        ("Plan de celular", "45000", "COLt", (h + timedelta(days=2)).isoformat(), "mensual", "servicios", "media", "claro.demo"),
        ("Internet", "89900", "COLt", proximo(10), "mensual", "servicios", "media", None),
        ("Adobe Creative Cloud", "25", "USDT", proximo(8), "mensual", "suscripcion", "media", None),
        ("Declaración de renta", "2400000", "COLt", sumar_meses(h, 2).replace(day=15).isoformat(), "unica", "impuestos", "alta", None),
    ]
    for nombre, monto, moneda, vence, rec, cat, prio, destino in obligaciones:
        e.docs.crear("obligaciones", {"nombre": nombre, "monto": monto, "moneda": moneda, "vence": vence, "recurrencia": rec, "categoria": cat,
                                      "prioridad": prio, "destino": destino, "tipo_destino": "BELOTAG", "estado": "pendiente", "pagadas": [], "origen": "demo", "notas": None})

    ingresos = [
        ("Pago cliente Miami", "1200", "USDT", proximo(15), "mensual", "Cliente Miami LLC", 1.0),
        ("Proyecto de branding local", "1800000", "COLt", (h + timedelta(days=22)).isoformat(), "unica", "Café Laureles", 0.7),
        ("Cliente Bogotá (logo)", "300", "USDT", (h - timedelta(days=8)).isoformat(), "unica", "Estudio Bogotá", 1.0),
    ]
    for desc, monto, moneda, cuando, rec, pagador, prob in ingresos:
        e.docs.crear("ingresos_esperados", {"descripcion": desc, "monto": monto, "moneda": moneda, "fecha": cuando, "recurrencia": rec, "pagador": pagador,
                                            "probabilidad": prob, "estado": "esperado", "recibidas": [], "origen": "demo"})

    e.docs.crear("metas", {"nombre": "Viaje a Brasil", "monto_objetivo": "800", "moneda": "USDT", "fecha_objetivo": sumar_meses(h, 7).isoformat(),
                           "ahorrado": "120", "prioridad": "media", "aporte_mensual": "80", "estado": "activa", "origen": "demo"})
    e.docs.crear("metas", {"nombre": "Colchón de 3 meses", "monto_objetivo": "4000000", "moneda": "COLt", "fecha_objetivo": sumar_meses(h, 6).isoformat(),
                           "ahorrado": "300000", "prioridad": "alta", "aporte_mensual": None, "estado": "activa", "origen": "demo",
                           "creado": sumar_meses(h, -4).isoformat() + "T12:00:00Z"})

    # Cuatro compras de supermercado, una por mes, con precios que suben distinto.
    precios = {
        "leche entera": ["4200", "4350", "4500", "4650"],
        "arroz": ["3800", "3800", "3950", "4100"],
        "huevos": ["16500", "17200", "17900", "18500"],
        "cafe": ["21000", "21000", "22500", "23900"],
        "pan tajado": ["5000", "5200", "5200", "5400"],
        "aceite": ["12900", "13500", "13500", "14200"],
    }
    cantidades = {"leche entera": "6", "arroz": "2", "huevos": "1", "cafe": "1", "pan tajado": "2", "aceite": "1"}
    for i, meses_atras in enumerate((3, 2, 1, 0)):
        dia = sumar_meses(h, -meses_atras) - timedelta(days=3)
        items = []
        for producto, serie in precios.items():
            total = int(serie[i]) * int(cantidades[producto])
            items.append({"descripcion": producto.upper(), "producto_normalizado": producto, "cantidad": cantidades[producto], "unidad": "un",
                          "precio_unitario": serie[i], "total": str(total)})
        registrar_factura({"emisor": "Supermercado Laureles", "fecha": dia.isoformat(), "moneda": "COP", "total": str(sum(int(x["total"]) for x in items)),
                           "categoria": "supermercado", "es_cuenta_por_pagar": False, "items": items}, None, False, "demo")

    # La «vaca» para Cartagena: Valentina custodia el fondo.
    inicio = sumar_meses(h, -2).replace(day=1)
    yo = {"id": "yo", "nombre": "Valentina Ríos", "belotag": "valen.rios", "rol": "administrador", "estado": "activo", "es_yo": True,
          "desde": inicio.isoformat(), "capacidad_mensual": None}
    ana = {"id": "ana01", "nombre": "Ana Restrepo", "belotag": "ana.demo", "rol": "integrante", "estado": "activo", "es_yo": False,
           "desde": inicio.isoformat(), "capacidad_mensual": "60"}
    camilo = {"id": "cam01", "nombre": "Camilo Duque", "belotag": "camilo.demo", "rol": "integrante", "estado": "activo", "es_yo": False,
              "desde": inicio.isoformat(), "capacidad_mensual": "40"}
    sofia = {"id": "sof01", "nombre": "Sofía Gómez", "belotag": "sofi.demo", "rol": "integrante", "estado": "invitado", "es_yo": False,
             "desde": None, "capacidad_mensual": None}
    aportes = []
    for n, mes in enumerate((2, 1, 0)):
        cuando = min(sumar_meses(h, -mes).replace(day=5), h).isoformat()
        aportes.append({"id": f"ap-yo-{n}", "miembro_id": "yo", "monto": "50.00", "fecha": cuando, "nota": None, "operacion_id": None, "estado": "apartado"})
        aportes.append({"id": f"ap-ana-{n}", "miembro_id": "ana01", "monto": "50.00", "fecha": cuando, "nota": None, "operacion_id": None, "estado": "completado", "verificado": "demo"})
    aportes.append({"id": "ap-cam-0", "miembro_id": "cam01", "monto": "50.00", "fecha": sumar_meses(h, -2).replace(day=5).isoformat(), "nota": None,
                    "operacion_id": None, "estado": "completado", "verificado": "demo"})
    e.docs.crear("grupos", {
        "nombre": "Vaca para Cartagena", "descripcion": "Ahorro de los cuatro para el viaje de mitad de año", "moneda": "USDT", "custodio_belotag": "valen.rios",
        "reglas": {"aporte_minimo": "50", "frecuencia": "mensual", "dia_aporte": 5, "aprobacion_retiros": "mayoria", "retiro_maximo_pct": "100",
                   "penalidad_salida_pct": "10", "permite_salida": True},
        "miembros": [yo, ana, camilo, sofia],
        "invitaciones": [{"token": "demo-sofia", "miembro_id": "sof01", "estado": "pendiente", "creada": h.isoformat()}],
        "metas": [{"id": "meta01", "nombre": "Viaje a Cartagena", "monto_objetivo": "2000", "fecha_objetivo": sumar_meses(h, 7).isoformat(), "creada": inicio.isoformat()}],
        "aportes": aportes, "retiros": [], "estado": "activo", "creado": inicio.isoformat() + "T12:00:00Z",
    })
    return True
