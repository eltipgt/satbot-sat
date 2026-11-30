"""Preguntas de precisión: identifican la variante exacta del trámite y buscan solo en sus páginas.

    v = Variantes(bus)                       # bus = Buscador() ya cargado
    v.detectar("Requisitos de inactivación de vehículos")
        -> {"tramite": "inactivacion", "nombre": ..., "preguntas": [{id, texto, opciones:[{id, etiqueta}], elegida}], "completo": bool}
    v.resolver("inactivacion", {"motivo": "definitivo", "exporta": "no"}, pregunta)
        -> {"accion": "respuesta" | "escalar" | "interno" | "ley_no_disponible" | "sin_fuente" | "ir_a" | "faltan", ...}

Sin elecciones, detectar() preselecciona lo que la consulta ya dice (campo 'detectar' de cada opción).
"""
import json, re
from pathlib import Path

from buscador import normal

AQUI = Path(__file__).resolve().parent
P = "https://portal.sat.gob.gt/portal/"


class Variantes:
    def __init__(self, bus, ruta=AQUI / "variantes.json"):
        self.bus = bus
        d = json.load(open(ruta, encoding="utf-8"))
        self.complementos = d["complementos"]
        self.tramites = d["tramites"]
        self.por_id = {t["id"]: t for t in self.tramites}
        # fragmentos por página (url completa)
        self.por_url = {}
        for i, f in enumerate(bus.frags):
            self.por_url.setdefault(f["url"], []).append(i)

    # ---------- detección ----------
    def tramite_de(self, pregunta):
        q = normal(pregunta)
        for t in self.tramites:
            if re.search(t["disparador"], q):
                return t
        return None

    def visibles(self, t, elecciones):
        return [p for p in t["preguntas"]
                if all(elecciones.get(k) == v for k, v in p.get("solo_si", {}).items())]

    def detectar(self, pregunta, tramite_id=None, elecciones=None):
        t = self.por_id.get(tramite_id) if tramite_id else self.tramite_de(pregunta)
        if not t:
            return None
        q, eleg = normal(pregunta), dict(elecciones or {})
        for p in t["preguntas"]:            # preselección por lo que ya dice la consulta
            if p["id"] in eleg:
                continue
            hits = [o["id"] for o in p["opciones"] if o.get("detectar") and re.search(o["detectar"], q)]
            if len(hits) == 1:
                eleg[p["id"]] = hits[0]
        preguntas = [{"id": p["id"], "texto": p["texto"], "elegida": eleg.get(p["id"]),
                      "opciones": [{"id": o["id"], "etiqueta": o["etiqueta"]} for o in p["opciones"]]}
                     for p in self.visibles(t, eleg)]
        completo = all(p["elegida"] for p in preguntas) or self._corta(t, eleg)
        return {"tramite": t["id"], "nombre": t["nombre"], "preguntas": preguntas, "elecciones": eleg, "completo": bool(completo)}

    def _corta(self, t, eleg):
        """Una opción elegida que termina el camino (acción o ir_a) no necesita más preguntas."""
        for p in t["preguntas"]:
            o = self._opcion(p, eleg.get(p["id"]))
            if o and (o.get("accion") or o.get("ir_a")):
                return True
        return False

    @staticmethod
    def _opcion(p, oid):
        return next((o for o in p["opciones"] if o["id"] == oid), None)

    # ---------- resolución ----------
    def resolver(self, tramite_id, elecciones, pregunta=""):
        t = self.por_id[tramite_id]
        urls, enfoque, notas, compl = [], [], [], []
        for p in self.visibles(t, elecciones):
            o = self._opcion(p, elecciones.get(p["id"]))
            if not o:
                if any(x.get("url") for x in p["opciones"]):   # falta una pregunta que decide la página
                    return {"accion": "faltan", "pregunta": p["id"]}
                continue
            if o.get("ir_a"):
                return {"accion": "ir_a", "tramite": o["ir_a"]}
            if o.get("accion"):
                return {"accion": o["accion"], "nota": o.get("nota", ""), "ley": o.get("ley", ""), "opcion": o["etiqueta"]}
            urls += [P + u for u in o.get("url", []) if P + u not in urls]
            if o.get("enfoque"): enfoque.append(o["enfoque"])
            if o.get("nota"): notas.append(o["nota"])
            if o.get("complemento"): compl.append(P + self.complementos[o["complemento"]])
        # si la opción dice dónde mirar (enfoque), eso manda; si no, las palabras de la consulta
        fuentes = self.fragmentos(urls, " ".join(enfoque) if enfoque else pregunta)
        faltantes = [u for u in urls if u not in self.por_url]
        return {"accion": "respuesta", "fuentes": fuentes, "complementos": compl, "notas": notas,
                "paginas": urls, "sin_corpus": faltantes}

    def fragmentos(self, urls, consulta, por_pagina=1):
        """El mejor fragmento de cada página, buscado solo dentro de esas páginas."""
        res = self.bus.buscar(consulta, k=10 ** 6, un_fragmento_por_documento=False)
        out = []
        for u in urls:
            mejores = [r for r in res if r["url"] == u][:por_pagina]
            if not mejores and u in self.por_url:   # sin palabras en común: el inicio de la página
                f = self.bus.frags[self.por_url[u][0]]
                mejores = [{**f, "puntaje": 0.0, "cobertura": 0.0}]
            out += mejores
        return out
