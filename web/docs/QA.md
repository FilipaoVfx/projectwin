# Verificación 2.1: API desplegada

90/90 pruebas Node aprobadas. Siete comprobaciones del navegador sobre API controlada a través del puente local y once comprobaciones de regresión de la demo local. Configurador privado probado sin eco de clave.

Evidencia: `docs/evidence/deployed-unit-tests.txt`, `deployed-browser-checks.json`, `deployed-configure-check.json`. Los registros de la versión anterior conservados abajo no equivalen a pruebas nuevas del backend.

Limitaciones: red nativa del navegador bloqueada por el entorno; solicitudes del navegador reenviadas mediante un harness a HTTP local. El túnel remoto no se pudo verificar. No se realizaron escrituras remotas, OAuth real, MCP real ni pruebas del proveedor IA desplegado. El backend no se modificó.

Revisión de código realizada localmente: destino fijo, bloqueo de redirecciones, protección de `.env.local`, origen y host local, carga multipart, timeout del feed, no reintentos de escrituras, migración de preferencias, formularios editados y permisos. No hubo un revisor/agente independiente disponible.

---

## Historial de verificación v2

# Verificacion de Belo Life 2.0 / Pulso 0.2.0

Fecha: 28 de noviembre de 2026. Fuentes: los dos ZIP proporcionados por el usuario; el backend no fue modificado.

## Entorno y alcance

Node.js 22.16.0, Python 3.13.5, Chromium mediante Playwright. Backend FastAPI en modo `simulado`, proveedor IA `ninguna`, datos desechables separados de los archivos originales. No se utilizaron fondos, cuentas, claves IA ni credenciales bancarias reales.

La comprobacion de integridad comparo los 41 archivos del ZIP del backend con la extraccion utilizada: ninguno cambio.

## Resultados de esta entrega

- `npm test`: **64 pruebas aprobadas, cero fallos**. Incluye las 30 pruebas originales y 34 de regresion/integracion de contratos.
- `npm run build`: compilacion correcta de 16 modulos en `dist/` y `belo-life-demo.html`.
- Backend suministrado: `python -m pytest -q`, **49 pruebas aprobadas, cero fallos**.
- Sintaxis de todos los modulos de `src/` comprobada con `node --check`.
- HTML, JavaScript, configuracion y favicon del servidor estatico: HTTP 200 con tipos de contenido apropiados.
- Preflight HTTP OPTIONS de la API: acepto POST y las cabeceras Content-Type, X-Pulso-Clave e Idempotency-Key. Esto no sustituye una prueba CORS nativa en otro navegador/despliegue.

Los reportes finales de navegador estan en `docs/evidence/`. Sus conteos agrupan escenarios; no representan cobertura exhaustiva de cada endpoint.

## Interfaz conectada al servidor

`tests/browser_api.py`: 12 pantallas, limites de permisos obtenidos del servidor y vistas a 360, 390, 768 y 1440 px, sin desbordamiento horizontal ni errores JavaScript.

`tests/browser_api_flows.py` verifica:

1. Transferencia: sin cambios al cotizar; consentimiento y confirmacion simulada separados; saldo actualizado despues.
2. Destinatario no habitual: revision adicional obligatoria y rechazo sin movimiento.
3. Conversion: par cotizado, aprobacion y actualizacion de ambos saldos.
4. Aporte al grupo con custodio propio: consentimiento y apartado contable, sin debito bancario inventado.
5. Invitacion y aceptacion por token: integrante activo, sin fingir segunda cuenta autenticada.
6. Aporte a otro custodio: operacion real del simulador, permiso y conciliacion del grupo.
7. Ahorro personal: incremento mediante PUT, sin transferencia inventada.
8. Escenario economico: simulacion sin modificar el saldo.
9. Acontecimiento convertido en obligacion: enlace persistente que evita ofrecerlo de nuevo tras recargar.
10. Texto: vista previa sin aplicar hasta la revision.
11. Comprobante manual: guardado una vez, sin crear automaticamente una obligacion.
12. Conversacion: continuidad del identificador entre dos turnos.
13. Evaluacion del agente en nivel Proponer: no confirma movimientos automaticamente.
14. Recomendacion de ahorro: consentimiento y verificacion de recursos antes de registrar el apartado.
15. Permisos soportados: guardar, pausar y reactivar en modo supervisado.
16. Ningun error JavaScript ni error HTTP inesperado en esos recorridos.

`tests/browser_api_guardrails.py` comprueba resultado incierto sin reintento automatico y archivo sin proveedor IA: muestra el 503 real, no inventa lectura ni registros.

`tests/browser_form_race.py` retrasa una consulta de grupos mientras se escribe un formulario: la respuesta tardia no borra sus campos.

`tests/browser_test.py` conserva las 11 comprobaciones de la demo local independiente, incluyendo consentimiento, ahorro compartido, cambios de persona y layout.

## Dinero y seguridad

Pruebas de aritmetica decimal y precision por moneda, fracciones de peso devueltas tras conversion, no redondear saldo hacia arriba, saldos ya asignados, cambio concurrente de meta, consentimiento ausente, sugerencias modificadas, respuestas malformadas y escrituras reales bloqueadas. Se revalida el modo antes de cada escritura; no se reutiliza un modo simulado en cache si el backend fue reiniciado en real.

El cierre de una ventana, cambiar de ruta o recibir una respuesta tardia no autoriza una operacion. Las llamadas con resultado incierto no se repiten automaticamente. Los controles son preventivos del frontend; no constituyen reservas atomicas, idempotencia de servidor o autenticacion multiusuario.

## Como se conecto Chromium durante la prueba

Este entorno restringe la navegacion de Chromium a direcciones locales. La prueba carga el HTML compilado real con `set_content` y conecta sus llamadas `fetch` mediante un puente a solicitudes HTTP reales al FastAPI local. No sustituye saldos ni decisiones por respuestas fabricadas. La clave de pruebas se introduce en el formulario de conexion.

El puente esta exclusivamente en `tests/browser_bridge.py`: no forma parte del producto ni de `dist/`. El frontend entregado usa `fetch` normal.

No se verifico CORS nativo en Windows, redireccion OAuth, sesiones bancarias multiples, IA externa, MCP real, Safari, Firefox, celulares fisicos ni un despliegue publico. Se revisaron capturas de escritorio y celular. La revision es interna, no una auditoria de seguridad independiente.

## Repetir las pruebas

```powershell
npm.cmd test
npm.cmd run build
```

Los tests de navegador son opcionales y requieren Playwright Python y Chromium. Deben ejecutarse SOLO contra una instancia simulada DESECHABLE: crean grupos, eventos, obligaciones y transacciones de prueba. No apuntarlos a la API de la presentacion ni a una base con datos que deban conservarse.

El backend original no garantiza privacidad bancaria multiusuario ni todos los limites sugeridos en la idea inicial. Las funciones administrativas de retiro/votacion/salida de grupos no tienen formularios nuevos en este paquete. Ver `README.md` y `API_CONTRACT.md` para los limites concretos.
