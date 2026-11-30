"""Catálogo de formularios SAT con lo que dice el propio corpus (23 nov 2026). Nada se completa a mano.

    .venv/bin/python herramientas/catalogo_formularios.py      # escribe app/formularios.json

Por cada número SAT-#### guarda, si el corpus lo dice:
- nombre: el que aparece junto al número («SAT-452, Declaración Jurada para…», «SAT-8370 “Ingresos privativos…”»);
- uso: para qué se usa, cuando la página lo explica («pago del IVA por enajenación … a través del formulario SAT-2311»);
- pago: si alguna página lo asocia a un pago (boleta, constancia de pago, recibo de pago);
- fuente: la página de donde salió el dato.
Los números que no tienen ni nombre ni uso en el corpus no entran: el catálogo se completa con los documentos de la SAT.
"""
import json, re, sys, collections
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from ficha import Fichero

SALIDA = Path(__file__).resolve().parent.parent / "app/formularios.json"
ALIAS = {"231": "2311", "861": "8611"}   # número recortado en algunas páginas del portal
NOM = (r"((?:Declaraci[oó]n|Solicitud|Boleta|Aviso|Constancia|Recibo|Detalle|Anexo|Planilla|Formulario de|Informe|Reporte|"
       r"Libro|Certificado|Registro|Inscripci[oó]n|Actualizaci[oó]n|Reposici[oó]n|Pago)[^.;:\n“”\"]{4,110})")
PATRONES_NOMBRE = [
    re.compile(r"SAT[- ]?(\d{2,5})\s*[“\"]([^”\"]{4,80})[”\"]"),                          # SAT-8370 “Ingresos privativos…”
    re.compile(r"SAT[- ]?(\d{2,5})\s*(?:\(versi[oó]n vigente\))?\s*[,–-]?\s*" + NOM),    # SAT-452, Declaración Jurada…
    re.compile(r"\b((?:IVA|ISR|ISO|IPRIMA)(?: [A-ZÁÉÍÓÚ]{3,15}){1,2}) SAT[- ]?(\d{2,5})"),  # IVA GENERAL SAT-2237
]
PATRON_USO = re.compile(r"((?:pago|Gesti[oó]n|declaraci[oó]n)[^.;:\n]{6,110}?) a trav[eé]s del formulario SAT[- ]?(\d{2,5})", re.I)
PATRON_PAGO = re.compile(r"(boleta|constancia de pago|recibo de pago|pago)[^.]{0,80}SAT[- ]?(\d{2,5})|SAT[- ]?(\d{2,5})[^.]{0,60}(boleta|pago)", re.I)
CORTE = re.compile(r"\s+(?:generad|firmad|debidamente|para realizar|que se|el cual|la cual|en el|debe|y genera|y adjunt|\(https?|solicitando)")


def limpiar(n):
    n = re.sub(r"\s+", " ", n).strip(" ,(“”\"")
    return CORTE.split(n)[0].strip(" ,(")


def armar():
    docs = Fichero().docs
    nombres, usos, pago = (collections.defaultdict(collections.Counter) for _ in range(3))
    fuente = {}
    for url, d in docs.items():
        t = d.get("texto") or ""
        for i, rx in enumerate(PATRONES_NOMBRE):
            for m in rx.finditer(t):
                num, nom = (m.group(2), m.group(1)) if i == 2 else (m.group(1), m.group(2))
                nom = limpiar(nom)
                if len(nom) >= 6:
                    nombres[num][nom] += 1; fuente.setdefault(num, (url, d["titulo"]))
        for m in re.finditer(r"Boleta SAT[- ]?(\d{2,5}) para realizar el pago", t):
            nombres[m.group(1)]["Boleta de pago en bancos autorizados"] += 1; fuente.setdefault(m.group(1), (url, d["titulo"]))
        for m in PATRON_USO.finditer(t):
            uso = limpiar(m.group(1)); uso = uso[0].lower() + uso[1:]
            usos[m.group(2)][uso] += 1; fuente.setdefault(m.group(2), (url, d["titulo"]))
        for m in PATRON_PAGO.finditer(t):
            pago[m.group(2) or m.group(3)]["sí"] += 1
    cat = {}
    for num in sorted(set(nombres) | set(usos), key=lambda x: int(x)):
        e = {}
        if nombres[num]: e["nombre"] = nombres[num].most_common(1)[0][0]
        if usos[num]: e["uso"] = usos[num].most_common(1)[0][0]
        e["pago"] = bool(pago[num]) or "pago" in (e.get("nombre", "") + e.get("uso", "")).lower()
        e["fuente"], e["titulo_fuente"] = fuente[num]
        cat[str(int(num))] = e    # SAT-0471 y SAT-471 son el mismo
    # el portal escribe a veces SAT-231 y SAT-861 en la misma frase donde otras páginas dicen SAT-2311 y SAT-8611
    for corto, largo in ALIAS.items():
        if corto in cat:
            e = cat.pop(corto)
            cat.setdefault(largo, e)
            for k in ("nombre", "uso"):
                if k in e and k not in cat[largo]: cat[largo][k] = e[k]
            cat[largo]["pago"] = cat[largo]["pago"] or e["pago"]
            cat[largo]["alias"] = f"SAT-{corto}"
    return cat


if __name__ == "__main__":
    cat = armar()
    json.dump({"nota": "Generado por app/catalogo_formularios.py desde el corpus (corte 23-nov-2026). Solo lo que dice el portal.",
               "formularios": cat, "alias": {k: v for k, v in ALIAS.items()}}, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(cat)} formularios con nombre o uso → {SALIDA}")
    for k, v in cat.items():
        print(f"  SAT-{k}: {v.get('nombre', '—')[:70]} | uso: {v.get('uso', '—')[:60]} | pago {v['pago']}")
