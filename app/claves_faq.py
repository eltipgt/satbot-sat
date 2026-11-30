"""Biblioteca de palabras clave para las preguntas frecuentes del portal (24 nov 2026).

Cada palabra clave apunta a las preguntas frecuentes que trata. Sale de:
- subtemas del portal (83; los repetidos entre páginas se juntan), y el tema de la página cuando no hay subtema;
- siglas que aparecen en las preguntas o sus respuestas (lista cerrada SIGLAS: se dejan fuera códigos de documentos);
- formularios SAT-#### citados, con su nombre cuando el catálogo lo tiene;
- alias del habla diaria (ALIAS): frases con que se suele preguntar, apuntando a un subtema del portal.
"""
import json, re, sqlite3, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SIGLAS = ["IVA", "FEL", "NIT", "DTE", "DUCA", "ISR", "RTU", "DPI", "CUI", "RECAUCA", "CAUCA", "EPSME", "COMIECO", "FYDUCA",
          "ISO", "ISCV", "FISEL", "CSV", "OEA", "TLC", "IUSI", "RENAP", "IDP", "IPRIMA", "XML", "SIECA", "DUA", "SEADEX",
          "ZDEEP", "ZOLIC", "CAFTA", "SOFI", "CAIS", "DEIC", "QR"]
ALIAS = {
    "Cese de Actividades": ["cerrar NIT", "cancelar NIT", "dar de baja el NIT", "cerrar negocio", "fallecimiento"],
    "FEL": ["factura electrónica", "facturar", "facturas", "certificador"],
    "Declaraguate": ["declarar", "declaración en línea", "boleta de pago"],
    "RTU": ["actualizar datos", "cambio de dirección", "domicilio fiscal", "registro tributario"],
    "Agencia Virtual": ["contraseña", "usuario", "cambio de correo"],
    "Cita": ["agendar", "turno"],
    "Consulta de Incumplimiento": ["multa", "infracción", "sanción"],
    "Verificador Integrado": ["omiso", "omisos", "consultar omisos", "ver omisos", "incumplimientos"],
    "SOFI": ["solvencia fiscal", "constancia de solvencia"],
    "Facilidades de Pago": ["convenio de pago", "pagar en cuotas"],
    "Impuesto de Circulación": ["calcomanía", "impuesto del carro"],
    "Traspaso por Notario": ["traspaso", "vender carro", "comprar carro"],
    "Vehículos": ["carro", "placas", "tarjeta de circulación"],
    "Terceros Autorizados": ["gestor", "tramitador", "mandatario"],
    "Declaración Jurada Regional de Viajero": ["viajero", "equipaje", "aeropuerto"],
    "Marchamo Electrónico": ["marchamo", "precinto"],
    "ISR en Relación de Dependencia": ["asalariado", "empleado"],
    "Pago de IVA Pequeño Contribuyente": ["pequeño contribuyente"],
    "Defraudación y Contrabando Aduaneros": ["contrabando"],
    "Información Pública": ["acceso a la información"],
    "Opiniones vinculantes": ["consulta vinculante"],
}
# categorías para recorrer las palabras clave: salen del tema de la página de preguntas frecuentes del portal
CATEGORIAS = [("Aduanas", ["Temas Aduaneros"]),
              ("Impuestos y declaraciones", ["Cumplimiento Tributario", "Declaraguate"]),
              ("Contribuyentes especiales", ["Contribuyentes Especiales"]),
              ("Vehículos", ["Temas de Vehículos"]),
              ("Agencia Virtual y gestiones en línea", ["Gestiones en Línea"]),
              ("NIT y RTU", ["Información de Contribuyentes"]),
              ("Jurídico", ["Temas Jurídicos"]),
              ("Sector agropecuario", ["Decreto 31-2024"])]
# nombre de palabra clave → categoría, cuando la mayoría de sus preguntas no la ubica donde un operador la buscaría
CATEGORIA_FIJA = {"Cese de Actividades": "NIT y RTU", "Actualización y Ratificación de Datos en RTU Digital": "NIT y RTU",
                  "NIT": "NIT y RTU", "RTU": "NIT y RTU",
                  "IPRIMA": "Vehículos", "Vehículos Marítimos": "Vehículos", "Pago de Impuesto de Vehículos Aéreos": "Vehículos"}


def categoria_de_tema(t):
    for nombre, temas in CATEGORIAS:
        if any(t.startswith(x) for x in temas):
            return nombre
    return None


def clave(t):
    t = unicodedata.normalize("NFKD", (t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", "".join(c for c in t if not unicodedata.combining(c)))).strip()


def construir(faq, base=RAIZ / "datos/sat_publico.sqlite"):
    """faq: lista de /api/faq ({p, s, t, u}). Devuelve [{nombre, tipo, alias, faqs:[índices]}], de más a menos preguntas."""
    resp = defaultdict(str)
    c = sqlite3.connect(base)
    for sec, txt in c.execute("SELECT f.seccion, f.texto FROM fragmentos f JOIN documentos d ON d.id=f.doc_id "
                              "WHERE d.tipo='Preguntas frecuentes'"):
        resp[" ".join(sec.split()).rpartition(" · ")[2].lower()] += " " + txt
    c.close()
    try:
        cat = json.load(open(RAIZ / "app/formularios.json", encoding="utf-8"))
        nombres, alias_f = cat["formularios"], cat.get("alias", {})
    except Exception:
        nombres, alias_f = {}, {}

    grupos = {}                                       # clave normalizada → entrada
    def entrada(nombre, tipo):
        k = clave(nombre)
        if k not in grupos:
            grupos[k] = {"nombre": nombre, "tipo": tipo, "alias": [], "faqs": []}
        return grupos[k]

    for i, x in enumerate(faq):
        texto = x["p"] + " " + resp.get(x["p"].lower(), "")
        sub = x["s"] or re.sub(r"\s+Ley para.*$", "", x["t"])
        if clave(sub) != "miscelanea de preguntas":
            e = entrada(sub, "subtema"); e["faqs"].append(i); e.setdefault("propias", set()).add(i)
        for s in SIGLAS:
            if re.search(rf"(?<![A-Za-z]){s}(?![A-Za-z])", texto):
                entrada(s, "sigla")["faqs"].append(i)
        for n in set(re.findall(r"\bSAT[\s-]?(\d{3,5})\b", texto)):
            n = str(int(n)); n = alias_f.get(n, n)
            nom = (nombres.get(n) or {}).get("nombre")
            e = entrada(f"SAT-{n}", "formulario")
            if nom and not e.get("detalle"):
                e["detalle"] = nom
            e["faqs"].append(i)
    for sub, al in ALIAS.items():
        e = grupos.get(clave(sub))
        if e:
            e["alias"] = al
    # primero las preguntas del subtema con ese nombre; después las que solo nombran la palabra
    out = [{**{k: v for k, v in e.items() if k != "propias"},
            "faqs": sorted(set(e["faqs"]), key=lambda i: (i not in e.get("propias", ()), i))} for e in grupos.values() if e["faqs"]]
    orden = {"subtema": 0, "sigla": 1, "formulario": 2}
    out.sort(key=lambda e: (orden[e["tipo"]], -len(e["faqs"]), e["nombre"]))
    for e in out:                                     # categoría: la de la mayoría de sus preguntas
        votos = Counter(categoria_de_tema(faq[i]["t"]) for i in e["faqs"])
        votos.pop(None, None)
        e["categoria"] = CATEGORIA_FIJA.get(e["nombre"]) or (votos.most_common(1)[0][0] if votos else None)
    return out
