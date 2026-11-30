#!/usr/bin/env bash
# Rehace todos los datos del prototipo desde el portal público de la SAT. Solo baja información pública.
#   bash herramientas/rehacer_datos.sh            # corpus, base pública y vectores (sin PDF)
#   bash herramientas/rehacer_datos.sh --pdf      # además baja y convierte los ~1,250 PDF enlazados (≈2.2 GB, horas)
# Necesita el entorno (.venv) y los modelos (herramientas/bajar_modelos.py). Para los PDF, pdftotext (poppler-utils).
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ"
PY="$RAIZ/.venv/bin/python"
[ -f .env ] && { set -a; . ./.env; set +a; }
[ -n "${HF_HOME:-}" ] || unset HF_HOME
echo "1/5 corpus de páginas → corpus/crudo/";            "$PY" herramientas/bajar_corpus.py
echo "2/5 fragmentos → corpus/fragmentos.jsonl";        "$PY" herramientas/construir_corpus.py
echo "3/5 todo lo público → datos/publico/crudo/";      "$PY" herramientas/bajar_publico.py
echo "4/5 base → datos/sat_publico.sqlite";             "$PY" herramientas/base_publica.py
if [ "${1:-}" = "--pdf" ]; then
  echo "    PDF enlazados → datos/publico/pdf*";        "$PY" herramientas/bajar_pdfs.py
  echo "    base con PDF";                              "$PY" herramientas/base_publica.py
fi
echo "5/5 vectores del buscador → datos/vectores_*";    HF_HUB_OFFLINE=1 "$PY" herramientas/calcular_vectores.py
echo "Listo."
