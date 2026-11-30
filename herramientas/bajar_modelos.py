"""Descarga los dos modelos locales que usa el prototipo (una sola vez; después el servidor trabaja sin internet).

    .venv/bin/python herramientas/bajar_modelos.py            # los dos
    .venv/bin/python herramientas/bajar_modelos.py --sin-voz  # solo el de búsqueda por significado

- Búsqueda por significado: SATBOT_MODELO (por defecto sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2).
- Dictado por voz: faster-whisper SATBOT_VOZ (por defecto «small»).
Se guardan en la caché de Hugging Face (HF_HOME; por defecto ~/.cache/huggingface).
"""
import os, sys

os.environ["HF_HUB_OFFLINE"] = "0"
modelo = os.environ.get("SATBOT_MODELO", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
from sentence_transformers import SentenceTransformer
SentenceTransformer(modelo, device="cpu")
print("búsqueda por significado:", modelo)
if "--sin-voz" not in sys.argv:
    from faster_whisper import download_model
    voz = os.environ.get("SATBOT_VOZ", "small")
    print("dictado por voz:", voz, "→", download_model(voz))
