# Gemelo digital económico (`/economia` y `/perfil`)

El gemelo es la **foto** y la **película** de la plata de la persona. La foto son los saldos de Belo consolidados en una moneda; la película es la proyección día a día con lo que vence y lo que va a entrar. Todo se calcula de forma determinista.

Código: [`app/economia.py`](../app/economia.py) · Pruebas: [`tests/test_economia.py`](../tests/test_economia.py)

## Conceptos

| Concepto | Dónde vive | Notas |
|---|---|---|
| **Moneda base** | `/perfil` → `moneda_base` | En ella se consolidan resumen, disponibilidad, proyección y escenarios. Ejemplo: `COLt` para alguien en Colombia |
| **Colchón** | `/perfil` → `colchon_minimo` | Reserva que nunca se cuenta como libre. Las alertas avisan cuando la proyección baja de él |
| **Saldos** | Belo (`belo_get_balances`) | Cada moneda con su rendimiento anual |
| **Obligaciones** | Pulso | Lo que hay que pagar: monto, moneda, vencimiento, recurrencia, prioridad y destino de pago |
| **Ingresos esperados** | Pulso | Lo que va a entrar: monto, fecha, recurrencia, pagador y **probabilidad** |
| **Metas** | Pulso | Objetivo, fecha, lo ahorrado y el aporte mensual comprometido |
| **Eventos** | Pulso + Belo | Acontecimientos registrados más los movimientos recientes de Belo |

**Recurrencias:** `unica`, `semanal`, `quincenal` (cada 15 días), `mensual` (el mismo día; si el mes es más corto, el último día), `bimestral`, `trimestral` y `anual`. Cada vencimiento ya pagado se guarda en `pagadas`, así una obligación recurrente sigue viva para el mes siguiente.

### Tasas de cambio y su fuente

Para consolidar hace falta convertir. Cada resumen dice de dónde salió cada tasa (`fuentes_tasas`):

| Fuente | Cuándo |
|---|---|
| `fija` | USDT y USDC (1 a 1) |
| `simulado` | Precio vivo del Belo simulado |
| `belo` | El último precio que Belo devolvió en una cotización real |
| `referencia` | Valor aproximado fijo, solo para monedas locales y solo si no hay precio de Belo |

Las cripto volátiles (BTC, ETH, SOL) **nunca** usan referencia: si no hay precio de Belo, quedan fuera de la suma y aparecen en `sin_tasa`. Así nunca se muestra un total inventado.

## Disponibilidad: lo realmente libre

```
libre = total − obligaciones que vencen en los próximos N días (incluidas las vencidas)
              − colchón
              − aportes mensuales comprometidos a metas × N / 30
```

`GET /economia/disponibilidad?dias=30`

```json
{
  "moneda_base": "COLt",
  "dias": 30,
  "total": "6897500.00",
  "comprometido": {"obligaciones": "1433650.00", "colchon": "300000.00", "metas": "316000.00"},
  "libre": "4847850.00",
  "faltante": "0.00",
  "desglose": [
    {"concepto": "Plan de celular", "tipo": "obligacion", "fecha": "2026-11-30", "vencida": false, "monto": "45000.00", "moneda": "COLt", "monto_base": "45000.00"},
    {"concepto": "Arriendo", "tipo": "obligacion", "fecha": "2026-12-05", "vencida": false, "monto": "1200000.00", "moneda": "COLt", "monto_base": "1200000.00"}
  ],
  "sin_tasa": [],
  "explicacion": "De tus 6.897.500 COLt, 1.433.650 ya están comprometidos en 4 pagos de los próximos 30 días, 300.000 son tu colchón y 316.000 van a tus metas. Lo realmente libre son 4.847.850 COLt."
}
```

Si lo comprometido supera el total, `libre` queda en `"0.00"` y `faltante` dice cuánto falta.

## Proyección

`GET /economia/proyeccion?dias=30&conservador=false`

- **Serie diaria** de `dias + 1` puntos: `entradas`, `salidas`, `rendimiento` (saldo × tasa ponderada / 365) y `saldo`, con los `movimientos` de cada día.
- Los ingresos inciertos se ponderan por su `probabilidad`. Con `conservador=true` se ignoran los que tienen probabilidad menor a 1.
- **`alertas`:** el primer día bajo el colchón (`bajo_colchon`) y el primero en negativo (`negativo`).
- **`resumen`:** saldo inicial y final, el mínimo con su fecha, totales y días en riesgo.

## Escenarios

`POST /economia/escenarios` compara hasta 6 escenarios contra «Actual (sin cambios)».

```json
{
  "dias": 60,
  "escenarios": [
    {"nombre": "Portátil en diciembre", "cambios": [{"tipo": "gasto_unico", "monto": "4500000", "moneda": "COLt", "fecha": "2026-12-10"}]},
    {"nombre": "Portátil en enero, después del cobro", "cambios": [{"tipo": "gasto_unico", "monto": "4500000", "moneda": "COLt", "fecha": "2027-01-20"}]}
  ]
}
```

Tipos de cambio:

| `tipo` | Campos |
|---|---|
| `gasto_unico` / `ingreso_unico` | `monto`, `moneda`, `fecha` |
| `nueva_obligacion` | `nombre`, `monto`, `moneda`, `fecha` (primer vencimiento), `recurrencia` |
| `quitar_obligacion` | `obligacion_id` |
| `ajustar_obligacion` | `obligacion_id`, `monto` |
| `pagar_ocurrencia` | `obligacion_id`, `fecha` (se quita solo ese vencimiento) |
| `aporte_meta` / `transferencia` | `monto`, `moneda`, `fecha` |

La respuesta trae el resumen y las alertas de cada escenario, la `diferencia_saldo_final` contra no hacer nada y el `recomendado`. El criterio es: menos días en negativo, después menos días bajo el colchón, después el saldo mínimo más alto y por último el saldo final.

## Optimizar

`POST /economia/optimizar` con `{"monto": "1200", "moneda": "USDT", "dias": 30}` reparte ese monto. Sin `monto`, reparte todo el saldo. El orden es:

1. **Lo que vence** en el horizonte, por fecha y prioridad.
2. **El colchón.**
3. **Las metas**, por prioridad, con el aporte que les toca en el período.
4. Lo que sobra queda **libre**.

Devuelve las `asignaciones`, lo que quedó `sin_cubrir` (si el monto no alcanza), `cubre_todo` y `sugerencias`. Las sugerencias son de dos tipos: `conversion_justo_a_tiempo` (convertir a la moneda de cada obligación solo antes de su vencimiento) y `poner_a_rendir`. **No ejecuta nada.**

## Resumen

`GET /economia/resumen` es la vista de inicio: total y saldos en la moneda base (`en_moneda_base` por saldo), rendimiento anual ponderado y estimado mensual, obligaciones e ingresos de los próximos 30 días (con la próxima), metas con su progreso, disponibilidad y la fuente de cada tasa.

## CRUD

| Recurso | Listar / crear | Ver · cambiar · borrar | Extra |
|---|---|---|---|
| Obligaciones | `GET/POST /economia/obligaciones` (`?estado=pendiente\|pagada\|cancelada\|todas`) | `GET/PUT/DELETE /economia/obligaciones/{id}` | `POST /economia/obligaciones/{id}/pagada?fecha=AAAA-MM-DD` |
| Ingresos esperados | `GET/POST /economia/ingresos-esperados` (`?estado=esperado\|recibido\|cancelado\|todos`) | `PUT/DELETE …/{id}` | |
| Metas | `GET/POST /economia/metas` (con `progreso`) | `PUT/DELETE …/{id}` | `PUT` con `ahorrado` para registrar lo apartado |
| Eventos | `GET/POST /economia/eventos` | | `?incluir_movimientos=false` para ver solo los propios |
| Perfil | `GET/PUT /perfil` | | |

El `progreso` de una meta trae `progreso_pct`, `faltante`, `meses_restantes`, `aporte_mensual_requerido`, `al_dia` y `esperado_a_hoy`. Este último es lineal entre la fecha de creación y la fecha objetivo.
