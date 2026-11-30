"""Buscador nuevo (24 nov 2026) sobre datos/sat_publico.sqlite: páginas, preguntas frecuentes, trámites y PDF enlazados.

Junta dos búsquedas y las combina por posición (fusión de rangos recíprocos):
1. Por palabras (BM25), con la consulta corregida y ampliada:
   - errores de escritura: cada palabra que no existe en el portal se cambia por la más parecida que sí existe;
   - sinónimos: frases del habla diaria → términos del portal («cerrar el NIT» → cese de actividades). Lista en SINONIMOS.
2. Por significado: un modelo multilingüe (paraphrase-multilingual-MiniLM-L12-v2, local, sin internet) compara la consulta
   con cada fragmento; en las preguntas frecuentes también con la pregunta misma.
No redacta nada: devuelve fragmentos tal como están en el portal, con el mismo formato que buscador.Buscador.
Los vectores se guardan en datos/vectores_<modelo>.npy y solo se recalculan los fragmentos que cambian.
"""
import difflib, hashlib, json, math, os, re, sqlite3, time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from buscador import fichas, normal, VACIAS, INCIDENCIA

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos/sat_publico.sqlite"
MODELO = os.environ.get("SATBOT_MODELO", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

# Frases del habla diaria → términos del portal. Se agregan a la consulta (no la reemplazan).
SINONIMOS = [
    (r"\b(cerr\w*|cierr\w*|cancel\w*|dar de baja|doy de baja|anul\w*|quit\w*|elimin\w*)\b.{0,20}\bnit\b|\bnit\b.{0,20}\b(cerr\w*|cierr\w*|cancel\w*|baja)", "cese de actividades"),
    (r"\b(dar|doy|darlo|darla|dar de) ?de baja\b.{0,25}\b(carro|vehiculo|moto|camion|auto|picop)|\b(retirar|desechar|chatarra|desarmar)\b.{0,25}\b(carro|vehiculo|moto)", "inactivacion de vehiculos retiro definitivo"),
    (r"\b(fallec\w*|muri\w*|difunt\w*|murio|se murio)\b", "fallecimiento mortual causante"),
    (r"\b(suspender|cerrar|parar|pausar)\b.{0,25}\b(negocio|empresa|actividad\w*|tienda)\b", "cese temporal de actividades"),
    (r"\b(multa|multas|castigo|recargo)\b", "sancion multa infraccion"),
    (r"\basiste ?libros?\b", "asistelibros"),
    (r"\bomis\w*", "verificador integrado omisos"),     # los omisos se consultan en el Verificador Integrado        # la página de la herramienta lo escribe junto: «AsisteLibros 2»
    (r"\b(tarde|atrasad\w*|fuera de tiempo|fuera de plazo|vencid\w*)\b", "extemporanea plazo"),
    (r"\bfactura(s|r)?\s+electronic\w*|\bfacturar\b|\bfacturacion\b", "fel factura electronica en linea dte"),
    (r"\b(carro|carros|auto|autos|automovil|camioneta|picop|pick ?up|moto|motos|bus|camion)\b", "vehiculo"),
    (r"\b(placa|placas)\b", "placas distintivos"),
    (r"\b(tarjeta de circulacion|la tarjeta del carro)\b", "tarjeta de circulacion"),
    (r"\b(pasar|poner)\b.{0,25}\ba (mi|su) nombre\b|\bcomprar?\b.{0,15}\b(carro|vehiculo|moto)\b", "traspaso"),
    (r"\b(perdi|extravi\w*|robaron|robo|se me perdio|reponer|reposicion)\b", "reposicion extravio robo"),
    (r"\b(contrasena|clave|password)\b", "contrasena"),
    (r"\b(empresa|sociedad|s\.? ?a\.?|compania|negocio juridico|persona juridica)\b", "persona juridica"),
    (r"\b(por internet|en linea|en la web|desde la casa|virtual)\b", "agencia virtual en linea"),
    (r"\b(oficina|ventanilla|agencia tributaria|presencial)\b", "oficina agencia tributaria"),
    (r"\b(devuelv\w*|devolucion|reintegro|reembolso)\b.{0,30}\b(pague|pagado|pago|de mas|demas|indebid\w*)", "devolucion pago indebido"),
    (r"\bpequeno contribuyente\b|\bpeque\w* contribuyente\b", "pequeno contribuyente"),
    (r"\b(papeles|documentos que necesito|que necesito|que piden)\b", "requisitos"),
    (r"\b(inscribir\w*|registrar\w*|sacar)\b.{0,15}\bnit\b", "inscripcion nit"),
    (r"\b(actualizar|cambiar|modificar)\b.{0,25}\b(datos|direccion|domicilio|correo)\b", "actualizacion de datos rtu"),
    (r"\b(confirmar|ratificar)\b.{0,25}\bdatos\b", "ratificacion de datos"),
    (r"\b(cocode|cocodes)\b", "organizaciones comunitarias"),
    (r"\bcdag\b", "confederacion deportiva autonoma"),
    (r"\b(timbre|timbres|marbete|marbetes)\b", "distintivos"),
    (r"\b(solvencia|estar al dia|constancia de no adeudo)\b", "solvencia fiscal"),
    (r"\b(retenedor|retenedores|retener)\b", "agente de retencion"),
]
RX_JUR = next(rx for rx, t in SINONIMOS if t == "persona juridica")
RX_LINEA = next(rx for rx, t in SINONIMOS if t.startswith("agencia virtual"))
RX_OFI = next(rx for rx, t in SINONIMOS if t.startswith("oficina"))
RX_IND = r"\b(persona(s)? individual(es)?|individual|persona natural|a mi nombre|a titulo personal|asalariad\w*)\b"
# siglas → qué son, para buscar sus trámites cuando se escribe la sigla sola
EXPANSION = {
    "rtu": "Registro Tributario Unificado actualización de datos ratificación inscripción",
    "nit": "Número de Identificación Tributaria inscripción NIT",
    "fel": "factura electrónica en línea emisión de documentos tributarios electrónicos",
    "dte": "documentos tributarios electrónicos factura electrónica",
    "duca": "Declaración Única Centroamericana aduanas",
    "iva": "Impuesto al Valor Agregado",
    "isr": "Impuesto Sobre la Renta",
    "iso": "Impuesto de Solidaridad",
    "iprima": "Impuesto a la Primera Matrícula de vehículos",
    "iscv": "Impuesto sobre Circulación de Vehículos",
    "sofi": "solvencia fiscal",
    "cais": "constancias de adquisición de insumos y servicios",
    "oea": "Operador Económico Autorizado",
    "cui": "Código Único de Identificación DPI",
}
# tipo de documento → peso al final (las páginas y preguntas del portal antes que los PDF y las noticias)
PESO_TIPO = {"PDF enlazado": 0.85, "Noticias": 0.75, "Entrada": 0.8}
W_SEM, W_LEX = 0.6, 0.4          # peso del significado y de las palabras al combinar
W_TITULO = 0.3                   # premio cuando el título coincide con la consulta


def tokens(t):
    """Palabras del buscador anterior + su raíz de 5 letras (inscribir ~ inscripción, devolver ~ devolución)."""
    f = fichas(t)
    extra = ["~" + w[:5] for w in f if len(w) >= 6 and w.isalpha()]
    for w in f:                                   # formularios: «SAT-1321» ~ «1321»
        m = re.fullmatch(r"sat-?(\d{3,5})", w) or re.fullmatch(r"(\d{3,5})", w)
        if m:
            extra.append("form" + str(int(m.group(1))))
    return f + extra


# palabras que solo arman la pregunta: no cuentan como «lo raro» de la consulta
GENERICAS = set(tokens("significa significado definicion concepto quiero saber necesito informacion consulta pregunta "
                       "explicar explica explicacion favor ayuda hacer tengo tiene puedo puede debo debe como cuando donde "
                       "cuanto cuanta cuantos tiempo proceso forma manera consultar revisar averiguar")) - {""}


def ampliar(pregunta):
    """Consulta corregida + términos de los sinónimos que aplican."""
    q = normal(pregunta)
    extra = [t for rx, t in SINONIMOS if re.search(rx, q)]
    return q, " ".join(extra)


class BuscadorNuevo:
    def __init__(self, base=BASE, modelo=MODELO, k1=1.4, b=0.7, vectores=True):
        c = sqlite3.connect(base)
        filas = c.execute("""SELECT f.id, d.id, d.titulo, d.tipo, f.seccion, f.texto, d.url, substr(coalesce(d.modificado,''),1,10), d.clase
                             FROM fragmentos f JOIN documentos d ON d.id=f.doc_id ORDER BY f.id""").fetchall()
        self.tramite = {}   # url → {canal, personas}: «solo persona jurídica», «solo en oficina» y demás
        for url, canal, tipos, fam, var in c.execute("""SELECT d.url, d.tipo, group_concat(DISTINCT r.tipo_persona), t.familia, t.variante
                                              FROM tramites t JOIN documentos d ON d.id=t.doc_id LEFT JOIN requisitos r ON r.doc_id=t.doc_id GROUP BY d.id"""):
            self.tramite[url] = {"canal": canal, "personas": sorted(set((tipos or "").split(",")) - {""}),
                                 "familia": fam, "variante": var}
        c.close()
        self.frags = [{"id": i, "doc_id": f"B{d:05d}", "titulo": t, "tipo": tp, "seccion": s or "", "texto": x, "url": u,
                       "modificado": m, "clase": cl} for i, d, t, tp, s, x, u, m, cl in filas]
        # --- índice por palabras (BM25), título y sección pesan doble
        self.k1, self.b = k1, b
        self.tf, self.largo, df, vocab = [], [], Counter(), Counter()
        for f in self.frags:
            toks = tokens(f["texto"]) + 2 * tokens(f["titulo"] + " " + f["seccion"])
            cc = Counter(toks); self.tf.append(cc); self.largo.append(len(toks)); df.update(cc.keys())
            vocab.update(w for w in re.findall(r"[a-z]{3,}", normal(f["titulo"] + " " + f["seccion"] + " " + f["texto"])))
        n = len(self.frags); self.prom = sum(self.largo) / n
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.inv = defaultdict(list)
        for i, cc in enumerate(self.tf):
            for t in cc:
                self.inv[t].append(i)
        self.vocab = {w for w, k in vocab.items() if k >= 2}
        self.por_letra = defaultdict(list)
        for w in self.vocab:
            self.por_letra[w[:1]].append(w)
        # --- vectores
        self._tit = {}
        self.modelo = None
        if vectores:
            self._vectores(modelo)

    # ---------- palabras ----------
    def corregir(self, q):
        """Cambia cada palabra desconocida (4+ letras) por la más parecida del portal."""
        out = []
        for w in re.findall(r"[a-z0-9]+", q):
            if len(w) >= 4 and w.isalpha() and w not in self.vocab and w not in VACIAS:
                m = difflib.get_close_matches(w, self.por_letra.get(w[:1], []), n=1, cutoff=0.84)
                out.append(m[0] if m else w)
            else:
                out.append(w)
        return " ".join(out)

    def bm25(self, consulta, extra=""):
        q = tokens(consulta); qe = [t for t in tokens(extra) if t not in q]
        self._peso_q = {t: (0.0 if t in GENERICAS else self.idf.get(t, 0.0)) for t in set(q)}
        self._peso_q.update({t: 0.5 * self.idf.get(t, 0.0) for t in set(qe)})
        punt = defaultdict(float)
        for peso, terms in ((1.0, set(q)), (0.6, set(qe))):
            for t in terms:
                for i in self.inv.get(t, ()):
                    f = self.tf[i][t]
                    punt[i] += peso * self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.largo[i] / self.prom))
        return punt, set(q) | set(qe), set(q)

    # ---------- significado ----------
    def _texto_vector(self, f):
        return f"{f['titulo']}. {f['seccion']}. {f['texto'][:700]}"

    def _vectores(self, modelo):
        from sentence_transformers import SentenceTransformer
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        torch.set_num_threads(int(os.environ.get("SATBOT_HILOS", "4")))
        self.modelo = SentenceTransformer(modelo, device="cpu")
        nombre = modelo.split("/")[-1]
        ruta, rutaid = RAIZ / f"datos/vectores_{nombre}.npy", RAIZ / f"datos/vectores_{nombre}.json"
        textos = [self._texto_vector(f) for f in self.frags]
        huellas = [hashlib.sha1(t.encode()).hexdigest()[:12] for t in textos]
        viejo = {}
        if ruta.exists() and rutaid.exists():
            V0 = np.load(ruta); ids0 = json.load(open(rutaid))
            viejo = {h: V0[k] for k, h in enumerate(ids0)}
        falta = [k for k, h in enumerate(huellas) if h not in viejo]
        if falta:
            t = time.time()
            nuevos = self.modelo.encode([textos[k] for k in falta], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
            for k, v in zip(falta, nuevos):
                viejo[huellas[k]] = v
            print(f"vectores: {len(falta)} fragmentos calculados en {time.time() - t:.0f} s", flush=True)
        self.V = np.stack([viejo[h] for h in huellas]).astype(np.float32)
        if falta:
            np.save(ruta, self.V); json.dump(huellas, open(rutaid, "w"))
        # preguntas frecuentes: la pregunta sola, para comparar pregunta con pregunta
        self.faq_idx = [k for k, f in enumerate(self.frags) if f["tipo"] == "Preguntas frecuentes" and "¿" in f["seccion"] + "?"]
        preg = [" ".join(self.frags[k]["seccion"].split()).rpartition(" · ")[2] for k in self.faq_idx]
        rq = RAIZ / f"datos/vectores_{nombre}_preguntas.npy"
        hq = hashlib.sha1("\n".join(preg).encode()).hexdigest()[:12]
        if rq.exists() and (RAIZ / f"datos/vectores_{nombre}_preguntas.txt").read_text() == hq:
            self.VQ = np.load(rq)
        else:
            self.VQ = self.modelo.encode(preg, batch_size=64, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)
            np.save(rq, self.VQ); (RAIZ / f"datos/vectores_{nombre}_preguntas.txt").write_text(hq)

    def similitud(self, consulta):
        v = self.modelo.encode([consulta], normalize_embeddings=True, show_progress_bar=False)[0].astype(np.float32)
        s = self.V @ v
        if len(self.faq_idx):
            sq = self.VQ @ v
            idx = np.array(self.faq_idx)
            s[idx] = np.maximum(s[idx], sq)
        return s

    # ---------- búsqueda ----------
    # siglas cuyo trámite debe nombrarse en el título: si el portal no tiene ninguno, no se rellena con lo más parecido
    # (FEL o DTE traían traspasos y NIT por «electrónico»; SOFI, contadores; CUI, códigos de fabricante)
    SIGLA_EN_TITULO = {"fel": r"\bfel\b|factura electronica", "dte": r"\bdte\b|documentos? tributarios? electronicos?|factura electronica",
                       "sofi": r"\bsofi\b|solvencia", "oea": r"\boea\b|operador economico", "cui": r"\bcui\b|codigo unico de identificacion",
                       "duca": r"\bduca\b|declaracion unica|aduan", "iso": r"\biso\b|solidaridad"}

    def opciones_tramite(self, palabra: str, k=40, corte=0.55):
        orden_todo = lambda orden: [(u, s, i) for u, (s, i) in orden]
        """Trámites de una palabra suelta («rtu», «placas»): las páginas de trámite más cercanas, sin repetir página."""
        w = normal(palabra).strip()
        q = palabra + " " + " ".join(v for s, v in EXPANSION.items() if re.search(rf"\b{s}\b", w))
        punt, *_ = self._puntuar(q)
        mejor = {}
        for i, s in punt.items():
            u = self.frags[i]["url"]
            if u in self.tramite and s > mejor.get(u, (0.0, 0))[0]:
                mejor[u] = (s, i)
        orden = sorted(mejor.items(), key=lambda x: -x[1][0])
        if not orden:
            return []
        top = orden[0][1][0]
        sel = [(u, s, i) for u, (s, i) in orden if s >= corte * top]
        claves = {t for t in tokens(q) if t.startswith("~") or (len(t) >= 3 and not t.isdigit())} - GENERICAS
        estrictas = [rx for sg, rx in self.SIGLA_EN_TITULO.items() if re.search(rf"\b{sg}\b", w)]
        if estrictas:
            sel = [x for x in orden_todo(orden) if any(re.search(rx, normal(self.frags[x[2]]["titulo"])) for rx in estrictas)]
        else:
            # el título debe nombrar la palabra o lo que significa; sin relleno con «lo más parecido» si ninguno la nombra
            sel = [x for x in sel if claves & set(tokens(self.frags[x[2]]["titulo"]))]
        return [{"url": u, "titulo": self.frags[i]["titulo"], "puntaje": round(s * 100, 1), **self.tramite[u]} for u, s, i in sel][:k]

    def buscar_faq(self, pregunta: str, k=40):
        """Solo preguntas frecuentes, una vez cada pregunta: [{p, puntaje, similitud}] de más a menos parecida."""
        punt, sim, *_ = self._puntuar(pregunta)
        vistos, out = set(), []
        for i, s in sorted(((i, s) for i, s in punt.items() if self.frags[i]["tipo"] == "Preguntas frecuentes"), key=lambda x: -x[1]):
            p = " ".join(self.frags[i]["seccion"].split()).rpartition(" · ")[2]
            if not p or p.lower() in vistos:
                continue
            vistos.add(p.lower())
            out.append({"p": p, "puntaje": round(s * 100, 1), "similitud": round(float(sim[i]), 3) if sim is not None else None})
            if len(out) == k:
                break
        return out

    def buscar(self, pregunta: str, k=5, un_fragmento_por_documento=True, detalle=False):
        punt, sim, lex, qset, qc, extra = self._puntuar(pregunta)
        orden, vistos, out = sorted(punt.items(), key=lambda x: -x[1]), set(), []
        for i, s in orden:
            f = self.frags[i]
            if un_fragmento_por_documento and f["url"] in vistos:
                continue
            vistos.add(f["url"])
            cob = sum(1 for t in qset if t in self.tf[i]) / max(1, len(qset))
            r = {**{x: f[x] for x in ("id", "doc_id", "titulo", "tipo", "seccion", "texto", "url", "modificado")},
                 "puntaje": round(s * 100, 1), "cobertura": round(cob, 2), "cobertura_rara": round(self.cobertura_idf(i), 2),
                 "similitud": round(float(sim[i]), 3) if sim is not None else None, "bm25": round(lex.get(i, 0.0), 2)}
            if f["url"] in self.tramite:
                r["tramite_info"] = self.tramite[f["url"]]
            out.append(r)
            if len(out) == k:
                break
        if out:
            out[0]["confiable"] = self.es_confiable(out[0])
            if detalle:
                out[0]["consulta_usada"] = {"corregida": qc, "sinonimos": extra}
        return out

    def _puntuar(self, pregunta):
        q, extra = ampliar(pregunta)
        qc = self.corregir(q)
        lex, terms, qset = self.bm25(qc, extra)
        top_lex = sorted(lex.items(), key=lambda x: -x[1])[:300]
        maxlex = top_lex[0][1] if top_lex else 1.0
        # el significado se compara con la consulta tal como se escribió (con tildes), más los sinónimos
        sim = self.similitud(pregunta + (". " + extra if extra else "")) if self.modelo is not None else None
        cand = {i for i, _ in top_lex}
        if sim is not None:
            cand |= {int(i) for i in np.argpartition(-sim, 300)[:300]}
        quiere_ind = bool(re.search(RX_IND, q)); quiere_jur = bool(re.search(RX_JUR, q)) and not quiere_ind; quiere_linea = bool(re.search(RX_LINEA, q)); quiere_ofi = bool(re.search(RX_OFI, q))
        punt = {}
        for i in cand:
            f = self.frags[i]
            sl = lex.get(i, 0.0) / maxlex if maxlex else 0.0
            s = (W_SEM * max(0.0, float(sim[i])) + W_LEX * sl) if sim is not None else sl
            s *= PESO_TIPO.get(f["tipo"], 1.0)
            # el título dice casi lo mismo que la consulta (p. ej. «Actualización de Domicilio Fiscal»)
            tt = self._tit.get(i)
            if tt is None:
                tt = self._tit[i] = {t for t in tokens(f["titulo"]) if not t.startswith("~")}
            if tt and W_TITULO:
                s *= 1 + W_TITULO * len(tt & qset) / len(tt)
            tr = self.tramite.get(f["url"])
            if tr:
                if quiere_jur and tr["personas"] == ["juridica"]: s *= 1.08
                if quiere_jur and tr["personas"] == ["individual"]: s *= 0.8     # solo de persona individual
                if quiere_ind and tr["personas"] == ["individual"]: s *= 1.08
                if quiere_ind and tr["personas"] == ["juridica"]: s *= 0.8       # solo de persona jurídica
                if quiere_linea and "Agencia Virtual" in tr["canal"]: s *= 1.05
                if quiere_ofi and "agencias" in tr["canal"]: s *= 1.05
            cov = self.cobertura_idf(i)
            s *= 0.6 + 0.4 * cov          # lo raro de la consulta («arancel», «IVA») tiene que estar en el resultado
            punt[i] = s
        return punt, sim, lex, qset, qc, extra

    def cobertura_idf(self, i):
        tot = sum(self._peso_q.values())
        return sum(w for t, w in self._peso_q.items() if t in self.tf[i]) / tot if tot else 0.0

    @staticmethod
    def es_confiable(r):
        sim = r.get("similitud")
        rara = r.get("cobertura_rara", 1.0)
        return bool((sim is not None and sim >= 0.85) or
                    (rara >= 0.5 and ((sim is not None and sim >= UMBRAL_SIMILITUD) or (r["bm25"] >= 10 and r["cobertura"] >= 0.5 and (sim is None or sim >= 0.35)))))

    @staticmethod
    def es_incidencia(pregunta: str) -> bool:
        return bool(INCIDENCIA.search(pregunta))


UMBRAL_SIMILITUD = 0.55
