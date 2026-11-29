# Cómo se conecta otro servicio (la interfaz, un bot, otro backend)

> Las URLs y las claves reales **no están en el repo** (es público). Están en el documento de Drive del equipo, «Pulso API — Cómo conectarse», en la carpeta `Hackaton30x`. Aquí van con marcadores: `<URL>` y `<CLAVE>`.

## 1. Lo mínimo

| Qué | Valor |
|---|---|
| URL base | `<URL>` (por ejemplo `https://algo.trycloudflare.com`) |
| Autenticación | Cabecera `X-Pulso-Clave: <CLAVE>` en todas las rutas salvo `/salud` |
| Formato | JSON. Montos como texto (`"1250.50"`); fechas `AAAA-MM-DD` |
| CORS | Abierto (`*`): se puede llamar desde cualquier origen del navegador |
| Documentación viva | `<URL>/docs` (Swagger, se puede probar ahí mismo) y `<URL>/redoc` |
| Esquema | `<URL>/openapi.json` |

```bash
curl <URL>/salud
curl -H "X-Pulso-Clave: <CLAVE>" <URL>/economia/resumen
```

## 2. Cliente en TypeScript

```ts
// .env de la interfaz
// VITE_PULSO_API=<URL>
// VITE_PULSO_CLAVE=<CLAVE>
const API = import.meta.env.VITE_PULSO_API;
const CLAVE = import.meta.env.VITE_PULSO_CLAVE;

export async function pulso<T>(ruta: string, opciones: RequestInit = {}): Promise<T> {
  const r = await fetch(`${API}${ruta}`, {
    ...opciones,
    headers: { "X-Pulso-Clave": CLAVE, ...(opciones.body && !(opciones.body instanceof FormData) ? { "Content-Type": "application/json" } : {}), ...opciones.headers },
  });
  const cuerpo = r.status === 204 ? null : await r.json();
  if (!r.ok) throw Object.assign(new Error(cuerpo?.mensaje ?? `Error ${r.status}`), { status: r.status, codigo: cuerpo?.error, cuerpo });
  return cuerpo as T;
}

// Ejemplos
const resumen = await pulso("/economia/resumen");
const evaluacion = await pulso("/agente/evaluar", { method: "POST", body: JSON.stringify({}) });
const form = new FormData(); form.append("archivo", archivoFoto);
const factura = await pulso("/captura/factura", { method: "POST", body: form });
```

**Tipos generados del esquema:**

```bash
npx openapi-typescript <URL>/openapi.json -o src/pulso.d.ts
```

`/openapi.json`, `/docs` y `/redoc` son públicos: no piden la clave. También está la copia `api/docs/openapi.json` del repo.

## 3. Tiempo real: consulta con espera

Los túneles rápidos de Cloudflare no soportan streaming, así que **usa `GET /eventos/recientes`** en lugar de `/eventos` (SSE):

```ts
let cursor = 0;
async function escuchar(alRecibir: (ev: { id: number; tipo: string; momento: string; datos: any }) => void) {
  for (;;) {
    try {
      const r = await pulso<{ eventos: any[]; cursor: number }>(`/eventos/recientes?desde=${cursor}&espera=25`);
      r.eventos.forEach(alRecibir);
      cursor = r.cursor;
    } catch {
      await new Promise((ok) => setTimeout(ok, 3000)); // red caída: reintentar
    }
  }
}
escuchar((ev) => { if (ev.tipo === "operacion") refrescarOperacion(ev.datos); if (ev.tipo === "movimiento") mostrarToast(ev.datos); });
```

- **Cómo funciona:** responde apenas pasa algo, o a los 25 s con `eventos: []`. En ambos casos se vuelve a llamar con el `cursor` nuevo.
- **Tipos de evento:** `operacion`, `movimiento`, `saldos`, `decision`, `evaluacion`, `agente`, `pacto`, `evento_economico`, `grupo`, `auditoria` y `conexion`.

## 4. Aprobar una operación (lo que más se usa)

```
POST /operaciones            → estado «esperando_tu_ok»   (o «bloqueada»: mostrar reglas[].detalle)
POST /operaciones/{id}/aprobar → «esperando_belo»          (mostrar belo.enlace_aprobacion como botón)
evento «operacion» o GET /operaciones/{id} → «completada» | «fallida» | «vencida» | «rechazada_en_belo»
```

En modo simulado, el enlace de aprobación abre una página con «Aprobar» que hace de la app de Belo. Las recomendaciones del agente siguen el mismo camino: `POST /agente/recomendaciones/{id}/aceptar` devuelve la `operacion`.

## 5. Conectar una cuenta Belo real (instancia real)

Belo solo acepta volver a `localhost` o a dominios que él autoriza; por eso el login se completa pegando una dirección:

1. Abrir **`<URL>/conectar`** en el navegador (enlace corto, sin clave: redirige al login de Belo). Desde código: `GET <URL>/auth/conectar?formato=json` con la clave → abrir `url`. No copies a mano la URL larga de Belo desde una terminal: se parte en líneas y Belo responde «La aplicación envió un pedido que no es válido».
2. Entrar con la cuenta Belo y elegir **Consultar** u **Operar**.
3. El navegador termina en `http://localhost:8760/auth/callback?code=…&state=…` y dice que no carga. Es normal: copia esa dirección completa.
4. Pégala en `<URL>/auth/pegar?clave=<CLAVE>`, o haz `POST /auth/completar {"url": "…"}`.
5. `GET /auth/estado` → `{"conectado": true}`.

El enlace de login vale 30 minutos. Si la API se reinicia en el medio, hay que pedir uno nuevo.

## 6. Si algo falla

| Síntoma | Causa probable |
|---|---|
| `401 clave_invalida` | Falta o está mal la cabecera `X-Pulso-Clave` |
| No responde o da error 530 | La URL del túnel cambió: mira el archivo «URL vigente» en Drive |
| `401 no_conectado` (instancia real) | Falta conectar la cuenta Belo (punto 5) |
| `503 ia_no_configurada` | La instancia no tiene IA; envía `datos` estructurados |

El resto está en [errores.md](errores.md).
