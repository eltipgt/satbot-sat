"""Buscador BM25 sobre corpus/fragmentos.jsonl. Sin dependencias externas; corre en CPU en milisegundos."""
import json, math, re, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VACIAS = set("""a al algo como con de del el en es esta este esto la las lo los me mi mis o para pero por que se si sin
su sus te tu un una uno y ya le les cual cuales cuando donde quien hay ser son fue era puedo puede pueden debo debe
deben hacer realizar mas muy ese esa eso nos ustedes usted favor podria quisiera saber tengo tiene tienen""".split())
SINONIMOS = {"carro": "vehiculo", "auto": "vehiculo", "automovil": "vehiculo", "moto": "motocicleta", "clave": "contrasena",
             "password": "contrasena", "dpi": "cui", "factura": "fel", "facturar": "fel", "agencia": "agenciavirtual",
             "domicio": "domicilio", "actulizar": "actualizar", "fomrulario": "formulario", "solvente": "solvencia",
             "inactivar": "inactivacion", "traspasar": "traspaso", "importar": "importador", "prescritos": "prescrito"}
# palabras que delatan una falla de sistema y no una duda de normativa
INCIDENCIA = re.compile(r"no (me )?(permite|deja|carga|aparece|funciona|abre|habilita|reconoce|detecta)|error|se traba|"
                        r"bloque|no puedo (ingresar|entrar|escribir)|me sale|rechaz", re.I)


def normal(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def raiz(p: str) -> str:
    for suf in ("aciones", "acion", "amente", "mente", "idades", "idad", "es", "s"):
        if len(p) > len(suf) + 3 and p.endswith(suf):
            return p[: -len(suf)]
    return p


def fichas(t: str):
    out = []
    for p in re.findall(r"[a-z0-9]+(?:-[0-9]+)?", normal(t)):
        if p in VACIAS or len(p) < 2:
            continue
        p = SINONIMOS.get(p, p)
        out.append(p if re.search(r"\d", p) else raiz(p))
    return out


class Buscador:
    def __init__(self, ruta=RAIZ / "corpus/fragmentos.jsonl", k1=1.4, b=0.7):
        self.frags = [json.loads(l) for l in open(ruta)]
        self.k1, self.b = k1, b
        self.tf, self.largo = [], []
        df = Counter()
        for f in self.frags:
            # título y sección pesan doble: suelen decir de qué trata el fragmento
            toks = fichas(f["texto"]) + 2 * fichas(f["titulo"] + " " + f.get("seccion", ""))
            c = Counter(toks); self.tf.append(c); self.largo.append(len(toks)); df.update(c.keys())
        n = len(self.frags); self.prom = sum(self.largo) / n
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.inv = defaultdict(list)
        for i, c in enumerate(self.tf):
            for t in c:
                self.inv[t].append(i)

    def buscar(self, pregunta: str, k=5, un_fragmento_por_documento=True):
        q = fichas(pregunta)
        punt = defaultdict(float)
        for t in set(q):
            for i in self.inv.get(t, ()):
                f = self.tf[i][t]
                punt[i] += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.largo[i] / self.prom))
        orden, vistos, out = sorted(punt.items(), key=lambda x: -x[1]), set(), []
        for i, s in orden:
            d = self.frags[i]["doc_id"]
            if un_fragmento_por_documento and d in vistos:
                continue
            vistos.add(d)
            # cobertura: qué parte de las palabras de la pregunta aparece en el fragmento
            cob = sum(1 for t in set(q) if t in self.tf[i]) / max(1, len(set(q)))
            out.append({**self.frags[i], "puntaje": round(s, 2), "cobertura": round(cob, 2)})
            if len(out) == k:
                break
        return out

    @staticmethod
    def es_incidencia(pregunta: str) -> bool:
        return bool(INCIDENCIA.search(pregunta))
