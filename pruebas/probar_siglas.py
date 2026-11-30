"""Revisa las opciones (/api/opciones) de cada sigla y palabra frecuente: que no se ofrezcan trámites ajenos.

    python3 pruebas/probar_siglas.py      (con el servidor en marcha; SATBOT_URL, por defecto http://127.0.0.1:8840)

Cada caso dice qué debe nombrar el título de cada trámite ofrecido (o que no haya ninguno) y qué consulta guiada debe salir.
"""
import json, os, re, sys, unicodedata, urllib.parse, urllib.request
URL = os.environ.get("SATBOT_URL", "http://127.0.0.1:8840").rstrip("/") + "/api/"

def n(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c))

CASOS = {  # palabra: (regex que debe cumplir el título de CADA trámite, o None = no debe haber trámites; guiada esperada; mínimo de trámites)
    "FEL": (None, "fel", 0), "DTE": (None, "fel", 0), "SOFI": (None, "solvencia", 0), "OEA": (None, None, 0),
    "CUI": (None, "consulta_nit", 0), "DUCA": (r"duca|declaracion unica|aduan", None, 0), "ISO": (r"solidaridad|\biso\b", "iso", 0),
    "NIT": (r"\bnit\b|inscripcion|actualizacion|rectificacion|primera", None, 8),
    "RTU": (r"actualiz|ratific|inscrip|rtu|registro", "actualizar_rtu", 10),
    "IVA": (r"\biva\b|valor agregado|impuesto", None, 5), "ISR": (r"\bisr\b|sobre la renta|impuesto", None, 5),
    "placas": (r"placa|distintivo", None, 3), "traspaso": (r"traspas", "traspaso", 5), "cita": (r"\bcita", None, 0),
    "solvencia": (r"solvencia", "solvencia", 0), "fideicomiso": (r"fideicomis", None, 2), "contador": (r"contador", "contador", 2),
}
CLAVE_ESPERADA = {"consultar omisos": "Verificador Integrado", "omisos": "Verificador Integrado", "ver mis omisos": "Verificador Integrado"}
for w in CLAVE_ESPERADA:
    CASOS.setdefault(w, (None, None, 0))
mal = 0
for w, (rx, guiada, minimo) in CASOS.items():
    o = json.load(urllib.request.urlopen(URL + "opciones?q=" + urllib.parse.quote(w)))
    T = [t["titulo"] for t in o["tramites"]]; G = [g["id"] for g in o["guiadas"]]
    fallas = []
    if rx is None and T: fallas.append(f"no debía ofrecer trámites: {T[:3]}")
    if rx: fallas += [f"ajeno: {t[:60]}" for t in T if not re.search(rx, n(t))]
    if len(T) < minimo: fallas.append(f"solo {len(T)} trámites (mínimo {minimo})")
    if guiada and guiada not in G: fallas.append(f"falta la consulta guiada {guiada}")
    if w in CLAVE_ESPERADA and CLAVE_ESPERADA[w] not in [c["nombre"] for c in o["claves"]]:
        fallas.append(f"falta la palabra clave {CLAVE_ESPERADA[w]}")
    mal += bool(fallas)
    print(("✘ " if fallas else "✓ ") + f"{w:12} trámites {len(T):3} · guiadas {G}" + ("".join("\n     " + f for f in fallas[:5])))
print(f"\n{len(CASOS) - mal}/{len(CASOS)} sin trámites ajenos")
sys.exit(1 if mal else 0)
