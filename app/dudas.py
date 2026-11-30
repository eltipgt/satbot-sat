"""Registro de dudas del buscador (23 nov 2026): una fila por duda, no por clic. Va en datos/dudas.sqlite.

- Una duda empieza cuando el colaborador escribe una consulta nueva; las elecciones de variantes, «buscar en todo el
  portal», copiar requisitos y calificar se suman a la misma fila.
- origen: «real» (llegó por la dirección pública), «interno» (desde el propio servidor: pruebas y capturas) o «prueba».
- canal: contact center u oficina/agencia, si el colaborador lo eligió en la página.
- Antes de guardar se tapan NIT, DPI/CUI, teléfonos y correos. Los nombres de personas no se pueden tapar con seguridad.
"""
import json, re, sqlite3, threading, time, uuid
from collections import Counter
from pathlib import Path

import os
RAIZ = Path(__file__).resolve().parent.parent
BASE = Path(os.environ.get("SATBOT_REGISTROS", RAIZ / "datos")) / "dudas.sqlite"
ESQUEMA = """CREATE TABLE IF NOT EXISTS dudas(
  id TEXT PRIMARY KEY, inicio TEXT, ultima TEXT, origen TEXT, canal TEXT, consulta TEXT,
  tramite TEXT, tramite_nombre TEXT, elecciones TEXT, resultado TEXT, pagina TEXT, pagina_url TEXT,
  pasos INTEGER, ms_total REAL, abierta INTEGER DEFAULT 0, copio INTEGER DEFAULT 0, califico INTEGER)"""
ESQUEMA_AT = """CREATE TABLE IF NOT EXISTS atenciones(
  id TEXT PRIMARY KEY, inicio TEXT, fin TEXT, origen TEXT, operador TEXT, desenlace TEXT, nota TEXT, consulta TEXT,
  ruta TEXT, dudas TEXT, req_marcados INTEGER, req_total INTEGER, req_lista TEXT, casos_abiertos INTEGER, copio INTEGER,
  duracion_s INTEGER, pagina TEXT, pagina_url TEXT)"""
DESENLACES = {"resuelta": "Resuelta", "no_resuelta": "No resuelta", "escalada": "Se escaló"}
RESULTADOS = {  # texto para la página «Dudas»
    "respondida": "Respondida con la página exacta",
    "respondida_abierta": "Respondida con búsqueda en todo el portal",
    "precisando": "Quedó a medias: faltó elegir la variante",
    "ley_no_disponible": "La respuesta está en una ley que el portal no deja descargar",
    "escalar": "Falla de sistema: se indicó escalar",
    "interno": "Requiere el sistema interno de la SAT",
    "sin_fuente": "Sin fuente pública",
    "sin_respaldo": "Sin respaldo: ninguna fuente coincide con claridad",
}
SIN_RESPUESTA = ("precisando", "ley_no_disponible", "sin_fuente", "sin_respaldo")
TAPAR = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[correo]"),
    (re.compile(r"\b\d{4}\s?\d{5}\s?\d{4}\b"), "[DPI]"),
    (re.compile(r"\b\d{5,9}\s?-?\s?[\dkK]\b"), "[NIT]"),
    (re.compile(r"\b(?:\+?502\s?)?\d{4}[\s-]?\d{4}\b"), "[teléfono]"),
]
_lock = threading.Lock()


def tapar(t: str) -> str:
    for rx, rep in TAPAR:
        t = rx.sub(rep, t)
    return t.strip()[:500]


def _db():
    BASE.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(BASE, timeout=10)
    c.execute(ESQUEMA); c.execute(ESQUEMA_AT)
    if "atencion" not in [r[1] for r in c.execute("PRAGMA table_info(dudas)")]:
        c.execute("ALTER TABLE dudas ADD COLUMN atencion TEXT")      # atención («Terminar consulta») a la que pertenece la duda
    return c


def nueva_id():
    return uuid.uuid4().hex[:16]


def registrar(duda_id, origen, canal, consulta, tramite, tramite_nombre, elecciones, resultado, pagina, pagina_url, ms, abierta, atencion=None):
    ahora = time.strftime("%Y-%m-%dT%H:%M:%S")
    with _lock, _db() as c:
        fila = c.execute("SELECT pasos, ms_total FROM dudas WHERE id=?", (duda_id,)).fetchone()
        if fila:
            c.execute("""UPDATE dudas SET ultima=?, canal=COALESCE(NULLIF(?,''),canal), tramite=?, tramite_nombre=?, elecciones=?,
                         resultado=?, pagina=?, pagina_url=?, pasos=pasos+1, ms_total=ms_total+?, abierta=MAX(abierta,?) WHERE id=?""",
                      (ahora, canal, tramite, tramite_nombre, json.dumps(elecciones or {}, ensure_ascii=False), resultado,
                       pagina, pagina_url, ms, int(abierta), duda_id))
            if atencion:
                c.execute("UPDATE dudas SET atencion=? WHERE id=?", (atencion, duda_id))
        else:
            c.execute("INSERT INTO dudas(id,inicio,ultima,origen,canal,consulta,tramite,tramite_nombre,elecciones,resultado,pagina,"
                      "pagina_url,pasos,ms_total,abierta) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)",
                      (duda_id, ahora, ahora, origen, canal, tapar(consulta), tramite, tramite_nombre,
                       json.dumps(elecciones or {}, ensure_ascii=False), resultado, pagina, pagina_url, ms, int(abierta)))
            if atencion:
                c.execute("UPDATE dudas SET atencion=? WHERE id=?", (atencion, duda_id))


def evento(duda_id, tipo, valor=None):
    with _lock, _db() as c:
        if tipo == "copio":
            c.execute("UPDATE dudas SET copio=copio+1 WHERE id=?", (duda_id,))
        elif tipo == "califico":
            c.execute("UPDATE dudas SET califico=? WHERE id=?", (1 if valor else 0, duda_id))


def cerrar(a, origen):
    """Guarda una atención terminada por el colaborador: ruta completa, desenlace y lo que marcó. La nota va tapada."""
    ahora = time.strftime("%Y-%m-%dT%H:%M:%S")
    ruta = [{"t": tapar(str(p.get("t", "")))[:60], "v": tapar(str(p.get("v", "")))[:200], "s": int(p.get("s") or 0)} for p in (a.get("ruta") or [])][:80]
    inicio = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - int(a.get("duracion_s") or 0)))
    with _lock, _db() as c:
        c.execute("INSERT OR REPLACE INTO atenciones VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (a["id"], inicio, ahora, origen, tapar(a.get("operador") or "")[:40], a.get("desenlace") if a.get("desenlace") in DESENLACES else "",
                   tapar(a.get("nota") or ""), tapar(a.get("consulta") or ""), json.dumps(ruta, ensure_ascii=False),
                   json.dumps((a.get("dudas") or [])[:50]), int(a.get("req_marcados") or 0), int(a.get("req_total") or 0),
                   json.dumps([tapar(str(x))[:160] for x in (a.get("req_lista") or [])][:40], ensure_ascii=False),
                   int(a.get("casos_abiertos") or 0), int(a.get("copio") or 0), int(a.get("duracion_s") or 0),
                   (a.get("pagina") or "")[:200], (a.get("pagina_url") or "")[:300]))


def _atenciones(origen):
    with _db() as c:
        c.row_factory = sqlite3.Row
        q = "SELECT * FROM atenciones" + ("" if origen == "todas" else " WHERE origen=?") + " ORDER BY fin DESC"
        filas = [dict(r) for r in c.execute(q, () if origen == "todas" else (origen,))]
        q2 = "SELECT COUNT(DISTINCT atencion) FROM dudas WHERE atencion IS NOT NULL AND atencion NOT IN (SELECT id FROM atenciones)"
        sin = c.execute(q2 + ("" if origen == "todas" else " AND origen=?"), () if origen == "todas" else (origen,)).fetchone()[0]
    for f in filas:
        f["ruta"] = json.loads(f["ruta"] or "[]"); f["req_lista"] = json.loads(f["req_lista"] or "[]")
        f["desenlace_texto"] = DESENLACES.get(f["desenlace"], "Sin indicar")
    return filas, sin


def ruta_texto(ruta):
    return " → ".join(f"{p['t']}: {p['v']} ({p['s'] // 60}:{p['s'] % 60:02d})" for p in ruta)


def _filas(origen):
    with _db() as c:
        c.row_factory = sqlite3.Row
        if origen == "todas":
            return [dict(r) for r in c.execute("SELECT * FROM dudas ORDER BY inicio DESC")]
        return [dict(r) for r in c.execute("SELECT * FROM dudas WHERE origen=? ORDER BY inicio DESC", (origen,))]


def _clave(t):
    import unicodedata
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9 ]+", "", re.sub(r"\s+", " ", t)).strip()


def resumen(origen="real"):
    F = _filas(origen)
    n = len(F)
    por_res = Counter(f["resultado"] for f in F)
    frec = Counter(); ejemplo = {}
    for f in F:
        k = _clave(f["consulta"]); frec[k] += 1; ejemplo.setdefault(k, f["consulta"])
    sinr = [f for f in F if f["resultado"] in SIN_RESPUESTA]
    sin_frec = Counter(_clave(f["consulta"]) for f in sinr)
    cal = [f["califico"] for f in F if f["califico"] is not None]
    return {
        "origen": origen, "total": n,
        "respondidas": sum(v for k, v in por_res.items() if k.startswith("respondida")),
        "sin_respuesta": len(sinr),
        "por_resultado": [{"resultado": k, "texto": RESULTADOS.get(k, k), "dudas": v} for k, v in por_res.most_common()],
        "frecuentes": [{"consulta": ejemplo[k], "veces": v} for k, v in frec.most_common(15)],
        "sin_respuesta_lista": [{"consulta": ejemplo[k], "veces": v,
                                 "resultado": RESULTADOS.get(next(f["resultado"] for f in sinr if _clave(f["consulta"]) == k), "")}
                                for k, v in sin_frec.most_common(20)],
        "tramites": [{"tramite": k, "dudas": v} for k, v in Counter(f["tramite_nombre"] for f in F if f["tramite_nombre"]).most_common(12)],
        "canal": dict(Counter(f["canal"] or "sin indicar" for f in F)),
        "calificaciones": {"si": sum(cal), "no": len(cal) - sum(cal)},
        "copiaron": sum(1 for f in F if f["copio"]),
        "ultimas": [{k: f[k] for k in ("inicio", "consulta", "tramite_nombre", "resultado", "canal")} | {"resultado_texto": RESULTADOS.get(f["resultado"], f["resultado"])}
                    for f in F[:25]],
        "origenes": dict(Counter(f["origen"] for f in _filas("todas"))),
        "atenciones": _resumen_atenciones(origen),
    }


def _resumen_atenciones(origen):
    A, sin = _atenciones(origen)
    dur = sorted(a["duracion_s"] for a in A)
    return {"terminadas": len(A), "sin_terminar": sin,
            "por_desenlace": dict(Counter(a["desenlace_texto"] for a in A)),
            "mediana_s": dur[len(dur) // 2] if dur else None,
            "lista": [{k: a[k] for k in ("id", "inicio", "fin", "operador", "desenlace_texto", "nota", "consulta", "ruta", "req_marcados",
                                         "req_total", "req_lista", "casos_abiertos", "copio", "duracion_s", "pagina", "pagina_url")} for a in A[:60]]}


def excel(origen="real"):
    import io, openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Dudas"
    cols = [("inicio", "Fecha y hora", 19), ("canal", "Canal", 16), ("consulta", "Consulta (datos tapados)", 60),
            ("tramite_nombre", "Trámite", 32), ("resultado", "Resultado", 40), ("pagina", "Página usada", 45),
            ("pasos", "Pasos", 7), ("copio", "Copió requisitos", 10), ("califico", "¿Le sirvió?", 10), ("origen", "Origen", 9)]
    ws.append([c[1] for c in cols])
    for f in _filas(origen):
        fila = dict(f); fila["resultado"] = RESULTADOS.get(f["resultado"], f["resultado"])
        fila["califico"] = {1: "Sí", 0: "No"}.get(f["califico"], "")
        ws.append([fila.get(c[0]) for c in cols])
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = c[2]
        ws.cell(1, i).font = Font(bold=True, color="FFFFFF"); ws.cell(1, i).fill = PatternFill("solid", fgColor="093758")
    for r in ws.iter_rows(min_row=2):
        for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    # atenciones terminadas: una fila por atención, con la ruta completa
    wa = wb.create_sheet("Atenciones")
    ca = [("fin", "Terminada", 19), ("operador", "Operador", 12), ("desenlace_texto", "Desenlace", 13), ("consulta", "Consulta inicial", 40),
          ("ruta_t", "Ruta (min:seg desde el inicio)", 90), ("pagina", "Ficha final", 40), ("req", "Requisitos marcados", 12),
          ("casos_abiertos", "Casos especiales abiertos", 11), ("copio", "Copió", 7), ("dur", "Duración", 9), ("nota", "Nota (datos tapados)", 40)]
    wa.append([c[1] for c in ca])
    for a in _atenciones(origen)[0]:
        a = dict(a); a["ruta_t"] = ruta_texto(a["ruta"]); a["req"] = f'{a["req_marcados"]} de {a["req_total"]}' if a["req_total"] else ""
        a["dur"] = f'{a["duracion_s"] // 60}:{a["duracion_s"] % 60:02d}'
        wa.append([a.get(c[0]) for c in ca])
    for i, c in enumerate(ca, 1):
        wa.column_dimensions[openpyxl.utils.get_column_letter(i)].width = c[2]
        wa.cell(1, i).font = Font(bold=True, color="FFFFFF"); wa.cell(1, i).fill = PatternFill("solid", fgColor="093758")
    for r in wa.iter_rows(min_row=2):
        for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
    wa.freeze_panes = "A2"
    b = io.BytesIO(); wb.save(b); return b.getvalue()
