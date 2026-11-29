# BELO LIFE - API desplegada

Version privada para el equipo. Ejecuta INICIAR_FRONTEND.cmd o `npm.cmd run dev` (Node.js 20+). Abre http://localhost:5173. No se requiere Python ni npm install.

La conexion se configura exclusivamente en `.env` (PULSO_API_URL y PULSO_API_KEY). El servidor local lee estas variables y envia la clave al backend por HTTPS; el navegador utiliza `/api`. No publicar `.env`, `.env.local`, ni este ZIP privado. Para GitHub, excluir esos archivos y utilizar `.env.example` como referencia. La clave de la instancia real no se incluye.

Si cambia el tunel, actualizar PULSO_API_URL en `.env` y reiniciar. Las variables de entorno del proceso tienen prioridad. El servidor solo escucha en loopback; para un despliegue publico se necesita un servidor proxy seguro con autenticacion y aislamiento de usuarios. No publicar solo dist esperando que funcione la API.

La interfaz no ofrece configuracion de conexion ni selector de demo. La etiqueta de entorno simulado permanece para transparencia. Se conservan aprobaciones y bloqueo de escrituras reales. La demo HTML independiente es solo local y no utiliza el servidor remoto.

Pruebas: npm test. Compilacion: npm run build.

## Avisos en la aplicación
Las propuestas pendientes y recomendaciones aparecen como avisos emergentes, incluso desde Inicio. La campana reúne las acciones pendientes; cerrar un aviso no rechaza ni autoriza nada. La revisión adicional conserva el flujo de seguridad existente. Los avisos se actualizan con las consultas del feed, sin notificaciones push fuera de la aplicación. Si se está completando un formulario, la actualización espera para no interrumpirlo.

## Despliegue público (servidor del equipo)

El mismo servidor sirve la interfaz detrás de un túnel o proxy HTTPS. Variables (además de `PULSO_API_URL` y `PULSO_API_KEY`):

| Variable | Para qué |
|---|---|
| `BELO_PUBLICO=1` | Acepta el host público (túnel o dominio) y el origen `https://` de ese mismo host. Sigue escuchando solo en `127.0.0.1` |
| `BELO_ACCESO` | Clave de acceso compartida. **Obligatoria** con `BELO_PUBLICO=1`, porque el puente lleva la clave de la API. Se entra con `/?acceso=CLAVE` (queda una cookie `HttpOnly` por 7 días) o con el formulario |
| `BELO_ESCRITURAS_REALES=1` | Deja pasar escrituras cuando la API está en modo real. Por defecto se bloquean, como en local |
| `PORT` | Puerto local (5181 simulado, 5180 real) |

En el servidor del equipo corren `belo-web-{simulado,real}` (Node, `scripts/serve.mjs --dist`) y `belo-web-tunel-{simulado,real}` (cloudflared). Al arrancar, el túnel ejecuta `ops/belo-web-url.sh`, que deja la URL vigente en `var/` y sube a Drive «Belo Life - enlace vigente (MODO).txt» con el enlace de entrada. Las plantillas están en `ops/*.service.ejemplo`; los `.env.MODO` son privados y están fuera de git.

## PWA

Se instala como app en el celular:
- **Archivos:** `manifest.webmanifest`, íconos en `assets/icons/` (192, 512, maskable y Apple) y `sw.js`.
- **Service worker:** guarda el cascarón de la app y **nunca** guarda `/api`, así que saldos, propuestas y recibos siempre vienen del servidor. Sin conexión abre igual y muestra `offline.html` o el aviso «Estás sin conexión».
- **Versiones:** cada build tiene su versión de caché y al activarse borra las anteriores.
- **Instalar:** en **Más → Instalar Belo Life** aparece el diálogo del navegador o, en iOS, los pasos para agregarla a la pantalla de inicio.

## Despliegue en Vercel (versión real)

La versión de Vercel es la **real**: la que está conectada al MCP de Belo con la cuenta del equipo.

| Pieza | Archivo |
|---|---|
| Sitio estático (`npm run build` → `dist/`) | `vercel.json` (`outputDirectory: dist`) |
| Puente hacia la API, con la clave del lado del servidor | `api/proxy.js` (función de Node; `vercel.json` reescribe `/api/:ruta*` → `/api/proxy?__ruta=…`) |
| Clave de acceso al sitio | `middleware.js` (Routing Middleware: `/?acceso=CLAVE` deja una cookie `HttpOnly` por 7 días) |

**Variables del proyecto** (todas secretas):

| Variable | Valor |
|---|---|
| `PULSO_API_URL` | La API real por su dirección fija con HTTPS (nginx + Let's Encrypt en el servidor del equipo) |
| `PULSO_API_KEY` | La clave de la instancia real |
| `BELO_ACCESO` | Opcional: la clave de acceso al sitio. Hoy no está: el sitio es abierto |
| `BELO_ESCRITURAS_REALES` | Opcional. Con `1` deja pasar escrituras a la API real. Hoy no está: la app real es de solo lectura, salvo las acciones del radar que no mueven dinero |

El puente aplica las mismas reglas que `scripts/server.mjs`:
- Solo deja pasar las rutas conocidas.
- No sigue redirecciones.
- Exige que la llamada venga del mismo sitio y con la cookie de acceso.
- Bloquea las escrituras si la API está en modo real.

Pruebas: `tests/vercel.test.mjs`.

```bash
npx vercel deploy --prod     # desde web/
```
