"""Corre el banco de 20 contra el buscador y mide si la fuente correcta sale entre los 3 primeros resultados.
Uso: python pruebas/evaluar.py   → imprime la tabla y guarda evaluacion/resultados_<fecha-hora>.json"""
import json, os, sys, time
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from buscador import Buscador, normal

RAIZ = Path(__file__).resolve().parent.parent
K = 3


def acierta(frag, esp):
    # vale la página esperada o un fragmento que remite a ella con su enlace
    if esp["url"] and not any(u in frag["url"] or u in frag["texto"] for u in esp["url"]):
        return False
    texto = normal(frag["titulo"] + " " + frag.get("seccion", "") + " " + frag["texto"])
    return all(c in texto for c in esp["claves"])


def main():
    ruta_banco = Path(os.environ.get("SATBOT_BANCO", RAIZ / "evaluacion/banco_depurado.json"))
    if not ruta_banco.exists():
        sys.exit(f"Falta el banco de preguntas de la SAT ({ruta_banco}); no viene en el repositorio. Ver LEEME.md.")
    banco = json.load(open(ruta_banco))["preguntas"]
    t0 = time.time(); bus = Buscador(); carga = time.time() - t0
    filas, res = [], {"literal": 0, "depurada": 0, "evaluables": 0}
    for p in banco:
        fila = {"no": p["no"], "tema": p["tema"], "insumo": p["insumo"]}
        if p["esperado"] is None:
            fila["estado"] = "sin fuente pública en el corpus"
            fila["fuera"] = p.get("fuente_fuera_del_corpus", "banco sin respuesta")
            filas.append(fila); continue
        res["evaluables"] += 1
        for modo, texto in (("literal", p["literal"]), ("depurada", " ".join(x for x in p["piezas"] if not x.startswith("[")))):
            t = time.time(); top = bus.buscar(texto, k=K); ms = (time.time() - t) * 1000
            pos = next((i + 1 for i, f in enumerate(top) if acierta(f, p["esperado"])), None)
            fila[modo] = {"posicion": pos, "ms": round(ms, 1), "top": [f"{f['titulo'][:60]} · {f.get('seccion','')[:50]}" for f in top]}
            res[modo] += pos is not None
        filas.append(fila)

    print(f"Corpus: {len(bus.frags)} fragmentos · carga {carga:.1f} s\n")
    print(f"{'No':>3}  {'Tema':<26} {'Literal':<9} {'Depurada':<9} Primer resultado (depurada)")
    for f in filas:
        if "estado" in f:
            print(f"{f['no']:>3}  {f['tema']:<26} {'—':<9} {'—':<9} {f['estado']} ({f['fuera']})"); continue
        pl = f["literal"]["posicion"]; pd = f["depurada"]["posicion"]
        print(f"{f['no']:>3}  {f['tema']:<26} {('✔ #'+str(pl)) if pl else '✘':<9} {('✔ #'+str(pd)) if pd else '✘':<9} {f['depurada']['top'][0]}")
    e = res["evaluables"]
    print(f"\nFuente correcta entre los {K} primeros · literal {res['literal']}/{e} · depurada {res['depurada']}/{e} "
          f"· sin fuente pública {len(banco) - e}/{len(banco)}")
    out = RAIZ / f"evaluacion/resultados_{datetime.now():%Y%m%d_%H%M}.json"
    json.dump({"k": K, "resumen": res, "filas": filas}, open(out, "w"), ensure_ascii=False, indent=1)
    print(out)


if __name__ == "__main__":
    main()
