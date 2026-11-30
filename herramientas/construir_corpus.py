"""Convierte la descarga del portal SAT (corpus/crudo/*.json, API de WordPress) en fragmentos citables.

Salidas:
  corpus/fragmentos.jsonl  un fragmento por línea: id, doc_id, titulo, seccion, texto, url, modificado
  corpus/indice.csv        lista de control del corpus: un documento por fila, con estado para validar
"""
import csv, glob, html, json, re
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CRUDO = RAIZ / "corpus/crudo"
FECHA_CONSULTA = "2026-11-23"
TIPO_CAT = {5424: "Preguntas frecuentes", 4420: "Requisitos (agencias)", 4421: "Requisitos (aduanas)", 4408: "Requisitos (Agencia Virtual)"}
PALABRAS_VENTANA, SOLAPE = 170, 40


def limpiar(h: str) -> str:
    h = html.unescape(h)
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"\[/?[a-z_]+[^\]]*\]", " ", h)                     # shortcodes de WPBakery
    h = re.sub(r"(?i)<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", r"\2 (\1)", h)
    h = re.sub(r"(?i)</?(p|br|tr|li|h[1-6]|div|table|tbody|ul|ol)[^>]*>", "\n", h)
    h = re.sub(r"(?i)</td>", " ", h)
    h = re.sub(r"<[^>]+>", " ", h)
    h = re.sub(r"\b[A-Za-z0-9%+/=]{60,}\b", " ", h)                  # bloques codificados (vc_raw_html)
    h = h.replace("\xa0", " ")
    lineas = [re.sub(r"[ \t]+", " ", l).strip() for l in h.split("\n")]
    return "\n".join(l for l in lineas if l)


def secciones_faq(raw: str):
    """Preguntas frecuentes: cada vc_tta_section es una pregunta con su respuesta."""
    raw = html.unescape(raw).replace("″", '"').replace("»", '"').replace("«", '"')
    marcas = list(re.finditer(r"\[vc_tta_(accordion|section)[^\]]*?title=\"([^\"]*)\"", raw))
    grupo, out = "", []
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(raw)
        if m.group(1) == "accordion":
            grupo = m.group(2).strip(); continue
        texto = limpiar(raw[raw.find("]", m.end()) + 1:fin])
        if texto:
            out.append((f"{grupo} · {m.group(2).strip()}" if grupo else m.group(2).strip(), texto))
    return out


def ventanas(texto: str):
    pal = texto.split()
    if len(pal) <= PALABRAS_VENTANA + SOLAPE:
        return [texto]
    paso = PALABRAS_VENTANA - SOLAPE
    return [" ".join(pal[i:i + PALABRAS_VENTANA]) for i in range(0, len(pal) - SOLAPE, paso)]


def main():
    docs = {}
    for f in sorted(glob.glob(str(CRUDO / "*.json"))):
        d = json.load(open(f))
        if not isinstance(d, list):
            continue
        for x in d:
            tipo = next((TIPO_CAT[c] for c in x.get("categories", []) if c in TIPO_CAT), "Página del portal")
            docs.setdefault(x["link"], (x, tipo))

    frags, filas = [], []
    for n, (url, (x, tipo)) in enumerate(sorted(docs.items()), 1):
        if "mapa-de-sitio" in url:        # solo una lista de enlaces: estorba en la búsqueda
            continue
        titulo = limpiar(x["title"]["rendered"]).replace("\n", " ")
        raw = x["content"]["rendered"]
        secs = secciones_faq(raw) if tipo == "Preguntas frecuentes" else []
        if not secs:
            texto = limpiar(raw)
            if len(texto) < 250:          # páginas de navegación o vacías
                continue
            secs = [("", t) for t in ventanas(texto)]
        doc_id = f"D{n:04d}"
        k = 0
        for seccion, texto in secs:
            for t in ventanas(texto):
                k += 1
                frags.append({"id": f"{doc_id}-{k:03d}", "doc_id": doc_id, "titulo": titulo, "tipo": tipo,
                              "seccion": seccion, "texto": t, "url": url, "modificado": x.get("modified", "")[:10]})
        filas.append([doc_id, titulo, tipo, url, x.get("modified", "")[:10], FECHA_CONSULTA, k,
                      "propuesto", "portal SAT (API pública)", "", ""])

    with open(RAIZ / "corpus/fragmentos.jsonl", "w") as f:
        for fr in frags:
            f.write(json.dumps(fr, ensure_ascii=False) + "\n")
    with open(RAIZ / "corpus/indice.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "titulo", "tipo", "enlace_oficial", "modificado_en_portal", "fecha_consulta",
                    "fragmentos", "estado", "propuso", "valido_sat", "observacion"])
        w.writerows(filas)
    por_tipo = {}
    for r in filas:
        por_tipo[r[2]] = por_tipo.get(r[2], 0) + 1
    print(f"{len(filas)} documentos · {len(frags)} fragmentos · {por_tipo}")


if __name__ == "__main__":
    main()
