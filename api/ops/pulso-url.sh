#!/usr/bin/env bash
# Lee la URL pública del túnel de una instancia, la escribe en su .env y reinicia la API si cambió.
# Uso: pulso-url.sh simulado|real   (lo llama el servicio del túnel al arrancar)
set -euo pipefail
modo="$1"
api_dir="$(cd "$(dirname "$0")/.." && pwd)"
env_file="$api_dir/.env.$modo"
url=""
for _ in $(seq 1 60); do
  url=$(journalctl -u "pulso-tunel-$modo" --since "-10 min" --no-pager 2>/dev/null | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1 || true)
  [ -n "$url" ] && break
  sleep 2
done
[ -z "$url" ] && { echo "sin URL del túnel $modo" >&2; exit 1; }
actual=$(grep -E '^PULSO_URL_PUBLICA=' "$env_file" | cut -d= -f2- || true)
if [ "$actual" != "$url" ]; then
  sed -i "s|^PULSO_URL_PUBLICA=.*|PULSO_URL_PUBLICA=$url|; s|^PULSO_URL_UI=.*|PULSO_URL_UI=$url/salud|" "$env_file"
  systemctl restart "pulso-api-$modo"
fi
mkdir -p "$api_dir/var"
printf '{"%s": "%s", "actualizada": "%s"}\n' "$modo" "$url" "$(date -u +%FT%TZ)" > "$api_dir/var/url-$modo.json"
# Copia la URL vigente a Drive (si rclone está configurado) para que el equipo siempre la encuentre.
if command -v rclone >/dev/null; then
  printf 'Pulso API (%s)\nURL vigente: %s\nActualizada: %s\n' "$modo" "$url" "$(date -u +%FT%TZ)" > "/tmp/pulso-url-$modo.txt"
  rclone copyto "/tmp/pulso-url-$modo.txt" "gdrive:Hackaton30x/Pulso API - URL vigente ($modo).txt" >/dev/null 2>&1 || true
fi
echo "$modo → $url"
