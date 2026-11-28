# API intermedia con Belo

La interfaz habla con esta API y esta API habla con el [MCP de Belo](https://b2b.belo.app/mcp). Aquí viven tres cosas que la interfaz no tiene que resolver:

1. **El login con Belo** (OAuth con registro dinámico y PKCE). La persona inicia sesión en la página de Belo, nunca en la nuestra.
2. **La autorización de cada operación.** Nada se confirma en Belo sin el OK explícito de la persona en Pulso, y después Belo pide su propia firma.
3. **El pacto.** Son reglas deterministas (topes, monedas protegidas, destinos permitidos) que frenan una operación antes de llegar a Belo. La IA propone y el pacto decide.

Documentación interactiva: **`/docs`** (Swagger). Esquema OpenAPI: `/openapi.json`.

## Correrla

```bash
cd api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # PULSO_MODO=simulado para empezar
.venv/bin/uvicorn app.main:app --port 8760 --reload
.venv/bin/python -m pytest -q # flujo completo contra el Belo simulado
```

**Modos:**
- `simulado`: tiene las mismas 18 herramientas, los mismos nombres y la misma forma de respuesta que Belo, pero no mueve dinero. Úsalo para construir la interfaz.
- `real`: habla con el MCP de Belo y **mueve dinero real**, porque Belo no tiene sandbox. Usa montos chicos.

## Autenticación de la interfaz

Si `PULSO_CLAVE_API` tiene valor, todas las rutas (menos `/salud`) piden la cabecera `X-Pulso-Clave`. Las rutas que se abren desde el navegador (`/auth/conectar` y `/eventos`) también la aceptan como `?clave=`.

## Rutas

| Método | Ruta | Para qué |
|---|---|---|
| GET | `/salud` | `{ok, modo, conectado}` |
| GET | `/auth/estado` | ¿Hay una cuenta Belo conectada? Muestra permisos y vencimiento |
| GET | `/auth/conectar?volver=<url>` | Redirige al login de Belo y, al terminar, vuelve a `volver?belo=conectado` (con `formato=json` devuelve `{url}`) |
| POST | `/auth/desconectar` | Olvida el token |
| GET | `/cuenta/saldos` | `[{moneda, nombre, disponible, rendimiento_anual, ganado}]` |
| GET | `/cuenta/movimientos?moneda&tipo&desde&hasta&pagina&limite` | `{movimientos: [...], paginacion}` |
| GET | `/cuenta/movimientos/{id}` | Un movimiento con su recibo |
| GET | `/cuenta/contactos?buscar=` | Agenda de Belo (belotags y cuentas) |
| GET | `/cuenta/redes/{moneda}` | Redes de envío con mínimo y comisión; sirve para comparar rutas |
| GET / PUT | `/pacto` | Leer y cambiar las reglas |
| POST | `/operaciones` | **Proponer** una conversión o una transferencia (cotiza y no mueve nada) |
| GET | `/operaciones` | Historial de operaciones de Pulso |
| GET | `/operaciones/{id}` | Ver una operación; si está esperando a Belo, la sincroniza |
| POST | `/operaciones/{id}/aprobar` | **El OK de la persona.** Recotiza si venció y confirma en Belo |
| POST | `/operaciones/{id}/rechazar` | La persona dice que no |
| GET | `/eventos` | SSE en vivo, ver abajo |
| POST | `/vigia/ahora` | Consultar Belo ya, sin esperar el intervalo |
| GET | `/belo/herramientas` | Lista de herramientas del MCP (para explorar) |
| POST | `/belo/consultar/{herramienta}` | Llamar una herramienta **de solo lectura** tal cual |
| POST | `/simulado/deposito` | *(solo simulado)* Simular que entra un cobro |
| POST | `/simulado/transacciones/{id}/aprobar\|rechazar` | *(solo simulado)* Hacer de la app de Belo |

## Operaciones

```jsonc
// POST /operaciones — conversión: vender 5 USDC por pesos colombianos
{"tipo": "conversion", "par": "USDC/COLt", "lado": "SELL", "moneda_monto": "USDC", "monto": "5",
 "motivo": "Pagar el arriendo", "agente": "ruteador"}

// POST /operaciones — transferencia por belotag (gratis e inmediata entre cuentas Belo)
{"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "1",
 "motivo": "Mitad del hosting", "agente": "ruteador"}
```

Los montos siempre van **como texto** (`"5"`, `"0.5"`), nunca como número.

Respuesta (resumida):

```jsonc
{
  "id": "9f2c1a7b3e10",
  "tipo": "transferencia",
  "estado": "esperando_tu_ok",
  "agente": "ruteador",
  "cotizacion": {
    "sale":  [{"moneda": "USDT", "monto": "1.000000"}],
    "entra": {"moneda": "USDT", "monto": "1.000000", "destino": "ana.demo", "via": "BELOTAG"},
    "precio_texto": null, "comision": "0", "vence": "2026-11-28T17:05:30Z"
  },
  "reglas": [{"regla": "tope_por_operacion", "ok": true, "detalle": "Saldrían 1 USDT; tu tope por operación es 20 USDT."}],
  "explicacion": "Enviar 1 USDT a ana.demo por belotag, sin comisión. Sale de tu saldo: 1 USDT. Motivo: Mitad del hosting. Cumple tu pacto.",
  "belo": null,
  "historial": [{"momento": "…", "estado": "esperando_tu_ok", "nota": "Cotizada. Espera tu OK."}]
}
```

### Estados

```
propuesta ─▶ bloqueada                     el pacto la frena (reglas[].ok = false)
   │
   ▼
esperando_tu_ok ─▶ rechazada               la persona dice que no
   │  POST /aprobar
   ▼
esperando_belo ─▶ vencida | rechazada_en_belo
   │  la persona firma en Belo: notificación en la app de Belo o belo.enlace_aprobacion + código por correo (15 min)
   ▼
en_proceso ─▶ completada | fallida
```

- **Al aprobar:** las cotizaciones de Belo duran unos 30 segundos. Si venció, la API recotiza. Si el monto cambió más de 2 %, la operación sigue en `esperando_tu_ok` con la cotización nueva y una nota en `historial`, y hay que mostrarla y aprobar otra vez.
- **En `esperando_belo`:** si `belo.enlace_aprobacion` tiene valor, hay que mostrarlo como botón. Si la cuenta es la misma que conectó, la notificación llega directo a la app de Belo.
- **Errores:** llegan siempre como `{error, mensaje}`, y `mensaje` ya está listo para mostrarle a la persona. Por ejemplo, 422 `insufficient_funds` devuelve "No te alcanza el saldo para esta operación.". Un 401 `no_conectado` quiere decir que hay que enviar a la persona a `/auth/conectar`.

## Eventos en vivo (SSE)

```js
const ev = new EventSource(`${API}/eventos?clave=${CLAVE}`);
ev.addEventListener("operacion",  e => /* cambió una operación: JSON.parse(e.data).datos */ {});
ev.addEventListener("movimiento", e => /* entró o salió plata en Belo (feed vivo) */ {});
ev.addEventListener("saldos",     e => /* los saldos cambiaron */ {});
ev.addEventListener("pacto",      e => {});
ev.addEventListener("conexion",   e => {});
```

Cada evento llega como `{tipo, momento, datos}`. El MCP de Belo no tiene webhooks: un vigía consulta movimientos y saldos cada `PULSO_INTERVALO_SONDEO_S` segundos.

## Lo que el MCP de Belo permite (y lo que no)

- **Sí:** consultar saldos (con su rendimiento), movimientos y contactos; cotizar y confirmar conversiones, transferencias (belotag, cripto, CVU/CBU/alias en Argentina) y pagos Pix.
- **No:** mover plata de las alcancías, tarjetas (en cuentas personales), operaciones programadas y webhooks. "Ahorrar" se hace convirtiendo a una moneda que rinde.
- **Monedas:** `USDT`, `USDC`, `ARGt`, `COLt`, `BRAt`, `MEXt`, `CHLt`, `PERt`, `BOLt`, `BTC`, `ETH` y `SOL`. No existe "USD": los dólares son `USDT` o `USDC`.
- **Sin saldo no se puede cotizar**, porque Belo valida el saldo antes de dar precio.
