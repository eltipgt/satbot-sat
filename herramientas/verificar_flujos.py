"""verificar_flujos.py — auditoría de la «Ruta de formularios y pago» (ficha.flujo) contra el texto de cada página.

Para cada página de trámite con estructura (requisitos + «Lista de Pasos») calcula flujo(est, con_tipos(req)) y lo
compara con los pasos de la propia página usando expresiones PROPIAS de este verificador (no las de ficha.py), para
que un error del detector no se confirme a sí mismo.

Uso:
  .venv/bin/python herramientas/verificar_flujos.py                 # audita app/ficha.py → docs/verificacion_flujos.md
  .venv/bin/python herramientas/verificar_flujos.py --propuesta RUTA.py  # además compara con una copia parcheada de ficha.py
  .venv/bin/python herramientas/verificar_flujos.py --diff RUTA.diff   # aplica el diff a una copia temporal y compara
  --salida RUTA.md  cambia el archivo de salida; --sin-md solo imprime el resumen.

Solo lee: no toca ficha.py, el servidor ni el corpus.
"""
import argparse, importlib.util, re, shutil, subprocess, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ / "app"
sys.path.insert(0, str(APP))          # para que la ficha (original o copia) encuentre buscador.py

# ---------- expresiones del verificador (independientes de ficha.DETECTORES) ----------
RX_FORM = re.compile(r"\bSAT[\s-]?(\d{2,5})\b|\bformulario\s+(?:electr[oó]nico\s+)?(\d{3,5})\b", re.I)
RX_PAGO_FUERTE = re.compile(
    r"SAT[\s-]?2000|\bboleta\s+(?:SAT|de\s+pago)|bancos?\s+(?:autorizad|del\s+sistema)|ventanilla\s+bancaria|banca\s+(?:en\s+l[ií]nea|electr[oó]nica|virtual)"
    r"|\b(?:realiza|realizar|efectuad[oa]|efectuar)\s+(?:el|los)\s+pagos?\b|\bpaga(?:r)?\s+(?:en|la|el|por|formulario)\b|\bllena\s+y\s+paga\b"
    r"|\bcancelar\s+en\s+el\s+banco|\bpagada\s+la\s+boleta|\bpaga\s+la\s+boleta", re.I)
RX_PAGO_DEBIL = re.compile(r"pagos?\s+realizados?|realices\s+el\s+pago|constancia\s+de\s+pago|debes?\s+cancelar|la\s+cual\s+debes\s+cancelar", re.I)
RX_PAGO_EXCLUYE = re.compile(r"pago\s+del\s+impuesto\s+se\s+haya|convenio\s+de\s+pago|pagos?\s+indebidos|facilidad(?:es)?\s+de\s+pago|pagos?\s+en\s+exceso"
                             r"|fecha\s+de\s+pago|solvente\s+en\s+el\s+pago|raz[oó]n\s+de\s+pago|pago\s+anticipado", re.I)
RX_OFICINA = re.compile(r"\bpres[eé]nta(?:te|rte|se)\b|\bpresentarse\b|\bpres[eé]ntese\b|\bpresentante\b|\bdeben?\s+presentarse\b", re.I)
RX_VIRTUAL = re.compile(r"ingres\w*\s+(?:a\s+)?(?:tu|la|su)\s+agencia\s+virtual|agencia\s+virtual[^.]{0,50}(?:descarg|gener|obt|imprim|solicit|envi)"
                        r"|(?:descarg|gener|obt)\w*[^.]{0,60}agencia\s+virtual", re.I)
RX_ANEXO_ACCION = re.compile(r"(?:gener|imprim|descarg)\w*[^.]{0,40}anexo|anexo[^.]{0,60}(?:impres|imprim|descarg)", re.I)
RX_COND = re.compile(r"^\W*(?:\d+(?:\.\d+)*\W+)?(?:si\b|s[ií]\s+es\b|en\s+caso|cuando\b|para\s+el\s+caso|para\s+los\s+(?:casos|veh[ií]culos)|para\s+veh[ií]culos)", re.I)
RX_SUB = re.compile(r"^\W*\d+\.\d+\b|^\s*[•\-–]")
RX_REFERENCIA = re.compile(r"(?:posees|poseas|tienes|tengas|cuentas?\s+con|emitido\s+v[ií]a)[^.]{0,60}$|certificado\s+de\s+propiedad[^().]{0,30}\([^()]{0,25}$", re.I)
RX_COSTO = re.compile(r"^(?:[^.:]{0,90}:\s*)?(?:Veh[ií]culos?\s+(?:de\s+)?\d\s+placas?:?\s*)?Q\.?\s?\d[\d,]*(?:\.\d{1,2})?\.?(?:\s+Veh[ií]culos?\s+\d\s+placas?\.?)*(?:\s*Q\.?\s?\d[\d,.]*\s*Veh[ií]culos?\s+\d\s+placas?\.?)*\s*$", re.I)
RX_COSTO_PEGADO = re.compile(r"Q\.?\s?\d[\d,]*\.\d{2}(?=[A-ZÁÉÍÓÚ][a-z])")
RX_CELDA = re.compile(r"^(?:No\.?|Monto|Tipo de T[ií]tulo|\d{1,2})$", re.I)
RX_ENCABEZADO_RUTA = re.compile(r"^[A-ZÁÉÍÓÚÑ0-9 ,.\-–()]{25,}$")
RX_DIFERENCIA_PERSONA = re.compile(r"persona\s+jur[ií]dica|persona\s+individual|si\s+eres\s+(?:empresa|sociedad)|en\s+caso\s+de\s+(?:empresa|sociedad)", re.I)
TERCERO = re.compile(r"^\s*si la gesti[oó]n (?:es|la) realiza(?:da)?\s+(?:por\s+)?(?:un|una)?\s*tercer", re.I)   # igual que index.html
RX_IDENT = re.compile(r"documento\s+(?:personal\s+)?de\s+identificaci[oó]n|\bDPI\b", re.I)

ETIQUETA = {
    "A1": "Formulario del diagrama que no aparece en el texto",
    "A2": "Número de formulario partido («SAT-893 3»)",
    "A3": "Formulario citado como documento o condición, no como formulario a llenar",
    "B1": "Orden de nodos distinto al de la primera mención en los pasos",
    "B2": "Boleta antes del formulario que la genera",
    "C1": "Nodo de pago/boleta sin mención de pago en los pasos",
    "C2": "Sin diagrama aunque los pasos piden pago (mención fuerte)",
    "C3": "Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil)",
    "D1": "Formulario de la ruta que falta en los nodos",
    "D2": "Paso de la ruta omitido (pago, oficina, Agencia Virtual o anexo)",
    "E1": "Conteo de requisitos del inicio distinto del que muestra la lista",
    "E2": "«Mismos requisitos» falso",
    "E3": "Inicio de persona que no corresponde",
    "E4": "Diagrama sin inicio",
    "E5": "«Mismos formularios» dudoso",
    "F1": "Nodo duplicado (mismo formulario dos veces)",
    "F2": "Oficina y Agencia Virtual a la vez contra lo que dice la página",
    "F3": "Nodo sacado de un paso condicional o de un subpaso",
    "F4": "Costos o celdas de tabla guardados como pasos",
    "F5": "Página con varias rutas fundidas en una sola cadena",
}


def cargar_modulo(ruta):
    spec = importlib.util.spec_from_file_location(f"ficha_{abs(hash(str(ruta)))}", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.CRUDO = RAIZ / "corpus/crudo"          # una copia en otra carpeta sigue leyendo el corpus real
    return m


def corto(t, n=110):
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def cita(texto, m, n=110):
    a = max(0, m.start() - 40)
    return corto(("…" if a else "") + texto[a:a + n], n + 2)


def num(n, alias):
    n = str(int(n)); return alias.get(n, n)


def diagrama(fl):
    if not fl:
        return "—"
    ini = " | ".join(i["texto"] + (f" ({i['detalle']})" if i.get("detalle") else "") for i in fl["inicios"]) or "(sin inicio)"
    nod = " → ".join(n["texto"] + (" [" + ", ".join(n["formularios"]) + "]" if n["formularios"] else "")
                     + (f" {{{n['detalle']}}}" if n.get("detalle") else "") for n in fl["nodos"])
    return f"{ini} ⇒ {nod}" + (" · mismos formularios" if fl.get("mismos_formularios") else "")


def menciones_form(pasos, alias, completos=frozenset()):
    """[(i_paso, pos_global, num, match, texto_paso, crudo)] en orden de aparición. Un número partido («SAT-893 3») cuenta
    como el completo (8933) si este aparece en la página; `crudo` guarda lo que dice el texto."""
    out, base = [], 0
    for i, p in enumerate(pasos):
        for m in RX_FORM.finditer(p):
            crudo = num(m.group(1) or m.group(2), alias)
            sig = re.match(r"\s(\d)\b", p[m.end():])
            n = crudo + sig.group(1) if sig and crudo + sig.group(1) in completos else crudo
            out.append((i, base + m.start(), n, m, p, crudo))
        base += len(p) + 1
    return out


def es_condicional(pasos):
    """Marca cada paso como condicional (empieza con «Si…», «Cuando…») o subpaso de un paso condicional."""
    out, padre = [], False
    for p in pasos:
        if RX_SUB.match(p):
            out.append(padre or bool(RX_COND.match(p))); continue
        padre = bool(RX_COND.match(p)); out.append(padre)
    return out


def ref_conteo(req, persona):
    """Requisitos que la lista muestra (index.html: primer grupo visible, sin la nota de tercero, sin los «solo jurídica» en individual).
    `req` debe ser lo que recibe la página: unificar(con_tipos(...)) si la ficha tiene unificar()."""
    prop = [g for g in req if g["tipo"] in (persona, "mixto")]
    if not prop:
        return None
    g = prop[0]
    return sum(1 for j, it in enumerate(g["items"]) if not TERCERO.search(it) and not (persona == "individual" and j in g["solo_juridica"]))


def auditar(mod, url, doc):
    est = doc["estructura"]
    req = mod.con_tipos(est["requisitos"])
    fl = mod.flujo(est, req)
    req_vista = getattr(mod, "unificar", lambda r: r)(req)     # lo que ve la lista de requisitos (armar → unificar)
    alias = getattr(mod, "ALIAS_FORM", {})
    pasos = est["pasos"]
    texto = " ".join(pasos)
    probs = []

    def P(cod, evid=""):
        probs.append((cod, evid))

    # ---- costos, celdas y rutas múltiples en los pasos (estructurar), en toda página ----
    costos = [p for p in pasos if RX_COSTO.match(p) or RX_CELDA.match(p) or RX_COSTO_PEGADO.search(p)]
    if costos:
        P("F4", f"{len(costos)} paso(s): «{corto(costos[0], 70)}»")
    enc = [p for p in pasos if RX_ENCABEZADO_RUTA.match(p)]
    if len(enc) >= 2 and not (fl and fl.get("rutas")):     # «rutas» = la ficha ya avisa que muestra solo la primera
        P("F5", f"{len(enc)} encabezados: «{corto(enc[0], 60)}»")

    pagos_f = [(p, m) for p in pasos for m in RX_PAGO_FUERTE.finditer(p) if not RX_PAGO_EXCLUYE.search(p[max(0, m.start() - 30):m.end() + 40])]
    pagos_d = [(p, m) for p in pasos for m in RX_PAGO_DEBIL.finditer(p) if not RX_PAGO_EXCLUYE.search(p[max(0, m.start() - 30):m.end() + 40])]

    if not fl:
        if pagos_f:
            p, m = pagos_f[0]; P("C2", cita(p, m))
        elif pagos_d:
            p, m = pagos_d[0]; P("C3", cita(p, m))
        return fl, req, probs

    nodos = fl["nodos"]
    if fl.get("rutas"):           # la ficha avisa que muestra solo la primera de varias rutas: se compara con ese tramo
        enc_i = [i for i, p in enumerate(pasos) if RX_ENCABEZADO_RUTA.match(p)]
        pasos = pasos[enc_i[0] + 1:enc_i[1]]
        texto = " ".join(pasos)
    cond = es_condicional(pasos)
    txt_req = " ".join(it for g in est["requisitos"] for it in g["items"])
    nums_pagina = {num(a or b, alias) for a, b in RX_FORM.findall(texto + " " + txt_req + " " + " ".join(est.get("casos", [])))}
    mf = menciones_form(pasos, alias, {n for n in nums_pagina if len(n) >= 4})

    # ---- A: formularios de los nodos contra el texto ----
    forms_nodos = [(k, f) for k, n in enumerate(nodos) for f in n["formularios"] if f != "2000"]
    for k, f in forms_nodos:
        partidos = [x for x in mf if x[5] == f and x[2] != f]
        if partidos:
            x = partidos[0]; P("A2", f"SAT-{f} en el diagrama: {cita(x[4], x[3])}"); continue
        ms = [x for x in mf if x[2] == f]
        if not ms and not re.search(rf"\bSAT[\s-]?0*{f}\b", txt_req):
            P("A1", f"SAT-{f}"); continue
        if ms and all(RX_REFERENCIA.search(x[4][max(0, x[3].start() - 70):x[3].start()]) for x in ms):
            x = ms[0]; P("A3", f"SAT-{f}: {cita(x[4], x[3])}")

    # ---- B: orden contra primera mención (expresiones propias) ----
    def primera(n):
        if n["tipo"] == "formulario":
            ps = [x[1] for x in mf if x[2] in n["formularios"]]
            return min(ps) if ps else None
        rx = {"boleta": re.compile(r"SAT[\s-]?2000|\bboleta\b", re.I), "pago": RX_PAGO_FUERTE, "anexo": RX_ANEXO_ACCION,
              "oficina": RX_OFICINA, "virtual": RX_VIRTUAL}.get(n["tipo"])
        m = rx.search(texto) if rx else None
        return m.start() if m else None
    pos = [(primera(n), n) for n in nodos]
    conocidos = [(p, n) for p, n in pos if p is not None]
    paso_de = lambda pg: len(texto[:pg].split(" ")) and next(i for i, _ in enumerate(pasos) if len(" ".join(pasos[:i + 1])) >= pg)
    for (p1, n1), (p2, n2) in zip(conocidos, conocidos[1:]):
        if n1["tipo"] == "formulario" and n2["tipo"] in ("boleta", "pago") and paso_de(p1) == paso_de(p2):
            continue          # boleta y formulario en el mismo paso: lo revisa B2
        if p2 < p1:
            q = texto[p2:p2 + 90]
            P("B1", f"«{n2['texto']}» aparece antes que «{n1['texto']}»: «{corto(q, 90)}»"); break
    tipos = [n["tipo"] for n in nodos]
    if "boleta" in tipos and "formulario" in tipos and tipos.index("boleta") < tipos.index("formulario"):
        P("B2", corto(next((p for p in pasos if re.search(r"SAT[\s-]?2000", p)), ""), 110))

    # ---- C1: nodo de pago sin mención ----
    if any(t in ("boleta", "pago") for t in tipos) and not pagos_f:
        P("C1", corto(texto, 80))

    # ---- D: formularios y pasos omitidos ----
    en_nodos = {f for n in nodos for f in n["formularios"]}
    for i, pos_g, f, m, p, _ in mf:
        if f in en_nodos or f == "2000":
            continue
        if RX_REFERENCIA.search(p[max(0, m.start() - 70):m.start()]):
            continue
        P("D1", f"SAT-{f}: {cita(p, m)}"); en_nodos.add(f)
    for tipo, rx in (("pago", RX_PAGO_FUERTE), ("oficina", RX_OFICINA), ("virtual", RX_VIRTUAL)):
        if tipo not in tipos:
            ms = [(p, m) for p in pasos for m in rx.finditer(p)
                  if not (tipo == "pago" and (RX_PAGO_EXCLUYE.search(p) or re.match(r"SAT|boleta", m.group(0), re.I)
                                              or ("boleta" in tipos and not re.search(r"banc", m.group(0), re.I))))]
            if ms:
                p, m = ms[0]; P("D2", f"{tipo}: {cita(p, m)}")
    if "anexo" not in tipos:
        ms = [(p, m) for p in pasos for m in RX_ANEXO_ACCION.finditer(p)]
        if ms:
            p, m = ms[0]; P("D2", f"anexo: {cita(p, m)}")

    # ---- E: inicios ----
    ini = {i["persona"]: i for i in fl["inicios"]}
    tipos_req = {g["tipo"] for g in req} - {"otro"}
    for persona, i in ini.items():
        d = i.get("detalle", "")
        mnum = re.match(r"(\d+)", d)
        ref = ref_conteo(req_vista, persona)
        if mnum and ref is not None and int(mnum.group(1)) != ref:
            P("E1", f"{i['texto']}: dice {mnum.group(1)}, la lista muestra {ref}")
        if d == "mismos requisitos":
            ri, rj = ref_conteo(req_vista, "individual"), ref_conteo(req_vista, "juridica")
            if any(g["solo_juridica"] for g in req_vista) or ri != rj:
                P("E2", f"individual {ri} vs jurídica {rj}")
    if tipos_req == {"juridica"} and "individual" in ini:
        P("E3", "solo hay grupos de persona jurídica y se muestra inicio individual")
    if tipos_req == {"individual"} and "juridica" in ini:
        P("E3", "solo hay grupos de persona individual y se muestra inicio jurídica")
    if "individual" in ini and re.search(r"\(persona jur[ií]dica\)|sociedades|aseguradora", doc["titulo"], re.I) and "individual" not in tipos_req:
        P("E3", f"título «{corto(doc['titulo'], 60)}» y se muestra inicio individual")
    for g in req:   # el documento de identificación es solo del representante legal → trámite de entidad
        if g["tipo"] == "mixto" and "individual" not in g["grupo"].lower() and "individual" in ini:
            ident = [j for j, it in enumerate(g["items"]) if RX_IDENT.search(it)]
            if ident and all(j in g["solo_juridica"] for j in ident):
                P("E3", f"grupo «{g['grupo']}»: la identificación pedida es la del representante legal: «{corto(g['items'][ident[0]], 70)}»")
            break
    if not fl["inicios"]:
        P("E4", "grupos: " + ", ".join(corto(g["grupo"], 35) for g in req) if req else "sin requisitos")
    if fl.get("mismos_formularios"):
        dif = RX_DIFERENCIA_PERSONA.search(texto)
        fi = {num(a or b, alias) for g in req if g["tipo"] in ("individual",) for it in g["items"] for a, b in RX_FORM.findall(it)}
        fj = {num(a or b, alias) for g in req if g["tipo"] in ("juridica",) for it in g["items"] for a, b in RX_FORM.findall(it)}
        if dif:
            P("E5", f"los pasos distinguen: {cita(texto, dif)}")
        elif fi and fj and fi != fj:
            P("E5", f"requisitos citan formularios distintos: individual {sorted(fi)} vs jurídica {sorted(fj)}")

    # ---- F: duplicados, oficina/virtual, condicionales ----
    cnt = Counter(f for n in nodos for f in n["formularios"])
    dup = [f for f, c in cnt.items() if c > 1]
    pref = [(a, b) for a in cnt for b in cnt if a != b and b.startswith(a) and len(b) == len(a) + 1]
    if dup:
        P("F1", "SAT-" + ", SAT-".join(dup))
    for a, b in pref:
        P("F1", f"SAT-{a} y SAT-{b} son el mismo formulario")
    ofi = [o.lower() for o in est.get("oficinas", [])]
    solo_av = ofi and all("agencia virtual" in o or "declaraguate" in o for o in ofi)
    if "oficina" in tipos and "virtual" in tipos and solo_av:
        P("F2", f"la columna lateral dice «{corto(est['oficinas'][0], 60)}» y hay nodos de oficina y de Agencia Virtual")
    # nodo cuyo primer origen es un paso condicional o subpaso de uno
    for n in nodos:
        if n["tipo"] == "oficina" or n.get("detalle") == "si corresponde":   # oficinas alternativas; o el diagrama ya lo marca
            continue
        if n["tipo"] == "formulario":
            idx = [x[0] for x in mf if x[2] in n["formularios"]]
        else:
            det = {t: rx for t, rx, _ in mod.DETECTORES}
            rx = det.get(n["tipo"])
            idx = [i for i, p in enumerate(pasos) if rx and rx.search(p)]
        if idx and cond[idx[0]]:
            P("F3", f"«{n['texto']}» sale de: «{corto(pasos[idx[0]], 90)}»")
    return fl, req, probs


def correr(mod):
    docs = mod.Fichero().docs
    filas = []
    for url, d in docs.items():
        if not d.get("estructura"):
            continue
        fl, req, probs = auditar(mod, url, d)
        filas.append({"url": url, "titulo": d["titulo"], "flujo": fl, "probs": probs})
    return filas


def totales(filas):
    t = {"tramites": len(filas), "con": sum(1 for f in filas if f["flujo"]), "sin": sum(1 for f in filas if not f["flujo"])}
    por = Counter(); pag = Counter()
    for f in filas:
        cods = {c for c, _ in f["probs"]}
        for c in cods:
            por[c] += 1
        if cods - {"C3", "F4"}:
            pag["con_problema"] += 1
        if f["flujo"] and cods - {"F4"}:
            pag["diagramas_con_problema"] += 1
    t.update(pag)
    return t, por


def resumen(nombre, filas):
    t, por = totales(filas)
    print(f"== {nombre}: {t['tramites']} trámites · {t['con']} con diagrama · {t['sin']} sin diagrama · "
          f"{t.get('con_problema', 0)} con ≥1 problema firme (sin C3 ni F4) · {t.get('diagramas_con_problema', 0)} de {t['con']} diagramas con ≥1 problema")
    for c in sorted(ETIQUETA):
        if por[c]:
            print(f"   {c} {por[c]:>4}  {ETIQUETA[c]}")
    return t, por


def esc(s):
    return s.replace("|", "\\|").replace("\n", " ")


def escribir_md(ruta, filas, t, por, comp=None):
    L = ["# Verificación de la «Ruta de formularios y pago»", "",
         "Generado por `app/verificar_flujos.py`. Cada diagrama (`ficha.flujo`) se compara con los pasos de su propia página "
         "con expresiones independientes de las de `ficha.py`. Una fila = un problema; la evidencia es una cita literal de los pasos "
         "(o de los requisitos, si así se indica). F4 es de `estructurar()` y se cuenta en todas las páginas.", "",
         "## Totales", "",
         f"| Medida | Valor |", "|---|---:|",
         f"| Páginas de trámite con estructura | {t['tramites']} |", f"| Con diagrama | {t['con']} |", f"| Sin diagrama | {t['sin']} |",
         f"| Páginas con ≥1 problema firme (todo salvo C3 y F4, que son avisos) | {t.get('con_problema', 0)} |",
         f"| Diagramas con ≥1 problema (sin contar F4) | {t.get('diagramas_con_problema', 0)} |", "",
         "| Código | Problema | Páginas |", "|---|---|---:|"]
    L += [f"| {c} | {ETIQUETA[c]} | {por[c]} |" for c in sorted(ETIQUETA)]
    if comp:
        tp, porp = comp
        L += ["", "## Antes y después de la propuesta (diff aplicado a una copia)", "",
              "Ojo: varias reglas de este verificador (A3, D2, F4 y el conteo de E1) son las mismas que adopta la propuesta, así que "
              "su caída a cero no es una prueba independiente; los diagramas que cambian se revisaron a mano contra el texto.", "",
              "| Medida | Actual | Con la propuesta |", "|---|---:|---:|",
              f"| Con diagrama | {t['con']} | {tp['con']} |", f"| Sin diagrama | {t['sin']} | {tp['sin']} |",
              f"| Páginas con ≥1 problema firme | {t.get('con_problema', 0)} | {tp.get('con_problema', 0)} |",
              f"| Diagramas con ≥1 problema (sin F4) | {t.get('diagramas_con_problema', 0)} | {tp.get('diagramas_con_problema', 0)} |"]
        L += [f"| {c} · {ETIQUETA[c]} | {por[c]} | {porp[c]} |" for c in sorted(ETIQUETA)]
    L += ["", "## Trámites con problemas", "",
          "| Trámite | Problema | Evidencia | Diagrama (inicios ⇒ nodos) |", "|---|---|---|---|"]
    orden = sorted(filas, key=lambda f: (not f["flujo"], f["titulo"]))
    for f in orden:
        for c, ev in f["probs"]:
            L.append(f"| [{esc(corto(f['titulo'], 70))}]({f['url']}) | {c} · {ETIQUETA[c]} | {esc(ev)} | {esc(diagrama(f['flujo']))} |")
    Path(ruta).write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modulo", default=str(APP / "ficha.py"))
    ap.add_argument("--propuesta", help="copia parcheada de ficha.py para comparar")
    ap.add_argument("--diff", help="diff unificado contra app/ficha.py; se aplica a una copia temporal (ficha.py no se toca)")
    ap.add_argument("--salida", default=str(RAIZ / "docs/verificacion_flujos.md"))
    ap.add_argument("--sin-md", action="store_true")
    a = ap.parse_args()
    filas = correr(cargar_modulo(a.modulo))
    t, por = resumen("actual", filas)
    comp = None
    if a.diff:
        tmp = Path(tempfile.mkdtemp(prefix="flujos_"))
        shutil.copy(a.modulo, tmp / "ficha.py")
        subprocess.run(["patch", "-s", "-p1", str(tmp / "ficha.py"), str(Path(a.diff).resolve())], check=True)
        a.propuesta = str(tmp / "ficha.py")
    if a.propuesta:
        fp = correr(cargar_modulo(a.propuesta))
        comp = resumen("propuesta", fp)
        antes = {f["url"]: f for f in filas}
        for f in fp:
            x = antes.get(f["url"])
            if x and diagrama(x["flujo"]) != diagrama(f["flujo"]):
                print(f"   Δ {corto(f['titulo'], 60)}\n       antes:   {diagrama(x['flujo'])}\n       después: {diagrama(f['flujo'])}")
    if not a.sin_md:
        escribir_md(a.salida, filas, t, por, comp)
        print("→", a.salida)


if __name__ == "__main__":
    main()
