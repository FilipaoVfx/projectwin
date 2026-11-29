# Operaciones, pacto y conexión con Belo

Esta es la base sobre la que se apoyan el agente y los grupos. Es la única vía por la que se mueve plata.

Código: [`app/operaciones.py`](../app/operaciones.py), [`app/pacto.py`](../app/pacto.py), [`app/oauth.py`](../app/oauth.py), [`app/belo.py`](../app/belo.py)

## Ciclo de vida de una operación

```
propuesta ─▶ bloqueada                      el pacto la frena (reglas[].ok = false)
   │
   ▼
esperando_tu_ok ─▶ rechazada                la persona dice que no
   │  POST /operaciones/{id}/aprobar        (o el agente, en nivel «autonomo» y dentro de su tope)
   ▼
esperando_belo ─▶ vencida | rechazada_en_belo
   │  la persona firma en Belo: notificación en la app o enlace + código por correo (15 min)
   ▼
en_proceso ─▶ completada | fallida
```

**Proponer** (`POST /operaciones`). Los montos van como texto:

```jsonc
// Conversión: vender 5 USDC por pesos colombianos
{"tipo": "conversion", "par": "USDC/COLt", "lado": "SELL", "moneda_monto": "USDC", "monto": "5", "motivo": "Pagar el arriendo"}

// Transferencia por belotag (gratis e inmediata entre cuentas Belo)
{"tipo": "transferencia", "destino": "ana.demo", "tipo_destino": "BELOTAG", "moneda": "USDT", "monto": "1", "motivo": "Mitad del hosting"}
```

| Campo opcional | Para qué |
|---|---|
| `agente` | Quién la propone (`ruteador`, `ahorrador`, `guardian`…). Vacío significa la persona. Si el agente está en pausa, las operaciones con `agente` quedan bloqueadas |
| `referencia` | `{tipo: obligacion\|aporte\|retiro\|recomendacion, id, fecha}`. Al completarse, la API actualiza lo referido: marca la obligación pagada, completa el aporte, etc. |

**Al aprobar:** las cotizaciones de Belo duran unos 30 segundos. Si venció, la API recotiza; si el monto cambió más de `PULSO_MAX_DESVIO_PRECIO` (2 %), la operación sigue en `esperando_tu_ok` con la cotización nueva y hay que aprobarla otra vez.

**En `esperando_belo`:** si `belo.enlace_aprobacion` tiene valor, hay que mostrarlo como botón. Si la cuenta es la misma que conectó, la notificación llega a la app de Belo. Una tarea en segundo plano consulta el estado cada pocos segundos y emite el evento `operacion` en cada cambio.

## El pacto

`GET/PUT /pacto` (o `PUT /agente/permisos` para cambiar solo algunos campos).

| Regla | Qué revisa |
|---|---|
| `agente_activo` | Solo en operaciones con `agente`: bloquea si el agente está en pausa |
| `tipo_permitido` | `tipos_permitidos` (`conversion`, `transferencia`) |
| `moneda_protegida` | Ninguna salida puede usar una moneda de `monedas_protegidas` |
| `tope_por_operacion` | Lo que sale, por moneda, no puede superar `topes_por_operacion` |
| `destino_permitido` | Si `destinos_permitidos` no está vacío, solo se puede enviar a esos destinos |

El pacto **no lee texto libre**: ni el motivo, ni la factura, ni el mensaje. Solo montos, monedas, destinos y tipos. Por eso una instrucción maliciosa escondida en un texto no cambia lo que se permite.

## Conexión con Belo

| Ruta | Para qué |
|---|---|
| `GET /auth/conectar?volver=<url>&formato=redirigir\|json` | Abre el login de Belo. El enlace vale 30 minutos |
| `GET /conectar` | Enlace corto y sin clave que redirige al login de Belo (para compartir a mano) |
| `GET /auth/callback` | Belo vuelve aquí cuando la API está en `localhost` |
| `POST /auth/completar` · `GET /auth/pegar` | Completar el login pegando la dirección de retorno (`…/auth/callback?code=…&state=…`) |
| `GET /auth/estado` | ¿Hay una cuenta conectada? Permisos y vencimiento del token |
| `POST /auth/desconectar` | Borra el token |

**Belo solo acepta como dirección de retorno `http://localhost` o dominios https que él autoriza.** Por eso, cuando la API está publicada en otro dominio (por ejemplo, un túnel), se configura `PULSO_OAUTH_REDIRECT=http://localhost:8760/auth/callback`. Después del login, el navegador termina en esa dirección, que no carga; se copia y se pega en `/auth/pegar` (o se envía a `POST /auth/completar`). Paso a paso en [conexion.md](conexion.md).

El login usa **OAuth 2.1 con registro dinámico y PKCE** contra `bifrost.belo.app`, que se descubre desde `https://b2b.belo.app/.well-known/oauth-protected-resource`. La API pide solo los permisos que usa (`PULSO_SCOPES`): `account:read transactions:read contacts:read transfers:read transfers:initiate swaps:execute offline_access`. Los declara también al registrarse: si el login pide permisos que el cliente no registró, o los que una cuenta personal no puede dar (tarjetas, alcancías, usuarios finales), Belo responde «La aplicación envió un pedido que no es válido». Si cambian los permisos, la API se registra de nuevo sola. La persona elige en Belo si concede **Consultar** u **Operar**.

## Lectura directa

| Ruta | Herramienta de Belo |
|---|---|
| `GET /cuenta/saldos` | `belo_get_balances` → `[{moneda, nombre, disponible, rendimiento_anual, ganado}]` |
| `GET /cuenta/movimientos` | `belo_list_transactions` (filtros `moneda`, `tipo`, `desde`, `hasta`, `pagina`, `limite`) |
| `GET /cuenta/movimientos/{id}` | `belo_get_transaction` |
| `GET /cuenta/contactos?buscar=` | `belo_list_contacts` |
| `GET /cuenta/redes/{moneda}` | `belo_get_transfer_networks` (mínimo y comisión por red) |
| `GET /belo/herramientas` | Lista de herramientas del MCP |
| `POST /belo/consultar/{herramienta}` | Cualquier herramienta **de solo lectura**, tal cual |

## Lo que el MCP de Belo permite (y lo que no)

| Sí | No |
|---|---|
| Saldos con rendimiento, movimientos, contactos | Mover plata a o desde alcancías |
| Cotizar y confirmar conversiones y transferencias (belotag, cripto, CVU/CBU/alias en Argentina) | Tarjetas, en cuentas personales |
| Pagos Pix | Operaciones programadas |
| | Webhooks (por eso hay un vigía que consulta cada cierto tiempo) |

- **Monedas:** `USDT`, `USDC`, `ARGt`, `COLt`, `BRAt`, `MEXt`, `CHLt`, `PERt`, `BOLt`, `BTC`, `ETH` y `SOL`. No existe «USD»: los dólares son `USDT` o `USDC`.
- **Sin saldo no se puede cotizar:** Belo valida el saldo antes de dar precio.
- **No hay entorno de pruebas:** en modo real, todo es dinero real.
