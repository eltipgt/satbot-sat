#!/usr/bin/env bash
# Instala satBOT en esta carpeta: entorno de Python, configuración, modelos y datos.
#   bash deploy/instalar.sh [--prefijo /satbot] [--sin-datos] [--sin-voz] [--pdf]
# No usa sudo ni toca nginx o systemd: deja en deploy/generado/ los archivos llenos y dice cómo instalarlos.
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
PREFIJO="/satbot"; DATOS=1; VOZ=""; PDF=""
while [ $# -gt 0 ]; do
  case "$1" in
    --prefijo) PREFIJO="${2%/}"; shift 2;;
    --sin-datos) DATOS=0; shift;;
    --sin-voz) VOZ="--sin-voz"; shift;;
    --pdf) PDF="--pdf"; shift;;
    *) echo "opción desconocida: $1" >&2; exit 2;;
  esac
done
PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 12), "hace falta Python 3.12 o más nuevo"'

echo "· entorno de Python en .venv"
[ -d .venv ] || "$PYTHON" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "· configuración"
[ -f .env ] || { cp .env.ejemplo .env; chmod 600 .env; echo "  .env creado a partir de .env.ejemplo"; }
set -a; . ./.env; set +a
[ -n "${HF_HOME:-}" ] || unset HF_HOME

echo "· modelos locales"
.venv/bin/python herramientas/bajar_modelos.py $VOZ

if [ "$DATOS" = 1 ]; then
  echo "· datos públicos de la SAT"
  bash herramientas/rehacer_datos.sh $PDF
fi

echo "· archivos de servicio en deploy/generado/"
mkdir -p deploy/generado
sed -e "s#{{RAIZ}}#$RAIZ#g" -e "s#{{USUARIO}}#$(id -un)#g" deploy/satbot.service.ejemplo > deploy/generado/satbot.service
sed -e "s#{{PREFIJO}}#$PREFIJO#g" -e "s#{{PUERTO}}#${SATBOT_PUERTO:-8840}#g" deploy/nginx-satbot.conf.ejemplo > deploy/generado/nginx-satbot.conf

cat <<FIN

Instalado. Para probar:   bash deploy/iniciar.sh     → http://${SATBOT_HOST:-127.0.0.1}:${SATBOT_PUERTO:-8840}/
Como servicio (con sudo): sudo cp deploy/generado/satbot.service /etc/systemd/system/ && sudo systemctl enable --now satbot
Detrás de nginx:          incluir deploy/generado/nginx-satbot.conf dentro del bloque server del sitio, probar con
                          sudo nginx -t y recargar con sudo systemctl reload nginx  → https://<sitio>${PREFIJO}/
FIN
