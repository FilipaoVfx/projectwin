# Captura inteligente e inflación personal (`/captura` y `/consumo`)

**Captura** convierte lo que la persona ya tiene a mano en datos del gemelo: la foto de una factura, un mensaje, un correo o su calendario. **Consumo** usa los ítems de las facturas para medir cuánto subió lo que esa persona compra de verdad, no el promedio del país.

Código: [`app/captura.py`](../app/captura.py) · Pruebas: [`tests/test_captura.py`](../tests/test_captura.py)

## Con IA y sin IA

| Ruta | Con IA (`PULSO_IA_PROVEEDOR=api` o `cli`) | Sin IA |
|---|---|---|
| `/captura/factura` | Lee la foto o el PDF | `503 ia_no_configurada`, salvo que se envíen los `datos` ya estructurados |
| `/captura/texto` | Entiende el texto libre | Intérprete de reglas simples (montos, fechas y palabras clave), con confianza `baja` |
| `/captura/correo` | Ídem | Ídem |
| `/captura/calendario` | Estima el impacto y el monto | Detecta el tipo de evento por palabras clave; el monto queda por confirmar |

La respuesta dice qué se usó en `fuente`: `"ia"` o `"reglas"`.

## Factura

`POST /captura/factura` acepta tres formas:

```bash
# 1. Foto o PDF (multipart)
curl -X POST "$API/captura/factura" -H "X-Pulso-Clave: $CLAVE" -F "archivo=@factura.jpg"

# 2. Foto en base64 (JSON)
curl -X POST "$API/captura/factura" -H "X-Pulso-Clave: $CLAVE" -H "Content-Type: application/json" \
  -d '{"archivo_base64": "<base64>", "tipo_mime": "image/jpeg"}'

# 3. Datos ya estructurados, sin IA
curl -X POST "$API/captura/factura" -H "X-Pulso-Clave: $CLAVE" -H "Content-Type: application/json" \
  -d '{"datos": {"emisor": "EPM", "fecha": "2026-11-28", "vencimiento": "2026-12-10", "moneda": "COP", "total": "185400",
                 "categoria": "servicios", "es_cuenta_por_pagar": true, "items": []}}'
```

**Formatos:** png, jpeg, webp, gif y PDF, hasta 10 MB. El archivo se guarda en `var/capturas/` con su huella SHA-256.

**Qué devuelve la IA** (y qué acepta `datos`):

| Campo | Notas |
|---|---|
| `emisor`, `identificacion_emisor` | Nombre y NIT/CUIT/RUT |
| `fecha`, `vencimiento` | `AAAA-MM-DD` o `null` |
| `moneda` | ISO 4217. Se convierte a la moneda de Belo: COP→`COLt`, ARS→`ARGt`, BRL→`BRAt`, MXN→`MEXt`, CLP→`CHLt`, PEN→`PERt`, BOB→`BOLt`, USD→`USDT` |
| `total` | Texto decimal |
| `categoria` | `supermercado`, `servicios`, `vivienda`, `transporte`, `salud`, `educacion`, `entretenimiento`, `suscripcion`, `impuestos`, `restaurantes`, `ropa`, `tecnologia`, `otros` |
| `es_cuenta_por_pagar` | `true` para facturas pendientes (servicios, arriendo, impuestos); `false` para recibos ya pagados |
| `items[]` | `descripcion`, `producto_normalizado`, `cantidad`, `unidad`, `precio_unitario`, `total` |

**Qué hace Pulso con eso:**
1. Guarda la factura (`/consumo/facturas`).
2. Registra el precio unitario de cada ítem por producto (`/consumo/precios`). Para no partir la serie de un mismo producto, le pasa a la IA los productos ya registrados y, como respaldo, empareja «aceite de girasol» con «aceite» si ya existe.
3. Si es una cuenta por pagar con vencimiento, crea la **obligación**. Se puede forzar con `crear_obligacion`.
4. Registra un evento económico y una entrada de auditoría.

Probado con la IA real: una factura de supermercado con 5 ítems se leyó completa (emisor, NIT, fecha, total e ítems) en 6,4 s, por la suscripción de Claude Code con esfuerzo `low`.

## Texto y correo

`POST /captura/texto`:

```json
{"texto": "El arriendo sube a 1.250.000 desde enero. Me pagan 500 USD el 18/12/2026.", "aplicar": true}
```

```json
{
  "interpretacion": {"resumen": "…", "hechos": [
    {"tipo": "obligacion_cambio", "descripcion": "El arriendo sube a 1.250.000 desde enero", "monto": "1250000.00", "moneda": "COLt", "referencia": "arriendo", "confianza": "alta"},
    {"tipo": "ingreso_esperado", "descripcion": "Me pagan 500 USD el 18/12/2026", "monto": "500.00", "moneda": "USDT", "fecha": "2026-12-18", "confianza": "alta"}
  ]},
  "fuente": "ia",
  "aplicados": [
    {"tipo": "obligacion_actualizada", "id": "…", "descripcion": "Arriendo: 1.200.000 → 1.250.000 COLt"},
    {"tipo": "ingreso_esperado", "id": "…", "descripcion": "Pago: 500 USDT el 2026-12-18"}
  ],
  "pendientes_de_confirmar": [],
  "aplicado": true
}
```

**Tipos de hecho:** `obligacion_nueva`, `obligacion_cambio` (busca la obligación existente por nombre y guarda el historial de montos), `ingreso_esperado`, `gasto`, `meta` y `otro`. Lo que llega incompleto (por ejemplo, una obligación sin monto) no se registra: vuelve en `pendientes_de_confirmar` con la lista `falta`. Con `"aplicar": false` solo interpreta y no guarda nada.

`POST /captura/correo` recibe `{asunto, remitente, cuerpo, fecha, aplicar}`. **No se conecta al buzón:** la persona pega o reenvía el correo.

## Calendario

`POST /captura/calendario` acepta una lista de eventos o el contenido de un `.ics` exportado de Google Calendar u Outlook:

```json
{"eventos": [{"titulo": "Cumpleaños de mamá", "inicio": "2026-12-20"}], "ics": "BEGIN:VCALENDAR…", "dias": 90, "aplicar": true}
```

Detecta eventos con impacto económico: `gasto_previsto` (regalos, viajes, matrículas), `renovacion` (seguros, suscripciones, impuestos; se registran como anuales) e `ingreso_previsto`. Los que traen monto se registran; los demás quedan por confirmar.

## Consumo

| Ruta | Qué devuelve |
|---|---|
| `GET /consumo/facturas?categoria=` | Facturas, de la más reciente a la más vieja |
| `GET /consumo/productos?meses=12` | Por producto: veces, unidades, gasto total, último precio, primera y última compra, comercios |
| `GET /consumo/cesta?meses=3` | Peso de cada producto y categoría en el gasto, con el gasto mensual promedio |
| `GET /consumo/precios?producto=huevos` | Serie de precios de un producto. Sin `producto`, la variación de cada uno |
| `GET /consumo/inflacion?meses=6` | Índice de precios personal |

### Inflación personal: método

**Índice de Laspeyres sobre la cesta propia:**

```
peso(p)     = gasto en p / gasto total          (facturas de los últimos `meses`)
relativo(p) = último precio unitario / primer precio unitario de p en el período
índice      = Σ peso(p) · relativo(p) / Σ peso(p)    (solo productos comprados ≥ 2 veces)
variación   = (índice − 1) × 100
anualizada  = índice^(365 / días del período) − 1    (si el período es de al menos 28 días)
```

```json
{
  "indice": "111.06",
  "variacion_pct": "11.06",
  "anualizada_pct": "51.6",
  "periodo": {"desde": "2026-08-25", "hasta": "2026-11-25", "dias": 92},
  "cobertura_de_la_cesta": "100.0",
  "contribuciones": [
    {"producto": "cafe", "peso": "0.2257", "variacion_pct": "13.81", "aporte_pct": "3.117"},
    {"producto": "leche entera", "peso": "0.2711", "variacion_pct": "10.71", "aporte_pct": "2.905"}
  ],
  "productos_considerados": 6,
  "explicacion": "Lo que compras subió 11,06 % entre 2026-08-25 y 2026-11-25 (≈ 51,63 % anual)."
}
```

`cobertura_de_la_cesta` dice qué parte del gasto entró en el cálculo. **No es el IPC oficial:** mide la canasta de esa persona, no la del promedio. La prueba `test_inflacion_personal_coincide_con_laspeyres` recalcula el índice de forma independiente y lo compara con el de la API.
