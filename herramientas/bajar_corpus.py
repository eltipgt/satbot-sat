"""Baja el corpus de páginas del portal de la SAT (API de WordPress) a corpus/crudo/, con el formato que leen
herramientas/construir_corpus.py (corpus/fragmentos.jsonl) y app/ficha.py (requisitos, pasos y oficinas).

    .venv/bin/python herramientas/bajar_corpus.py

Qué baja: todas las páginas (pages_pN.json) y las entradas de cuatro categorías (posts_c<categoría>_pN.json):
5424 preguntas frecuentes, 4420 requisitos en agencias, 4421 requisitos en aduanas y 4408 requisitos en Agencia Virtual.
Una pausa de 1 s entre pedidos para no cargar el portal. Solo información pública.
"""
import json, os, time, urllib.error, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CRUDO = RAIZ / "corpus/crudo"
API = os.environ.get("SATBOT_API_PORTAL", "https://portal.sat.gob.gt/portal/wp-json/wp/v2")
UA = {"User-Agent": "Mozilla/5.0 (prototipo de consulta normativa)"}
CATEGORIAS = (5424, 4420, 4421, 4408)
CAMPOS_PAGINAS = "id,date,modified,link,title,content,parent"
CAMPOS_ENTRADAS = "id,date,modified,link,title,content,categories"


def pedir(url):
    """Devuelve (datos, total de páginas). Una página fuera de rango devuelve ([], 0)."""
    for intento in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r), int(r.headers.get("X-WP-TotalPages") or 1)
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return [], 0
            time.sleep(3 * (intento + 1))
        except Exception:
            time.sleep(3 * (intento + 1))
    raise RuntimeError(f"no se pudo bajar {url}")


def bajar(nombre, url_base):
    pag, total, n = 1, 1, 0
    while pag <= total:
        datos, total = pedir(f"{url_base}&page={pag}")
        if not datos:
            break
        json.dump(datos, open(CRUDO / f"{nombre}_p{pag}.json", "w", encoding="utf-8"), ensure_ascii=False)
        n += len(datos); pag += 1
        time.sleep(1)
    print(f"{nombre}: {n}", flush=True)
    return n


def main():
    CRUDO.mkdir(parents=True, exist_ok=True)
    total = bajar("pages", f"{API}/pages?per_page=100&_fields={CAMPOS_PAGINAS}")
    for cat in CATEGORIAS:
        total += bajar(f"posts_c{cat}", f"{API}/posts?per_page=100&categories={cat}&_fields={CAMPOS_ENTRADAS}")
    print(f"{total} documentos → {CRUDO}")


if __name__ == "__main__":
    main()
