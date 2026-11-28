# Ahorro grupal (`/grupos`)

Una «vaca», natillera o tanda con reglas claras, aportes que se pueden rastrear y retiros con aprobación.

Código: [`app/grupos.py`](../app/grupos.py) · Pruebas: [`tests/test_grupos.py`](../tests/test_grupos.py)

## El modelo de custodia (léelo primero)

El MCP de Belo **no tiene cuentas compartidas** ni deja mover plata a alcancías. Por eso el fondo del grupo vive en la cuenta Belo de un **custodio** (por defecto quien crea el grupo, identificado por su belotag), y Pulso lleva el **libro del grupo**.

```mermaid
flowchart LR
    subgraph Aporte["POST /grupos/{id}/aportes"]
        A1{"¿Quién aporta?"} -- "yo, y el custodio es otro" --> OP["Transferencia real al custodio<br/>cotiza → pacto → tu OK → firma en Belo"]
        A1 -- "yo, y soy el custodio" --> AP["apartado<br/>(no se mueve plata)"]
        A1 -- "otro integrante" --> PV["por_verificar"]
        PV -- "llega a la cuenta del custodio una entrada<br/>suya por ese monto (Belo)" --> OK["completado"]
        PV -- "el administrador lo confirma" --> OK
    end
```

Esta API corre con **una cuenta Belo**: la de quien la usa, marcada como `es_yo`. Los demás integrantes se identifican por su belotag. Las invitaciones y aceptaciones ya están modeladas para cuando cada integrante tenga su propia sesión; en la demo, la persona acepta en nombre del invitado con el token.

## Reglas

`PUT /grupos/{id}/reglas`. También se pueden fijar al crear el grupo.

| Campo | Por defecto | Significado |
|---|---|---|
| `aporte_minimo` | `"0"` | Por integrante y por período |
| `frecuencia` | `mensual` | `semanal`, `quincenal` o `mensual` |
| `dia_aporte` | `5` | Día del mes (solo para `mensual`) |
| `aprobacion_retiros` | `mayoria` | `automatica`, `administrador` o `mayoria` (la mitad más uno de los activos) |
| `retiro_maximo_pct` | `"100"` | Máximo retirable, en % de lo que el integrante aportó neto |
| `penalidad_salida_pct` | `"0"` | % que se descuenta al salir |
| `permite_salida` | `true` | Si es `false`, `/salir` responde `409 salida_no_permitida` |

**Al día:** un integrante va al día si aportó al menos `aporte_minimo` por cada fecha de aporte que pasó desde que entró. Por ejemplo, con aporte mensual el día 5, entrando el 1 de septiembre, al 28 de noviembre ya pasaron 3 fechas.

## Estados

**Integrante:** `invitado` → `activo` → `saliendo` → `retirado`.

**Aporte:**

| Estado | Significado |
|---|---|
| `apartado` | Mi aporte siendo custodio: la plata sigue en mi cuenta, marcada para el grupo |
| `por_verificar` | Aporte de otro integrante, todavía sin respaldo en Belo |
| `esperando_tu_ok` → `esperando_belo` | Mi aporte a un custodio ajeno, en curso (es una operación real) |
| `completado` | Confirmado por Belo (`verificado: "belo"`), por el administrador o por la operación |
| `fallido` / `cancelado` | El pacto lo frenó, falló en Belo o se rechazó |

**Retiro:** `pendiente_aprobacion` → (votos) → según quién custodia y quién recibe:

| Situación | Resultado |
|---|---|
| Soy el custodio y el beneficiario es otro con belotag | Transferencia real al beneficiario (`esperando_tu_ok` → … → `pagado`) |
| Soy el custodio y el beneficiario soy yo | `liberado`: la plata deja de estar apartada |
| El custodio es otro | `aprobado`: el custodio debe enviar la plata |
| Votos en contra suficientes | `rechazado` |

`POST /grupos/{id}/retiros/{rid}/votar` recibe `{miembro_id, aprueba}`. Con `administrador`, solo vota el administrador.

## Salida

`POST /grupos/{id}/salir` (sin `miembro_id`, sale el que llama) liquida así:

```
liquidación = aportado neto − aportado neto × penalidad_salida_pct / 100
```

Esa liquidación se tramita como un retiro con motivo «Salida del grupo» y sigue las mismas reglas de aprobación. Cuando el retiro se paga o se libera, el integrante pasa a `retirado`. Si no aportó nada, sale de inmediato.

## Optimizar y proyectar

**`POST /grupos/{id}/optimizar`** (`{meta_id?, capacidades?}`) reparte lo que falta para la meta en los períodos que quedan: **partes iguales, con tope en la capacidad de cada uno**. Lo que un integrante no alcanza a cubrir se reparte entre los demás. Así nadie termina pagando de más solo porque tiene más margen.

| Fuente de capacidad | De dónde sale |
|---|---|
| `declarada` | `capacidad_mensual` del integrante o el campo `capacidades` del pedido |
| `gemelo` | Para mí: lo realmente libre en `/economia/disponibilidad`, prorrateado al período |
| `sin_dato` | Si no hay dato: entra en partes iguales, sin tope |

Responde `requerido_por_periodo` y el `plan` por integrante (`al_tope` marca a quien ya da todo lo que puede). Dice si es `viable` y, si no lo es, trae una `sugerencia`: mover la fecha o bajar la meta.

**`GET /grupos/{id}/proyeccion`** proyecta al mayor de dos ritmos: el histórico (aportado / períodos transcurridos) y el de las reglas (aporte mínimo × activos). Devuelve la serie por período, la `fecha_estimada`, si `cumple` a tiempo y una explicación.

## Ejemplo: la vaca de la demo

```json
{
  "nombre": "Vaca para Cartagena",
  "moneda": "USDT",
  "saldo": "350.00",
  "activos": 3,
  "proximo_aporte": "2026-12-05",
  "custodio_soy_yo": true,
  "reglas": {"aporte_minimo": "50", "frecuencia": "mensual", "dia_aporte": 5, "aprobacion_retiros": "mayoria",
             "retiro_maximo_pct": "100", "penalidad_salida_pct": "10", "permite_salida": true},
  "metas": [{"id": "meta01", "nombre": "Viaje a Cartagena", "monto_objetivo": "2000", "asignado": "350.00", "progreso_pct": "17.5", "cumplida": false}],
  "miembros": [
    {"id": "cam01", "nombre": "Camilo Duque", "belotag": "camilo.demo", "estado": "activo",
     "aportado": "50.00", "neto": "50.00", "al_dia": false, "esperado_a_hoy": "150.00"}
  ]
}
```

El saldo se asigna a las metas en orden de fecha: primero se llena la más cercana.
