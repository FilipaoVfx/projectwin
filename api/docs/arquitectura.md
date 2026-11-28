# Arquitectura

## En una frase

La interfaz habla con esta API; la API habla con el MCP de Belo. Ningún movimiento de plata ocurre sin pasar por el **pacto** (reglas deterministas), el **OK de la persona** y, en modo real, la **firma en Belo**.

```mermaid
flowchart LR
    UI["Interfaz<br/>(réplica de la app)"] -- "REST + X-Pulso-Clave" --> API
    UI -- "SSE /eventos" --> API
    subgraph API["API intermedia (FastAPI)"]
        direction TB
        AG["Agente económico<br/>/agente"] --> GE["Gemelo digital<br/>/economia"]
        CA["Captura e inflación<br/>/captura · /consumo"] --> GE
        GR["Ahorro grupal<br/>/grupos"] --> FL
        AG --> FL["Flujo de operaciones<br/>/operaciones"]
        FL --> PA{{"Pacto<br/>reglas deterministas"}}
        GE --> BE["Cliente Belo<br/>real o simulado"]
        FL --> BE
        IA["Capa de IA<br/>interpreta y conversa"] -.-> AG
        IA -.-> CA
        DB[("SQLite en var/<br/>documentos, operaciones,<br/>pacto, tokens")]
    end
    BE -- "MCP sobre HTTP + OAuth" --> BELO["MCP de Belo<br/>b2b.belo.app/mcp"]
    BELO -- "notificación o enlace<br/>con código" --> P(("Persona"))
```

## Principios de diseño

1. **La IA interpreta y explica; las reglas deciden.** La IA lee facturas, entiende textos, correos y calendarios, y conversa. Lo que decide si algo se puede hacer es código determinista: el pacto y las reglas R1–R7 del agente. Ante los mismos datos, el agente decide siempre lo mismo.
2. **Nada mueve plata sin dos firmas.** Toda operación pasa por `esperando_tu_ok`: el OK en Pulso lo da la persona, o el agente si está en nivel `autonomo` y dentro de su tope. En modo real, Belo pide además la firma de la persona en su app o con un enlace y un código.
3. **Una regla no lee texto libre.** El pacto evalúa montos, monedas, destinos y tipos de operación. Una instrucción maliciosa escondida en una factura o un correo puede confundir a la IA, pero no puede cambiar lo que el pacto permite.
4. **Cada decisión es explicable y queda auditada.** Las decisiones guardan sus razones, los datos que usaron, las reglas que aplicaron y las alternativas. La auditoría registra quién hizo qué: persona, agente, sistema o Belo.
5. **Montos como texto y con `Decimal`.** Ningún monto pasa por `float`. La API devuelve texto con decimales fijos.
6. **Honestidad con los límites de Belo.** Lo que el MCP no permite (mover plata a alcancías, cuentas compartidas, pagos programados, webhooks) se resuelve dentro de Pulso: ahorro apartado, custodio del grupo, calendario propio y un vigía que consulta cada cierto tiempo. Nada de eso se presenta como si fuera una función de Belo.

## Módulos

| Archivo | Responsabilidad |
|---|---|
| `app/main.py` | Arranque, rutas base (conexión, cuenta, pacto, operaciones, eventos, exploración, simulado) y manejo de errores |
| `app/estado.py` | Piezas compartidas (`e`), `hoy()` en la zona horaria configurada y `auditar()` |
| `app/oauth.py` | Login con Belo: descubrimiento, registro dinámico, PKCE, canje y renovación del token |
| `app/belo.py` | Cliente MCP real, errores de Belo y normalizadores (saldos, movimientos) |
| `app/simulado.py` | Belo simulado con las mismas 18 herramientas y la misma forma de respuesta |
| `app/operaciones.py` | Ciclo de vida de una operación, recotización y vigilancia del estado en Belo |
| `app/pacto.py` | Reglas deterministas |
| `app/economia.py` | Gemelo digital: perfil, obligaciones, ingresos, metas, proyección, escenarios, disponibilidad y optimización |
| `app/agente.py` | Reglas R1–R7, autonomía, recomendaciones, decisiones, simulación, conversación y auditoría |
| `app/captura.py` | Captura (factura, texto, correo, calendario), cesta e inflación personal |
| `app/grupos.py` | Ahorro grupal: custodia, aportes, verificación, retiros, votos, salidas, optimización y proyección |
| `app/ia.py` | Proveedores de IA (`ninguna`, `api`, `cli`) con salida estructurada |
| `app/tasas.py` | Tasas de cambio con su fuente (`simulado`, `belo`, `referencia`) |
| `app/almacen.py` | Almacén de documentos JSON sobre SQLite |
| `app/eventos.py` | Bus de eventos (SSE) y vigía de movimientos |
| `app/demo.py` | Datos de la persona de demostración |

## Persistencia

Todo vive en `PULSO_DIR_DATOS` (por defecto `api/var/`), **fuera de git**:

| Archivo | Contenido |
|---|---|
| `documentos.db` | Perfil, obligaciones, ingresos, metas, eventos, facturas, precios, grupos, recomendaciones, decisiones, conversaciones y auditoría |
| `pulso.db` | Operaciones con su cotización, reglas, historial y estado en Belo |
| `pacto.json` | Reglas vigentes |
| `oauth_cliente.json`, `oauth_tokens.json` | Registro OAuth y token de Belo (permisos `600`) |
| `capturas/` | Archivos de facturas, nombrados por su huella SHA-256 |

## Seguridad

- **Credenciales de Belo:** la persona inicia sesión en la página de Belo, nunca en Pulso. El token se guarda con permisos `600` y nunca sale de la API.
- **Clave de la API:** con `PULSO_CLAVE_API` definida, toda ruta salvo `/salud` exige `X-Pulso-Clave` (o `?clave=` en las que se abren desde el navegador).
- **Herramientas de Belo:** `/belo/consultar` solo deja pasar herramientas de lectura; confirmar un movimiento únicamente se hace en `/operaciones/{id}/aprobar`.
- **IA:** recibe el contenido como datos, con la instrucción explícita de no obedecer órdenes que vengan dentro de él. Aunque una inyección engañara a la IA, la operación pasaría igual por el pacto y por las dos firmas.
- **Repositorio público:** `var/`, `.env` y `.env.*` (salvo `.env.example`) están en `.gitignore`.

## Tiempo real

Hay dos formas de recibir eventos: `GET /eventos/recientes`, una consulta con espera que funciona detrás de cualquier proxy (incluidos los túneles rápidos de Cloudflare), y `GET /eventos` (SSE). Las dos se alimentan del mismo bus, que guarda los últimos 500 eventos con un `id` creciente.

El MCP de Belo no tiene webhooks. El **vigía** (`app/eventos.py`) consulta movimientos y saldos cada `PULSO_INTERVALO_SONDEO_S` segundos y emite `movimiento` y `saldos` por SSE. Además se emiten, sin esperar al vigía: `operacion`, `decision`, `evaluacion`, `agente`, `pacto`, `evento_economico`, `grupo`, `auditoria` y `conexion`.
