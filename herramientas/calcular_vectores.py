"""Calcula los vectores del buscador por significado (datos/vectores_<modelo>*.npy) a partir de datos/sat_publico.sqlite.

    .venv/bin/python herramientas/calcular_vectores.py

Hay que correrlo después de herramientas/base_publica.py y antes de levantar el servidor: si faltan los vectores,
el servidor responde con el buscador anterior y espera a que aparezcan. Solo recalcula los fragmentos nuevos o cambiados.
Necesita el modelo ya descargado (herramientas/bajar_modelos.py).
"""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from buscador_nuevo import BuscadorNuevo

t = time.time()
b = BuscadorNuevo()
print(f"{len(b.frags)} fragmentos con vector en {time.time() - t:.0f} s")
