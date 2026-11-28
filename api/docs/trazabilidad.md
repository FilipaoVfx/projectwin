# Trazabilidad: las 45 APIs de la especificación

La especificación del equipo (las cuatro capturas de `gdrive:Hackaton30x`, secciones **B**, **C**, **D** y **6**) es la autoridad. Esta tabla relaciona cada ruta pedida con su implementación, su archivo y lo que hay que saber de ella.

**Estado:** las 45 rutas están implementadas, respetan el método y la ruta exactos de la especificación y tienen pruebas automáticas (`api/tests/`).

**Convenciones comunes:**
- Montos siempre como texto: `"1250.50"`.
- Fechas en formato `AAAA-MM-DD`.
- Los errores llegan como `{error, mensaje}`, con el `mensaje` listo para mostrar.
- Todas las rutas piden `X-Pulso-Clave` cuando la API la tiene configurada.

## B. APIs del agente económico (12)

Código: [`app/agente.py`](../app/agente.py). Guía: [agente.md](agente.md).

| # | Método | Ruta | Funcionalidad pedida | Qué hace la implementación |
|---|---|---|---|---|
| B1 | GET | `/agente/estado` | Estado actual del agente | Activo/pausado, nivel de autonomía, última evaluación, pendientes, proveedor de IA y conexión con Belo |
| B2 | POST | `/agente/activar` | Activar la autonomía autorizada | Quita la pausa; opcionalmente fija `nivel_autonomia` y `tope_autonomo` |
| B3 | POST | `/agente/pausar` | Suspender la autonomía | El agente deja de proponer y aprobar; **las operaciones manuales de la persona siguen** |
| B4 | POST | `/agente/conversar` | Interactuar en lenguaje natural | Responde con los datos reales; devuelve `acciones_sugeridas` con endpoint y cuerpo listos. Sin IA, entiende preguntas directas |
| B5 | POST | `/agente/evaluar` | Evaluar el estado económico | Corre las reglas R1–R7: hallazgos, recomendaciones y, según la autonomía, operaciones cotizadas |
| B6 | GET | `/agente/decisiones` | Historial de decisiones | Cada decisión con tipo, razones, datos usados, reglas y alternativas |
| B7 | GET | `/agente/decisiones/{id}` | Explicar una decisión | La decisión, su recomendación, su operación y un texto `en_simple` |
| B8 | GET | `/agente/permisos` | Consultar permisos | Nivel de autonomía, tope autónomo y el pacto (topes, monedas protegidas, destinos, tipos) |
| B9 | PUT | `/agente/permisos` | Modificar permisos autorizados | Cambio parcial de cualquiera de esos campos; queda auditado |
| B10 | POST | `/agente/simular` | Simular las consecuencias de una decisión | Revisa el pacto en seco y compara la proyección antes y después, sin cotizar ni mover nada |
| B11 | GET | `/agente/recomendaciones` | Consultar acciones recomendadas | Filtra por estado: `pendiente`, `propuesta`, `ejecutada`, `aceptada`, `descartada`, `vencida`, `todas` |
| B12 | GET | `/agente/auditoria` | Trazabilidad de acciones | Quién hizo qué (persona, agente, sistema, Belo), incluido cada cambio de estado de cada operación |

## C. APIs del gemelo digital económico (9)

Código: [`app/economia.py`](../app/economia.py). Guía: [gemelo.md](gemelo.md).

| # | Método | Ruta | Funcionalidad pedida | Qué hace la implementación |
|---|---|---|---|---|
| C1 | GET | `/economia/resumen` | Estado económico consolidado | Saldos de Belo en la moneda base, rendimiento ponderado, obligaciones e ingresos a 30 días, metas y lo libre |
| C2 | GET | `/economia/proyeccion` | Flujo de caja futuro | Serie diaria (`dias`, hasta 365) con entradas, salidas, rendimiento y saldo, más alertas. `conservador=true` ignora ingresos inciertos |
| C3 | GET / POST | `/economia/obligaciones` | Gastos y compromisos futuros | Listar (por estado) y registrar, con recurrencia, prioridad y destino de pago |
| C4 | GET / POST | `/economia/ingresos-esperados` | Ingresos pendientes | Listar y registrar, con recurrencia, pagador y probabilidad |
| C5 | GET / POST | `/economia/metas` | Objetivos económicos | Listar con progreso (al día o no, aporte mensual requerido) y crear |
| C6 | POST | `/economia/escenarios` | Comparar decisiones alternativas | Hasta 6 escenarios con cambios hipotéticos contra «Actual», y cuál conviene |
| C7 | GET | `/economia/disponibilidad` | Dinero realmente libre | Total − lo que vence en `dias` − colchón − aportes comprometidos a metas, con desglose y explicación |
| C8 | POST | `/economia/optimizar` | Distribuir recursos según prioridades | Reparte un monto (o todo el saldo): primero lo que vence, después el colchón, después las metas; sugiere conversiones justo a tiempo |
| C9 | GET / POST | `/economia/eventos` | Acontecimientos económicos | Eventos propios más los movimientos recientes de Belo, y registro de eventos nuevos |

## D. APIs de captura inteligente e inflación personal (9)

Código: [`app/captura.py`](../app/captura.py). Guía: [captura-consumo.md](captura-consumo.md).

| # | Método | Ruta | Funcionalidad pedida | Qué hace la implementación |
|---|---|---|---|---|
| D1 | POST | `/captura/factura` | Interpretar una fotografía o PDF | `multipart` o JSON. La IA lee la factura; se guarda la factura, el precio de cada ítem y, si es una cuenta por pagar, la obligación |
| D2 | POST | `/captura/texto` | Interpretar acontecimientos descritos por el usuario | Extrae obligaciones nuevas o que cambian, ingresos, gastos y metas; registra lo completo y devuelve lo que falta confirmar |
| D3 | POST | `/captura/correo` | Extraer información económica de un correo | El correo se pega o reenvía como texto (asunto, remitente, cuerpo); no hace falta conectar el buzón |
| D4 | POST | `/captura/calendario` | Interpretar acontecimientos futuros | Lista de eventos o un archivo `.ics`; detecta regalos, viajes, renovaciones y cobros |
| D5 | GET | `/consumo/productos` | Historial de productos comprados | Por producto: veces, unidades, gasto, último precio, comercios |
| D6 | GET | `/consumo/cesta` | Cesta de consumo personal | Peso de cada producto y categoría en el gasto real |
| D7 | GET | `/consumo/precios` | Evolución de precios | Serie de un producto (`?producto=`) o la variación de todos |
| D8 | GET | `/consumo/inflacion` | Índice de precios personal | Laspeyres sobre la cesta propia, con contribuciones por producto y nota metodológica |
| D9 | GET | `/consumo/facturas` | Facturas registradas | De la más reciente a la más vieja, filtrable por categoría |

La especificación aclara que *"estas APIs pueden desarrollarse en paralelo sin modificar el cliente MCP existente"*, y así se hizo: no tocan el cliente de Belo.

## 6. APIs necesarias para el ahorro grupal (15)

Código: [`app/grupos.py`](../app/grupos.py). Guía: [grupos.md](grupos.md).

| # | Método | Ruta | Funcionalidad pedida | Qué hace la implementación |
|---|---|---|---|---|
| G1 | POST | `/grupos` | Crear un grupo | Con moneda, custodio, reglas y una meta opcional; quien lo crea es administrador |
| G2 | GET | `/grupos` | Consultar mis grupos | Cada grupo con saldo, metas y estado de cada integrante |
| G3 | GET | `/grupos/{id}` | Consultar saldo y progreso grupal | Saldo, progreso por meta, quién va al día y el próximo aporte; verifica aportes contra Belo |
| G4 | PUT | `/grupos/{id}` | Modificar condiciones del grupo | Nombre, descripción y custodio (las reglas van por G11) |
| G5 | POST | `/grupos/{id}/invitar` | Invitar integrantes | Crea al integrante como `invitado`, con token y enlace de invitación |
| G6 | POST | `/grupos/{id}/aceptar` | Aceptar invitación | Con el token; el integrante pasa a `activo` |
| G7 | GET | `/grupos/{id}/miembros` | Consultar integrantes | Aportado, retirado, neto y si va al día |
| G8 | POST | `/grupos/{id}/metas` | Crear una meta de ahorro | El saldo del grupo se asigna a las metas por fecha |
| G9 | GET | `/grupos/{id}/aportes` | Consultar aportes realizados | Con estado (`apartado`, `por_verificar`, `esperando_tu_ok`, `esperando_belo`, `completado`, `fallido`, `cancelado`) |
| G10 | POST | `/grupos/{id}/aportes` | Iniciar un aporte individual | Según la custodia: operación real en Belo, apartado o por verificar |
| G11 | PUT | `/grupos/{id}/reglas` | Configurar condiciones grupales | Aporte mínimo, frecuencia, día, aprobación de retiros, máximo retirable, penalidad, si se permite salir |
| G12 | POST | `/grupos/{id}/optimizar` | Calcular aportes económicamente viables | Partes iguales con tope en la capacidad de cada uno (la mía sale del gemelo); dice si es viable y qué cambiar si no |
| G13 | GET | `/grupos/{id}/proyeccion` | Proyectar cumplimiento de la meta | Fecha estimada al ritmo actual (o de las reglas) y si se cumple a tiempo |
| G14 | POST | `/grupos/{id}/retiros` | Solicitar un retiro según las reglas | Valida el máximo; aprobación automática, del administrador o por mayoría |
| G15 | POST | `/grupos/{id}/salir` | Gestionar salida de un integrante | Liquida lo aportado neto menos la penalidad y lo tramita como retiro |

## Rutas complementarias (no estaban en la especificación)

Se agregaron porque la interfaz las necesita para completar los flujos que la especificación describe. Ninguna contradice la especificación.

| Ruta | Por qué |
|---|---|
| `GET/PUT /perfil` | La moneda base, el colchón y el belotag son parte del gemelo (C1, C7) y del grupo (G1) |
| `GET/PUT/DELETE /economia/obligaciones/{id}`, `POST …/{id}/pagada` | Editar, borrar y marcar como pagado lo que se registró en C3 |
| `PUT/DELETE /economia/ingresos-esperados/{id}`, `PUT/DELETE /economia/metas/{id}` | Ídem para C4 y C5 (por ejemplo, registrar lo ahorrado en una meta) |
| `POST /agente/recomendaciones/{id}/aceptar` y `/descartar` | Sin esto, las recomendaciones de B11 no se pueden ejecutar desde la interfaz |
| `POST /grupos/{id}/retiros/{rid}/votar` | La regla «mayoría» de G11 y G14 necesita votos |
| `POST /grupos/{id}/aportes/{aid}/confirmar` | El administrador confirma a mano un aporte que Belo no puede verificar |
| `POST /simulado/sembrar` | Reponer los datos de la demo en modo simulado |

Las rutas que ya existían antes de la especificación (login con Belo, cuenta, pacto, operaciones, eventos) siguen igual y se documentan en [operaciones-y-pacto.md](operaciones-y-pacto.md).
