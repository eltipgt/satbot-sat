"""Compara buscadores con preguntas escritas con palabras propias (evaluacion/banco_parafraseado.json) y con las preguntas
frecuentes del portal tal cual.

    .venv/bin/python pruebas/evaluar_buscador.py            # buscador actual y nuevo
    .venv/bin/python pruebas/evaluar_buscador.py --nuevo    # solo el nuevo

Aciertos:
- «exacta»: el primer resultado es la página esperada (y, en preguntas frecuentes, esa misma pregunta).
- «top 3»: la página esperada sale entre los tres primeros.
- Sin respuesta esperada (N*): acierta si el buscador NO la da por confiable.
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from buscador import Buscador, normal

RAIZ = Path(__file__).resolve().parent.parent
UMBRAL_PUNTAJE, UMBRAL_COBERTURA = 10, 0.5     # los del servidor para el buscador actual


def confiable_viejo(res):
    return bool(res) and res[0]["puntaje"] >= UMBRAL_PUNTAJE and res[0]["cobertura"] >= UMBRAL_COBERTURA


def pregunta_de(f):
    s = " ".join((f.get("seccion") or "").split())
    return s.rpartition(" · ")[2]


def cumple(f, it):
    # la misma pregunta frecuente publicada en otra página también vale
    if it.get("pregunta_faq") and normal(pregunta_de(f)) == normal(it["pregunta_faq"]):
        return True
    if it.get("url") and not any(u in f["url"] for u in it["url"]):
        return False
    t = normal(f["titulo"] + " " + (f.get("seccion") or "") + " " + f["texto"])
    if it.get("claves") and not all(c in t for c in it["claves"]):
        return False
    if it.get("claves_alguna") and not any(c in t for c in it["claves_alguna"]):
        return False
    if it.get("pregunta_faq") and normal(pregunta_de(f)) != normal(it["pregunta_faq"]):
        return "pagina"
    return True


def evaluar(nombre, buscar, confiable, items, detalle=True):
    ok1 = ok3 = okp = conf_ok = 0; malos = []; t0 = time.time()
    for it in items:
        res = buscar(it["consulta"])
        c = confiable(res)
        if it["url"] is None:
            conf_ok += not c
            if c: malos.append((it["id"], it["consulta"], "dio por confiable: " + res[0]["titulo"][:50]))
            continue
        marcas = [cumple(f, it) for f in res[:3]]
        e1 = bool(marcas) and marcas[0] is True
        ok1 += e1; ok3 += any(m is True for m in marcas); okp += bool(marcas) and bool(marcas[0])
        conf_ok += c and e1
        if not e1:
            malos.append((it["id"], it["consulta"], (res[0]["titulo"][:45] + " · " + pregunta_de(res[0])[:40]) if res else "—"))
    n = sum(1 for it in items if it["url"] is not None); nn = len(items) - n
    ms = (time.time() - t0) * 1000 / len(items)
    print(f"\n{nombre}: exacta {ok1}/{n} · página correcta 1.º {okp}/{n} · top 3 {ok3}/{n} · "
          f"sin respuesta bien rechazadas {sum(1 for x in malos if x[0][0]=='N' and False) or nn - sum(1 for x in malos if x[0][0]=='N')}/{nn} · {ms:.0f} ms por consulta")
    if detalle:
        for m in malos:
            print("   ✘", m[0], m[1][:60], "→", m[2])
    return ok1, okp, ok3


def main():
    items = json.load(open(RAIZ / "evaluacion/banco_parafraseado.json"))["items"]
    faq = json.load(open(RAIZ / "evaluacion/faq_portal.json")) if (RAIZ / "evaluacion/faq_portal.json").exists() else []
    faq_items = [{"id": "Q", "consulta": x["p"], "url": [x["u"]], "pregunta_faq": x["p"]} for x in faq]
    if "--nuevo" not in sys.argv:
        b = Buscador()
        evaluar("Buscador actual · palabras propias", lambda q: b.buscar(q, k=5), confiable_viejo, items)
        if faq_items:
            evaluar(f"Buscador actual · {len(faq_items)} preguntas frecuentes tal cual", lambda q: b.buscar(q, k=5), confiable_viejo, faq_items, False)
    from buscador_nuevo import BuscadorNuevo
    t = time.time(); bn = BuscadorNuevo(); print(f"\n(carga del buscador nuevo: {time.time()-t:.1f} s, {len(bn.frags)} fragmentos)")
    evaluar("Buscador nuevo · palabras propias", lambda q: bn.buscar(q, k=5), lambda r: bool(r) and r[0].get("confiable", False), items)
    if faq_items:
        evaluar(f"Buscador nuevo · {len(faq_items)} preguntas frecuentes tal cual", lambda q: bn.buscar(q, k=5),
                lambda r: bool(r) and r[0].get("confiable", False), faq_items, False)


if __name__ == "__main__":
    main()
