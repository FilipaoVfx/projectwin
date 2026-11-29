# Belo Life 2.0 - frontend conectado a Pulso

Frontend web adaptado al `projectwin-main.zip` actualizado del equipo. Conserva el aspecto oscuro/verde y las pantallas para celular y escritorio. El backend original no fue modificado.

**Esta entrega inicia en modo API.** La demo local sigue disponible, pero sus personas, saldos y respuestas no se mezclan con el servidor. Es un prototipo de hackathon, no la app oficial de Belo ni una entrega lista para manejar dinero real.

## 1. Arranque en Windows

Descomprime este paquete en una carpeta nueva. No lo mezcles con el frontend anterior. En la carpeta que contiene `package.json`, abre PowerShell:

```powershell
npm.cmd run dev
```

No hace falta ejecutar `npm install`: el frontend no tiene dependencias externas. Requiere Node.js 20 o posterior, según `package.json`. También puedes abrir `INICIAR_FRONTEND.cmd` o ejecutar:

```powershell
node scripts/serve.mjs
```

Abre `http://localhost:5173` y conserva abierta la terminal. Si el puerto está ocupado:

```powershell
node scripts/serve.mjs --port 5174
```

En ese caso, agrega el nuevo origen al CORS del backend. Para detener el servidor usa Ctrl+C.

## 2. Arranque del backend de tu compañero

Usa el repositorio actualizado, no el backend de la primera versión. En otra terminal, dentro de `projectwin-main\api`, con su entorno virtual ya preparado:

```powershell
$env:PULSO_MODO="simulado"
$env:PULSO_CORS_ORIGENES="http://localhost:5173,http://127.0.0.1:5173"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8760
```

Si aún no existe ese entorno, sigue el README del backend para instalar `requirements.txt`. No sobrescribas su `.env` ni borres su carpeta de datos. Sus variables relevantes son:

```dotenv
PULSO_MODO=simulado
PULSO_URL_UI=http://localhost:5173
PULSO_CORS_ORIGENES=http://localhost:5173,http://127.0.0.1:5173
PULSO_SEMBRAR_DEMO=true
PULSO_IA_PROVEEDOR=ninguna
```

La opción `ninguna` permite probar las reglas de texto y los formularios manuales; no ofrece lectura de fotografías con IA. Para activarla utiliza la configuración documentada por el backend. Nunca pongas su clave de IA en el frontend.

Comprueba `http://localhost:8760/salud` y `http://localhost:8760/docs`.

## 3. Conectar la web

En **Más → Conexión y demo** selecciona **API de mi equipo**. La dirección inicial es `http://localhost:8760`.

Si tu compañero configuró `PULSO_CLAVE_API`, introduce ese mismo valor en **Clave de desarrollo de la API**. Se envía como `X-Pulso-Clave` y solo permanece en memoria: al recargar debes volver a introducirla. No es la contraseña de Belo. No se necesita un Bearer inventado ni un token OAuth en esta pantalla.

Pulsa **Guardar y comprobar conexión**. La cabecera debe indicar **API simulada** y mostrar el perfil recibido del backend. En modo API no aparece el selector de Laura/Ana/Daniel/Sofía: ese selector pertenece exclusivamente al simulador local.

Una API caída o una clave incorrecta muestra el error. No activa silenciosamente una demo ni inventa saldos.

## 4. Flujos adaptados

| Pantalla | Comportamiento con el servidor |
|---|---|
| Inicio y fondos | Lee `/perfil`, saldos, movimientos y contactos. Distingue el saldo COP del total convertido de varias monedas. |
| Transferir e intercambiar | Crea la cotización, pide consentimiento, vuelve a leerla y requiere la confirmación simulada final. |
| Mi agente | Lee estado, recomendaciones y auditoría. Analiza, conversa, permite revisar/aceptar/descartar y pausar. |
| Permisos | Usa topes por moneda, tipos permitidos, destinos y monedas protegidas. No inventa un límite diario. |
| Alcancías | Crea metas y grupos; registra aportes propios; prepara transferencias a otro custodio; invita y acepta con token. |
| Economía | Lee disponibilidad, proyecciones, obligaciones, ingresos esperados y acontecimientos. Simula una compra sin ejecutarla. |
| Captura | Texto con `aplicar=false`; revisión antes de guardar. Facturas con consentimiento previo y `crear_obligacion=false`. |
| Mi cesta | Lee cesta, precios e inflación del servidor, mostrando cobertura y periodo sin inventar cantidades base. |

### Autorizaciones y fallos

Las transferencias y conversiones no se aprueban al cotizar, al abrir un chat ni al pulsar una recomendación. Para destinatarios no habituales se exige revisar el riesgo y escribir **CONFIRMO**. Esto es una comprobación de la interfaz, no un detector bancario completo de fraude.

Los permisos configurables se limitan a **Sugerir** y **Proponer**. Si el servidor está en **Autónomo**, se advierte y se bloquea el análisis desde esta web hasta cambiar ese permiso. Pausar el agente no cancela operaciones anteriores ni bloquea todas las operaciones manuales del servidor.

Si una escritura pierde su respuesta, no se reintenta automáticamente. Se bloquean nuevas escrituras de esa conexión hasta que la persona revise los registros y confirme **Resolver verificación**. Este desbloqueo no cancela ni repite la solicitud original. La marca persiste en `sessionStorage` cuando el navegador lo permite; no es una garantía de idempotencia en el servidor.

Las escrituras contra un backend que informa `modo=real` están bloqueadas. No utilices esta entrega para probar con fondos reales.

### Lo que realmente significa ahorro grupal

El backend usa **una sola cuenta conectada**. Un grupo tiene un custodio; no crea una cuenta bancaria conjunta.

- Cuando tú eres el custodio, tu aporte es un **apartado contable**: sube el libro del grupo, pero no debita ni bloquea dinero en Belo.
- Cuando otra persona es custodio, el backend devuelve un aporte con `operacion_id`; la web abre esa operación y exige los permisos correspondientes.
- Los estados **por verificar**, **esperando tu permiso**, **apartado** y **confirmado** se muestran separados.

Las invitaciones generan un token/enlace. No se afirma que se haya enviado un correo. Aceptar el token activa el registro del invitado; no autentica una segunda cuenta bancaria.

Las metas personales se actualizan mediante `PUT /economia/metas/{id}`. El frontend verifica saldo no asignado y que la meta no haya cambiado desde la revisión. Son controles preventivos del cliente, no reservas atómicas ni bloqueos de fondos.

## 5. Archivos

```text
src/api.js                  Transporte HTTP, autenticación y bloqueo de escrituras reales/inciertas
src/pulso.js                Adaptación del contrato real a los modelos de pantalla
src/pulso-flows.js          Confirmaciones y verificaciones previas de ahorro
src/pulso-dialogs.js        Formularios específicos del backend
src/pages/pulso-panels.js   Permisos, captura, precios y custodia grupal
src/app.js                  Navegación, consultas y ciclo de autorizaciones
src/demo.js                 Simulador local independiente
config.js                   URL pública y modo inicial; nunca claves
scripts/                    Servidor local y compilación sin dependencias
dist/                      Archivos generados para hosting estático
belo-life-demo.html          Demo local de un archivo, no el modo API predeterminado
```

El contrato y los ejemplos del backend están en `docs/API_CONTRACT.md` y `docs/contracts/`. Las limitaciones y las pruebas están en `docs/QA.md`.

## 6. Compilar y publicar

```powershell
npm.cmd test
npm.cmd run build
node scripts/serve.mjs --dist
```

Publica el contenido de `dist/` en un hosting estático y configura `dist/config.js` con la URL HTTPS de tu backend. Ajusta también su CORS al origen publicado. `localhost` en el celular o en el navegador del jurado apunta a su equipo, no al tuyo. Este paquete no incluye un despliegue público.

Las modificaciones de `src/` requieren volver a compilar. No edites solo `dist/app.js`.

## 7. Alcance y límites

Se conserva la demo local con cuatro personas para comparar el concepto, sin mezclarla con API. Los pagos Pix, las tarjetas y plataformas externas siguen identificados como fuera del prototipo. Esta versión no añade formularios para retiros/votación/salida de grupo ni una consola para todas las rutas administrativas del backend.

La lectura de fotos requiere el proveedor IA del servidor. No se verificó IA externa, OAuth real ni MCP de Belo con dinero real. Una clave compartida no sustituye sesiones por usuario; los controles del navegador no sustituyen autorización, concurrencia, antifraude e idempotencia del servidor.
