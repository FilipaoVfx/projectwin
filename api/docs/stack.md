# Radar del stack: generador de recibos de demostración

El radar del stack lee los recibos y avisos de los servicios que paga un indie hacker o freelancer: VPS, Claude, Supabase, Vercel, dominios, API de OpenAI y Copilot. Con eso arma el inventario de gastos recurrentes en dólares, avisa antes de cada cobro, detecta subidas de precio y muestra los dominios que no se usan.

Este documento cubre la **primera pieza**, el generador de recibos sintéticos. Sirve para dos cosas:

1. **Llenar la bandeja que escucha el radar** con correos parecidos a los reales, enviados por Gmail a la misma cuenta.
2. **Ser el set de prueba del radar.** La respuesta correcta de cada recibo se guarda en `indice.json`, fuera del correo, y sirve para medir cuánto acierta la lectura.

Código: [`app/stack/catalogo.py`](../app/stack/catalogo.py) (datos investigados, con fuentes) y [`app/stack/generador.py`](../app/stack/generador.py).

```bash
.venv/bin/python -m app.stack.generador --perfil indie_hacker --hoy 2026-11-29 --salida var/recibos-demo
# 25 recibos (.eml) + indice.json (respuestas esperadas) + vista.html (para revisarlos en el navegador)
```

## Lo que es y lo que no es

Los recibos **copian la estructura, los montos y los plazos** de cada servicio. **No copian** su marca, logos, diseño, numeración, remitente ni datos legales. Cada uno lo dice en tres lugares:

- En el asunto: `[pulso demo]`.
- En el pie: «Recibo sintético de demostración generado por Pulso… No fue emitido por {proveedor} y no tiene validez comercial ni fiscal».
- En las cabeceras: `X-Pulso-Demo: 1`.

La tarjeta que aparece siempre es `Visa •••• 4242`, la tarjeta de prueba de Stripe.

## Lo que se investigó (29 nov 2026)

| Servicio | Datos que usa el generador | Fuente |
|---|---|---|
| **Claude** (Anthropic) | Pro 20 USD al mes (o 200 al año), Max 100, Ultra 200. Asunto real: «Your receipt from Anthropic». Se cobra con tarjeta y el recibo llega después de cada cobro. Los créditos de uso tienen recibo aparte. El impuesto depende de la dirección del medio de pago | [precios](https://claude.com/pricing) · [recibos](https://support.claude.com/en/articles/8325618) · [facturas](https://support.claude.com/en/articles/16607638-understanding-your-pro-max-or-ultra-plan-invoices) |
| **Supabase** | Pro 25 USD al mes, cobrados por adelantado. La factura sale al reiniciar el ciclo: la cuota fija es del ciclo nuevo y el uso, del anterior. Cómputo Micro 10 USD por proyecto (744 h), menos 10 USD de créditos de cómputo. Egreso: 250 GB incluidos y luego 0,09 USD por GB. 100.000 usuarios activos al mes incluidos | [factura mensual](https://supabase.com/docs/guides/platform/your-monthly-invoice) · [precios](https://supabase.com/pricing) |
| **Vercel** | Pro 20 USD al mes: incluye un asiento para desplegar y 20 USD de crédito de uso. Cada asiento extra cuesta 20 USD. Cobra al inicio del ciclo, solo mensual y solo con tarjeta. La factura incluye el uso extra del ciclo anterior y luego llega el recibo. Si el uso se dispara, hay facturas «Partial» | [Pro](https://vercel.com/docs/plans/pro-plan) · [facturación](https://vercel.com/docs/plans/pro-plan/billing) · [factura](https://vercel.com/docs/pricing/understanding-my-invoice) |
| **Hostinger** (VPS) | KVM 1/2/4: 6,49, 8,79 y 12,99 USD al mes de entrada, con 24 meses pagados por adelantado. La renovación cuesta 11,99, 14,99 y 28,99 USD al mes. Con renovación automática, cobra 14 días antes en los planes de un año o más, el día del vencimiento en los mensuales y 27 días antes en los dominios. Si no se paga, el servicio se suspende al vencer | [precios](https://www.hostinger.com/pricing/vps-hosting) · [renovación](https://www.hostinger.com/support/3316237-how-to-automatically-renew-hostinger-services/) · [facturas impagas](https://www.hostinger.com/support/5401909-how-to-delete-an-unpaid-invoice-at-hostinger/) |
| **Dominios** (GoDaddy) | La renovación de un .com cuesta unos 22,99 USD al año (según fuentes de terceros). **ICANN obliga a avisar** unos 30 días antes (entre 26 y 35) y unos 7 días antes (entre 4 y 10). Si no se renueva, hay un aviso más dentro de los 5 días siguientes, con instrucciones para renovar | [ICANN ERRP](https://www.icann.org/resources/pages/errp-2013-02-28-en) · [precios](https://zoutons.com/news/godaddy-domain-pricing-2026-renewal-explained) |
| **OpenAI API** | Créditos prepagos con recarga automática, activada por defecto: cuando el saldo baja de un umbral, recarga hasta un objetivo. La recarga mínima es de 5 USD y los créditos vencen al año. Si la recarga falla, llega un correo | [facturación prepaga](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing) |
| **GitHub Copilot** | Pro 10 USD al mes y Pro+ 39 USD al mes. Llega un recibo por correo con cada cobro, con un PDF adjunto | [planes](https://github.com/features/copilot/plans) · [recibos PDF](https://github.blog/news-insights/pdf-receipts/) |
| **IVA en Colombia** | Los servicios digitales prestados desde el exterior a usuarios en Colombia causan IVA del 19 %. Es la regla general; no se verificó que cada proveedor lo cobre, así que es una opción (`--sin-iva` lo quita) | [DIAN](https://www.dian.gov.co/Prensa/Paginas/NG-Prestadores-de-servicios-desde-el-exterior.aspx) · [Resolución 17 de 2020](https://normograma.dian.gov.co/dian/compilacion/docs/resolucion_dian_0017_2020.htm) |

**Supuestos (no verificados):**
- Solo el asunto de Anthropic está confirmado; los demás son plausibles (`asunto_verificado` en el catálogo).
- No se encontró cuándo envía Hostinger sus recordatorios ni cuál es el formato de los correos de GoDaddy.
- El cargo de ICANN de 0,20 USD por dominio y año no se verificó en esta investigación.
- Se supone que Hostinger y GoDaddy escriben en español a un cliente en Colombia y los demás en inglés.

## El perfil «indie_hacker» (3 meses, 25 correos)

Un indie hacker colombiano que cobra en dólares. Cada escenario activa una regla del radar:

| Escenario | Qué pasa en los correos | Qué debería hacer el radar |
|---|---|---|
| `cobro` | Claude Max, Copilot Pro, Supabase y Vercel cada mes | Inventario y costo mensual del stack |
| `recarga` | Cuatro recargas de 20 USD de la API de OpenAI, cada vez más seguidas | Detectar que el uso crece |
| `subida_precio` | Supabase pasa de 29,75 a 47,01 USD (segundo proyecto y egreso extra) y Vercel de 23,80 a 47,60 USD (un asiento más) | Alertar y explicar la causa |
| `compra` → `subida_precio` → `pago_fallido` | El VPS de Hostinger se compró a 8,79 USD al mes y renueva a 14,99. La factura de renovación es de 428,11 USD y el cobro automático falla 14 días antes | Apartar los dólares antes de que venza y explicar el salto |
| `aviso_30_dias`, `aviso_7_dias`, `vencido` | Tres dominios: uno en uso con renovación automática, uno abandonado sin renovación automática y uno que ya venció | Proponer dejar vencer el abandonado y recuperar el vencido si importa |

Los montos incluyen el IVA del 19 % salvo con `--sin-iva`. En 3 meses, el perfil paga 968,25 USD y tiene 428,11 USD por renovar.

## La respuesta esperada (`indice.json`)

Por cada correo:
- **Identificación:** `archivo`, `asunto`, `id` (también va en la cabecera `X-Pulso-Demo-Id`), `numero` y `referencia` (organización o dominio).
- **Servicio:** `servicio`, `proveedor`, `producto`, `categoria` y `plan`.
- **Clasificación:** `tipo` (`recibo`, `factura`, `aviso_renovacion`, `pago_fallido` o `aviso_vencido`) y `escenario`.
- **Montos:** `fecha`, `moneda`, `subtotal`, `impuesto`, `total` y `precio_anterior` (solo en una subida).
- **Plazos y estado:** `ciclo`, `periodo_desde` y `periodo_hasta`, `pagado`, `proximo_cobro`, `vence` y `renovacion_automatica`.

Ninguno de estos datos viaja en el correo: el radar tiene que sacarlos del texto, como pasaría con un recibo real.

## Envío por Gmail

[`app/stack/gmail.py`](../app/stack/gmail.py) autoriza una cuenta de Gmail con dos permisos, **leer** (`gmail.readonly`, para el radar) y **enviar** (`gmail.send`, para el generador), y le envía los recibos a ella misma. Llegan a la bandeja de entrada como no leídos.

| Variable | Para qué |
|---|---|
| `PULSO_GMAIL_CLIENTE` | JSON del cliente OAuth «web» de Google Cloud. Debe tener registrada la dirección de retorno `http://localhost:8765/gmail/callback` |
| `PULSO_GMAIL_CUENTA` | Cuenta esperada. Si se autoriza otra, no se guarda nada |

**Autorizar.** Funciona como el login de Belo:
1. Abrir `<URL de la API>/gmail/conectar`, un enlace corto que redirige a Google.
2. Aceptar los dos permisos.
3. Copiar la dirección `http://localhost:8765/gmail/callback?...` en la que termina el navegador.
4. Ejecutar:

```bash
.venv/bin/python -m app.stack.gmail completar "<dirección>"
```

El token queda en `<PULSO_DIR_DATOS>/gmail/token.json`, con permisos `600` y fuera de git.

**Enviar:**

```bash
.venv/bin/python -m app.stack.gmail enviar --hoy 2026-11-29                     # los 25 del perfil
.venv/bin/python -m app.stack.gmail enviar --servicio hostinger --escenario pago_fallido --repetir   # uno, en vivo
.venv/bin/python -m app.stack.gmail enviar --simular                            # qué enviaría, sin enviar
.venv/bin/python -m app.stack.gmail estado
```

Los enviados quedan anotados en `gmail/enviados.json` para no repetirlos; `--repetir` los vuelve a mandar.

## El lector del radar

[`app/stack/radar.py`](../app/stack/radar.py) escucha la bandeja y [`app/stack/rutas.py`](../app/stack/rutas.py) expone el resultado. Funciona en cuatro pasos:

1. **Escucha.** Cada `PULSO_RADAR_INTERVALO_S` (60 s), busca en Gmail los correos nuevos que cumplen `PULSO_RADAR_CONSULTA` (por defecto, `in:inbox subject:"[pulso demo]"`). Gmail se lee con permiso de solo lectura. Cada correo se procesa una sola vez (el id de Gmail es la clave).
2. **Interpreta.**
   - Con **IA**: salida estructurada con el esquema `ESQUEMA_RECIBO`. El correo entra como *dato*; la instrucción dice que no obedezca órdenes que vengan dentro.
   - Sin IA, o si falla, con **reglas** (`leer_reglas`). Entiende rótulos en inglés y español y montos como «$1,234.56» o «US$ 1.234,56».
   - `PULSO_RADAR_LECTOR=auto|ia|reglas` elige el modo.
3. **Las reglas deciden.**
   - **Suscripción.** Cada correo se agrupa por servicio con una clave canónica. Por ejemplo, «KVM 2» y «VPS KVM 2» son `hostinger:kvm-2`, y la referencia nunca es un número de recibo.
   - **Historial y estado.** El historial no tiene duplicados. El estado es `activa`, `por_renovar`, `pago_fallido`, `vencida`, `dejar_vencer` o `cancelada`.
   - **Costo mensual normalizado.** Un plan anual cuenta /12; uno de 24 meses, /24; uno por uso, el promedio de 90 días.
   - **Subida de precio.** Se avisa si sube más del 10 % y al menos 1 USD. La explicación compara los conceptos sin fechas y sin el impuesto, que es consecuencia y no causa.
   - **Gemelo.** La suscripción entra como **obligación en USDT** (`origen: radar`, categoría `stack`), así la ven la proyección y el agente.
4. **Avisa.** Publica en el bus el evento `stack` (`leyendo`, `recibo`, `suscripcion`, `reconstruido`) y pide una evaluación al agente.

### Reglas del agente (dentro de `POST /agente/evaluar`)

| Regla | Cuándo | Qué propone |
|---|---|---|
| **R8 Cobro cercano** | Una renovación pendiente o un pago fallido en los próximos 14 días. También un cobro con tarjeta en los próximos 3 días | Si faltan USDT para lo que viene, una **conversión** por lo que falta (pasa por el pacto y por tu OK). Si alcanzan, un aviso. Urgencia alta si el pago falló |
| **R9 Subida de precio** | Más del 10 % frente al cobro anterior | Aviso con la causa: por ejemplo, «Nuevo: Compute Hours Micro — project 2 (10,00 USD)» |
| **R10 Dominios** | Vence en 35 días o menos y no tiene renovación automática, o ya venció | Aceptar deja vencer el dominio (o lo recupera, si ya venció) y lo saca del plan |
| **R11 Costo del stack** | Siempre que haya servicios | Hallazgo: «Tu stack cuesta X USD al mes (Y % de tus ingresos)» |

Pulso **no paga con tarjeta**. Prevé los dólares, avisa y, si faltan, el agente propone convertir solo lo necesario. En modo real, esa conversión es la señal que llega a la app de Belo para firmar.

### Rutas (`/stack`, con `X-Pulso-Clave`)

| Ruta | Para qué |
|---|---|
| `GET /stack/resumen` | Costo mensual y anual, por categoría, por renovar, próximos cobros (30 días), alertas, peso en los ingresos y estado del lector |
| `GET /stack/suscripciones` · `GET /stack/suscripciones/{id}` | Servicios detectados; el detalle incluye historial y recibos |
| `POST /stack/suscripciones/{id}/decision` | `mantener`, `dejar_vencer`, `cancelada` o `recuperar` |
| `GET /stack/recibos` · `GET /stack/recibos/{id}` | Correos leídos y lo que entendió el radar (`fuente`: `ia` o `reglas`) |
| `GET /stack/recibos/{id}/original` | El correo tal como llegó. El HTML va **saneado**: sin scripts, marcos, formularios, manejadores de eventos ni enlaces `javascript:`. La app lo muestra en un `iframe` con `sandbox` |
| `POST /stack/recibos/importar` | Importar un `.eml` sin pasar por Gmail |
| `GET /stack/lector` · `POST /stack/lector/revisar` · `POST /stack/lector/reconstruir` | Estado del lector, revisar ahora, y rearmar el stack con lo ya leído (sin volver a llamar a la IA) |
| `POST /stack/demo/en-vivo` | Solo en modo simulado. Manda a la bandeja un recibo con fecha de hoy (`recarga_openai`, `subida_vercel`, `dominio_por_vencer`, `pago_fallido_vps`). En unos 15 s aparece en la app |

### Qué tan bien lee (29 nov 2026, 25 recibos del perfil)

```bash
.venv/bin/python -m app.stack.evaluar --lector reglas
PULSO_IA_PROVEEDOR=cli .venv/bin/python -m app.stack.evaluar --lector ia
```

| Lector | Servicio | Tipo | Total | Fecha | Pagado | Vence | Próximo cobro | Referencia | Renov. automática | Tiempo |
|---|---|---|---|---|---|---|---|---|---|---|
| Reglas | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | ~0 s |
| IA (Claude, esfuerzo bajo) | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 84 % → corregido* | 6,7 s por correo |

\* La IA marcaba como automáticas las recargas de OpenAI, y tenía razón: el correo dice «we automatically recharged it». Se corrigió la respuesta esperada.

Las reglas aciertan todo porque conocen este formato. La IA es la que generaliza a recibos reales de otros proveedores. Con los correos reales de Gmail aparecieron variaciones que las pruebas no mostraban, como el nombre del plan escrito de dos formas o el número de recibo como referencia. Ahora las corrigen reglas fijas y quedaron cubiertas por pruebas.
