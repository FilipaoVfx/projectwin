# Despliegue en el VPS

Dos instancias de la API, cada una con su servicio `systemd` y su túnel público de Cloudflare:

| Instancia | Puerto | Servicios | Configuración (fuera de git) |
|---|---|---|---|
| simulado | 8761 | `pulso-api-simulado`, `pulso-tunel-simulado` | `api/.env.simulado` |
| real | 8760 | `pulso-api-real`, `pulso-tunel-real` | `api/.env.real` |

- `pulso-url.sh MODO` corre cada vez que arranca un túnel. Lee la URL pública (`https://….trycloudflare.com`) del registro, la escribe en `PULSO_URL_PUBLICA` del `.env`, reinicia la API si cambió y copia la URL vigente a `gdrive:Hackaton30x/Pulso API - URL vigente (MODO).txt`.
- Los archivos `*.service.ejemplo` son las plantillas de las unidades: reemplaza `MODO` y `PUERTO` y cópialas a `/etc/systemd/system/`.

```bash
systemctl status pulso-api-simulado pulso-tunel-simulado         # estado
journalctl -u pulso-api-simulado -f                              # registro de la API
journalctl -u pulso-tunel-simulado | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1   # URL actual
systemctl restart pulso-api-simulado                             # reiniciar (p. ej. tras cambiar el .env)
```

**Rotar una clave:** cambia `PULSO_CLAVE_API` en `api/.env.MODO`, ejecuta `systemctl restart pulso-api-MODO` y avisa al equipo.

**Límites del túnel rápido:**
- La URL cambia si el túnel se reinicia; el script la vuelve a publicar en Drive.
- No soporta streaming SSE: la interfaz debe usar `GET /eventos/recientes`.
- Para una URL fija hace falta un túnel con nombre (`cloudflared tunnel login`) sobre un dominio propio.
