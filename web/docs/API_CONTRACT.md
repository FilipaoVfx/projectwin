# Actualización 2.1: conexión desplegada

El contrato económico de v2 se conserva abajo. La nueva conexión se basa en el PDF privado "Pulso API - Cómo conectarse" del 28-nov-2026. No se incluye ese PDF porque contiene secretos.

- Instancia seleccionada: simulada, por HTTPS. URL pública en `config.js`.
- Autenticación: `X-Pulso-Clave`. El iniciador lee `PULSO_API_KEY` de `.env.local` o del entorno; nunca de una variable pública de compilación.
- Con el iniciador, `/api` se reenvía a un destino fijo configurado con `PULSO_API_URL`. No es una nueva ruta de Pulso.
- Feed: `GET /eventos/recientes?desde=0&espera=25`; respuesta `{eventos:[{id,tipo,momento,datos}],cursor}`. Cursor numérico no negativo. No SSE.
- Errores del servidor: `{error,mensaje}`; el transporte mantiene el estado HTTP y el código. Una página HTML de Cloudflare 530 no se trata como respuesta JSON exitosa.
- `belo.enlace_aprobacion`: se ofrece como enlace solo para el simulador y el origen API conocido. No se reconstruye una firma ni se marca completada por abrirla. La confirmación por endpoint del simulador sigue disponible.
- Acceso real: lecturas solamente; movimientos bloqueados tanto por la interfaz como por el puente local.
- El servicio remoto no fue accesible desde el entorno de construcción. Compatibilidad basada en la documentación aportada y fixtures verificables; no se afirma verificación del servidor remoto.

---

# Contrato de integración - Belo Life 2.0 / Pulso 0.2.0

**Base:** código del `projectwin-main.zip` suministrado, OpenAPI generado y respuestas de su simulador. No son rutas hipotéticas de la propuesta anterior. El backend se mantuvo sin modificaciones.

`src/pulso.js` traduce algunos nombres internos antiguos de pantalla. Esas rutas internas NO deben agregarse al backend: por ejemplo, la UI solicita internamente `/cuenta/perfil`, pero el transporte efectivamente llama a `/perfil`.

## Transporte

URL inicial: `http://localhost:8760`. Cabecera de desarrollo: `X-Pulso-Clave`, solo si se configuró `PULSO_CLAVE_API`. Los montos se envían como cadenas decimales, sin separadores de miles. `COLt` se presenta como COP, sin cambiar el código enviado.

Los saldos Belo pueden tener ceros adicionales (`380000.000000`) o fracciones de peso despues de una conversion (`1387880.466684`). Se comparan exactamente, sin redondearlos hacia arriba; la precision permitida al introducir un aporte se valida por separado. Los aportes grupales del backend usan dos decimales incluso en USDT, por lo que el formulario rechaza mayor precisión para ese caso.

Se envía `Idempotency-Key`, pero este backend no lo hace cumplir universalmente. No debe interpretarse como garantía transaccional. No hay reintentos automáticos de escrituras. Una respuesta incierta requiere verificación humana antes de nuevas escrituras.

## Cuenta y operaciones

| Método/ruta real | Uso |
|---|---|
| GET `/salud` | `ok`, `modo`, `version`, `conectado`, `ia.disponible` |
| GET/PUT `/perfil` | `nombre`, `belotag`, `moneda_base`, `pais`, `colchon_minimo:{monto,moneda}` |
| GET `/cuenta/saldos` | Array con `moneda`, `disponible` y `rendimiento_anual` |
| GET `/cuenta/movimientos` | `{movimientos:[],paginacion:{...}}` |
| GET `/cuenta/contactos` | Contactos para comparar el destinatario; no son autorizaciones de pago |
| GET/POST `/operaciones` | Historial y creación de cotizaciones |
| GET `/operaciones/{id}` | Estado actualizado de la propuesta |
| POST `/operaciones/{id}/aprobar` | Consentimiento explícito después de releer la cotización |
| POST `/operaciones/{id}/rechazar` | Rechazar la propuesta |
| POST `/simulado/transacciones/{transaction_id}/aprobar` | Segunda confirmación, exclusivamente del simulador |
| POST `/simulado/transacciones/{transaction_id}/rechazar` | Rechazar la firma simulada |
| POST `/simulado/deposito` | `{moneda,monto,de}`; no es una recarga bancaria real |
| POST `/simulado/sembrar` | Cargar datos iniciales si faltan, NO reiniciar ni borrar |

Transferencia:
```json
{"tipo":"transferencia","destino":"ana.demo","tipo_destino":"BELOTAG","moneda":"USDT","monto":"1","motivo":"Mi aporte","agente":"usuario"}
```
Conversión:
```json
{"tipo":"conversion","par":"USDT/COLt","lado":"SELL","moneda_monto":"USDT","monto":"2","motivo":"Preparar mi meta","agente":"usuario"}
```
La respuesta contiene `id`, `estado`, `solicitud`, `cotizacion.sale`, `cotizacion.entra`, comisión y vencimiento, reglas, historial y después `belo.transaction_id`. Se distinguen `esperando_tu_ok`, `esperando_belo`, `en_proceso`, `completada`, rechazo, bloqueo y fallo. Nunca se marca una transferencia completada solo porque un POST respondió HTTP 200.

## Agente

GET `/agente/estado`, `/agente/permisos`, `/agente/recomendaciones`, `/agente/auditoria`.
POST `/agente/activar`, `/agente/pausar`, `/agente/evaluar`, `/agente/conversar`, `/agente/recomendaciones/{id}/aceptar`, `/agente/recomendaciones/{id}/descartar`.

Permisos enviados con PUT `/agente/permisos`:
```json
{"nivel_autonomia":"proponer","topes_por_operacion":{"USDT":"300","COLt":"1500000"},"tipos_permitidos":["conversion","transferencia"],"destinos_permitidos":[],"monedas_protegidas":[]}
```
La lista de destinos vacía no restringe; con valores es una lista permitida. No hay `limite_diario`, `pedir_siempre` ni `reserva_minima` como nuevos controles del servidor. El colchón es parte del perfil, no una restricción bancaria dura. La UI solo ofrece `sugerir`/`proponer`.

Conversación: `{mensaje,conversacion_id?}`; se conserva el ID de respuesta. El campo `fuente` puede indicar reglas o IA. Las acciones sugeridas no se ejecutan como URLs arbitrarias: solo abren formularios permitidos para revisión.

Aceptar una recomendación puede preparar una operación, registrar ahorro contable o marcar un ingreso recibido. Por eso todas requieren una pantalla de consentimiento antes del POST. El ahorro recomendado verifica la moneda y el saldo no asignado antes de aceptarse.

## Economía

| Ruta | Campos reales y adaptación |
|---|---|
| GET `/economia/resumen` | `total`, `moneda_base`, `ingresos_esperados_30_dias.total` |
| GET `/economia/disponibilidad?dias=30` | `libre`, `comprometido.colchon`, `.obligaciones`, `.metas` |
| GET `/economia/proyeccion?dias=30` | `serie` y `resumen` del escenario base |
| GET `/economia/proyeccion?dias=30&conservador=true` | Escenario conservador: no se etiqueta como saldo confirmado |
| GET/POST `/economia/obligaciones` | `nombre,monto,moneda,vence,recurrencia,prioridad,notas` |
| GET/POST `/economia/ingresos-esperados` | `descripcion,monto,moneda,fecha,recurrencia` |
| GET/POST `/economia/eventos` | `descripcion,tipo,monto,moneda,fecha,datos` |
| GET/POST `/economia/metas` | `nombre,monto_objetivo,moneda,fecha_objetivo,prioridad` |
| PUT `/economia/metas/{id}` | `{ahorrado:"nuevo_total"}` para apartados contables consentidos |
| POST `/agente/simular` | `{accion:{tipo:"gasto",monto,moneda,nombre},dias:30}` |

No se llama a una ruta ficticia `/economia/metas/{id}/aportes`. Para aportar se relee la meta, se compara con la versión revisada, se verifica saldo no asignado y se incrementa con aritmética decimal antes del PUT. Esto no es atómico frente a otros clientes.

Al convertir un acontecimiento en obligación, se guarda `BeloLife:event:{id}` en `notas`, campo soportado por el backend. Al releer, se vinculan ambos y no vuelve a ofrecerse la misma acción. No se inventa soporte para `evento_id` en la API.

Los tipos visuales como `viaje`/`imprevisto` se conservan en `datos.tipo_visual`; el campo `tipo` usa el enum real. Las fechas sin hora no se desplazan al día anterior por la zona horaria.

## Ahorro grupal

GET/POST `/grupos`; GET `/grupos/{id}`. Creación:
```json
{"nombre":"Gastos familiares","moneda":"USDT","custodio_belotag":"valen.rios","meta":{"nombre":"Gastos familiares","monto_objetivo":"1000","fecha_objetivo":"2026-12-31"}}
```
La vista utiliza `saldo` como total del libro, suma `metas[].monto_objetivo`, conserva `custodio_soy_yo`, `custodio_belotag`, integrantes, aportes y estados.

POST `/grupos/{id}/aportes`: `{monto,nota}`. No se permite seleccionar arbitrariamente a otro miembro como autor. La respuesta es `{aporte,mensaje}`, no una operación plana. Si `aporte.operacion_id` existe, la web obtiene la operación real; si el estado es `apartado`, lo presenta como registro contable y no simula un débito.

POST `/grupos/{id}/invitar`: `{nombre,belotag,correo?}` devuelve `token`. Se construye un enlace a `#grupo/{id}?invitar={token}` para esta SPA. No se llama a `/grupos/invitaciones`, ruta inexistente. POST `/grupos/{id}/aceptar`: `{token}`. No se atribuye al token una autenticación bancaria individual.

POST `/grupos/{id}/optimizar`: `{}`. Se toma `plan[].aporte_por_periodo` para `miembro_id="yo"`, no un reparto inventado por la interfaz. La sugerencia abre el formulario de aporte, no registra fondos.

Los endpoints de retiros, votos, reglas y salida existen en el backend, pero sus formularios de administración no forman parte de esta adaptación de las pantallas existentes.

## Captura y precios

POST `/captura/texto`: `{texto,aplicar:false}`. Se revisan `interpretacion.hechos`. Las monedas ISO de una interpretación no aplicada se mapean como en `app/tasas.py` (COP→COLt, USD→USDT, BRL→BRAt, etc.) y la pantalla informa la moneda original. No cambia un importe USD a COP por omisión.

POST `/captura/factura` con multipart: `archivo` y `crear_obligacion=false`. Este endpoint **guarda** factura, precios y evento al tener éxito; no es una previsualización. El formulario pide permiso antes de subir. Una respuesta guardada no se vuelve a insertar como evento.

Alternativa manual sin IA:
```json
{"datos":{"emisor":"Comercio de ejemplo","fecha":"2026-11-28","moneda":"COLt","total":"23000","categoria":"otros","es_cuenta_por_pagar":false,"items":[]},"crear_obligacion":false}
```
Sin items no se añaden precios individuales a la cesta. Un proveedor IA no disponible genera el error real del servidor; no se reemplaza con una lectura ficticia.

GET `/consumo/facturas`, `/consumo/cesta?meses=6`, `/consumo/precios?meses=6`, `/consumo/inflacion`. La cesta no es un array simple ni contiene cantidades base fijas. Se muestran el índice, variación, cobertura, observaciones y precios de la respuesta. No se afirma representar el IPC oficial.

## Referencias locales verificables

- `docs/contracts/pulso-openapi.json`: OpenAPI generado por el backend suministrado.
- `docs/contracts/pulso-simulated-responses.json`: respuestas del simulador, sin credenciales.
- `docs/contracts/demo-local-examples.json`: ejemplos de la demo antigua, NO del servidor.
- `tests/pulso*.test.mjs` y pruebas de navegador: traducciones y flujos ejercitados.
