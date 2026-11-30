"""Pasa cada pregunta frecuente del desplegable por /api/consultar (abierta, origen=prueba), como lo hace la página.
Guarda en evaluacion/faq_todas.json lo que la página mostraría: si hay ficha confiable, si la respuesta literal
es esa misma pregunta, si se interpone una pregunta de precisión, y el texto que va al bloque «Respuesta»."""
import json, os, re, sys, time, unicodedata, urllib.request
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
URL = os.environ.get("SATBOT_URL", "http://127.0.0.1:8840").rstrip("/") + "/api/"
def n(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in t if not unicodedata.combining(c)))).strip()
faq = json.load(urllib.request.urlopen(URL + "faq"))
out = []
for i, x in enumerate(faq):
    body = json.dumps({"pregunta": x["p"], "abierta": True, "origen": "prueba", "elecciones": {}, "faq": x["u"]}).encode()
    t0 = time.time()
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(URL + "consultar", body, {"Content-Type": "application/json"}), timeout=60))
        err = None
    except Exception as e:
        r, err = {}, str(e)
    f = r.get("ficha") or {}
    pr = r.get("precision")
    p = f.get("principal") or {}
    lit = next((y for y in r.get("resultados", []) if y.get("id") == p.get("ref")), None) 
    sec = (lit or {}).get("seccion") or ""
    preg = sec.rpartition(" · ")[2] if ("?" in sec or "¿" in sec or (lit or {}).get("tipo") == "Preguntas frecuentes") else ""
    out.append({"i": i, "p": x["p"], "u": x["u"], "err": err, "ms": round((time.time() - t0) * 1000),
                "confiable": r.get("confiable"), "tramite": bool(f.get("tramite")),
                "precision": bool(pr) and not pr.get("completo"), "precision_nombre": (pr or {}).get("nombre"),
                "titulo": p.get("titulo"), "url_res": p.get("url"), "preg_res": preg,
                "misma": n(preg) == n(x["p"]), "misma_pagina": (p.get("url") or "") == x["u"],
                "texto": (f.get("texto_fuente") or (lit or {}).get("texto") or ""), "faq_lit": (lit or {}).get("tipo") == "Preguntas frecuentes",
                "nreq": len(f.get("requisitos") or []), "nacc": len(f.get("acciones") or [])})
    if i % 50 == 0:
        print(i, file=sys.stderr, flush=True)
json.dump(out, open(RAIZ / "evaluacion/faq_todas.json", "w"), ensure_ascii=False)
ok = sum(1 for o in out if o["confiable"] and o["misma"] and not o["precision"])
print(f"{len(out)} preguntas · respuesta literal correcta {ok} · errores {sum(1 for o in out if o['err'])}")
