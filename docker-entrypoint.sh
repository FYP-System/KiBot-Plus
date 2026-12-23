#!/bin/sh
set -eu
umask 077
: "${KIBOT_DATA_DIR:=/var/lib/kibot}"
mkdir -p "$KIBOT_DATA_DIR"
if [ "$(id -u)" = 0 ]; then
  chown -R kibot:kibot "$KIBOT_DATA_DIR"
  chmod 700 "$KIBOT_DATA_DIR"
  exec gosu kibot gunicorn --workers 1 --threads 4 --timeout 180 --bind "0.0.0.0:${PORT:-8000}" app:app
fi
exec gunicorn --workers 1 --threads 4 --timeout 180 --bind "0.0.0.0:${PORT:-8000}" app:app
