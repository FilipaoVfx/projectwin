# Belo Life 2.1 - API desplegada

Frontend actualizado a partir del ZIP v2 y de la guía privada de conexión de Pulso del 28 de noviembre de 2026. Se conserva el backend de tu compañero sin cambios.

## Inicio recomendado en Windows

1. Cierra el frontend anterior con Ctrl+C. Descomprime este ZIP en una carpeta nueva.
2. Abre **CONECTAR_API.cmd**. Cuando pregunte por la URL, presiona Enter para utilizar la instancia simulada indicada en el PDF.
3. Pega la clave de la fila **Simulada** del PDF. No se verá mientras escribes o pegas; presiona Enter. No uses la clave real.
4. Abre `http://localhost:5173`. Mantén la terminal encendida.

La URL inicial es:

```text
https://exhaust-sponsors-sellers-cinema.trycloudflare.com
```

La clave se guarda en **.env.local**, fuera del código público. El iniciador no sirve ese archivo al navegador y la compilación no lo incluye en `dist/`. El ZIP entregado no contiene claves reales ni simuladas del documento.

Para las siguientes sesiones basta abrir **INICIAR_FRONTEND.cmd**. No necesitas iniciar Python, FastAPI ni el backend de tu compañero en tu computador.

### Alternativa desde PowerShell

Dentro de la carpeta que contiene `package.json`:

```powershell
npm.cmd run configure
npm.cmd run dev
```

La configuración se hace una vez. No necesitas `npm install`. Requiere Node.js 20 o posterior; la verificación de esta entrega utilizó Node.js 22.

## Qué cambia

La interfaz conserva su diseño y sus formularios. El iniciador Node recibe las consultas en `/api` y las envía a la instancia HTTPS desplegada. Es un puente de conexión, no una copia del backend financiero.

El puente añade `X-Pulso-Clave` en el servidor cuando la clave está en `.env.local`. No la copia al JavaScript. Solo escucha en el computador local y rechaza llamadas de otros orígenes y redirecciones de la API.

Las actualizaciones usan `GET /eventos/recientes?desde=...&espera=25`. No se usa SSE ni `/eventos`. El cliente espera hasta 35 segundos, se reconecta con pausa ante errores y cancela el ciclo cuando se cambia de conexión o se oculta la pestaña.

Los eventos refrescan los datos cuando es seguro: no sustituyen un formulario editado ni cierran una autorización abierta. Después de firmar en otra pestaña, usa **Actualizar estado** en la propuesta para releer su resultado.

Se conservan los permisos, la revisión adicional de destinatarios no habituales, la confirmación simulada y el bloqueo de escrituras contra un backend real. Una respuesta incierta no se reintenta automáticamente.

Las preferencias antiguas de conexión v2 no hacen que esta entrega vuelva al backend `localhost:8760`. La demo local sigue existiendo por separado y nunca reemplaza silenciosamente una API caída.

## Verificar en la interfaz

En **Más > Conexión y demo**, comprueba:

- **API autenticada: Sí** cuando se haya podido leer el perfil.
- **Entorno: simulado**.
- **Actualizaciones: En vivo** después de recibir la primera respuesta del feed.

Con el iniciador, ver `http://localhost:5173/api` en Ruta de conexión es correcto. La API de destino remota se muestra aparte. No significa que debas ejecutar el backend local.

## Cuando cambie la URL del túnel

El PDF indica que estas direcciones de Cloudflare pueden cambiar al reiniciar el servidor. Pide o consulta **Pulso API - URL vigente (simulado).txt** en la carpeta de Drive del equipo.

Cierra el iniciador, vuelve a abrir **CONECTAR_API.cmd** e introduce la nueva URL. En la pregunta de la clave puedes presionar Enter para conservar la que ya guardaste. Luego vuelve a abrir la web.

El frontend no intenta leer esa carpeta de Drive: no se proporcionó un enlace público de descubrimiento.

## Modo directo y publicación estática

La carpeta `dist/` conserva conexión directa a la URL pública de `config.js`. En un hosting estático, introduce la clave de demostración en **Conexión y demo**; permanecerá en memoria, no en localStorage, y debes volver a introducirla al recargar. Esa modalidad necesita CORS habilitado por el backend para el origen publicado.

```powershell
npm.cmd test
npm.cmd run build
```

No publiques `.env.local`, el PDF de claves ni una clave con prefijo `VITE_` o `NEXT_PUBLIC_`. Este proyecto no es Vite ni Next.js: sus variables públicas no son un almacén privado.

La alternativa para una demo pública sin clave en el navegador es un intermediario alojado con autenticación y autorización propias. El iniciador incluido es local y no debe exponerse a Internet como si fuera un servicio de producción. No se realizó un despliegue público del frontend en esta entrega.

## Diagnóstico

| Mensaje | Acción |
|---|---|
| Clave requerida / 401 | Repite la configuración con la clave **Simulada** del PDF. |
| Túnel no disponible / 530 / proxy sin respuesta | Comprueba tu conexión y la URL vigente con tu compañero. No repitas movimientos cuyo resultado sea incierto. |
| API real / solo lectura | Usa la instancia simulada. Esta versión bloquea movimientos reales. |
| Puerto ocupado | Cierra el frontend anterior o ejecuta `node scripts/serve.mjs --port 5174` y abre ese puerto. |
| Estado en proceso | Consulta la operación; abrir un enlace no prueba que se completó. |
| 503 IA no configurada | La lectura con IA depende de la configuración del backend. No se inventa una extracción. |

## Pruebas y alcance

Se aprobaron **90 pruebas de código**. Además, se comprobaron **7 recorridos de la integración de interfaz** contra un servidor HTTP de prueba controlado y **11 comprobaciones de la demo local**. El configurador fue ejecutado en una carpeta temporal: guardó la clave de prueba sin mostrarla en la salida.

El navegador de este entorno bloqueó la red nativa; la verificación visual utilizó un puente de pruebas que pasaba las solicitudes al servidor HTTP local. No simula respuestas dentro del frontend. Los datos del servidor de prueba provienen de las fixtures del contrato anterior, no de una consulta al servidor desplegado.

**No se pudo verificar en vivo el túnel desde este entorno**: la resolución de su dominio falló y la herramienta web tampoco lo pudo abrir. Eso no demuestra que esté caído desde tu computador. La disponibilidad remota, su CORS y el proveedor IA requieren una comprobación desde el equipo conectado. No se realizaron movimientos remotos ni se usó la instancia real.

Se mantiene el alcance del ahorro grupal con custodio y una sola cuenta conectada. Las salvaguardas de la interfaz no sustituyen autorización multiusuario, idempotencia, concurrencia o antifraude en el backend.

## Archivos principales

- `src/api.js`: transporte, errores, claves en memoria, timeouts y bloqueo de escrituras reales.
- `src/live.js`: consulta continua de eventos, cancelación y reconexión.
- `src/connection.js`: configuración pública y validación del enlace de firma simulada.
- `scripts/server.mjs`: puente local con clave de servidor y destino fijo.
- `scripts/configure.mjs`: configurador privado.
- `scripts/settings.mjs`: lectura de `.env.local` sin publicarlo.
- `config.js`: URL pública predeterminada, sin claves.
- `tests/browser_deployed.py`: prueba reproducible contra servidor controlado; requiere Playwright y Chromium, no son dependencias para usar el frontend.

La documentación de v2 se conserva en `docs/historico/README-v2.md` como referencia; no son las instrucciones de inicio de esta versión.
