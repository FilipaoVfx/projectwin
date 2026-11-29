"""Catálogo del stack de un indie hacker o freelancer, con datos investigados el 2026-11-29.

Cada servicio guarda lo que hace creíble un recibo: los planes y precios vigentes, cuándo y cómo cobra, qué
líneas trae y qué avisos envía. Cada dato tiene su fuente y se indica cuándo es un supuesto.

Los recibos que salen de aquí son **sintéticos**. Copian la estructura, los montos y los plazos de cada servicio,
pero no su marca, su diseño, su numeración, su remitente ni sus datos legales. Todos dicen que son de demostración.
"""

from decimal import Decimal as D

VERIFICADO = "2026-11-29"
TARJETA = "Visa •••• 4242"  # el último grupo es el de la tarjeta de prueba de Stripe: delata que es de demostración

SERVICIOS: dict[str, dict] = {
    "claude": {
        "proveedor": "Anthropic",
        "producto": "Claude",
        "categoria": "ia",
        "idioma": "en",
        "asunto": "Your receipt from Anthropic",
        "asunto_verificado": True,
        "planes": {
            "pro": {"nombre": "Claude Pro", "precio": D("20.00"), "ciclo": "mensual"},
            "pro_anual": {"nombre": "Claude Pro (annual)", "precio": D("200.00"), "ciclo": "anual"},
            "max": {"nombre": "Claude Max", "precio": D("100.00"), "ciclo": "mensual"},
            "ultra": {"nombre": "Claude Ultra", "precio": D("200.00"), "ciclo": "mensual"},
        },
        "como_cobra": "Renueva cada mes (Pro también cada año) con tarjeta de crédito o débito. Después de cada cobro, "
        "el recibo llega al correo de facturación. Los créditos de uso se cobran aparte y tienen su propio recibo.",
        "impuestos": "Se calculan con la dirección del medio de pago. Los precios publicados no incluyen impuestos.",
        "avisos": "No se encontró un aviso antes de la renovación.",
        "fuentes": [
            "https://claude.com/pricing",
            "https://support.claude.com/en/articles/8325618",
            "https://support.claude.com/en/articles/16607638-understanding-your-pro-max-or-ultra-plan-invoices",
        ],
    },
    "supabase": {
        "proveedor": "Supabase",
        "producto": "Supabase",
        "categoria": "base_de_datos",
        "idioma": "en",
        "asunto": "Your Supabase invoice",
        "asunto_verificado": False,
        "planes": {"pro": {"nombre": "Pro Plan", "precio": D("25.00"), "ciclo": "mensual"}},
        "uso": {
            "computo_micro_mes": D("10.00"),  # 744 h de una instancia Micro por proyecto
            "creditos_computo": D("10.00"),  # los planes pagos traen 10 USD de créditos de cómputo al mes
            "egreso_incluido_gb": 250,
            "egreso_usd_gb": D("0.09"),
            "mau_incluidos": 100_000,
        },
        "como_cobra": "Se factura al reiniciar el ciclo. La cuota fija es del ciclo que empieza; el uso, del ciclo que terminó. "
        "Se cobra solo al medio de pago activo.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "Avisa por correo cuando se supera una cuota.",
        "fuentes": [
            "https://supabase.com/docs/guides/platform/your-monthly-invoice",
            "https://supabase.com/pricing",
        ],
    },
    "vercel": {
        "proveedor": "Vercel",
        "producto": "Vercel",
        "categoria": "hosting",
        "idioma": "en",
        "asunto": "Your Vercel receipt",
        "asunto_verificado": False,
        "planes": {"pro": {"nombre": "Pro Plan", "precio": D("20.00"), "ciclo": "mensual"}},
        "uso": {"asiento_extra": D("20.00"), "credito_uso": D("20.00")},
        "como_cobra": "Cobra al inicio de cada ciclo, solo mensual y solo con tarjeta. La factura cubre el ciclo que empieza y "
        "el uso extra del anterior. Después del cobro manda un recibo. Si el uso se dispara, puede emitir una factura «Partial» a mitad del ciclo.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "Las facturas van al primer dueño del equipo o al destinatario que se configure.",
        "fuentes": [
            "https://vercel.com/docs/plans/pro-plan",
            "https://vercel.com/docs/plans/pro-plan/billing",
            "https://vercel.com/docs/pricing/understanding-my-invoice",
        ],
    },
    "hostinger": {
        "proveedor": "Hostinger",
        "producto": "VPS",
        "categoria": "infraestructura",
        "idioma": "es",
        "asunto": "Factura de Hostinger",
        "asunto_verificado": False,
        "planes": {
            # precio de entrada con plazo de 24 meses y precio de renovación (página de precios, promoción vigente)
            "kvm1": {"nombre": "VPS KVM 1", "precio": D("6.49"), "renovacion": D("11.99"), "ciclo": "24_meses"},
            "kvm2": {"nombre": "VPS KVM 2", "precio": D("8.79"), "renovacion": D("14.99"), "ciclo": "24_meses"},
            "kvm4": {"nombre": "VPS KVM 4", "precio": D("12.99"), "renovacion": D("28.99"), "ciclo": "24_meses"},
        },
        "como_cobra": "Se paga por adelantado por 1, 12 o 24 meses. Con renovación automática, el cobro se intenta 14 días "
        "antes en los planes anuales o más largos, el día del vencimiento en los mensuales y 27 días antes en los dominios. "
        "La factura de renovación se genera unos días antes del fin del ciclo. Un servicio impago se suspende al vencer.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "No se encontró cuándo envía los recordatorios.",
        "fuentes": [
            "https://www.hostinger.com/pricing/vps-hosting",
            "https://www.hostinger.com/support/3316237-how-to-automatically-renew-hostinger-services/",
            "https://www.hostinger.com/support/5401909-how-to-delete-an-unpaid-invoice-at-hostinger/",
            "https://www.hostinger.com/support/5401907-how-to-download-invoices-for-hostinger-purchases/",
        ],
    },
    "godaddy": {
        "proveedor": "GoDaddy",
        "producto": "Dominios",
        "categoria": "dominio",
        "idioma": "es",
        "asunto": "Renovación de tu dominio",
        "asunto_verificado": False,
        "planes": {"com": {"nombre": "Renovación de dominio .COM", "precio": D("22.99"), "ciclo": "anual"}},
        "uso": {"cargo_icann": D("0.20")},  # supuesto: el cargo de ICANN por dominio y año; no se verificó en esta investigación
        "como_cobra": "La renovación de un .com cuesta alrededor de 22,99 USD al año, según fuentes de terceros. Con renovación automática, se cobra antes del vencimiento.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "ICANN (ERRP) obliga a avisar dos veces antes del vencimiento: uno a unos 30 días (entre 26 y 35) y otro a unos 7 días "
        "(entre 4 y 10). Si no se renueva, hay un aviso más dentro de los 5 días posteriores, con instrucciones para renovar.",
        "fuentes": [
            "https://www.icann.org/resources/pages/errp-2013-02-28-en",
            "https://zoutons.com/news/godaddy-domain-pricing-2026-renewal-explained",
            "https://priceworld.com/domains/godaddy/",
        ],
    },
    "openai": {
        "proveedor": "OpenAI",
        "producto": "OpenAI API",
        "categoria": "ia",
        "idioma": "en",
        "asunto": "Your receipt from OpenAI",
        "asunto_verificado": False,
        "planes": {"creditos": {"nombre": "API credits (auto-recharge)", "precio": D("20.00"), "ciclo": "uso"}},
        "uso": {"recarga_minima": D("5.00")},
        "como_cobra": "Créditos prepagos. La recarga automática viene activada: cuando el saldo baja de un umbral, recarga hasta "
        "un saldo objetivo, con un límite mensual opcional. La recarga mínima es de 5 USD y los créditos vencen al año. "
        "Si la recarga falla, llega un correo.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "Correo cuando falla una recarga.",
        "fuentes": [
            "https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing",
        ],
    },
    "copilot": {
        "proveedor": "GitHub",
        "producto": "GitHub Copilot",
        "categoria": "herramientas",
        "idioma": "en",
        "asunto": "[GitHub] Payment Receipt",
        "asunto_verificado": False,
        "planes": {
            "pro": {"nombre": "GitHub Copilot Pro", "precio": D("10.00"), "ciclo": "mensual"},
            "pro_plus": {"nombre": "GitHub Copilot Pro+", "precio": D("39.00"), "ciclo": "mensual"},
        },
        "como_cobra": "Manda un recibo por correo con cada cobro a la tarjeta, con un PDF adjunto. Se le pueden agregar razón social, dirección y NIT.",
        "impuestos": "No se encontró el detalle.",
        "avisos": "No se encontró un aviso antes de la renovación.",
        "fuentes": [
            "https://github.com/features/copilot/plans",
            "https://github.blog/news-insights/pdf-receipts/",
        ],
    },
}

# Colombia: los servicios digitales prestados desde el exterior a usuarios en Colombia causan IVA del 19 %.
# Es la regla general. No se verificó que cada uno de estos proveedores lo cobre, así que es una opción del perfil.
IVA_COLOMBIA = D("0.19")
FUENTES_IVA = [
    "https://www.dian.gov.co/Prensa/Paginas/NG-Prestadores-de-servicios-desde-el-exterior.aspx",
    "https://normograma.dian.gov.co/dian/compilacion/docs/resolucion_dian_0017_2020.htm",
]
