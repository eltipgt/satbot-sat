# satBOT · Consulta normativa al instante

> **Prototipo.** No es un servicio oficial de la SAT. Solo usa información pública del portal de la SAT y no se
> conecta a ningún sistema interno.

Prototipo hecho en el hackatón **InnovaCon 2026** (23 al 25 de noviembre de 2026, Universidad Rafael Landívar) para
el reto **H-03 de la SAT, «Consulta normativa al instante»**. El reto pide dar al personal del contact center y de las
agencias acceso inmediato a normativa confiable, con una cita que se pueda verificar.

- **Responsable:** Carlos Tórtola · Programador SEGEPLAN
- **Versión:** 0.10 (ver `VERSION` y `CAMBIOS.md`)
- **Organizan:** SEGEPLAN y El Taller de Innovación Pública (EL TIP), con el apoyo de Diálogos

## Qué hace

El operador escribe o dicta la duda de la persona que atiende. satBOT le devuelve una ficha armada con el texto
literal del portal y el enlace a su fuente. No inventa respuestas: no usa IA generativa.

- **Búsqueda por etapas:** palabra → vía → familia → trámite → ficha, con recorrido visible, botón «Atrás» y teclas.
  Las 899 preguntas frecuentes del portal se responden con su texto exacto.
- **Ficha del trámite:** normativa citada (en un panel lateral), requisitos según persona individual o jurídica (con
  casos especiales y botón «Copiar requisitos»), ventanillas, la ruta de formularios y pago cuando hay pago, y enlaces
  a las herramientas del portal (Verificador Integrado, Declaraguate, Agencia Virtual…).
- **Preguntas de precisión** (`app/variantes.json`): cuando un trámite tiene variantes, preguntas cerradas que
  llevan a la página exacta.
- **Buscador híbrido** (`app/buscador_nuevo.py`): palabras (BM25 con raíces, sinónimos del habla diaria y corrección
  de errores) más significado (modelo local MiniLM multilingüe). Corre en CPU, sin servicios externos.
- **Dictado por voz** (`/api/voz`): faster-whisper local. El audio no se guarda.
- **Registro de dudas** (`/dudas`, con clave): una fila por duda y por atención, para saber qué se pregunta y qué no
  tiene respuesta. Antes de guardar se tapan NIT, DPI, teléfonos y correos. Se descarga en Excel.

## Requisitos

- Linux con Python 3.12 o más nuevo. Se probó con Python 3.13.
- Unos 3 GB de disco para el entorno y los modelos. Con los PDF del portal hacen falta 2.5 GB más.
- Internet solo para instalar y para bajar los datos. Después funciona sin conexión.
- Para los PDF (opcional): `pdftotext`, del paquete `poppler-utils`.
- Para publicarlo (opcional): nginx y systemd.

## Instalación

```bash
git clone <este repositorio> satbot-sat && cd satbot-sat
bash deploy/instalar.sh --prefijo /satbot     # entorno, .env, modelos, datos y archivos de servicio
bash deploy/iniciar.sh                        # → http://127.0.0.1:8840/
```

`instalar.sh` no usa `sudo`: deja en `deploy/generado/` el servicio de systemd y el bloque de nginx ya llenos, y
explica cómo instalarlos. Tiene estas opciones:

- `--sin-datos`: no baja los datos.
- `--sin-voz`: no baja el modelo de voz.
- `--pdf`: además baja los PDF del portal. Son unos 2.2 GB y tarda horas.

La configuración va en `.env` y se crea a partir de `.env.ejemplo`. Ahí se fijan el puerto, la clave de
`/dudas`, dónde se guardan los registros de uso, el buscador y los modelos.

## Datos: cómo se rehacen

Los datos no van en el repositorio. Todos se rehacen desde el portal público:

```bash
bash herramientas/rehacer_datos.sh          # corpus, base pública y vectores (sin PDF)
bash herramientas/rehacer_datos.sh --pdf    # además los PDF enlazados
```

| Paso | Script | Sale en |
|---|---|---|
| Páginas de trámites y preguntas frecuentes | `herramientas/bajar_corpus.py` | `corpus/crudo/` |
| Fragmentos citables | `herramientas/construir_corpus.py` | `corpus/fragmentos.jsonl` |
| Todo lo público (páginas, entradas, etiquetas, lista de PDF) | `herramientas/bajar_publico.py` | `datos/publico/crudo/<fecha>/` |
| PDF enlazados, pasados a texto (opcional) | `herramientas/bajar_pdfs.py` | `datos/publico/pdf*` |
| Base con trámites, requisitos, pasos, normas y búsqueda | `herramientas/base_publica.py` | `datos/sat_publico.sqlite` |
| Vectores del buscador por significado | `herramientas/calcular_vectores.py` | `datos/vectores_*` |
| Modelos locales (una vez) | `herramientas/bajar_modelos.py` | caché de Hugging Face |

Para la actualización diaria basta con `bajar_publico.py --desde <ayer>`, seguido de `base_publica.py` y
`calcular_vectores.py`. Otras dos herramientas sirven para revisar:

- `catalogo_formularios.py` rehace el catálogo de formularios (`app/formularios.json`).
- `verificar_flujos.py` audita los diagramas de pago y escribe el resultado en `docs/verificacion_flujos.md`.

## Pruebas

Con el servidor en marcha (`SATBOT_URL` indica dónde, por defecto `http://127.0.0.1:8840`):

```bash
.venv/bin/python pruebas/probar_siglas.py        # siglas sin trámites ajenos
.venv/bin/python pruebas/probar_temas_todos.py   # cada tema del inicio da ficha, requisitos o pasos
.venv/bin/python pruebas/probar_faq_todas.py     # cada pregunta frecuente da su respuesta exacta
```

Sin servidor:

```bash
.venv/bin/python pruebas/evaluar_buscador.py     # buscadores contra preguntas escritas con palabras propias
.venv/bin/python pruebas/evaluar.py              # banco de 20 preguntas de la SAT (*)
.venv/bin/python pruebas/probar_variantes.py     # preguntas de precisión contra el mismo banco (*)
```

(*) Estas dos usan el banco de 20 preguntas que entregó la SAT. El banco no viene en el repositorio: hay que ponerlo
en `evaluacion/banco_depurado.json` o indicar su ruta en `SATBOT_BANCO`.

## Estructura

```
app/            servidor (FastAPI), buscadores, ficha, variantes, registro de dudas y la página (static/)
herramientas/   bajar y rehacer datos, modelos y vectores; catálogo de formularios; verificador de flujos
pruebas/        pruebas contra el servidor y evaluaciones del buscador
evaluacion/     preguntas de evaluación propias y preguntas frecuentes del portal
deploy/         instalar.sh, iniciar.sh y ejemplos de systemd y nginx
docs/           historial técnico, decisiones de interfaz y verificación de flujos
```

## Qué no incluye y por qué

| Fuera del repositorio | Por qué |
|---|---|
| Registros de uso (`dudas.sqlite`, bitácora, calificaciones) y la clave de `/dudas` | Son consultas reales del evento |
| Material del reto (fichas, anexos, encuesta, banco de 20 preguntas de la SAT) | Es de la SAT y de EL TIP; la encuesta trae datos personales. Se pide a quienes organizaron el reto |
| Base pública, PDF, vectores y modelos | Pesan varios GB y se rehacen o descargan con los scripts |
| Propuestas que no se aprobaron (12 consultas guiadas, ajustes visuales) | No forman parte de la versión entregada |

## Fuentes

- Portal público de la SAT, `portal.sat.gob.gt`, por su API de WordPress. Primera descarga: 23 nov 2026.
- Modelos: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` y faster-whisper `small` (Systran).
