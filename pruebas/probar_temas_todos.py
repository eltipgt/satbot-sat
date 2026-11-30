"""Recorre cada tema del inicio como lo hace la página: /api/opciones → cada trámite (consulta con `pagina`) y cada
consulta guiada (consulta con `tramite`). Revisa que haya ficha con título, requisitos o pasos, y sin errores."""
import json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
URL = os.environ.get("SATBOT_URL", "http://127.0.0.1:8840").rstrip("/") + "/api/"
temas = sorted(set(re.findall(r'data-tema="([^"]+)"', open(RAIZ / "app/static/index.html").read())))
def consultar(**kw):
    body = json.dumps({"origen": "prueba", "elecciones": {}, **kw}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(URL + "consultar", body, {"Content-Type": "application/json"}), timeout=60))
filas, vistos = [], {}
for tema in temas:
    o = json.load(urllib.request.urlopen(URL + "opciones?q=" + urllib.parse.quote(tema)))
    print(f"{tema}: {len(o['tramites'])} trámites, {len(o['guiadas'])} guiadas", file=sys.stderr, flush=True)
    for t in o["tramites"]:
        if t["url"] in vistos:
            filas.append({**vistos[t["url"]], "tema": tema}); continue
        try:
            r = consultar(pregunta=t["titulo"], pagina=t["url"], abierta=False); err = None
        except Exception as e:
            r, err = {}, str(e)
        f = r.get("ficha") or {}; tr = f.get("tramite") or {}; pr = r.get("precision")
        fila = {"tema": tema, "tipo": "trámite", "titulo": t["titulo"], "url": t["url"], "err": err,
                "confiable": r.get("confiable"), "ficha_url": tr.get("url") or (f.get("principal") or {}).get("url"),
                "misma": (tr.get("url") or (f.get("principal") or {}).get("url")) == t["url"],
                "nreq": sum(len(g.get("items", [])) for g in f.get("requisitos") or []),
                "pasos": sum(len(a.get("items", [])) for a in f.get("acciones") or [] if a.get("tipo") == "Pasos"),
                "flujo": bool(f.get("flujo")), "precision": bool(pr) and not pr.get("completo")}
        vistos[t["url"]] = fila; filas.append(fila)
    for g in o["guiadas"]:
        try:
            r = consultar(pregunta=tema, tramite=g["id"], abierta=False); err = None
        except Exception as e:
            r, err = {}, str(e)
        pr = r.get("precision") or {}
        filas.append({"tema": tema, "tipo": "guiada", "titulo": g.get("nombre"), "err": err,
                      "preguntas": len(pr.get("preguntas") or []), "opciones": [len(q.get("opciones") or []) for q in pr.get("preguntas") or []]})
json.dump(filas, open(RAIZ / "evaluacion/temas_todos.json", "w"), ensure_ascii=False, indent=1)
tr = [f for f in filas if f["tipo"] == "trámite"]
print(f"{len(temas)} temas · {len(vistos)} trámites distintos · {sum(1 for f in filas if f['tipo']=='guiada')} guiadas · errores {sum(1 for f in filas if f['err'])}")
print("sin ficha confiable:", sum(1 for f in vistos.values() if not f["confiable"]), "· otra página:", sum(1 for f in vistos.values() if not f["misma"]),
      "· sin requisitos ni pasos:", sum(1 for f in vistos.values() if not f["nreq"] and not f["pasos"]))
