#!/bin/sh
# Seed /app/configs from the image defaults on first run (never overwrite).
if [ -z "$(ls -A /app/configs 2>/dev/null)" ]; then
  echo "[entrypoint] seeding /app/configs from base_configs"
  cp -a /app/base_configs/. /app/configs/
fi
exec "$@"
