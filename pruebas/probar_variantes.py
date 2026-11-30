"""Prueba de las preguntas de precisión contra el banco de 20 preguntas.

    .venv/bin/python pruebas/probar_variantes.py

1. Que cada página de variantes.json esté en el corpus.
2. Que cada pregunta del banco caiga en su trámite.
3. Que, con la elección que corresponde a la pregunta, la respuesta traiga la página esperada y sus datos clave,
   consultando como máximo 3 páginas.
"""
import json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from buscador import Buscador, normal
from variantes import Variantes, P

RAIZ = Path(__file__).resolve().parent.parent
# elección que corresponde a cada pregunta del banco (lo que respondería el contribuyente)
ELECCION = {
    1: {"que": "motor", "documentos": "si", "quien": "titular"},
    2: {"dato": "otros"},
    3: {"que": "mensaje"},
    4: {"canal": "virtual", "quien": "titular"},
    5: {"que_pasa": "falla"},
    6: {"motivo": "definitivo", "exporta": "no"},
    7: {"que": "bienes"},
    8: {"sentido": "a_simplificado"},
    9: {"que": "solicitar"},
    10: {"quien": "individual", "obligaciones": "con", "canal": "linea"},
    11: {"quien": "individual"},
    12: {"que": "como"},
    13: {"como": "distancia", "quien": "individual"},
    14: {"cual": "firma"},
    15: {"que": "plazo"},
    16: {"bien": "inmueble"},
    17: {"entidad": "no_lucrativa"},
    18: {"forma": "endosado", "quien": "titular"},
    19: {"que": "nombrar"},
    20: {"que": "inscripcion"},
}


def main():
    bus = Buscador(); v = Variantes(bus)
    faltan = sorted({P + u for t in v.tramites for p in t["preguntas"] for o in p["opciones"] for u in o.get("url", [])} - set(v.por_url))
    faltan += [u for u in (P + c for c in v.complementos.values()) if u not in v.por_url]
    print(f"Páginas de variantes.json que no están en el corpus: {len(faltan)}")
    for u in faltan: print("   ", u.replace(P, ""))

    ruta_banco = Path(os.environ.get("SATBOT_BANCO", RAIZ / "evaluacion/banco_depurado.json"))
    if not ruta_banco.exists():
        sys.exit(f"Falta el banco de preguntas de la SAT ({ruta_banco}); no viene en el repositorio. Ver LEEME.md.")
    banco = json.load(open(ruta_banco))["preguntas"]
    ok_tramite = ok_resp = con_esperado = 0
    for b in banco:
        det = v.detectar(b["literal"])
        esperado_t = next((t["id"] for t in v.tramites if b["no"] in t.get("banco", [])), None)
        bien_t = det and det["tramite"] == esperado_t
        ok_tramite += bool(bien_t)
        pre = {k: x for k, x in (det or {}).get("elecciones", {}).items()}
        tid = esperado_t
        r = v.resolver(tid, ELECCION[b["no"]], b["literal"])
        while r["accion"] == "ir_a":
            tid = r["tramite"]; r = v.resolver(tid, ELECCION[b["no"]], b["literal"])
        linea = f"#{b['no']:>2} {'✓' if bien_t else '✗'} {det['tramite'] if det else '—':<20} presel={pre} → {r['accion']}"
        e = b.get("esperado")
        if r["accion"] == "respuesta":
            pags = len(r["paginas"]); linea += f" · {pags} pág."
            if e:
                con_esperado += 1
                texto = " ".join(normal(f["texto"]) for f in r["fuentes"])
                url_ok = not e["url"] or any(any(u in f["url"] or u in f["texto"] for f in r["fuentes"]) for u in e["url"])
                claves_ok = all(normal(c) in texto for c in e["claves"])
                hit = url_ok and claves_ok and pags <= 3
                ok_resp += hit
                linea += f" · {'ACIERTA' if hit else 'FALLA'} (url {url_ok}, claves {claves_ok})"
        elif r["accion"] in ("ley_no_disponible", "escalar", "interno", "sin_fuente"):
            linea += f" · {r.get('ley') or r.get('nota')}"
        print(linea)
    print(f"\nTrámite correcto: {ok_tramite}/20 · respuesta exacta (con fuente pública esperada): {ok_resp}/{con_esperado}")


if __name__ == "__main__":
    main()
