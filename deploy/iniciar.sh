#!/usr/bin/env bash
# Levanta satBOT con la configuración de .env (o de .env.ejemplo si no hay .env).
#   bash deploy/iniciar.sh
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
CONF=".env"; [ -f "$CONF" ] || CONF=".env.ejemplo"
set -a; . "./$CONF"; set +a
[ -n "${HF_HOME:-}" ] || unset HF_HOME
[ -n "${SATBOT_CLAVE_DUDAS:-}" ] || unset SATBOT_CLAVE_DUDAS
case "${SATBOT_REGISTROS:-datos}" in /*) ;; *) export SATBOT_REGISTROS="$RAIZ/${SATBOT_REGISTROS:-datos}";; esac
case "${SATBOT_BANCO:-}" in ""|/*) ;; *) export SATBOT_BANCO="$RAIZ/$SATBOT_BANCO";; esac
export HF_HUB_OFFLINE=1
exec "$RAIZ/.venv/bin/uvicorn" servidor:app --app-dir "$RAIZ/app" \
     --host "${SATBOT_HOST:-127.0.0.1}" --port "${SATBOT_PUERTO:-8840}"
