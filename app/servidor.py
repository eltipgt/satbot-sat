"""Bot de consulta normativa (prototipo InnovaCon 2026 · H-03).
Arranque: .venv/bin/uvicorn servidor:app --app-dir app --host 127.0.0.1 --port 8840   (o deploy/iniciar.sh, que lee .env)"""
import json, os, sys, time
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buscador import Buscador
from ficha import Fichero
from variantes import Variantes
import dudas

RAIZ = Path(__file__).resolve().parent.parent
# registros de uso (bitácora, calificaciones, dudas): datos/ o SATBOT_REGISTROS; no van al repositorio
REGISTROS = Path(os.environ.get("SATBOT_REGISTROS", RAIZ / "datos"))
REGISTROS.mkdir(parents=True, exist_ok=True)
BITACORA = REGISTROS / "bitacora_consultas.jsonl"
UMBRAL_PUNTAJE, UMBRAL_COBERTURA = 10, 0.5

app = FastAPI(title="Consulta normativa al instante · prototipo")
bus = Buscador()
# buscador nuevo (buscador_nuevo.py) para la búsqueda abierta; SATBOT_BUSCADOR=viejo vuelve al anterior
os.environ.setdefault("HF_HUB_OFFLINE", "1")
bus_nuevo = None
CORPUS_NUEVO = None
# la búsqueda abierta pasa al buscador nuevo solo con SATBOT_ABIERTA=nuevo (cuando mida mejor que el anterior);
# mientras, el nuevo atiende la búsqueda dentro de las preguntas frecuentes
ABIERTA_NUEVO = os.environ.get("SATBOT_ABIERTA", "nuevo") == "nuevo"   # medido 24-nov: mejor o igual en los tres conjuntos


def _cargar_nuevo():
    """Se carga en segundo plano: el servidor atiende desde el arranque con el buscador anterior y cambia al terminar."""
    global bus_nuevo, CORPUS_NUEVO
    import glob
    for _ in range(4 * 60 * 3):                        # si otro proceso está calculando los vectores, se esperan (hasta 3 h)
        if glob.glob(str(RAIZ / "datos/vectores_*MiniLM*.npy")):
            break
        time.sleep(15)
    try:
        from buscador_nuevo import BuscadorNuevo
        b = BuscadorNuevo()
        CORPUS_NUEVO = {"fragmentos": len(b.frags), "documentos": len({f["url"] for f in b.frags}), "corte": "2026-11-23",
                        "pdf": len({f["url"] for f in b.frags if f["clase"] == "pdf"})}
        bus_nuevo = b
        print("buscador nuevo listo", flush=True)
    except Exception as e:                               # sin modelo o sin base: sigue el buscador anterior
        print("buscador nuevo no disponible:", repr(e), flush=True)


if os.environ.get("SATBOT_BUSCADOR", "nuevo") == "nuevo":
    __import__("threading").Thread(target=_cargar_nuevo, daemon=True).start()
fichero = Fichero()
variantes = Variantes(bus)   # preguntas de precisión por trámite (variantes.json)
DOCUMENTOS = len({f["doc_id"] for f in bus.frags})
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
# banco de 20 preguntas de prueba entregado por la SAT: no viene en el repositorio; sin él, /api/banco devuelve una lista vacía
_BANCO = Path(os.environ.get("SATBOT_BANCO", RAIZ / "evaluacion/banco_depurado.json"))
banco = json.load(open(_BANCO))["preguntas"] if _BANCO.exists() else []
# preguntas de prueba que se ofrecen en la página: las que dan trámite exacto, requisitos y propuesta clara (23 nov 2026)
CLARAS = {1, 4, 6, 10, 11, 12, 13, 18, 19}


class Consulta(BaseModel):
    pregunta: str
    tramite: str | None = None     # trámite fijado por la pregunta de precisión
    elecciones: dict = {}          # {id de pregunta: id de opción}
    abierta: bool = False          # «Ninguna de estas»: búsqueda abierta, sin variantes
    duda_id: str | None = None     # misma duda mientras el colaborador precisa variantes
    canal: str = ""                 # contact_center | ventanilla
    origen: str = ""                # «prueba» para marcar pruebas a mano
    pagina: str | None = None       # página de trámite elegida en «Opciones para…»: se arma su ficha directo
    faq: str | None = None          # página de la pregunta frecuente elegida en el desplegable: se responde con esa misma
    atencion: str | None = None     # atención en curso (hasta «Terminar consulta»): agrupa las dudas de una misma llamada


class Calificacion(BaseModel):
    pregunta: str
    fragmento: str
    util: bool


@app.get("/")
def inicio():
    return FileResponse(Path(__file__).parent / "static/index.html")


FORMULARIOS = json.load(open(Path(__file__).parent / "formularios.json", encoding="utf-8"))


@app.get("/api/formularios")
def ver_formularios():
    """Catálogo de formularios con nombre o uso tomado del corpus (catalogo_formularios.py)."""
    return FORMULARIOS


@app.get("/api/banco")
def ver_banco():
    return [{"no": p["no"], "literal": p["literal"], "tema": p["tema"], "clara": p["no"] in CLARAS} for p in banco]


_FAQ = _CLAVES = None


@app.get("/api/faq")
def ver_faq():
    """Preguntas frecuentes del portal (datos/sat_publico.sqlite): pregunta, subtema, página y enlace."""
    global _FAQ
    if _FAQ is None:
        import sqlite3
        c = sqlite3.connect(RAIZ / "datos/sat_publico.sqlite")
        vistos, out = set(), []
        for titulo, seccion, url in c.execute(
                "SELECT d.titulo, f.seccion, d.url FROM fragmentos f JOIN documentos d ON d.id=f.doc_id "
                "WHERE d.tipo='Preguntas frecuentes' AND f.seccion!='' ORDER BY d.id, f.id"):
            sub, _, preg = seccion.rpartition(" · ")
            preg = " ".join(preg.split())
            if preg and preg.lower() not in vistos:
                vistos.add(preg.lower())
                out.append({"p": preg, "s": sub, "t": titulo, "u": url})
        c.close()
        _FAQ = out
    return _FAQ


_TEXTOS = {}


def texto_completo(url, maximo=6000):
    """Texto completo de una página pública (datos/sat_publico.sqlite), con sus saltos de línea."""
    if url not in _TEXTOS:
        import sqlite3
        c = sqlite3.connect(RAIZ / "datos/sat_publico.sqlite")
        fila = c.execute("SELECT texto FROM documentos WHERE url=? AND clase!='pdf'", (url,)).fetchone()
        c.close()
        _TEXTOS[url] = (fila[0] or "")[:maximo] if fila else ""
    return _TEXTOS[url]


@app.get("/api/opciones")
def opciones(q: str = ""):
    """Palabra suelta («rtu», «placas») → trámites, consultas guiadas y preguntas frecuentes para elegir."""
    import re as _re
    from buscador import normal as _normal
    w = q.strip()[:60]
    if not w:
        return {"palabra": w, "tramites": [], "guiadas": [], "claves": []}
    nw = _normal(w)
    guiadas = [{"id": t["id"], "nombre": t["nombre"]} for t in variantes.tramites if _re.search(t["disparador"], nw)]
    # las palabras de persona («empresa», «persona jurídica») filtran, no buscan
    RX_PERS = r"\b(personas? (juridica|individual)e?s?|juridic[ao]s?|individual(es)?|empresas?|sociedad(es)?|s\.? ?a\.?|compania|cooperativa|asociacion|a mi nombre|a titulo personal|de una|para una|para un|de un|para|mi|su)\b"
    w_busca = _re.sub(r"\s+", " ", _re.sub(RX_PERS, " ", nw)).strip() or w
    tramites = bus_nuevo.opciones_tramite(w_busca) if bus_nuevo is not None else []
    if bus_nuevo is None:                                # mientras carga el buscador nuevo: la palabra en el título del trámite
        import sqlite3
        c = sqlite3.connect(RAIZ / "datos/sat_publico.sqlite")
        pal = [x for x in _re.findall(r"[a-z0-9]{3,}", w_busca)]
        if pal:
            filas = c.execute("""SELECT d.url, t.titulo, d.tipo, t.familia, t.variante, group_concat(DISTINCT r.tipo_persona)
                                 FROM tramites t JOIN documentos d ON d.id=t.doc_id LEFT JOIN requisitos r ON r.doc_id=t.doc_id GROUP BY d.id""").fetchall()
            for url, tit, canal, fam, var, tp in filas:
                if all(_re.search(rf"\b{x[:6]}", _normal(tit)) for x in pal):
                    tramites.append({"url": url, "titulo": tit, "canal": canal, "familia": fam, "variante": var,
                                     "personas": sorted(set((tp or "").split(",")) - {""})})
        c.close()
    import claves_faq
    kw = claves_faq.clave(w)
    def _en_frase(t):            # la palabra clave o su alias aparece en la frase (admite plural: «omiso» en «omisos»)
        t = claves_faq.clave(t)
        return len(t) >= 4 and _re.search(rf"\b{_re.escape(t)}", kw)
    claves = [{"i": i, "nombre": c["nombre"], "tipo": c["tipo"], "faqs": c["faqs"]} for i, c in enumerate(ver_claves())
              if kw and (claves_faq.clave(c["nombre"]) == kw or kw in [claves_faq.clave(a) for a in c.get("alias", [])]
                         or (len(kw) >= 4 and claves_faq.clave(c["nombre"]).startswith(kw))
                         or (c["tipo"] == "subtema" and (_en_frase(c["nombre"]) or any(_en_frase(a) for a in c.get("alias", [])))))][:4]
    return {"palabra": w, "tramites": tramites, "guiadas": guiadas, "claves": claves}


@app.get("/api/claves")
def ver_claves():
    """Biblioteca de palabras clave de las preguntas frecuentes (claves_faq.py)."""
    global _CLAVES
    if _CLAVES is None:
        import claves_faq
        _CLAVES = claves_faq.construir(ver_faq())
    return _CLAVES


@app.get("/api/populares")
def populares(n: int = 6):
    """Consultas reales que más se repiten (al menos dos dudas distintas), para la pantalla de inicio.
    Se dejan fuera las que traen datos tapados y las que nunca tuvieron respuesta."""
    import sqlite3
    try:
        c = sqlite3.connect(dudas.BASE)
        filas = c.execute("""SELECT consulta, COUNT(*) n, SUM(resultado NOT IN ('sin_respaldo','sin_fuente')) ok FROM dudas
                             WHERE origen='real' GROUP BY lower(trim(consulta)) HAVING n >= 2 ORDER BY n DESC""").fetchall()
        c.close()
    except Exception:
        return []
    out = [{"q": q.strip(), "n": k} for q, k, ok in filas if ok and "[" not in q and len(q) <= 80]
    return out[:n]


@app.get("/api/faq/buscar")
def buscar_faq(q: str = ""):
    """Preguntas frecuentes ordenadas por parecido con lo escrito (palabras y significado). Devuelve índices de /api/faq."""
    q = q.strip()[:300]
    if len(q) < 3 or bus_nuevo is None:
        return []
    pos = {x["p"].lower(): i for i, x in enumerate(ver_faq())}
    out = []
    for r in bus_nuevo.buscar_faq(q, k=40):
        i = pos.get(" ".join(r["p"].split()).lower())
        if i is not None:
            out.append({"i": i, "similitud": r["similitud"]})
    return out


# ---------- voz: el audio se transcribe en memoria y no se guarda ----------
_VOZ = None
_voz_lock = __import__("threading").Lock()
PISTA_VOZ = ("Consulta a la SAT de Guatemala sobre NIT, RTU, FEL, DTE, DUCA, IVA, ISR, ISO, IPRIMA, SOFI, Agencia Virtual, "
             "Declaraguate, formulario SAT-2000, solvencia fiscal, cese de actividades, traspaso de vehículo, placas.")


def _decodificar(datos):
    """Audio del navegador (webm/opus, mp4, wav) → 16 kHz mono en float32, como lo espera Whisper."""
    import io, av, numpy as np
    trozos = []
    with av.open(io.BytesIO(datos), mode="r") as c:
        res = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for fr in c.decode(c.streams.audio[0]):
            trozos += [x.to_ndarray() for x in res.resample(fr)]
        trozos += [x.to_ndarray() for x in res.resample(None)]
    return (np.concatenate(trozos, axis=1).flatten().astype(np.float32) / 32768.0) if trozos else np.zeros(0, np.float32)


@app.post("/api/voz")
async def voz(request: Request):
    import io
    datos = await request.body()
    if not datos or len(datos) > 3_000_000:
        return Response("audio vacío o demasiado largo", status_code=400)
    def transcribir():
        global _VOZ
        with _voz_lock:
            if _VOZ is None:
                from faster_whisper import WhisperModel
                _VOZ = WhisperModel(os.environ.get("SATBOT_VOZ", "small"), device="cpu", compute_type="int8", cpu_threads=4)
            t = time.time()
            seg, info = _VOZ.transcribe(_decodificar(datos), language="es", beam_size=3, vad_filter=True, initial_prompt=PISTA_VOZ)
            texto = " ".join(x.text.strip() for x in seg).strip()
            return {"texto": texto, "segundos_audio": round(info.duration, 1), "ms": round((time.time() - t) * 1000)}
    from starlette.concurrency import run_in_threadpool
    try:
        return await run_in_threadpool(transcribir)
    except Exception as e:
        return Response(f"no se pudo transcribir: {type(e).__name__}", status_code=422)


def faq_fija(pregunta, url):
    """Fragmento(s) de la pregunta frecuente `pregunta` en la página `url`, unidos si la respuesta quedó partida."""
    if bus_nuevo is None or not url.startswith("https://portal.sat.gob.gt/"):
        return None
    import claves_faq
    k = claves_faq.clave(pregunta)
    fr = [f for f in bus_nuevo.frags if f["url"] == url and f["tipo"] == "Preguntas frecuentes"
          and claves_faq.clave(" ".join(f["seccion"].split()).rpartition(" · ")[2]) == k]
    if not fr:
        return None
    texto = fr[0]["texto"]
    for f in fr[1:]:                          # los trozos se solapan: se quita lo repetido al unirlos
        b = f["texto"]
        k = next((k for k in range(min(len(texto), len(b), 1500), 19, -1) if texto.endswith(b[:k])), 0)
        texto += ("" if k else "\n") + b[k:]
    return {**fr[0], "texto": texto, "cobertura": 1.0, "confiable": True}


@app.post("/api/consultar")
def consultar(c: Consulta, request: Request = None):
    t = time.time()
    incidencia = bus.es_incidencia(c.pregunta)
    precision, tramite_url = None, None
    det = None if (c.abierta or c.pagina) else variantes.detectar(c.pregunta, c.tramite, c.elecciones)
    vistos = set()
    while det:
        vistos.add(det["tramite"])
        precision = {**det, "resultado": None}
        if not det["completo"]:
            break
        r = variantes.resolver(det["tramite"], det["elecciones"], c.pregunta)
        if r["accion"] == "ir_a" and r["tramite"] not in vistos:
            det = variantes.detectar(c.pregunta, r["tramite"], {})
            continue
        precision["resultado"] = r
        break
    resultado = (precision or {}).get("resultado")
    if precision and not resultado:                      # falta elegir: solo se devuelve la pregunta de precisión
        res, confiable, ficha = [], False, None
    elif resultado and resultado["accion"] == "respuesta" and resultado["fuentes"]:
        res, confiable = resultado["fuentes"], True     # solo las páginas de la variante elegida
        tramite_url = resultado["paginas"][0]
        ficha = fichero.armar(c.pregunta, res, True, incidencia, tramite_url=tramite_url)
    elif resultado:                                      # ley no disponible, escalar, interno o sin fuente
        res, confiable, ficha = [], False, None
    elif c.pagina and c.pagina.startswith("https://portal.sat.gob.gt/"):   # trámite elegido de la lista de opciones
        res = variantes.fragmentos([c.pagina], c.pregunta)
        if not res and bus_nuevo is not None:
            res = [{**f, "puntaje": 1.0, "cobertura": 0.0} for f in bus_nuevo.frags if f["url"] == c.pagina][:1]
        confiable = bool(res)
        ficha = fichero.armar(c.pregunta, res, confiable, incidencia, tramite_url=c.pagina) if res else None
    elif c.faq and (fija := faq_fija(c.pregunta, c.faq)):   # pregunta frecuente elegida: su respuesta, sin volver a buscar
        otros = [x for x in (bus_nuevo.buscar(c.pregunta, k=5) if bus_nuevo is not None else []) if x["url"] != c.faq][:4]
        res = [{**fija, "puntaje": max([1.0] + [x["puntaje"] for x in otros]) * 2}] + otros
        confiable = True
        ficha = fichero.armar(c.pregunta, res, True, incidencia)
    else:                                                # sin trámite reconocido: búsqueda abierta
        if bus_nuevo is not None and ABIERTA_NUEVO:
            res = bus_nuevo.buscar(c.pregunta, k=5)
            confiable = bool(res) and res[0]["confiable"]
        else:
            res = bus.buscar(c.pregunta, k=5)
            confiable = bool(res) and res[0]["puntaje"] >= UMBRAL_PUNTAJE and res[0]["cobertura"] >= UMBRAL_COBERTURA
        ficha = fichero.armar(c.pregunta, res, confiable, incidencia)   # extracción y plantilla, sin IA generativa
    if ficha and not ficha.get("tramite") and ficha.get("principal"):   # fuente que no es trámite: su texto completo, en líneas
        ref = ficha["principal"].get("ref"); top = next((x for x in res if x.get("id") == ref), None)
        if top and top.get("tipo") != "Preguntas frecuentes":
            completo = texto_completo(ficha["principal"]["url"])
            if completo:
                ficha["texto_fuente"] = completo
    if resultado and resultado.get("fuentes"):
        resultado = {**resultado, "fuentes": [f["id"] for f in resultado["fuentes"]]}
        precision["resultado"] = resultado
    ms = round((time.time() - t) * 1000, 1)
    salida = {"pregunta": c.pregunta, "ms": ms, "incidencia": incidencia, "confiable": confiable, "resultados": res,
              "ficha": ficha, "precision": precision,
              "corpus": CORPUS_NUEVO if bus_nuevo is not None and ABIERTA_NUEVO and not precision else {"fragmentos": len(bus.frags), "documentos": DOCUMENTOS, "corte": "2026-11-23"}}
    # registro de dudas: una fila por duda; origen «real» solo si llegó por la dirección pública (nginx agrega X-Forwarded-For)
    publico = bool(request and request.headers.get("x-forwarded-for"))
    origen = "prueba" if c.origen == "prueba" else ("real" if publico else "interno")
    if precision and not resultado:
        estado_duda = "precisando"
    elif resultado:
        estado_duda = "respondida" if resultado["accion"] == "respuesta" and ficha else resultado["accion"]
    else:
        estado_duda = "respondida_abierta" if confiable else "sin_respaldo"
    pag = (ficha or {}).get("tramite") or (ficha or {}).get("principal") or {}
    duda_id = c.duda_id or dudas.nueva_id()
    try:
        dudas.registrar(duda_id, origen, c.canal, c.pregunta, (precision or {}).get("tramite"), (precision or {}).get("nombre"),
                        (precision or {}).get("elecciones"), estado_duda, pag.get("titulo"), pag.get("url"), ms, c.abierta,
                        (c.atencion or "")[:32] or None)
    except Exception as e:      # el registro nunca debe impedir la respuesta
        print("dudas:", e)
    salida["duda_id"] = duda_id
    with open(BITACORA, "a") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "pregunta": dudas.tapar(c.pregunta), "ms": ms, "origen": origen,
                            "tramite": (precision or {}).get("tramite"), "elecciones": (precision or {}).get("elecciones"),
                            "confiable": confiable, "top": [r["id"] for r in res[:3]]}, ensure_ascii=False) + "\n")
    return salida


class Evento(BaseModel):
    duda_id: str
    tipo: str                      # copio | califico
    valor: bool | None = None


@app.post("/api/evento")
def registrar_evento(e: Evento):
    if e.tipo in ("copio", "califico"):
        dudas.evento(e.duda_id, e.tipo, e.valor)
    return {"ok": True}


class Cierre(BaseModel):
    id: str
    operador: str = ""
    desenlace: str = ""
    nota: str = ""
    consulta: str = ""
    ruta: list = []
    dudas: list = []
    req_marcados: int = 0
    req_total: int = 0
    req_lista: list = []
    casos_abiertos: int = 0
    copio: int = 0
    duracion_s: int = 0
    pagina: str = ""
    pagina_url: str = ""
    origen: str = ""


@app.post("/api/cierre")
def cerrar_atencion(a: Cierre, request: Request = None):
    """«Terminar consulta»: la ruta completa del colaborador queda para el analista en «Dudas registradas»."""
    publico = bool(request and request.headers.get("x-forwarded-for"))
    origen = "prueba" if a.origen == "prueba" else ("real" if publico else "interno")
    dudas.cerrar({**a.model_dump(), "id": a.id[:32]}, origen)
    return {"ok": True}


# «Dudas registradas» guarda rutas y códigos de operador: se entra con la clave SATBOT_CLAVE_DUDAS o, si no está,
# con la del archivo SATBOT_CLAVE_DUDAS_ARCHIVO (por defecto datos/clave_dudas.txt, que se crea al primer arranque)
CLAVE_DUDAS_F = Path(os.environ.get("SATBOT_CLAVE_DUDAS_ARCHIVO", REGISTROS / "clave_dudas.txt"))
if not os.environ.get("SATBOT_CLAVE_DUDAS") and not CLAVE_DUDAS_F.exists():
    import secrets
    CLAVE_DUDAS_F.parent.mkdir(parents=True, exist_ok=True)
    CLAVE_DUDAS_F.write_text(secrets.token_urlsafe(9) + "\n"); CLAVE_DUDAS_F.chmod(0o600)
CLAVE_DUDAS = os.environ.get("SATBOT_CLAVE_DUDAS") or CLAVE_DUDAS_F.read_text().strip()
PEDIR_CLAVE = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dudas registradas</title><body style="font-family:system-ui,sans-serif;background:#f6f8fb;color:#0b2540;display:grid;place-items:center;min-height:90vh">
<form method="get" style="background:#fff;border:1px solid #d5dee8;border-radius:14px;padding:24px;max-width:340px;width:100%">
<h1 style="font-size:20px;margin:0 0 6px">Dudas registradas</h1><p style="font-size:14px;color:#5a6b7d;margin:0 0 14px">Acceso para el análisis de datos.</p>
<input name="clave" type="password" placeholder="Clave" autofocus style="width:100%;box-sizing:border-box;padding:9px 12px;border:1px solid #c3cfdb;border-radius:9px;font-size:15px">
<button style="margin-top:10px;width:100%;padding:9px;border:0;border-radius:9px;background:#1560a8;color:#fff;font-weight:600;font-size:15px">Entrar</button>
</form></body></html>"""


def _autorizado(request, clave):
    import hmac
    dada = clave or request.cookies.get("dudas_clave") or ""
    return hmac.compare_digest(dada, CLAVE_DUDAS)


def _con_cookie(resp, clave):
    if clave:
        resp.set_cookie("dudas_clave", clave, httponly=True, samesite="lax", max_age=60 * 60 * 24 * 30)
    return resp


@app.get("/dudas")
def pagina_dudas(request: Request, clave: str = ""):
    if not _autorizado(request, clave):
        return Response(PEDIR_CLAVE, media_type="text/html", status_code=401 if clave else 200)
    return _con_cookie(FileResponse(Path(__file__).parent / "static/dudas.html"), clave)


@app.get("/api/dudas")
def ver_dudas(request: Request, origen: str = "real", clave: str = ""):
    if not _autorizado(request, clave):
        return Response('{"detail":"clave"}', media_type="application/json", status_code=401)
    return dudas.resumen(origen if origen in ("real", "interno", "prueba", "todas") else "real")


@app.get("/api/dudas.xlsx")
def bajar_dudas(request: Request, origen: str = "real", clave: str = ""):
    if not _autorizado(request, clave):
        return Response('{"detail":"clave"}', media_type="application/json", status_code=401)
    datos = dudas.excel(origen if origen in ("real", "interno", "prueba", "todas") else "real")
    return Response(datos, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="dudas_satbot_{origen}.xlsx"'})


@app.post("/api/calificar")
def calificar(c: Calificacion):
    with open(REGISTROS / "calificaciones.jsonl", "a") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), **c.model_dump()}, ensure_ascii=False) + "\n")
    return {"ok": True}
