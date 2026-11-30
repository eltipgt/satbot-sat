"""Baja los PDF que enlazan las páginas públicas del portal de la SAT y los pasa a texto plano con pdftotext.

    .venv/bin/python herramientas/bajar_pdfs.py          # baja lo que falte y convierte
    .venv/bin/python herramientas/bajar_pdfs.py --solo-texto   # no baja; solo convierte lo ya bajado

- Lista: los enlaces .pdf dentro del HTML de páginas y entradas (datos/sat_publico.sqlite) más los PDF de la
  biblioteca de medios. Solo portal.sat.gob.gt.
- Archivos: datos/publico/pdf/<huella>.pdf y datos/publico/pdf_txt/<huella>.txt (huella = sha1 de la URL, 16 car.).
- Índice: datos/publico/pdfs.jsonl, una línea por PDF: url, título del enlace, documentos que lo enlazan, bytes,
  páginas, caracteres de texto y «escaneado» (sin capa de texto: necesitaría OCR, que no se hace aquí).
- La conversión es pdftotext (poppler), local y sin costo. Pausa de 1 s entre descargas para no cargar el portal.
"""
import hashlib, html, json, re, sqlite3, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
from urllib.parse import urljoin, urlparse, quote, unquote

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos/sat_publico.sqlite"
DPDF = RAIZ / "datos/publico/pdf"
DTXT = RAIZ / "datos/publico/pdf_txt"
INDICE = RAIZ / "datos/publico/pdfs.jsonl"
UA = {"User-Agent": "Mozilla/5.0 (prototipo de consulta normativa)"}
RE_A = re.compile(r'<a\b[^>]*href=["\']([^"\']+?\.pdf)(?:[?#][^"\']*)?["\'][^>]*>(.*?)</a>', re.I | re.S)
MAX_BYTES = 80 * 1024 * 1024


def huella(u):
    return hashlib.sha1(u.encode()).hexdigest()[:16]


def lista():
    c = sqlite3.connect(BASE)
    pdfs = {}
    for did, url, crudo in c.execute("SELECT id, url, crudo FROM documentos"):
        for m in RE_A.finditer(crudo or ""):
            u = urljoin(url, html.unescape(m.group(1).strip()))
            if urlparse(u).netloc != "portal.sat.gob.gt":
                continue
            texto = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
            e = pdfs.setdefault(u, {"url": u, "titulo": "", "documentos": []})
            if texto and len(texto) > len(e["titulo"]):
                e["titulo"] = texto[:300]
            if did not in e["documentos"]:
                e["documentos"].append(did)
    for titulo, url in c.execute("SELECT titulo, url FROM archivos WHERE mime='application/pdf'"):
        e = pdfs.setdefault(url, {"url": url, "titulo": "", "documentos": []})
        e["titulo"] = e["titulo"] or titulo
    return list(pdfs.values())


def bajar(u, dest):
    p = urlparse(u)
    seguro = p._replace(path=quote(unquote(p.path), safe="/%")).geturl()
    for intento in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(seguro, headers=UA), timeout=90) as r:
                datos = r.read(MAX_BYTES + 1)
            if len(datos) > MAX_BYTES:
                return "muy_grande"
            if not datos.startswith(b"%PDF"):
                return "no_es_pdf"
            dest.write_bytes(datos)
            return "ok"
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                return f"http_{e.code}"
            time.sleep(3 * (intento + 1))
        except Exception:
            time.sleep(3 * (intento + 1))
    return "fallo"


def convertir(pdf, txt):
    try:
        subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), str(txt)], check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, timeout=60).stdout
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    return int(m.group(1)) if m else None


def main():
    solo_texto = "--solo-texto" in sys.argv
    DPDF.mkdir(parents=True, exist_ok=True); DTXT.mkdir(parents=True, exist_ok=True)
    previos = {}
    if INDICE.exists():
        for l in INDICE.open(encoding="utf-8"):
            e = json.loads(l); previos[e["url"]] = e
    items = lista()
    print(f"{len(items)} PDF enlazados", flush=True)
    out, n = [], 0
    for e in items:
        h = huella(e["url"]); pdf = DPDF / f"{h}.pdf"; txt = DTXT / f"{h}.txt"
        e["archivo"] = h
        estado = "ok" if pdf.exists() else previos.get(e["url"], {}).get("estado")
        if not pdf.exists() and not solo_texto and estado not in ("http_404", "http_410", "http_403", "no_es_pdf", "muy_grande"):
            estado = bajar(e["url"], pdf); n += 1
            time.sleep(1)
        e["estado"] = estado or "pendiente"
        if pdf.exists():
            e["bytes"] = pdf.stat().st_size
            if not txt.exists() or txt.stat().st_mtime < pdf.stat().st_mtime:
                e["paginas"] = convertir(pdf, txt)
            else:
                e["paginas"] = previos.get(e["url"], {}).get("paginas")
            t = txt.read_text(encoding="utf-8", errors="replace") if txt.exists() else ""
            e["caracteres"] = len(re.sub(r"\s+", "", t))
            e["escaneado"] = bool(e["paginas"]) and e["caracteres"] < 80 * e["paginas"]
        out.append(e)
        if n and n % 50 == 0:
            print(f"  {n} bajados…", flush=True)
    with INDICE.open("w", encoding="utf-8") as f:
        for e in out:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    from collections import Counter
    print(Counter(e["estado"] for e in out))
    ok = [e for e in out if e.get("caracteres") is not None]
    print(f"con texto: {sum(1 for e in ok if not e['escaneado'])} · escaneados (sin texto): {sum(1 for e in ok if e['escaneado'])}"
          f" · páginas: {sum(e.get('paginas') or 0 for e in ok)}")


if __name__ == "__main__":
    main()
