#!/bin/sh
set -eu

mkdir -p /var/lib/adcs/protected /var/lib/adcs/decoys

if [ -d /app/demo-files ]; then
  for f in /app/demo-files/*; do
    if [ -f "$f" ]; then
      base=$(basename "$f")
      if [ ! -f "/var/lib/adcs/protected/$base" ]; then
        cp "$f" "/var/lib/adcs/protected/$base"
      fi
    fi
  done
fi

if [ "$(id -u)" = "0" ]; then
  chown -R 10001:10001 /var/lib/adcs
  exec python -c "import os, sys; os.setgid(10001); os.setuid(10001); os.execvp(sys.argv[1], sys.argv[1:])" \
    uvicorn adcs.api.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8080}" \
    --proxy-headers \
    --forwarded-allow-ips='*'
fi

exec uvicorn adcs.api.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8080}" \
  --proxy-headers \
  --forwarded-allow-ips='*'
