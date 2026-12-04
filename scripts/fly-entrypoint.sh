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

exec uvicorn adcs.api.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8080}" \
  --proxy-headers \
  --forwarded-allow-ips='*'
