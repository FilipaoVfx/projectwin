# Planificador de rutas de pago y Pulso personal

Código: [`app/rutas.py`](../app/rutas.py); se integra en `Agente.evaluar` (R1 y R2). Pruebas: [`tests/test_rutas.py`](../tests/test_rutas.py).

## Qué resuelve (auditoría del 29 nov 2026)

| Antes | Ahora |
|---|---|
| Cada recomendación miraba el saldo como si las demás no existieran: dos pagos usaban los mismos pesos | **Un solo plan** que reserva cada saldo una vez (`restante`). R4 («poner a rendir») solo usa lo que el plan deja libre |
| «No alcanza» aunque sí alcanzaba: no sabía convertir USDC ↔ USDT | Rutas entre dólares digitales (par `USDC/USDT`) y **combinación de fuentes** |
| Elegía la moneda con más saldo («para que el resto siga rindiendo»), aunque fuera la que más rinde | Elige la de **menor costo total**: `diferencial estimado + rendimiento perdido a 30 días`. Gastar primero el dólar que menos rinde conserva más |
| Alternativas fijas, sin números | Cada alternativa con su costo, si alcanza sola y cuánto cuesta convertir hoy en vez de justo a tiempo |
| Cotizaba el día que evaluaba (la cotización vence en segundos) | **Justo a tiempo**: `convertir_el` es el día anterior al pago; la autonomía cotiza ese día |
| Si no alcanzaba, cubría por fecha aunque dejara sin pagar lo esencial | Si no alcanza, compara con **prioridad alta primero** y elige el plan que deja menos de lo esencial sin cubrir; lo dice |
| Sin ciclo propio | **Pulso personal** a las 7:00: hasta 5 tarjetas por urgencia, «Eso es todo por hoy», silencio si nada es urgente, feedback que ajusta el día siguiente |

## Supuestos (y cómo se protegen)

- **Diferenciales estimados:** `PULSO_RUTAS_SPREAD_LOCAL=0.008` (pesos ↔ dólar) y `PULSO_RUTAS_SPREAD_ESTABLES=0.002` (USDT ↔ USDC). Belo incluye su comisión en el precio y solo la muestra al cotizar. Al aceptar, la cotización real pasa por el pacto, que frena un desvío de precio mayor al permitido.
- **Las criptomonedas de precio variable** (BTC, ETH, SOL) no se usan como fuente; si hay saldo, se avisa.
- **Horizonte:** `PULSO_RUTAS_HORIZONTE_DIAS=14`. Las recomendaciones salen para lo que vence en 7 días.
- **La IA no decide ni calcula.** Los números salen del motor; la IA (cuando se conecte) solo explica.

## Propiedades probadas (300 escenarios al azar)

1. Nunca se usa más saldo del que hay.
2. Si en total alcanza, no se declara faltante.
3. Lo cubierto más lo faltante es exactamente lo pedido.
4. La ruta elegida nunca es más cara que otra que cubra todo sola.

## Rutas

| Ruta | Para qué |
|---|---|
| `GET /agente/rutas` | El plan de los próximos días: cada pago, lo apartado, los tramos de conversión, las rutas evaluadas con su costo y lo que no alcanza |
| `GET /agente/pulso` · `POST /agente/pulso` | El Pulso de hoy (uno al día) y regenerarlo |
| `POST /agente/pulso/feedback` | `{tipo, reaccion: util · no_util · ocultar · neutral}`. Lo urgente nunca se oculta |

## Cerebro: crítico → motor → explicador (OpenAI, `app/cerebro.py`)

`POST /agente/analisis` (unos 80 s) · `GET /agente/analisis` (el último).

1. **Crítico (B, `SISTEMA_CRITICO`).** Hace de director financiero personal. Lee el estado y el plan del motor y busca, en orden: supuestos frágiles, concentración y timing, costo de oportunidad, coherencia con metas y prioridades. Cada riesgo cita su evidencia (campo y valor). Propone **como máximo 3 escenarios** con cambios que el motor sabe simular, entre ellos `quitar_ingreso` y `retrasar_ingreso`.
2. **Motor.** Valida cada escenario (los mal formados se descartan y se informan) y los calcula con `Gemelo.escenarios`.
3. **Explicador (A, `SISTEMA_EXPLICADOR`).** Escribe titular, resumen, plan explicado (ruta, por qué frente a las descartadas, cuándo), lectura de cada escenario, recomendación con su compromiso, riesgos, supuestos, qué cambiaría la decisión y datos faltantes. **Toda cifra tiene que estar en los datos.**
4. **Verificación.** Cada número del texto se compara con los datos (tolerancia de redondeo, tasas como porcentaje; se excluyen fechas y conteos ≤ 31). Si hay cifras que no aparecen, se pide una corrección **una vez**; si persisten, el análisis queda `verificado: false` y se listan.

**Privacidad:** a OpenAI van montos, monedas, fechas y nombres de conceptos. No van correos, belotags, destinos ni nombres de pagadores (`tests/test_cerebro.py`).

**Configuración:**
- `OPENAI_API_KEY`: está en `.env.*`, fuera de git.
- `PULSO_CEREBRO_MODELO`: por defecto `gpt-5.5`.
- `PULSO_CEREBRO_ESFUERZO_CRITICO` (`medium`) y `PULSO_CEREBRO_ESFUERZO_EXPLICADOR` (`low`).

**Primera corrida real (29 nov 2026, gpt-5.5):**
- Tiempos: 42 s el crítico y 81 s en total. Quedó verificado tras un reintento.
- El crítico detectó un cobro atrasado tratado como seguro, un ingreso con probabilidad 0,7, la concentración de pagos entre el 3 y el 6 de diciembre y el VPS con cobro fallido.
- Los 3 escenarios que propuso fueron válidos.
- **Matiz encontrado:** «retrasar» un ingreso ya atrasado lo vuelve a meter en la proyección, así que el escenario sale más optimista que el actual. El explicador lo advirtió; conviene modelar ese caso como `quitar_ingreso`.
