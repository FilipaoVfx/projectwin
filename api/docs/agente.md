# Agente económico (`/agente`)

El agente **observa, recomienda, propone y explica**. Nunca mueve plata por su cuenta: todo lo que prepara pasa por el pacto, por el OK en Pulso y, en modo real, por la firma en Belo.

Código: [`app/agente.py`](../app/agente.py) · Pruebas: [`tests/test_agente.py`](../tests/test_agente.py)

## Cómo decide

```mermaid
flowchart TD
    A["POST /agente/evaluar"] --> B["Foto: saldos de Belo en la moneda base"]
    B --> C["Disponibilidad a 30 días y proyección"]
    C --> D{"Reglas R1–R7"}
    D --> H["Hallazgos<br/>(alertas informativas)"]
    D --> R["Recomendaciones<br/>(una por clave, sin duplicados)"]
    R --> N{"¿Nivel de autonomía?"}
    N -- sugerir --> F["Queda pendiente"]
    N -- proponer --> O["Operación cotizada<br/>→ pacto → esperando_tu_ok"]
    N -- autonomo --> T{"¿Dentro del tope autónomo?"}
    T -- sí --> AP["El agente la aprueba en Pulso<br/>→ esperando_belo (Belo pide tu firma)"]
    T -- no --> O
    R --> DEC["Decisión explicable + auditoría"]
```

Las reglas son deterministas: ante los mismos datos, el agente decide siempre lo mismo. La IA no participa en las decisiones; si está configurada, solo redacta una narrativa opcional (`"narrativa": true`) y conversa.

### Las reglas

| Regla | Agente | Qué detecta | Qué propone |
|---|---|---|---|
| **R1** Convertir justo a tiempo | `ruteador` | Una obligación vence en ≤ 7 días y no alcanza el saldo en su moneda | Convertir **solo lo que falta** desde el dólar digital con más saldo, para que el resto siga rindiendo |
| **R2** Pagar | `ruteador` | Una obligación vence en ≤ 3 días, tiene destino registrado y sí alcanza | Transferencia al destino, ligada a la obligación: al completarse, la marca como pagada |
| **R3** Liquidez | `guardian` | La proyección a 30 días baja del colchón o queda en negativo | Alerta con la fecha y el saldo; sugiere revisar escenarios |
| **R4** Poner a rendir | `ahorrador` | Hay dólares libres en un dólar digital que rinde al menos 1,5 puntos menos que otro | Mover la mitad de lo libre entre dólares digitales (USDC ↔ USDT), sin riesgo cambiario. **Nunca** propone cambiar a otra moneda local por rendimiento |
| **R5** Meta atrasada | `ahorrador` | Lo ahorrado va por debajo del ritmo necesario | Apartar el aporte mensual requerido. Como el MCP de Belo no mueve plata a alcancías, se registra como ahorro apartado |
| **R6** Cobro atrasado | `guardian` | Un ingreso esperado no llegó (hasta 30 días atrás) | Marcarlo como recibido o recordárselo a quien paga |
| **R7** Salida inusual | `guardian` | Una salida de más de 3 veces la mediana de su moneda (con al menos 3 salidas) | Hallazgo para revisar |

R4 no se ejecuta si hay alertas de liquidez. Las recomendaciones que ya no aplican pasan a `vencida`.

### Niveles de autonomía

| Nivel | Qué hace el agente |
|---|---|
| `sugerir` | Solo recomienda. No prepara operaciones. |
| `proponer` *(por defecto)* | Recomienda y deja operaciones cotizadas en `esperando_tu_ok`. |
| `autonomo` | Además aprueba en Pulso lo que esté dentro de su `tope_autonomo` (por moneda). En modo real, Belo igual pide la firma de la persona. |

`/agente/pausar` frena al agente: no propone ni aprueba nada, y sus operaciones (las que tienen `agente`) quedan bloqueadas por el pacto. **Las operaciones manuales de la persona no se frenan.**

## Recomendaciones

Ciclo de vida: `pendiente` → `propuesta` (ya tiene operación) → `ejecutada`. También pueden terminar `aceptada`, `descartada` o `vencida`.

```json
{
  "id": "931fe977aa05",
  "tipo": "convertir_para_pagar",
  "agente": "ruteador",
  "titulo": "Convertir lo justo para «Arriendo»",
  "detalle": "«Arriendo» vence en 7 días (1.200.000 COLt). Te faltan 865.000 COLt: propongo convertir solo eso desde USDT, para que el resto siga rindiendo.",
  "urgencia": "media",
  "impacto": {"monto": "865000.00", "moneda": "COLt"},
  "razones": ["El vencimiento es el 2026-12-05.", "En COLt tienes 335.000.", "USDT es la moneda con más saldo para cubrirlo."],
  "alternativas": ["Convertir todo hoy (pierdes rendimiento en dólares).", "Esperar al día del vencimiento (más riesgo de que cambie el precio)."],
  "accion": {
    "tipo": "operacion",
    "solicitud": {"tipo": "conversion", "par": "USDT/COLt", "lado": "SELL", "moneda_monto": "COLt", "monto": "865000.00",
                  "motivo": "Pagar «Arriendo»", "agente": "ruteador", "referencia": {"tipo": "obligacion", "id": "cc0a8af8d75b", "fecha": "2026-12-05"}}
  },
  "estado": "propuesta",
  "operacion_id": "7af22a0062ee",
  "decision_id": "58b445590d34"
}
```

Tipos de `accion`:

| `accion.tipo` | Al aceptar (`POST /agente/recomendaciones/{id}/aceptar`) |
|---|---|
| `operacion` | Se cotiza en Belo, pasa por el pacto y queda en `esperando_tu_ok` (devuelve `operacion`) |
| `registrar_ahorro` | Suma `monto` a lo ahorrado de la meta (devuelve `meta`) |
| `marcar_recibido` | Marca la ocurrencia del ingreso como recibida |
| `informativa` | Solo pasa a `aceptada` |

## Decisiones

Cada paso del agente deja una decisión: `recomendacion`, `propuesta_operacion`, `aprobacion_automatica`, `bloqueo` (el pacto la frenó), `no_ejecutable` (por ejemplo, sin saldo) o `simulacion`.

`GET /agente/decisiones/{id}` devuelve la decisión, su recomendación, su operación y un texto `en_simple`:

```json
{
  "tipo": "recomendacion",
  "resumen": "Convertir lo justo para «Arriendo»",
  "razones": ["El vencimiento es el 2026-12-05.", "En COLt tienes 335.000.", "USDT es la moneda con más saldo para cubrirlo."],
  "alternativas": ["Convertir todo hoy (pierdes rendimiento en dólares).", "Esperar al día del vencimiento (más riesgo de que cambie el precio)."],
  "nivel_autonomia": "proponer",
  "en_simple": "Convertir lo justo para «Arriendo». Por qué: El vencimiento es el 2026-12-05. En COLt tienes 335.000. USDT es la moneda con más saldo para cubrirlo."
}
```

## Permisos

`GET /agente/permisos` une la configuración del agente con el pacto:

```json
{
  "activo": true,
  "nivel_autonomia": "proponer",
  "que_significa": "Recomienda y deja operaciones cotizadas esperando tu OK.",
  "tope_autonomo": {"USDT": "5", "USDC": "5", "COLt": "20000"},
  "topes_por_operacion": {"USDT": "300", "USDC": "300", "COLt": "1500000", "ARGt": "30000"},
  "monedas_protegidas": [],
  "destinos_permitidos": [],
  "tipos_permitidos": ["conversion", "transferencia"]
}
```

`PUT /agente/permisos` acepta cualquier subconjunto de esos campos y deja el cambio en la auditoría.

## Simular

`POST /agente/simular` responde «¿qué pasa si…?» sin cotizar ni mover nada.

```json
{"accion": {"tipo": "gasto", "monto": "2500000", "moneda": "COLt", "nombre": "Portátil"}, "dias": 30}
```

`accion.tipo` puede ser `conversion`, `transferencia`, `pago_obligacion` (con `obligacion_id`), `gasto`, `aporte_meta` (con `meta_id`) o `ingreso`.

```json
{
  "permitido_por_pacto": true,
  "antes":   {"libre_30_dias": "4852484.52", "proyeccion": {"saldo_final": "11539991.12", "dias_bajo_colchon": 0}},
  "despues": {"libre_30_dias": "2352484.52", "proyeccion": {"saldo_final": "9019379.70", "dias_bajo_colchon": 0}},
  "riesgos": [],
  "explicacion": "Tu pacto lo permite. Lo libre a 30 días pasaría de 4.852.485 a 2.352.485 COLt. En 30 días terminarías con 9.019.380 COLt (hoy proyectado: 11.539.991)."
}
```

## Conversar

`POST /agente/conversar` recibe `{"mensaje": "...", "conversacion_id": "..."}`. Responde con los datos reales de la persona y, si ella pide algo, devuelve `acciones_sugeridas` con el endpoint y el cuerpo listos para que la interfaz los confirme. **No ejecuta nada por su cuenta.**

```json
{
  "conversacion_id": "428b682d5833",
  "respuesta": "Listo, te propongo registrar el gimnasio como pago mensual.",
  "acciones_sugeridas": [
    {"tipo": "crear_obligacion", "descripcion": "Gimnasio mensual", "endpoint": "POST /economia/obligaciones",
     "cuerpo": {"nombre": "Gimnasio", "monto": "120000", "moneda": "COLt", "vence": "2026-12-12", "recurrencia": "mensual"}}
  ],
  "fuente": "ia"
}
```

- Con IA (`fuente: "ia"`): responde en lenguaje natural con el contexto completo: saldos, disponibilidad, obligaciones próximas, metas, recomendaciones y permisos.
- Sin IA (`fuente: "reglas"`): entiende preguntas directas sobre saldo, lo libre, lo que vence, metas y recomendaciones.

## Estado y auditoría

- `GET /agente/estado`: activo, nivel, última evaluación, recomendaciones pendientes, operaciones esperando, decisiones de hoy, proveedor de IA y conexión con Belo.
- `GET /agente/auditoria?actor=persona|agente|sistema|belo`: quién hizo qué, incluido **cada cambio de estado de cada operación**, con quién lo provocó.
