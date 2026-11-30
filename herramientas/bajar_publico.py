"""Baja todo lo público del portal de la SAT por su API (WordPress REST) a datos/publico/crudo/<fecha>/.

    .venv/bin/python herramientas/bajar_publico.py            # todo
    .venv/bin/python herramientas/bajar_publico.py --desde 2026-11-23T00:00:00   # solo lo modificado después (actualización nocturna)

Qué baja: páginas, entradas (todas las categorías, también noticias), categorías, etiquetas y la lista de PDF de la
biblioteca de medios (solo sus datos, no los archivos). Una pausa de 1 s entre pedidos para no cargar el portal.
"""
import json, sys, time, urllib.request, urllib.error
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = "https://portal.sat.gob.gt/portal/wp-json/wp/v2"
UA = {"User-Agent": "Mozilla/5.0 (prototipo de consulta normativa)"}
CAMPOS = {
    "pages": "id,date,modified,slug,link,title,content,excerpt,parent,menu_order",
    "posts": "id,date,modified,slug,link,title,content,excerpt,categories,tags",
    "categories": "id,name,slug,count,parent",
    "tags": "id,name,slug,count",
    "media": "id,date,modified,link,title,source_url,mime_type",
}


def pedir(url):
    for intento in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r), int(r.headers.get("X-WP-TotalPages") or 1)
        except urllib.error.HTTPError as e:
            if e.code == 400:      # página fuera de rango
                return [], 0
            time.sleep(3 * (intento + 1))
        except Exception:
            time.sleep(3 * (intento + 1))
    raise RuntimeError(f"no se pudo bajar {url}")


def bajar(tipo, extra="", desde=None):
    out, pag, total = [], 1, 1
    while pag <= total:
        url = f"{API}/{tipo}?per_page=100&page={pag}&_fields={CAMPOS[tipo]}{extra}"
        if desde and tipo in ("pages", "posts", "media"):
            url += f"&modified_after={desde}"
        datos, total = pedir(url)
        out += datos; pag += 1
        time.sleep(1)
    return out


def main():
    desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else None
    dest = RAIZ / "datos/publico/crudo" / date.today().isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    resumen = {}
    for tipo, extra in [("pages", ""), ("posts", ""), ("categories", ""), ("tags", ""), ("media", "&mime_type=application/pdf")]:
        datos = bajar(tipo, extra, desde)
        json.dump(datos, open(dest / f"{tipo}.json", "w", encoding="utf-8"), ensure_ascii=False)
        resumen[tipo] = len(datos)
        print(f"{tipo}: {len(datos)}", flush=True)
    json.dump({"bajado": time.strftime("%Y-%m-%dT%H:%M:%S"), "desde": desde, "cantidades": resumen},
              open(dest / "resumen.json", "w"), ensure_ascii=False, indent=1)
    print("→", dest)


if __name__ == "__main__":
    main()
