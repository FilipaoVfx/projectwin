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
