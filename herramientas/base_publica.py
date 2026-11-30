"""Primera base de datos del bot: todo lo público del portal SAT en datos/sat_publico.sqlite (23 nov 2026).

    .venv/bin/python herramientas/bajar_publico.py      # baja la API pública a datos/publico/crudo/<fecha>/
    .venv/bin/python herramientas/base_publica.py       # arma la base con la bajada más reciente

Tablas
  documentos      cada página o entrada: tipo, categoría, etiquetas, fechas, texto limpio y huella (hash)
  versiones       historial: una fila cada vez que cambia la huella de un documento (se conserva entre armados)
  categorias, etiquetas
  tramites        páginas de requisitos, con familia y variante sacadas del título («Inactivación de Vehículos | por Robo»)
  requisitos      por trámite, grupo y tipo de persona (individual, jurídica, mixto, otro), con «solo persona jurídica»
  pasos, oficinas
  formularios     catálogo con nombre o uso tomado del corpus (formularios.json); formularios_doc = dónde se citan
  normas          ley y artículo citados en cada documento
  archivos        PDF de la biblioteca de medios (solo datos)
  pdfs            PDF enlazados desde las páginas (app/bajar_pdfs.py → pdftotext): cada uno es también un documento
                  de clase «pdf», con sus fragmentos, normas y formularios; los escaneados sin capa de texto se marcan
  fragmentos      trozos para la búsqueda; fragmentos_fts (palabras, sin tildes) y tramites_fts (trigramas, para errores
                  de escritura y sugerencias mientras se escribe)
Las dudas del buscador van aparte, en datos/dudas.sqlite, para que rearmar esta base no las borre.
"""
import glob, hashlib, html, json, re, shutil, sqlite3, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from construir_corpus import limpiar, secciones_faq, ventanas
from ficha import estructurar, _decodificados, normas, con_tipos, RE_FORM, ALIAS_FORM

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos/sat_publico.sqlite"
CAT_TIPO = {5424: "Preguntas frecuentes", 4420: "Requisitos (agencias)", 4421: "Requisitos (aduanas)",
            4408: "Requisitos (Agencia Virtual)", 20: "Noticias"}
ESQUEMA = """
CREATE TABLE documentos(id INTEGER PRIMARY KEY, wp_id INTEGER, clase TEXT, tipo TEXT, categorias TEXT, etiquetas TEXT,
  url TEXT UNIQUE, slug TEXT, titulo TEXT, publicado TEXT, modificado TEXT, texto TEXT, huella TEXT, crudo TEXT);
CREATE TABLE versiones(url TEXT, modificado TEXT, huella TEXT, visto TEXT, PRIMARY KEY(url, huella));
CREATE TABLE categorias(id INTEGER PRIMARY KEY, nombre TEXT, slug TEXT, conteo INTEGER);
CREATE TABLE etiquetas(id INTEGER PRIMARY KEY, nombre TEXT, slug TEXT, conteo INTEGER);
CREATE TABLE tramites(doc_id INTEGER PRIMARY KEY, titulo TEXT, familia TEXT, variante TEXT, canal TEXT, cita TEXT);
CREATE TABLE requisitos(doc_id INTEGER, grupo TEXT, tipo_persona TEXT, orden INTEGER, texto TEXT, solo_juridica INTEGER);
CREATE TABLE pasos(doc_id INTEGER, orden INTEGER, texto TEXT);
CREATE TABLE oficinas(doc_id INTEGER, orden INTEGER, texto TEXT);
CREATE TABLE formularios(num TEXT PRIMARY KEY, nombre TEXT, uso TEXT, pago INTEGER, fuente TEXT, alias TEXT);
CREATE TABLE formularios_doc(num TEXT, doc_id INTEGER, veces INTEGER, PRIMARY KEY(num, doc_id));
CREATE TABLE normas(doc_id INTEGER, norma TEXT, articulo TEXT, cita TEXT);
CREATE TABLE archivos(wp_id INTEGER PRIMARY KEY, titulo TEXT, url TEXT, mime TEXT, fecha TEXT);
CREATE TABLE fragmentos(id TEXT PRIMARY KEY, doc_id INTEGER, seccion TEXT, texto TEXT);
CREATE VIRTUAL TABLE fragmentos_fts USING fts5(titulo, seccion, etiquetas, texto, frag_id UNINDEXED,
  tokenize='unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE tramites_fts USING fts5(titulo, familia, etiquetas, doc_id UNINDEXED, tokenize='trigram');
CREATE TABLE pdfs(doc_id INTEGER PRIMARY KEY, url TEXT UNIQUE, archivo TEXT, paginas INTEGER, caracteres INTEGER,
  escaneado INTEGER, ambito TEXT, enlazado_desde TEXT);
CREATE TABLE info(clave TEXT PRIMARY KEY, valor TEXT);
"""
CORTE_FAMILIA = re.compile(r"\s+(por|con|para|a favor de|en caso de|ante)\s+", re.I)


def familia_variante(titulo):
    """«Inactivación de Vehículos por Robo o Hurto» → («Inactivación de Vehículos», «por Robo o Hurto»)."""
    t = re.sub(r"\s+", " ", titulo).strip()
    t = re.sub(r"^Requisitos (para|de)( la)?\s+", "", t, flags=re.I)
    m = CORTE_FAMILIA.search(t)
    if m and m.start() > 3:
        return t[:m.start()].strip(), t[m.start():].strip()
    return t, ""


def clave_familia(fam):
    """Agrupa variantes de redacción: «Traspaso Electrónico» y «Traspaso» van a la misma familia «Traspaso»."""
    p = fam.split()
    base = p[0].capitalize() if p else fam
    if re.search(r"veh[ií]cul", fam, re.I):
        base += " de vehículos"
    return base


def ultima_bajada():
    dirs = sorted(glob.glob(str(RAIZ / "datos/publico/crudo/*/resumen.json")))
    if not dirs:
        sys.exit("No hay bajadas: corra antes app/bajar_publico.py")
    return Path(dirs[-1]).parent


INDICE_PDF = RAIZ / "datos/publico/pdfs.jsonl"
DTXT = RAIZ / "datos/publico/pdf_txt"
# páginas de gestión institucional (transparencia, convenios, directorio…): sus PDF quedan en la base pero no en el buscador
RE_INSTITUCIONAL = re.compile(r"transparencia|libre-acceso|convenios-interinstitucionales|directorio|convocatoria|concurso-publico|"
                              r"memoria-de-labores|meta-de-recaudacion|seleccion-|sinacig|subvenciones|contratacion-de-servicios")
# en los PDF, «SAT-1234» solo cuenta como formulario si no es parte de un código («OPC-SAT-10004-2014»)
RE_FORM_PDF = re.compile(r"(?<![A-Za-z]-)(?<![A-Za-z])\bSAT[\s-]?(\d{3,5})\b(?!-\d)")


def texto_pdf(t):
    """pdftotext corta las líneas a lo ancho de la página: se unen las líneas de un mismo párrafo."""
    t = t.replace("\f", "\n\n").replace("\u00ad\n", "")
    t = re.sub(r"-\n(?=[a-záéíóúñ])", "", t)
    parr = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", t)]
    return "\n".join(p for p in parr if p)[:1_500_000]


def agregar_pdfs(db, ultimo_id):
    if not INDICE_PDF.exists():
        return 0, 0
    enlaces = {}
    rx = re.compile(r'href=["\']([^"\']+?\.pdf)(?:[?#][^"\']*)?["\']', re.I)
    from urllib.parse import urljoin
    for url, crudo in db.execute("SELECT url, crudo FROM documentos"):
        for m in rx.finditer(crudo or ""):
            enlaces.setdefault(urljoin(url, html.unescape(m.group(1).strip())), []).append(url)
    n = nf = 0
    doc_id = ultimo_id
    for linea in INDICE_PDF.open(encoding="utf-8"):
        e = json.loads(linea)
        txt = DTXT / f"{e['archivo']}.txt"
        if e.get("estado") != "ok" or not txt.exists():
            continue
        doc_id += 1
        texto = texto_pdf(txt.read_text(encoding="utf-8", errors="replace"))
        nombre = re.sub(r"[-_]+", " ", Path(e["url"]).stem)
        titulo = (e.get("titulo") or "").strip()
        titulo = titulo if len(titulo) > 3 and not re.fullmatch(r"(?i)(aqu[ií]|descargar|ver|clic|click|pdf|enlace)\W*", titulo) else nombre
        desde = sorted(set(enlaces.get(e["url"], [])))
        huella = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]
        db.execute("INSERT INTO documentos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (doc_id, None, "pdf", "PDF enlazado", "[]", "[]", e["url"], e["archivo"], titulo, None, None, texto, huella, None))
        ambito = "institucional" if desde and all(RE_INSTITUCIONAL.search(u) for u in desde) else "tributario"
        db.execute("INSERT INTO pdfs VALUES (?,?,?,?,?,?,?,?)", (doc_id, e["url"], e["archivo"], e.get("paginas"), e.get("caracteres"),
                                                                int(bool(e.get("escaneado"))), ambito, json.dumps(desde, ensure_ascii=False)))
        if e.get("escaneado") or len(texto) < 200 or ambito == "institucional":
            continue
        cuenta = {}
        for m in RE_FORM_PDF.finditer(texto):
            k = str(int(m.group(1))); k = ALIAS_FORM.get(k, k); cuenta[k] = cuenta.get(k, 0) + 1
        db.executemany("INSERT INTO formularios_doc VALUES (?,?,?)", [(k, doc_id, c) for k, c in cuenta.items()])
        db.executemany("INSERT INTO normas VALUES (?,?,?,?)",
                       [(doc_id, nm["norma"], nm["articulo"], nm["cita"]) for nm in normas(texto[:300_000], {})])
        k = 0
        for t in ventanas(texto):
            k += 1; fid = f"F{doc_id:05d}-{k:04d}"
            db.execute("INSERT INTO fragmentos VALUES (?,?,?,?)", (fid, doc_id, "", t))
            db.execute("INSERT INTO fragmentos_fts VALUES (?,?,?,?,?)", (titulo, "", "", t, fid))
        nf += k; n += 1
    return n, nf


def main():
    src = ultima_bajada()
    carga = lambda n: json.load(open(src / f"{n}.json", encoding="utf-8"))
    pages, posts, cats, tags, media = (carga(n) for n in ("pages", "posts", "categories", "tags", "media"))
    nom_cat = {c["id"]: html.unescape(c["name"]) for c in cats}
    nom_tag = {t["id"]: html.unescape(t["name"]) for t in tags}

    nueva = BASE.with_suffix(".nueva")
    nueva.unlink(missing_ok=True); BASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(nueva); db.executescript(ESQUEMA)
    if BASE.exists():                                   # el historial de versiones se conserva
        db.execute("ATTACH ? AS vieja", (str(BASE),))
        db.execute("INSERT INTO versiones SELECT * FROM vieja.versiones")
        db.commit(); db.execute("DETACH vieja")

    db.executemany("INSERT INTO categorias VALUES (?,?,?,?)", [(c["id"], nom_cat[c["id"]], c["slug"], c["count"]) for c in cats])
    db.executemany("INSERT INTO etiquetas VALUES (?,?,?,?)", [(t["id"], nom_tag[t["id"]], t["slug"], t["count"]) for t in tags])
    db.executemany("INSERT INTO archivos VALUES (?,?,?,?,?)",
                   [(m["id"], html.unescape(m["title"]["rendered"]), m["source_url"], m["mime_type"], m["date"][:10]) for m in media])

    visto = json.load(open(src / "resumen.json"))["bajado"]
    n_frag = n_tram = 0
    docs = [("pagina", x) for x in pages] + [("entrada", x) for x in posts]
    for doc_id, (clase, x) in enumerate(docs, 1):
        raw = x["content"]["rendered"]
        titulo = limpiar(x["title"]["rendered"]).replace("\n", " ")
        ccat = x.get("categories", [])
        tipo = next((CAT_TIPO[c] for c in ccat if c in CAT_TIPO), "Página del portal" if clase == "pagina" else "Entrada")
        etqs = [nom_tag.get(t, "") for t in x.get("tags", [])]
        texto = limpiar(raw)
        huella = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
        db.execute("INSERT INTO documentos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (doc_id, x["id"], clase, tipo, json.dumps([nom_cat.get(c, "") for c in ccat], ensure_ascii=False),
                    json.dumps(etqs, ensure_ascii=False), x["link"], x["slug"], titulo, x["date"], x["modified"], texto, huella, raw))
        db.execute("INSERT OR IGNORE INTO versiones VALUES (?,?,?,?)", (x["link"], x["modified"], huella, visto))

        # trámite: página de requisitos con «Lista de Pasos»
        if "/requisitos" in x["link"] and "Lista de Pasos" in _decodificados(raw):
            est = estructurar(raw)
            fam, var = familia_variante(titulo)
            db.execute("INSERT INTO tramites VALUES (?,?,?,?,?,?)", (doc_id, titulo, clave_familia(fam), var or fam, tipo, est["cita"]))
            db.execute("INSERT INTO tramites_fts VALUES (?,?,?,?)", (titulo, clave_familia(fam), " ".join(etqs), doc_id))
            for g in con_tipos(est["requisitos"]):
                db.executemany("INSERT INTO requisitos VALUES (?,?,?,?,?,?)",
                               [(doc_id, g["grupo"], g["tipo"], i, it, int(i in g["solo_juridica"])) for i, it in enumerate(g["items"])])
            db.executemany("INSERT INTO pasos VALUES (?,?,?)", [(doc_id, i, p) for i, p in enumerate(est["pasos"])])
            db.executemany("INSERT INTO oficinas VALUES (?,?,?)", [(doc_id, i, o) for i, o in enumerate(est["oficinas"])])
            n_tram += 1

        # formularios citados y normas
        cuenta = {}
        for m in RE_FORM.finditer(texto):
            n = str(int(m.group(1))); n = ALIAS_FORM.get(n, n); cuenta[n] = cuenta.get(n, 0) + 1
        db.executemany("INSERT INTO formularios_doc VALUES (?,?,?)", [(n, doc_id, c) for n, c in cuenta.items()])
        db.executemany("INSERT INTO normas VALUES (?,?,?,?)",
                       [(doc_id, nm["norma"], nm["articulo"], nm["cita"]) for nm in normas(texto, {})])

        # fragmentos para la búsqueda (las preguntas frecuentes, una por pregunta)
        if "mapa-de-sitio" in x["link"]:
            continue
        secs = secciones_faq(raw) if tipo == "Preguntas frecuentes" else []
        if not secs:
            if len(texto) < 250:
                continue
            secs = [("", t) for t in ventanas(texto)]
        k = 0
        for seccion, t0 in secs:
            for t in ventanas(t0):
                k += 1; fid = f"P{doc_id:04d}-{k:03d}"
                db.execute("INSERT INTO fragmentos VALUES (?,?,?,?)", (fid, doc_id, seccion, t))
                db.execute("INSERT INTO fragmentos_fts VALUES (?,?,?,?,?)", (titulo, seccion, " ".join(etqs), t, fid))
                n_frag += 1

    n_pdf, n_frag_pdf = agregar_pdfs(db, len(docs))
    n_frag += n_frag_pdf

    cat = json.load(open(RAIZ / "app/formularios.json", encoding="utf-8"))["formularios"]
    db.executemany("INSERT INTO formularios VALUES (?,?,?,?,?,?)",
                   [(n, e.get("nombre"), e.get("uso"), int(e["pago"]), e["fuente"], e.get("alias")) for n, e in cat.items()])
    for n in {r[0] for r in db.execute("SELECT num FROM formularios_doc")} - set(cat):   # citados sin nombre conocido
        db.execute("INSERT INTO formularios(num, pago) VALUES (?, NULL)", (n,))
    db.executemany("INSERT INTO info VALUES (?,?)", [("bajada", str(src)), ("bajado", visto), ("armado", __import__("time").strftime("%Y-%m-%dT%H:%M:%S"))])
    db.commit(); db.execute("VACUUM"); db.close()
    shutil.move(nueva, BASE)

    db = sqlite3.connect(BASE)
    q = lambda s: db.execute(s).fetchone()[0]
    print(f"{BASE}")
    pag = q("select count(*) from documentos where clase='pagina'")
    ent = q("select count(*) from documentos where clase='entrada'")
    fam = q("select count(distinct familia) from tramites")
    req = q("select count(*) from requisitos"); pas = q("select count(*) from pasos")
    frm = q("select count(*) from formularios")
    frm_n = q("select count(*) from formularios where nombre is not null or uso is not null")
    nor = q("select count(*) from normas"); arc = q("select count(*) from archivos"); ver = q("select count(*) from versiones")
    print(f"documentos {pag + ent} (páginas {pag}, entradas {ent}) · trámites {n_tram} en {fam} familias · requisitos {req} · "
          f"pasos {pas} · formularios {frm} ({frm_n} con nombre o uso) · normas citadas {nor} · fragmentos {n_frag} · "
          f"archivos {arc} · versiones {ver} · PDF con texto {n_pdf} ({n_frag_pdf} fragmentos)")


if __name__ == "__main__":
    main()
