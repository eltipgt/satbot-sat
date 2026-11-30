"""ficha.py — arma la ficha de una consulta solo por extracción de las fuentes encontradas (sin IA generativa).

Bloques, en el orden del flujorama del reto:
  1. propuesta   texto breve para el contribuyente, armado con plantilla a partir de los bloques 2–4, con la cita
  2. normativa   leyes, decretos, acuerdos y artículos mencionados en las fuentes, con enlace y fecha
  3. requisitos  lista de requisitos (de las páginas «Requisitos y trámites» del portal), por grupo
  4. acciones    formulario, pasos, ruta en Agencia Virtual, dónde se gestiona, costo, plazo y escalamiento

Las páginas de requisitos del portal tienen siempre la misma forma: encabezados «Requisitos», «Lista de Pasos»,
«¿Qué obtengo?» y «Casos especiales» (guardados en bloques vc_raw_html codificados), grupos en vc_tta_section y una
columna lateral con las oficinas. Aquí se leen tal cual vienen en corpus/crudo/*.json.
"""
import base64, glob, html, json, re, sys, urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buscador import fichas as _fichas

RAIZ = Path(__file__).resolve().parent.parent
CRUDO = RAIZ / "corpus/crudo"
ENCABEZADOS = {"requisitos": "requisitos", "lista de pasos": "pasos", "¿que obtengo?": "obtengo", "¿qué obtengo?": "obtengo",
               "casos especiales": "casos", "información importante": "importante"}

# ---------- expresiones ----------
RE_NORMA = re.compile(
    r"(Decreto(?:\s+(?:Número|Numero|No\.?|Ley))?\s+\d{1,3}-\d{2,4}"
    r"|Acuerdo\s+Gubernativo(?:\s+(?:Número|Numero|No\.?))?\s+\d{1,4}-\d{2,4}"
    r"|Acuerdo\s+de\s+Directorio(?:\s+(?:Número|Numero|No\.?))?\s+\d{1,4}-\d{2,4}"
    r"|Acuerdo\s+Ministerial(?:\s+(?:Número|Numero|No\.?))?\s+\d{1,4}-\d{2,4}"
    r"|C[óo]digo\s+Tributario|C[óo]digo\s+de\s+Comercio|C[óo]digo\s+Aduanero\s+Uniforme\s+Centroamericano|CAUCA|RECAUCA"
    r"|Ley\s+(?:Org[áa]nica\s+de\s+la\s+(?:Superintendencia|SAT)[\w ]{0,60}?|(?:de|del|sobre)\s+(?:(?:[A-ZÁÉÍÓÚ][a-záéíóúñ]+|IVA|ISR|ISO|de|del|la|las|los|al|el|y|sobre|e)\s*){1,9}))",
    re.U)
RE_ARTICULO = re.compile(r"\b[Aa]rt(?:[íi]culo|\.)s?\s+(\d{1,3}(?:\s+(?:bis|ter|quater)\b)?(?:\s*[\"“«]?[A-Z][\"”»]?(?![a-záéíóú]))?(?:\s*(?:,|y)\s*\d{1,3})*)")
RE_FORM = re.compile(r"\bSAT[\s-]?(\d{3,5})\b")
RE_MONTO = re.compile(r"Q\.?\s?\d[\d,]*(?:\.\d{2})?")
RE_PLAZO = re.compile(r"\b(\d{1,3})\s+d[íi]as(?:\s+h[áa]biles|\s+calendario)?\b", re.I)
RE_RUTA = re.compile(r"(?:[A-ZÁÉÍÓÚ][\wÁÉÍÓÚáéíóúñ\"“”\-]+(?:\s+[\wÁÉÍÓÚáéíóúñ\"“”\-]+){0,6})(?:\s*(?:>|»|→)\s*[A-ZÁÉÍÓÚ\"“][\wÁÉÍÓÚáéíóúñ\"“”\-]+(?:\s+[\wÁÉÍÓÚáéíóúñ\"“”\-]+){0,6}){1,6}")
CONECTORES = {"de", "del", "la", "las", "los", "al", "el", "y", "sobre", "e"}


def _txt(h: str) -> str:
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"<img[^>]*>", " ", h)
    h = re.sub(r"\[/?[a-z_]+[^\]]*\]", " ", h)
    h = re.sub(r"(?i)</?(p|br|tr|li|h[1-6]|div|ul|ol|table|tbody)[^>]*>", "\n", h)
    h = re.sub(r"(?i)</td>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h).replace("\xa0", " ")
    h = re.sub(r"\b[A-Za-z0-9%+/=]{60,}\b", " ", h)            # bloques codificados (vc_raw_html)
    h = re.sub(r"(?<![\w=])=+(?![\w=])", " ", h)               # relleno suelto de esos bloques
    return "\n".join(l for l in (re.sub(r"\s+", " ", x).strip() for x in h.split("\n")) if l)


def _encabezado(b64: str) -> str:
    try:
        t = urllib.parse.unquote(base64.b64decode(b64.strip()).decode("utf-8", "ignore"))
    except Exception:
        return ""
    m = re.search(r'id="text"\s*>(.*?)</div>', t, flags=re.S)
    return re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""


def estructurar(raw: str):
    """Página de requisitos → {requisitos:[{grupo, items}], pasos, obtengo, casos, importante, oficinas, cita}."""
    raw = html.unescape(raw)
    cita = "con cita" if "gestion-con-cita" in raw else ("sin cita" if "gestion-sin-cita" in raw else "")
    corte = re.search(r"\[vc_column width=.1/4", raw)
    principal, lateral = (raw[:corte.start()], raw[corte.start():]) if corte else (raw, "")
    # marcas de encabezado y de grupo, para cortar después
    principal = re.sub(r"\[vc_raw_html[^\]]*\](.*?)\[/vc_raw_html\]",
                       lambda m: f"\n§H§{_encabezado(m.group(1))}\n", principal, flags=re.S)
    principal = re.sub(r"\[vc_tta_section[^\]]*?title=.([^\"»″]*)[\"»″]?[^\]]*\]", lambda m: f"\n§G§{m.group(1).strip()}\n", principal)
    sec, grupo, out = None, "", {"requisitos": [], "pasos": [], "obtengo": [], "casos": [], "importante": []}
    for l in _txt(principal).split("\n"):
        if l.startswith("§H§"):
            sec = ENCABEZADOS.get(l[3:].strip().lower()); grupo = ""; continue
        if l.startswith("§G§"):
            grupo = l[3:].strip(); continue
        if sec is None or l in (">",):
            continue
        if sec == "requisitos":
            if not out["requisitos"] or out["requisitos"][-1]["grupo"] != grupo:
                out["requisitos"].append({"grupo": grupo, "items": [], "_nuevo": True})
            g = out["requisitos"][-1]
            if re.fullmatch(r"\d{1,2}", l):          # celda con el número: empieza un requisito
                g["_nuevo"] = True; continue
            m = re.match(r"^(\d{1,2})[.)]?\s+(.*)", l)
            texto = m.group(2) if m else l
            if m or g["_nuevo"] or not g["items"]:
                g["items"].append(texto); g["_nuevo"] = False
            else:                                   # continuación de la fila anterior
                g["items"][-1] += " " + texto
        elif sec == "pasos":
            # un costo pegado al paso siguiente («Q. 60.00Efectuado el pago…») se separa
            for parte in re.sub(r"(Q\.?\s?\d[\d,]*\.\d{2})(?=[A-ZÁÉÍÓÚ][a-z])", "\\1\n", l).split("\n"):
                parte = parte.strip()
                out["pasos"].append(parte if re.fullmatch(r"\d{1,2}", parte) else re.sub(r"^\d{1,2}[.)]?\s+", "", parte))
        else:
            out[sec].append(re.sub(r"^\d{1,2}[.)]?\s+", "", l))
    out["pasos"], out["costos"] = _separar_costos(out["pasos"])
    lat = [l for l in _txt(lateral).split("\n") if l and not l.startswith("Oficinas o Agencias") and l != "realizar el trámite"]
    out["oficinas"] = lat
    out["cita"] = cita
    out["requisitos"] = [{"grupo": g["grupo"], "items": g["items"]} for g in out["requisitos"] if g["items"]]
    return out


# 24-nov-2026 (verificación de flujos): los montos sueltos («Por Certificado de Propiedad: Q. 60.00») y las celdas de
# tablas de montos no son pasos: se pegan al paso que los anuncia (el texto no cambia) y se copian en «costos».
RE_COSTO = re.compile(r"^(?:[^.:]{0,90}:\s*)?(?:Veh[ií]culos?\s+(?:de\s+)?\d\s+placas?:?\s*)?Q\.?\s?\d[\d,]*(?:\.\d{1,2})?\.?"
                      r"(?:\s*(?:Q\.?\s?\d[\d,.]*\s*)?Veh[ií]culos?\s+\d\s+placas?\.?)*\s*$", re.I)
RE_CELDA = re.compile(r"^(?:No\.?|Monto|\d{1,2}|[^.:;,]{1,45}|Q\.?\s?\d[\d,]*(?:\.\d{2})?)$")
RE_VERBO = re.compile(r"^(?:ingres|selecciona|haz|imprim|paga|genera|llena|descarg|pres[eé]nta|recorta|envía|valida|busca)", re.I)


def _separar_costos(pasos):
    costos, quedan, i = [], [], 0

    def pegar(t):
        if not quedan:
            quedan.append(t); return
        quedan[-1] += (" " if quedan[-1].endswith(":") else " · ") + t
        while (len(quedan) > 1 and RE_COSTO.match(quedan[-1]) and not RE_VERBO.match(quedan[-1])
               and len(quedan[-1].split(":")[0].split()) <= 6):     # «Por Certificado de Propiedad:» + «Q. 60.00» sigue siendo un costo
            t = quedan.pop(); quedan[-1] += " · " + t

    while i < len(pasos):
        j = i            # tramo de celdas cortas consecutivas que incluye al menos un monto = tabla de montos
        while j < len(pasos) and RE_CELDA.match(pasos[j]) and not RE_VERBO.match(pasos[j]):
            j += 1
        if j - i >= 4 and any(re.search(r"Q\.?\s?\d", x) for x in pasos[i:j]):
            t = " · ".join(pasos[i:j]); costos.append(t); pegar(t); i = j; continue
        if RE_COSTO.match(pasos[i]):
            costos.append(pasos[i]); pegar(pasos[i])
        else:
            quedan.append(pasos[i])
        i += 1
    return quedan, costos


def _cargar_docs():
    docs = {}
    for f in sorted(glob.glob(str(CRUDO / "*.json"))):
        d = json.load(open(f))
        if not isinstance(d, list):
            continue
        for x in d:
            if x["link"] in docs:
                continue
            raw = x["content"]["rendered"]
            es_req = "/requisitos" in x["link"] and "Lista de Pasos" in _decodificados(raw)
            docs[x["link"]] = {"estructura": estructurar(raw) if es_req else None,
                               "texto": _txt(html.unescape(raw)) if es_req else None,
                               "titulo": _txt(html.unescape(x["title"]["rendered"])).replace("\n", " "),
                               "modificado": x.get("modified", "")}
    return docs


def _decodificados(raw):
    return " ".join(_encabezado(b) for b in re.findall(r"\[vc_raw_html[^\]]*\](.*?)\[/vc_raw_html\]", raw, flags=re.S))


# ---------- extracción sobre texto ----------
def _oraciones(t: str):
    t = re.sub(r"(?<=[:;,])\s*\n\s*", " ", t)
    t = re.sub(r"\s*\n\s*", ". ", t)
    return [o.strip(" .") for o in re.split(r"(?<=[.;:!?])\s+(?=[A-ZÁÉÍÓÚ¿0-9“\"])", t) if len(o.strip()) > 3]


def _corto(t, n=200):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def _breve(t, n=90):
    """Primer tramo de un requisito (antes de paréntesis o dos puntos), para la propuesta."""
    t = re.split(r"\s+\(|:\s|,\s+en caso", t, maxsplit=1)[0].strip(" .;,")
    return _corto(t, n)


def _limpiar_norma(n):
    pal = n.split()
    while pal and pal[-1].lower() in CONECTORES:
        pal.pop()
    return re.sub(r"\s+", " ", " ".join(pal))


def normas(texto, fuente):
    out = []
    for o in _oraciones(texto):
        ns = []
        for m in RE_NORMA.finditer(o):
            n = _limpiar_norma(m.group(0))
            if (len(n.split()) >= 2 or n in ("CAUCA", "RECAUCA")) and n not in ns:
                ns.append(n)
        if ns:                                   # varias normas en la misma oración = una sola mención
            art = RE_ARTICULO.search(o)
            out.append({"norma": " · ".join(ns), "articulo": art.group(1).strip() if art else "", "cita": _corto(o, 240), **fuente})
    return out


def _con_contexto(rx, texto, n=150):
    vistos, out = set(), []
    for o in _oraciones(texto):
        for m in rx.finditer(o):
            clave = re.sub(r"\s", "", m.group(0)).lower()
            if clave in vistos:
                continue
            vistos.add(clave); out.append({"valor": m.group(0).strip(), "contexto": _corto(o, n)})
    return out


def rutas(texto):
    out = []
    for m in RE_RUTA.finditer(texto):
        partes = [p.strip(" \"“”") for p in re.split(r"\s*(?:>|»|→)\s*", m.group(0))]
        if len(partes) >= 2 and all(len(re.sub(r"\W", "", p)) >= 3 for p in partes):
            r = " › ".join(partes)
            if r not in out:
                out.append(r)
    return out[:3]


def _mejores_oraciones(texto, pregunta, k=2):
    q = set(_fichas(pregunta))
    ors = _oraciones(texto)
    punt = [(len(q & set(_fichas(o))), i, o) for i, o in enumerate(ors)]
    top = sorted([p for p in punt if p[0] > 0], key=lambda x: (-x[0], x[1]))[:k]
    return [o for _, _, o in sorted(top, key=lambda x: x[1])]


def _sin_enlaces(t):
    t = re.sub(r"\s*\((?:https?://|www\.)[^)]*\)", "", t)
    return re.sub(r"\s+", " ", t).strip()


RE_URL = re.compile(r"https?://portal\.sat\.gob\.gt/portal/[^\s)\]#\"]+")


def _fecha(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso and len(iso) >= 10 else ""



# 23-nov-2026 (Carlos): los requisitos muchas veces abren con persona jurídica. Cada grupo lleva su tipo para que la
# página muestre primero el de persona individual, y en los grupos mezclados se marcan los requisitos que son
# solo de persona jurídica (sin quitarlos: el texto de la fuente no se cambia).
RE_REQ_JUR = re.compile(r"persona jur[ií]dica|representante legal|nombramiento|escritura|constituci|sociedad|patente|asamblea|junta directiva|estatutos", re.I)
RE_REQ_ALT = re.compile(r"propietario|individual|mandatari|funcionario|\bo persona jur|o representante|contribuyente", re.I)


def tipo_grupo(nombre):
    n = (nombre or "").lower()
    ind, jur = "individual" in n, "jur" in n
    if ind and jur:
        return "mixto"
    if jur:
        return "juridica"
    if ind:
        return "individual"
    if not n or n.startswith("requisitos"):
        return "mixto"
    return "otro"


def unificar(req):
    """Una sola lista cuando el portal repite la misma para persona individual y jurídica; sin requisitos repetidos."""
    out = []
    for g in req:
        vistos, items, solo = set(), [], []
        for j, it in enumerate(g["items"]):
            k = re.sub(r"\W+", " ", it.lower()).strip()
            if k in vistos:
                continue
            vistos.add(k)
            if j in g.get("solo_juridica", []):
                solo.append(len(items))
            items.append(it)
        g = {**g, "items": items, "solo_juridica": solo}
        igual = next((o for o in out if [re.sub(r"\W+", " ", x.lower()).strip() for x in o["items"]] ==
                      [re.sub(r"\W+", " ", x.lower()).strip() for x in items]), None)
        if igual is not None:
            if {igual["tipo"], g["tipo"]} == {"individual", "juridica"}:
                igual["tipo"], igual["grupo"], igual["solo_juridica"] = "mixto", "Persona individual o jurídica", []
            continue
        out.append(g)
    return out


def con_tipos(req):
    out = []
    for g in req:
        t = tipo_grupo(g["grupo"])
        solo = [i for i, it in enumerate(g["items"]) if t == "mixto" and RE_REQ_JUR.search(it) and not RE_REQ_ALT.search(it)]
        out.append({**g, "tipo": t, "solo_juridica": solo})
    return out


# 23-nov-2026 (Carlos): ruta mini de formularios y pago, solo con lo que dicen los pasos de la página.
ALIAS_FORM = {"231": "2311", "861": "8611"}   # números recortados en algunas páginas del portal
RE_F = re.compile(r"SAT[- ]?(\d{2,5})\b")
DETECTORES = [   # (tipo, expresión, texto del nodo); el orden dentro del paso lo da la posición en el texto
    ("boleta", re.compile(r"boleta\s+SAT[- ]?2000|SAT[- ]?2000", re.I), "Boleta de pago"),
    ("pago", re.compile(r"bancos? (?:autorizados?|del sistema)|banca (?:en l[ií]nea|electr[oó]nica|virtual)|ventanilla bancaria|cancelar en el banco"
                        r"|\b(?:realiza|realizar|efectuad[oa])\s+(?:el|los)\s+pagos?\b|\bpaga(?:r)?\s+(?:en|la boleta|el formulario|formulario)\b|\bllena y paga\b", re.I), "Pago en banco"),
    ("anexo", re.compile(r"(?:imprim\w*|genera\w*|descarga\w*)[^.]{0,40}anexo|anexo[^.]{0,60}impresi[oó]n", re.I), "Anexo impreso"),
    ("oficina", re.compile(r"pres[eé]ntate|presentarte|pres[eé]ntese|presentarse|\bpresentante\b", re.I), "Oficina o agencia"),
    ("virtual", re.compile(r"(?:descarga\w*|obt\w+|genera\w*)[^.]{0,60}agencia virtual|agencia virtual[^.]{0,50}(?:descarga\w*|obt\w+|genera\w*|imprim\w*|solicit\w*)"
                           r"|ingres\w*\s+(?:a\s+)?(?:tu|la|su)\s+agencia virtual", re.I), "Agencia Virtual"),
]
# 24-nov-2026 (verificación de flujos): reglas generales que salieron de comparar los 48 diagramas con sus páginas.
RE_REFERENCIA = re.compile(r"(?:posees|poseas|tienes|tengas|cuentas?\s+con|emitido\s+v[ií]a)[^.]{0,60}$|certificado\s+de\s+propiedad[^().]{0,30}\([^()]{0,25}$", re.I)
RE_CONDICION = re.compile(r"^\W*(?:\d+(?:\.\d+)*\W+)?(?:si\b|s[ií]\s+es\b|en\s+caso|cuando\b|para\s+el\s+caso)", re.I)
RE_SUBPASO = re.compile(r"^\W*\d+\.\d+\b|^\s*[•\-–]")
RE_ENCABEZADO = re.compile(r"^[A-ZÁÉÍÓÚÑ0-9 ,.\-–()]{25,}$")
TERCERO = re.compile(r"^\s*si la gesti[oó]n (?:es|la) realiza(?:da)?\s+(?:por\s+)?(?:un|una)?\s*tercer", re.I)   # igual que index.html
RE_IDENT = re.compile(r"documento\s+(?:personal\s+)?de\s+identificaci[oó]n|\bDPI\b", re.I)


def _unir_partidos(p, completos):
    """«SAT-893 3» → «SAT-8933» cuando el número completo aparece en la misma página."""
    return re.sub(r"(SAT[- ]?)(\d{2,4})\s(\d)\b", lambda m: m.group(1) + m.group(2) + m.group(3)
                  if m.group(2) + m.group(3) in completos else m.group(0), p)


def _lugar(p):
    t = p.lower()
    if "notario" in t and "oficina" not in t and "agencia" not in t:
        return "Ante notario"
    if "aduana" in t and "oficina" not in t and "agencia" not in t:
        return "Aduana"
    return "Oficina o agencia"


def _n_req(g, persona):
    """Requisitos que la lista muestra para esa persona: sin la nota de tercero y, en individual, sin los «solo jurídica»."""
    return sum(1 for j, it in enumerate(g["items"]) if not TERCERO.search(it) and not (persona == "individual" and j in g["solo_juridica"]))


def _num(n):
    n = str(int(n)); return ALIAS_FORM.get(n, n)


def flujo(est, req):
    """Nodos en orden de los pasos: formulario(s) → boleta SAT-2000 → pago → anexo → oficina. None si no hay pago."""
    if not est or not est.get("pasos"):
        return None
    req = unificar(req)                       # lo mismo que ve la lista de requisitos
    pasos = est["pasos"]
    enc = [i for i, p in enumerate(pasos) if RE_ENCABEZADO.match(p)]
    rutas = len(enc) if len(enc) >= 2 else 1
    if rutas > 1:                             # página con varias rutas (p. ej. despacho a notarios / a patentados): solo la primera
        pasos = pasos[enc[0] + 1:enc[1]]
    todo = " ".join(pasos + [i for g in est.get("requisitos", []) for i in g["items"]] + est.get("casos", []))
    completos = {m for m in re.findall(r"SAT[- ]?(\d{4,5})\b", todo)}
    nodos, padre_cond = [], False
    for p in pasos:
        p = _unir_partidos(p, completos)
        if RE_SUBPASO.match(p):
            cond = padre_cond or bool(RE_CONDICION.match(p))
        else:
            cond = padre_cond = bool(RE_CONDICION.match(p))
        hall = []
        pos_forms = []                        # formularios nuevos de este paso
        vistos0 = {f for x in nodos for f in x["formularios"]}
        for m in RE_F.finditer(p):
            n = _num(m.group(1))
            if n == "2000" or RE_REFERENCIA.search(p[max(0, m.start() - 70):m.start()]):
                continue                      # «si posees Certificado de Propiedad (SAT-4061…)»: documento que se tiene, no se llena
            if n not in vistos0:
                pos_forms.append(m.start())
            hall.append((m.start(), {"tipo": "formulario", "texto": "Declaraguate" if "declaraguate" in p.lower() else "Formulario", "formularios": [n]}))
        for tipo, rx, txt in DETECTORES:
            m = rx.search(p)
            if m:
                pos = m.start()
                if tipo in ("boleta", "pago"):    # la boleta y el pago salen del formulario («…en el formulario SAT-8611»)
                    m2 = re.search(r"(?:en|a trav[eé]s)\s+(?:de\s+)?(?:del?|el)\s+(?:mismo\s+)?formulario\s+(?:electr\w+\s+)?SAT[- ]?\d+", p[m.end():m.end() + 90])
                    if m2:
                        pos = m.end() + m2.end()
                    elif pos_forms and pos < min(pos_forms):
                        pos = min(pos_forms) + 1
                if tipo == "pago" and not re.search(r"banc", p, re.I):
                    txt = "Pago"
                if tipo == "oficina":
                    txt = _lugar(p)
                hall.append((pos, {"tipo": tipo, "texto": txt, "formularios": ["2000"] if tipo == "boleta" else []}))
        for _, nd in sorted(hall, key=lambda x: x[0]):
            if cond and nd["tipo"] != "oficina":
                nd["detalle"] = "si corresponde"
            ult = nodos[-1] if nodos else None
            if ult and ult["tipo"] == nd["tipo"]:
                if nd["tipo"] == "formulario":
                    ult["formularios"] += [f for f in nd["formularios"] if f not in ult["formularios"]]
                continue
            vistos = {f for x in nodos for f in x["formularios"]}
            if nd["tipo"] == "formulario" and set(nd["formularios"]) <= vistos:
                continue          # vuelve a un formulario ya llenado (p. ej. «ingresar de nuevo a Declaraguate» para el anexo)
            if nd["tipo"] != "formulario" and any(x["tipo"] == nd["tipo"] for x in nodos):
                continue
            nodos.append(nd)
    if not any(n["tipo"] in ("boleta", "pago") for n in nodos):
        return None
    if est.get("cita"):
        for n in nodos:
            if n["tipo"] == "oficina": n["detalle"] = est["cita"]
    tipos = {g["tipo"] for g in req}
    inicios = []
    primero = lambda ts: next((g for g in req if g["tipo"] in ts), None)   # los grupos son alternativas: se cuenta el que se muestra
    g_ind, g_jur = primero(("individual", "mixto")), primero(("juridica", "mixto"))
    # un grupo «Requisitos generales» cuya identificación es solo la del representante legal es de una entidad, no de una persona individual
    entidad = (g_ind is not None and g_ind["tipo"] == "mixto" and "individual" not in g_ind["grupo"].lower() and "individual" not in tipos
               and (lambda ids: bool(ids) and all(j in g_ind["solo_juridica"] for j in ids))([j for j, it in enumerate(g_ind["items"]) if RE_IDENT.search(it)]))
    if g_ind is not None and not entidad:
        n = _n_req(g_ind, "individual")
        inicios.append({"persona": "individual", "texto": "Persona individual", "detalle": f"{n} requisitos" if n else ""})
    if "juridica" in tipos or any(g["solo_juridica"] for g in req) or entidad:
        n = _n_req(g_jur, "juridica")
        inicios.append({"persona": "juridica", "texto": "Persona jurídica", "detalle": f"{n} requisitos" if n else ""})
    elif "mixto" in tipos:
        inicios.append({"persona": "juridica", "texto": "Persona jurídica", "detalle": "mismos requisitos"})
    if not inicios and req:                   # solo grupos «otros» (Entidad del Estado, interesado extranjero…)
        g = req[0]; n = _n_req(g, "otro")
        inicios.append({"persona": "otro", "texto": _corto(g["grupo"] or "Requisitos", 40), "detalle": f"{n} requisitos" if n else ""})
    pasos_txt = " ".join(pasos).lower()
    forms_de = lambda t: {_num(x) for g in req if g["tipo"] == t for it in g["items"] for x in RE_F.findall(it)}
    mismos = ("jurídica" not in pasos_txt and "individual" not in pasos_txt
              and not (forms_de("individual") and forms_de("juridica") and forms_de("individual") != forms_de("juridica")))
    out = {"inicios": inicios, "nodos": nodos, "mismos_formularios": mismos and len(inicios) > 1}
    if rutas > 1:
        out["rutas"] = rutas                  # la página trae varias rutas; el diagrama muestra la primera
    return out

class Fichero:
    def __init__(self):
        self.docs = _cargar_docs()

    def _tramite(self, pregunta, principal, resultados):
        """Página de requisitos que responde: la principal, una enlazada desde ella o una entre las fuentes cercanas."""
        r = lambda t: {x[:-2] if len(x) > 5 and x[-2:] in ("ar", "er", "ir") else x for x in _fichas(t)}
        q = r(pregunta) - {"requisito", "tramite", "pas", "como", "cual", "solicit", "proceso"}
        if not q:
            return None
        ov = lambda u: len(q & r(self.docs[u]["titulo"]))
        ppal_est = bool((self.docs.get(principal["url"]) or {}).get("estructura"))
        if ppal_est and ov(principal["url"]) >= len(q) / 2:
            return principal["url"]
        top = resultados[0]["puntaje"]
        enlazadas = [u.rstrip("/") + "/" for u in RE_URL.findall(principal["texto"])]
        cercanas = [x["url"] for x in resultados[1:5] if x["puntaje"] >= 0.6 * top]
        # una página que no enlaza la principal debe conservar lo que la principal ya acotó (p. ej. «FEL»)
        acotado = q & r(principal["titulo"] + " " + (principal.get("seccion") or ""))
        exigido_cercana = max(2, len(q) - 1) if len(q) <= 4 else 0.75 * len(q)
        mejor, mejor_p = None, 0
        for u in dict.fromkeys(enlazadas + cercanas):
            d = self.docs.get(u)
            if not d or not d["estructura"] or u == principal["url"]:
                continue
            p = ov(u)
            if u not in enlazadas and (p < exigido_cercana or not acotado <= r(d["titulo"])):
                continue
            if p > mejor_p:
                mejor, mejor_p = u, p
        if mejor and mejor_p >= max(1, len(q) / 2):
            return mejor
        if ppal_est and ov(principal["url"]) >= max(1, len(q) / 3):
            return principal["url"]
        return None

    def armar(self, pregunta, resultados, confiable, incidencia, tramite_url=None):
        if not resultados:
            return {"principal": None, "propuesta": None, "normativa": [], "requisitos": [], "acciones": [], "nota": "Sin fuentes."}
        top = resultados[0]["puntaje"]
        usados = [r for r in resultados[:3] if r["puntaje"] >= 0.6 * top]
        principal = usados[0]
        fuente = lambda r: {"titulo": r["titulo"], "url": r["url"], "fecha": _fecha(r.get("modificado", "")), "ref": r["id"]}
        # tramite_url: página ya fijada por la pregunta de precisión (variantes.py)
        if tramite_url and (self.docs.get(tramite_url) or {}).get("estructura"):
            tramite = tramite_url
        else:
            tramite = None if tramite_url else self._tramite(pregunta, principal, resultados)
        if tramite:
            doc = self.docs[tramite]
            est, texto_ppal = doc["estructura"], doc["texto"]
            ftram = {"titulo": doc["titulo"], "url": tramite, "fecha": _fecha(doc["modificado"]), "ref": ""}
        else:
            doc = self.docs.get(principal["url"], {})
            est, texto_ppal, ftram = None, principal["texto"], None

        # 2 · normativa: de las fuentes usadas (la principal completa si es página de requisitos)
        norm, vistos = [], set()
        pares = ([(texto_ppal, ftram)] if ftram else []) + [(self.docs.get(r["url"], {}).get("texto") or r["texto"], fuente(r)) for r in usados]
        for t, fu in pares:
            for n in normas(t, fu):
                k = (n["norma"].lower(), n["articulo"])
                if k not in vistos:
                    vistos.add(k); norm.append(n)
        norm = norm[:8]

        # 3 · requisitos
        req = est["requisitos"] if est else []

        # 4 · acciones
        acc = []
        forms = sorted({f"SAT-{m}" for m in RE_FORM.findall(texto_ppal)}, key=lambda x: int(x[4:]))
        if forms:
            acc.append({"tipo": "Formulario", "items": forms})
        if est and est["pasos"]:
            acc.append({"tipo": "Pasos", "items": est["pasos"][:10], "lista": True})
        rr = rutas(texto_ppal)
        if rr:
            acc.append({"tipo": "Ruta en Agencia Virtual", "items": rr})
        if est:
            donde = []
            if est["cita"]:
                donde.append(f"Gestión {est['cita']}.")
            ofi = [o for o in est["oficinas"] if not o.lower().startswith(("región", "trámite para"))]
            if any("agencia virtual" in o.lower() for o in est["oficinas"]) and len(ofi) <= 2:
                donde.append("Se gestiona en Agencia Virtual.")
            elif ofi:
                donde.append(f"Oficinas o Agencias Tributarias habilitadas: {len(ofi)}.")
            if donde:
                acc.append({"tipo": "Dónde se gestiona", "items": donde, "detalle": est["oficinas"] if len(ofi) > 2 else []})
            if est["obtengo"]:
                acc.append({"tipo": "Qué obtiene", "items": est["obtengo"][:4]})
        ya = " ".join((est["obtengo"] + est["pasos"]) if est else [])
        montos = [m for m in _con_contexto(RE_MONTO, texto_ppal) if m["contexto"].rstrip("…") not in ya]
        if montos:
            def _monto(m):  # no repetir el valor si el contexto ya empieza por él; sin puntos dobles
                ctx = re.sub(r"\.{2,}", ".", m["contexto"]).strip()
                return ctx if re.sub(r"\s", "", ctx).startswith(re.sub(r"\s", "", m["valor"])) else f"{m['valor']} — {ctx}"
            acc.append({"tipo": "Costo o pago", "items": [_monto(m) for m in montos[:3]]})
        plazos = _con_contexto(RE_PLAZO, texto_ppal)
        if plazos:
            acc.append({"tipo": "Plazo", "items": [m["contexto"] for m in plazos[:3]]})
        if incidencia:
            acc.append({"tipo": "Escalar", "items": ["La consulta describe una falla del sistema: registrar el caso y escalar a soporte técnico."]})
        if est and est["casos"]:
            acc.append({"tipo": "Casos especiales", "items": est["casos"][:8], "plegado": True})

        # 1 · propuesta (plantilla con lo extraído; nada fuera de las fuentes)
        prop = None
        if confiable:
            f = ftram or fuente(principal)
            partes = []
            if est and req:
                items = [i for g in req[:1] for i in g["items"] if not i.lower().startswith("si la gestión es realizada por un tercero")]
                partes.append(f"Para el trámite «{f['titulo']}» se requiere"
                              + (f" ({req[0]['grupo']})" if req[0]["grupo"] else "") + ": "
                              + "; ".join(_breve(i) for i in items[:5])
                              + (f"; y {len(items) - 5} requisitos más." if len(items) > 5 else "."))
                if forms:
                    partes.append(f"Formulario: {', '.join(forms)}.")
                if est["cita"]:
                    partes.append(f"La gestión es {est['cita']}.")
                if est["obtengo"]:
                    partes.append(f"Se obtiene: {_corto(est['obtengo'][0], 140).rstrip('.')}.")
                if est["pasos"] and any("agencia virtual" in o.lower() for o in est["oficinas"]):
                    partes.append("El trámite se hace en Agencia Virtual.")
            else:
                base = principal["texto"]
                ors = _mejores_oraciones(base, (principal.get("seccion") or "") + " " + pregunta, 3)
                if principal.get("seccion"):
                    ors = list(dict.fromkeys(_oraciones(base)[:1] + ors))[:3]
                fr = [_corto(_sin_enlaces(o), 260).rstrip(".:") for o in ors if _sin_enlaces(o)]
                cuerpo = " ".join(x if x.endswith("…") else x + "." for x in fr)
                preg = (principal.get("seccion") or "").split(" · ")[-1].strip()
                partes.append(f"{preg} {cuerpo}" if preg.startswith("¿") else cuerpo)
            texto = " ".join(p for p in partes if p.strip(" ."))
            prop = {"texto": texto, "fuente": f,
                    "cita": f"Fuente: portal SAT, «{f['titulo']}»" + (f", actualizado el {f['fecha']}" if f["fecha"] else "") + f". {f['url']}"}
        return {"principal": fuente(principal), "tramite": ftram, "propuesta": prop, "normativa": norm, "requisitos": unificar(con_tipos(req)), "flujo": flujo(est, con_tipos(req)) if est else None,
                "acciones": acc, "fuentes_usadas": [r["id"] for r in usados]}
