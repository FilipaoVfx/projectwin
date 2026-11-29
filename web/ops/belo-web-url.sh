#!/usr/bin/env bash
# Lee la URL pública del túnel de la interfaz y la deja en var/ y en Drive, con el enlace de acceso listo.
# Uso: belo-web-url.sh simulado|real   (lo llama el servicio del túnel al arrancar)
set -euo pipefail
modo="$1"
web_dir="$(cd "$(dirname "$0")/.." && pwd)"
url=""
for _ in $(seq 1 60); do
  url=$(journalctl -u "belo-web-tunel-$modo" --since "-10 min" --no-pager 2>/dev/null | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -1 || true)
  [ -n "$url" ] && break
  sleep 2
done
[ -z "$url" ] && { echo "sin URL del túnel $modo" >&2; exit 1; }
acceso=$(grep -E '^BELO_ACCESO=' "$web_dir/.env.$modo" | cut -d= -f2-)
mkdir -p "$web_dir/var"
umask 077
printf '{"%s": "%s", "actualizada": "%s"}\n' "$modo" "$url" "$(date -u +%FT%TZ)" > "$web_dir/var/url-$modo.json"
if command -v rclone >/dev/null; then
  printf 'Belo Life (%s)\nEnlace para entrar (ya lleva la clave): %s/?acceso=%s\nSitio: %s\nClave de acceso: %s\nActualizada: %s\n' \
    "$modo" "$url" "$acceso" "$url" "$acceso" "$(date -u +%FT%TZ)" > "/tmp/belo-web-url-$modo.txt"
  rclone copyto "/tmp/belo-web-url-$modo.txt" "gdrive:Hackaton30x/Belo Life - enlace vigente ($modo).txt" >/dev/null 2>&1 || true
  rm -f "/tmp/belo-web-url-$modo.txt"
fi
echo "$modo → $url"
