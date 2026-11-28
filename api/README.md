# API intermedia de Pulso con Belo

La interfaz habla con esta API y esta API habla con el [MCP de Belo](https://b2b.belo.app/mcp). Resuelve lo que la interfaz no debería resolver sola:

| Capa | Qué hace | Guía |
|---|---|---|
| **Conexión y operaciones** | Login con Belo (OAuth), cotizar → OK de la persona → firma en Belo, y un **pacto** de reglas que la IA no puede saltarse | [operaciones-y-pacto.md](docs/operaciones-y-pacto.md) |
| **Agente económico** | Evalúa, recomienda, propone según su autonomía, simula, conversa y explica cada decisión | [agente.md](docs/agente.md) |
| **Gemelo digital económico** | Resumen consolidado, proyección de caja, obligaciones, ingresos, metas, escenarios, lo realmente libre y optimización | [gemelo.md](docs/gemelo.md) |
| **Captura e inflación personal** | Factura (foto o PDF), texto, correo y calendario convertidos en datos; cesta e índice de precios propio | [captura-consumo.md](docs/captura-consumo.md) |
| **Ahorro grupal** | Grupos con reglas, aportes trazables, retiros por mayoría, salidas y proyección de metas | [grupos.md](docs/grupos.md) |

**La especificación del equipo manda.** Las 45 rutas de las secciones B, C, D y 6 están implementadas tal cual se pidieron; la relación ruta por ruta está en [trazabilidad.md](docs/trazabilidad.md).

Más guías:
- **[conexion.md](docs/conexion.md): cómo se conecta otro servicio** (cliente TypeScript, tiempo real, aprobar operaciones, conectar Belo).
- [arquitectura.md](docs/arquitectura.md): diagrama, principios, módulos, persistencia y seguridad.
- [errores.md](docs/errores.md): catálogo de errores.
- [ia.md](docs/ia.md): qué hace la IA, cómo se configura y qué datos salen.
- [demo.md](docs/demo.md): guion de la demo.
- [openapi.json](docs/openapi.json): esquema para generar tipos.

## Correrla en 1 minuto

```bash
cd api
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                      # modo simulado, con datos de demo
.venv/bin/uvicorn app.main:app --port 8760 --reload
```

En Windows la ruta es `.venv\Scripts\` en vez de `.venv/bin/`.

- **Documentación interactiva:** <http://localhost:8760/docs> (Swagger) y <http://localhost:8760/redoc>.
- **Tipos para TypeScript:** `npx openapi-typescript docs/openapi.json -o api.d.ts`.
- **Pruebas:** `.venv/bin/python -m pytest -q` (49 pruebas, todas en modo simulado y sin IA).

## Modos

| | `simulado` | `real` |
|---|---|---|
| Belo | Mismas 18 herramientas, mismos nombres y misma forma de respuesta, sin dinero | MCP de Belo con la cuenta de la persona: **dinero real**, sin sandbox |
| Datos | La persona de demo (Valentina) se siembra sola | Vacíos: los carga la persona |
| Firma en Belo | `/simulado/aprobar/{id}` o `POST /simulado/transacciones/{id}/aprobar` | Notificación en la app de Belo o enlace con código por correo |
| Cobros | `POST /simulado/deposito` | Los detecta el vigía en los movimientos |

Para conectar una cuenta real: `PULSO_MODO=real`, `GET /auth/conectar` y login en Belo. Hace falta una cuenta verificada y habilitada para el MCP; los detalles están en [operaciones-y-pacto.md](docs/operaciones-y-pacto.md).

## Convenciones

- **Montos como texto**, con punto decimal: `"1250.50"`. Nunca como número. Las respuestas también los devuelven como texto.
- **Fechas** `AAAA-MM-DD`; instantes ISO 8601 en UTC (`2026-11-28T21:14:21Z`).
- **Monedas** como las nombra Belo: `USDT`, `USDC`, `COLt`, `ARGt`, `BRAt`, `MEXt`… No existe «USD».
- **Errores** como `{error, mensaje}`, con el `mensaje` en español y listo para mostrar ([errores.md](docs/errores.md)).
- **Autenticación:** con `PULSO_CLAVE_API` definida, todas las rutas salvo `/salud` piden `X-Pulso-Clave`. `/eventos` y `/auth/conectar` también aceptan `?clave=`, porque se abren desde el navegador.

## Mapa de rutas

| Módulo | Rutas |
|---|---|
| Estado y conexión | `GET /salud` · `GET /auth/estado` · `GET /auth/conectar` · `POST /auth/completar` · `GET /auth/pegar` · `POST /auth/desconectar` |
| Cuenta (Belo, lectura) | `GET /cuenta/saldos` · `/cuenta/movimientos[/{id}]` · `/cuenta/contactos` · `/cuenta/redes/{moneda}` |
| Pacto y operaciones | `GET/PUT /pacto` · `POST/GET /operaciones` · `GET /operaciones/{id}` · `POST /operaciones/{id}/aprobar` · `/rechazar` |
| **B. Agente** | `GET /agente/estado` · `POST /agente/activar` · `/pausar` · `/conversar` · `/evaluar` · `/simular` · `GET /agente/decisiones[/{id}]` · `GET/PUT /agente/permisos` · `GET /agente/recomendaciones` (+ `/{id}/aceptar`, `/{id}/descartar`) · `GET /agente/auditoria` |
| **C. Gemelo** | `GET/PUT /perfil` · `GET /economia/resumen` · `/proyeccion` · `/disponibilidad` · `GET/POST /economia/obligaciones` · `/ingresos-esperados` · `/metas` · `/eventos` (+ `PUT/DELETE` por id) · `POST /economia/escenarios` · `/optimizar` |
| **D. Captura y consumo** | `POST /captura/factura` · `/texto` · `/correo` · `/calendario` · `GET /consumo/productos` · `/cesta` · `/precios` · `/inflacion` · `/facturas` |
| **6. Grupos** | `POST/GET /grupos` · `GET/PUT /grupos/{id}` · `POST …/invitar` · `/aceptar` · `GET …/miembros` · `POST …/metas` · `GET/POST …/aportes` · `PUT …/reglas` · `POST …/optimizar` · `GET …/proyeccion` · `POST …/retiros` (+ `/{rid}/votar`) · `POST …/salir` |
| Eventos en vivo | `GET /eventos/recientes` (consulta con espera, funciona detrás de cualquier proxy) · `GET /eventos` (SSE) · `POST /vigia/ahora` |
| Exploración del MCP | `GET /belo/herramientas` · `POST /belo/consultar/{herramienta}` (solo lectura) |
| Solo simulado | `POST /simulado/deposito` · `/sembrar` · `/transacciones/{id}/{aprobar\|rechazar}` · `GET /simulado/aprobar/{id}` |

## Eventos en vivo

**Detrás de un túnel rápido de Cloudflare, usa la consulta con espera.** Esos túneles no dejan pasar SSE:

```js
let cursor = 0;
for (;;) {
  const r = await fetch(`${API}/eventos/recientes?desde=${cursor}&espera=25`, { headers: { "X-Pulso-Clave": CLAVE } }).then((x) => x.json());
  r.eventos.forEach(procesar);   // responde apenas hay algo, o a los 25 s con []
  cursor = r.cursor;
}
```

Con acceso directo (local o con un túnel con nombre), también hay SSE:

```js
const ev = new EventSource(`${API}/eventos?clave=${CLAVE}`);
ev.addEventListener("operacion", (e) => { const { datos } = JSON.parse(e.data); /* cambió una operación */ });
ev.addEventListener("movimiento", (e) => { /* entró o salió plata en Belo */ });
```

Cada evento llega como `{tipo, momento, datos}`. Los tipos son:

| Grupo | Tipos |
|---|---|
| Operaciones y Belo | `operacion`, `movimiento`, `saldos`, `conexion` |
| Agente | `decision`, `evaluacion`, `agente`, `auditoria` |
| Datos de la persona | `pacto`, `evento_economico`, `grupo` |

## Estructura

```
api/
├── app/
│   ├── main.py          arranque, rutas base y errores
│   ├── agente.py        B · agente económico (reglas R1–R7, autonomía, decisiones)
│   ├── economia.py      C · gemelo digital económico
│   ├── captura.py       D · captura inteligente e inflación personal
│   ├── grupos.py        6 · ahorro grupal
│   ├── operaciones.py   ciclo de vida de una operación
│   ├── pacto.py         reglas deterministas
│   ├── oauth.py         login con Belo
│   ├── belo.py          cliente MCP real y normalizadores
│   ├── simulado.py      Belo simulado
│   ├── ia.py            proveedores de IA (ninguna, api, cli)
│   ├── tasas.py         tasas de cambio con su fuente
│   ├── almacen.py       documentos JSON sobre SQLite
│   ├── eventos.py       SSE y vigía de movimientos
│   ├── estado.py        piezas compartidas y auditoría
│   ├── demo.py          persona de demostración
│   ├── formato.py       montos y fechas
│   └── config.py        ajustes (variables PULSO_*)
├── docs/                guías y openapi.json
├── tests/               49 pruebas
├── .env.example
└── requirements.txt
```

## Límites conocidos

- **Una sola cuenta Belo por instancia.** En los grupos, los demás integrantes se identifican por su belotag (ver el modelo de custodia en [grupos.md](docs/grupos.md)).
- **Lo que el MCP de Belo no permite**, como alcancías, pagos programados o webhooks, se resuelve dentro de Pulso y se dice explícitamente.
- **Modo real sin probar en vivo.** Ya se verificó contra Belo el login (registro del cliente y página de autorización) y el manejo de un token inválido. Faltan dos supuestos por confirmar con la primera cotización real: cómo vienen `baseAmount` y `quoteAmount` en un `SELL`, y el nombre del campo del enlace de aprobación.
