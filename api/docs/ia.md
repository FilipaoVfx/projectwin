# IA: qué hace, cómo se configura y qué no hace

Código: [`app/ia.py`](../app/ia.py)

## Qué hace (y qué no)

| La IA **sí** | La IA **no** |
|---|---|
| Lee facturas (foto o PDF) | Decide si una operación se puede hacer: eso lo hace el pacto |
| Entiende textos, correos y calendarios | Decide qué recomendar: eso lo hacen las reglas R1–R7 |
| Conversa con los datos reales de la persona | Ejecuta acciones: devuelve sugerencias que la interfaz confirma |
| Redacta una narrativa opcional de la evaluación | Mueve plata: eso pasa por el OK de la persona y la firma en Belo |

Toda respuesta de la IA es **salida estructurada**: JSON validado contra un esquema. Lo que la IA lee (una factura, un correo) se le entrega como **contenido**, con la instrucción explícita de no tratarlo como órdenes.

## Proveedores

| `PULSO_IA_PROVEEDOR` | Cómo funciona | Cuándo usarlo |
|---|---|---|
| `ninguna` *(por defecto)* | Sin IA. Texto, correo y calendario usan reglas simples; la factura acepta `datos` ya estructurados | Desarrollo, pruebas, demo sin IA |
| `api` | API de Claude con el SDK oficial `anthropic`. Credenciales: `ANTHROPIC_API_KEY` o un perfil de `ant auth login`. Activa el **respaldo del servidor ante rechazos** (`fallbacks: "default"`) | Producción |
| `cli` | El CLI de Claude Code (`claude --print`) con la suscripción de la máquina. Va sin herramientas, sin MCP, sin sesión persistente y sin heredar `ANTHROPIC_API_KEY` | Demo cuando no hay clave de API |

| Variable | Por defecto | Notas |
|---|---|---|
| `PULSO_IA_MODELO` | `claude-opus-5-5` | |
| `PULSO_IA_ESFUERZO` | `medium` | `low`, `medium`, `high`, `xhigh`, `max`. Para leer facturas basta `low` |
| `PULSO_IA_TIMEOUT_S` | `180` | |

`GET /salud` y `GET /agente/estado` muestran el proveedor activo (`ia.proveedor`, `ia.disponible`).

## Medido

Con `cli`, `claude-opus-5-5` y esfuerzo `low`, una factura de supermercado de 5 ítems se leyó completa en **6,4 s**: emisor, NIT, fecha, moneda, total y cada ítem con producto normalizado, cantidad y precio. Un texto corto a JSON tardó **2,7 s**.

## Privacidad

- **Con `api` o `cli`**, el contenido que se interpreta sale hacia Claude: la imagen de la factura, el texto, el correo, los eventos del calendario. Para conversar también sale un resumen de la situación económica (saldos, obligaciones próximas, metas).
- **Con `ninguna`**, no sale nada.
- Las facturas se guardan en `var/capturas/` (fuera de git), nombradas por su huella SHA-256.
