# Catálogo de errores

Todos los errores llegan con la misma forma:

```json
{"error": "insufficient_funds", "mensaje": "No te alcanza el saldo para esta operación."}
```

- `error` es estable y sirve para que la interfaz decida qué hacer.
- `mensaje` está en español y listo para mostrarse a la persona.
- Algunos traen campos extra: `conectar`, `detalle_belo`, `pista`.

| HTTP | `error` | Cuándo | Qué hacer en la interfaz |
|---|---|---|---|
| 400 | `modo_simulado` | `/auth/conectar` en modo simulado | Nada: no hace falta conectar |
| 401 | `clave_invalida` | Falta o sobra la `X-Pulso-Clave` | Revisar la configuración de la interfaz |
| 401 | `no_conectado` | No hay cuenta Belo, o el token dejó de servir | Enviar a la persona a `conectar` (`/auth/conectar`) |
| 403 | `no_permitida` | `/belo/consultar` con una herramienta que no es de lectura | Usar `/operaciones` |
| 403 | `sin_permiso` | Votar un retiro sin ser administrador (cuando la regla es `administrador`) | Ocultar el botón |
| 404 | `no_encontrado` | No existe la operación, obligación, meta, grupo, integrante… | Refrescar la lista |
| 404 | `invitacion_invalida` | El token de invitación no existe o ya se usó | Pedir una invitación nueva |
| 409 | `login_vencido` | `/auth/completar` con un login que ya se usó, venció (30 min) o es de antes de un reinicio | Pedir un enlace nuevo en `/auth/conectar` |
| 422 | `url_invalida` | `/auth/completar` con una dirección sin `code` y `state` | Copiar la dirección completa de la barra |
| 400 | `belo_rechazo` | La persona canceló o Belo rechazó el login | Volver a intentar |
| 502 | `canje_fallido` | Belo no entregó el token | Volver a intentar el login |
| 404 | `solo_simulado` | Una ruta `/simulado/*` en modo real | Nada |
| 409 | `conflicto` | Aprobar o rechazar una operación o recomendación que no está en el estado correcto; aportar como integrante inactivo | Refrescar y mostrar el estado actual |
| 409 | `salida_no_permitida` | Las reglas del grupo no permiten salir | Mostrar la regla |
| 413 | `archivo_grande` | Factura de más de 10 MB | Pedir una foto más liviana |
| 415 | `tipo_no_soportado` | La factura no es png, jpeg, webp, gif ni PDF | Pedir otro formato |
| 422 | `insufficient_funds` | Belo: no alcanza el saldo para cotizar o confirmar | Mostrar el mensaje |
| 422 | `unsupported_currency` | Belo no opera esa moneda o ese par | Elegir otro par |
| 422 | `quote_expired` | La cotización venció | Volver a cotizar |
| 422 | `supera_reglas` | El retiro pasa el máximo de las reglas del grupo | Mostrar el máximo que trae el mensaje |
| 422 | `falta_archivo` | `/captura/factura` sin archivo ni `datos` | Pedir la foto |
| 422 | *(validación)* | El cuerpo no cumple el esquema (por ejemplo, monto con coma) | Ver `/docs`; los montos usan punto: `"12.50"` |
| 422 | *otro código de Belo* | Cualquier otro rechazo de Belo; trae `detalle_belo` y `pista` | Mostrar «Belo no pudo hacer esta operación.» |
| 502 | `ia_fallo` | La IA no respondió, se pasó de tiempo o devolvió algo inválido | Reintentar o cargar los datos a mano |
| 503 | `ia_no_configurada` | Una función que necesita IA, con `PULSO_IA_PROVEEDOR=ninguna` | Ofrecer la carga manual |

Los errores de validación de FastAPI (422 con `detail`) conservan su formato estándar: una lista de campos con su problema.
