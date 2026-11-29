# Parches: un agente proactivo para un grupo

> **Nombre visible: «Parche».** En la app, los correos y los resúmenes, el fondo de ahorro entre amigos se llama *parche* (p. ej. «Parche Los Amigos»; los correos llevan `[parche]` en el asunto). En el código, las rutas (`/natilleras`) y el modelo conserva el nombre técnico `natillera`.

> «Pulse lee tu correo para ayudarte a ti. Pulso lee el correo del parche para ayudar al grupo, sin que nadie vea lo de nadie.»

La natillera implementa el documento de requerimientos «Pulso — Agente proactivo para natilleras» (v0.1). No es un sistema aparte: **una natillera es un grupo** (`tipo: natillera`) cuyo custodio es el tesorero. Pulso **no custodia plata** (D3): la caja es la cuenta del tesorero, y Pulso lleva el libro, concilia, recuerda, propone y prepara.

Código: [`app/natillera/`](../app/natillera)

| Archivo | Qué hace |
|---|---|
| `motor.py` | Determinista: reglamento compilado y validado, libro de solo agregar, cuotas, multas, préstamos (cuota fija, tope, usura), liquidación que cuadra |
| `servicio.py` | Estado sobre el grupo: alias que se aprenden, pagos, **señal y razón**, préstamos, votaciones, multas, memoria por miembro, correo de salida con bloqueo de fugas |
| `correo.py` | Lo que el buzón le entrega: clasificar, extraer con IA o reglas, verificar al remitente y aplicar |
| `ciclo.py` | Ciclo nocturno, resumen finito y programador (2:00 ciclo, 7:00 resumen) |
| `rutas.py` | `/natilleras` |
| `demo.py` | «Los Amigos»: 6 miembros, 10 meses de historia y los correos del guion |

## Cero fricción

| Persona | Hace | No tiene que |
|---|---|---|
| Miembro | Paga (por belotag, banco o efectivo), escribe al buzón y vota respondiendo «SÍ» | Instalar nada ni crear cuentas |
| Tesorero | Confirma el reglamento una vez, lee **un** resumen al día, aprueba con un toque y firma en Belo | Llevar Excel ni cobrar en el grupo |
| Grupo | Recibe solo lo que el reglamento obliga | Ver quién debe ni por qué |

- **Por defecto, nada.** Si no hay nada que importe, no hay resumen.
- **Un mensaje, una acción.**
- **Lo que se pregunta una vez se aprende:** el alias de un pago queda guardado.

## Relación con Belo (sin conflictos con la app oficial)

La natillera, los grupos y el radar del stack **no existen en la app oficial de Belo**, así que **no leen el MCP**. Su única interacción con Belo es **pedir una aprobación**: el desembolso de un préstamo se cotiza y se confirma, y la persona lo firma en su app de Belo, donde llega como notificación.

La conciliación viene de las alertas reenviadas y verificadas, y de lo que registra o asigna el tesorero (`POST /natilleras/{id}/pagos`, `/pagos/{pid}/asignar`).

Para habilitar la lectura de los movimientos de Belo existe `PULSO_MCP_LECTURA_FUNCIONES_PROPIAS=true`, pero está apagado y **no se recomienda**.

## El buzón general (fase 0)

Hay **un solo buzón**: `felipearango306@gmail.com`, con permiso de lectura y envío. El radar (`app/stack/radar.py`) lee cada minuto con `PULSO_RADAR_CONSULTA` y despacha:

- Lo que **escribe Pulso** (cabecera `X-Pulso-Salida`) se ignora.
- Lo de la **natillera** (`[natillera]`, `pulso voto`, `pulso privado` o un remitente registrado) va a `natillera/correo.py`.
- El resto es un posible recibo del **stack**.

**Convención de la demo**, porque hay una sola cuenta: los miembros escriben «desde» el buzón con `Reply-To` en su dirección, que usa los alias `+` de Gmail (`felipearango306+juan@gmail.com`). Los mensajes privados del agente a cada miembro llegan a esos alias.

En producción, cada miembro escribe desde su propio correo y el buzón es una cuenta dedicada a la natillera que administra el agente: el tesorero ve señales, no los correos.

## Trazabilidad

| Requerimiento | Implementación | Prueba |
|---|---|---|
| RF-01 Crear natillera, miembros y consentimiento | `POST /natilleras` (consentimiento registrado por miembro) | `test_demo_tiene_historia…` |
| RF-02 Reglamento en lenguaje natural, confirmado y versionado | IA con esquema estricto (`ESQUEMA_REGLAMENTO`) o reglas; `validar_reglas`; `POST /reglamento` y `/reglamento/confirmar` (nada se aplica sin confirmar; versiones en `historial_reglas`) | `test_reglamento_…`, `test_reglamento_nuevo_no_se_aplica_sin_confirmar` |
| RF-03 Ingesta idempotente | Id de Gmail; un candado aplica los cambios de a uno | `test_correos_en_paralelo_no_se_pisan` |
| RF-04 Clasificación | IA con esquema `ESQUEMA_CORREO` o reglas. Guion real por Gmail: 8 de 8 bien clasificados | `test_alertas_…`, `test_inyeccion_…` |
| RF-05 Monto validado contra el texto | `_verificar_alerta`: el monto tiene que aparecer literal | `test_alertas_…` |
| RF-06 Conciliación | Un único alias más el monto se registra solo; cualquier otra cosa va a «por identificar». Al asignar, el alias se aprende | `test_alertas_…` |
| RF-07 Verificación del remitente | Solo alertas reenviadas por el tesorero y de un dominio de banco configurado; si no, señal y urgencia | `test_alertas_…` (la falsa se rechaza) |
| RF-08 Estado por periodo | `estado_cuotas` (cuotas cubiertas en orden, días de atraso) | `test_demo_…` |
| RF-09 y RF-10 Promesas y seguimiento privado | La promesa se registra con su fecha absoluta. Vencida: mensaje **privado** con la opción de pago dividido que permite el reglamento | `test_p6_…`, `test_acuerdo_de_pago_dividido…` |
| RF-11 Riesgo de mora | Memoria por miembro: a tiempo (%), atraso promedio, promesas cumplidas e incumplidas. Aviso anticipado a quien suele pagar tarde | `test_demo_…` |
| RF-12 Multas | `proponer_multas`: nivel 2, igual para todos, incluido el tesorero | `test_ciclo_…` |
| RF-13 Discreción | La razón va a `natillera_notas` (otra colección). Ninguna ruta la devuelve, el redactor no la recibe y `enviar` **bloquea** cualquier mensaje con texto de la nota de otra persona | `test_p6_la_razon_privada_nunca_sale_hacia_otra_persona` |
| RF-14 a RF-16 Préstamos | Tope por ahorro, caja disponible, plazo y **usura** (28,34 % E.A., noviembre de 2026, configurable). Cuota fija. La comparación con una tarjeta va **solo al solicitante** | `test_prestamo_…`, `test_prestamo_cuota_fija_usura…` |
| RF-17 Votación sin el motivo | Correo a cada miembro; se vota respondiendo «SÍ» o «NO» al hilo; gana el último voto; cierra por mayoría o al vencer | `test_prestamo_votacion_por_correo…` |
| RF-18 Desembolso | El tesorero lo prepara, el pacto lo revisa, va su OK y la **firma en Belo**. Al completarse se registra y nace el plan de cuotas | `test_prestamo_…_desembolso_firmado_en_belo` |
| RF-19 Ciclo nocturno | `ciclo_nocturno` con los pasos de §8.1. Es reanudable: cada acción tiene clave | `test_ciclo_…` (correrlo dos veces no repite mensajes) |
| RF-20 y RF-21 Resúmenes finitos | Tesorero: hasta 7 tarjetas por prioridad (§9.3), cierre «Eso es todo por hoy» y silencio si no hay nada de prioridad 1 a 5. Miembro: hasta 3, solo cuando le toca | `test_ciclo_…` |
| RF-22 Feedback | Útil, no útil u ocultar ajustan el día siguiente; los niveles 1 y 2 no se tocan | `test_ciclo_…` |
| RF-23 y RF-24 Liquidación | `motor.liquidacion`: aportes más utilidades, menos multas y capital que se deben. **La suma es la caja, peso a peso** | `test_demo_…`, `test_liquidacion_final_deja_la_caja_en_cero` |
| RF-25 Acta | `POST /liquidar` arma el acta y el lote de transferencias; con `registrar_pagos` la caja queda en 0 | idem |
| RF-26 Auditoría | `auditar(...)` en cada acción, con fuente, regla y quién | — |
| RF-27 Explicabilidad | `GET /explicar?miembro_id` | `test_acuerdo_…` |
| §13 Inyección | El correo es dato; un pedido de registrar o cambiar algo deja una señal y no se aplica nada | `test_inyeccion_y_ruido_no_cambian_nada` |

## Guion de la demo

```bash
# 1. Sembrar «Los Amigos» y mandar al buzón los correos del guion (en la instancia simulada).
POST /natilleras/demo/sembrar
POST /natilleras/{id}/demo/correos   {"caso": "guion"}      # alertas (válida, ambigua, falsa), promesa, préstamo, inyección, ruido
# 2. Votar por correo (respuestas «SÍ»/«NO» de los miembros).
POST /natilleras/{id}/demo/correos   {"caso": "votos"}
# 3. El ciclo nocturno, ahora, con envío del resumen al tesorero.
POST /natilleras/{id}/ciclo?enviar=true
# 4. Desembolso: preparar, OK y firma en Belo.
POST /natilleras/{id}/prestamos/{pid}/desembolsar
# 5. Cierre.
GET  /natilleras/{id}/preliquidacion
```

En la app (PWA), la vista del tesorero está en **Natillera**: resumen finito con feedback por tarjeta, lo que hay que aprobar (desembolso, multas y pagos por asignar en un toque), miembros, votaciones y señales.
