# Historial técnico del prototipo (23 y 24 nov 2026)

Notas escritas durante el hackatón, en el orden en que se hicieron. Las rutas y órdenes ya están puestas al día con la estructura de este repositorio: los scripts de datos están en `herramientas/`, las pruebas en `pruebas/`, el entorno en `.venv/` y los registros de uso en `datos/`.

## Bot (prototipo v1, 23 nov 2026)
- Buscador BM25 propio (app/buscador.py), sin IA externa ni GPU: responde en milisegundos con el fragmento literal y su enlace.
- Corpus: 505 documentos públicos del portal SAT (API de WordPress), 3,046 fragmentos. Rehacer:
  `.venv/bin/python -I herramientas/construir_corpus.py` (lee corpus/crudo/).
- Evaluar contra el banco: `.venv/bin/python -I pruebas/evaluar.py` → evaluacion/resultados_*.json
- Bitácora de consultas: datos/bitacora_consultas.jsonl · calificaciones «¿le sirvió?»: datos/calificaciones.jsonl


### Ficha de respuesta (23 nov 2026)
`app/ficha.py` arma, sin IA generativa, los cuatro bloques del flujorama a partir de las fuentes encontradas: propuesta de respuesta (plantilla con cita), contexto normativo (expresiones regulares), requisitos (páginas «Requisitos y trámites» leídas de `corpus/crudo/`) y ventanillas/acciones. Sale en `/api/consultar` como campo `ficha`. La página admite `?q=` para lanzar una consulta al cargar. Logo: `app/static/logo_sat_blanco.png` (portal.sat.gob.gt).

### Preguntas de precisión (23 nov 2026)
- `app/variantes.json`: por trámite, preguntas cerradas cuyas opciones llevan a páginas exactas del portal; `app/variantes.py` las detecta y resuelve; `pruebas/probar_variantes.py` las prueba contra el banco (20/20 trámite, 12/13 dato exacto).
- `/api/consultar` acepta `tramite`, `elecciones` y `abierta` («Ninguna de estas»); devuelve `precision`.
- La página acepta `?q=…&t=<trámite>&e=pregunta:opción,…` para mostrar una respuesta ya elegida (demostraciones).

### Formularios y ruta de pago (23 nov 2026)
- `herramientas/catalogo_formularios.py` → `app/formularios.json`: 20 formularios con nombre o uso **tomado del corpus** (nada a mano); el portal escribe a veces SAT-231/SAT-861 por SAT-2311/SAT-8611 (alias). `/api/formularios` lo sirve; la página muestra el nombre al pasar el cursor sobre cualquier SAT-####.
- `ficha.flujo()`: ruta de formularios y pago en el orden de los pasos de la página (formulario → Boleta SAT-2000 → banco → anexo → oficina), con dos inicios (persona individual / jurídica) cuando la página trae ambos. Solo aparece si el trámite tiene pago.

### Primera base de datos: lo público de la SAT (23 nov 2026)
- `herramientas/bajar_publico.py` baja por la API pública del portal páginas (329), entradas (422, con noticias), categorías (16),
  etiquetas (928) y la lista de PDF (42) a `datos/publico/crudo/<fecha>/`. `--desde AAAA-MM-DDTHH:MM:SS` baja solo lo modificado.
- `herramientas/base_publica.py` arma `datos/sat_publico.sqlite`: documentos, versiones (historial que se conserva entre armados),
  trámites con familia y variante (273 en 64 familias), requisitos por tipo de persona, pasos, oficinas, formularios y
  dónde se citan, normas, archivos, fragmentos con índice FTS5 (palabras sin tildes) y trámites con índice de trigramas.
- Actualización nocturna (para programarla con cron): `.venv/bin/python herramientas/bajar_publico.py --desde <ayer> && .venv/bin/python herramientas/base_publica.py`.
- El bot todavía responde con `corpus/fragmentos.jsonl`; pasa a la base cuando esté el buscador nuevo.

### Registro de dudas (23 nov 2026)
- `app/dudas.py` → `datos/dudas.sqlite`: una fila por duda (consulta, trámite, variantes, resultado, página usada, pasos,
  copió, ¿le sirvió?, canal). Tapa NIT, DPI, teléfonos y correos antes de guardar; los nombres no se pueden tapar con seguridad.
- origen: «real» si llegó por la dirección pública (X-Forwarded-For de nginx), «interno» desde el servidor, «prueba» con `?origen=prueba`.
- Página `dudas` (enlazada al pie de la consulta) y descarga `api/dudas.xlsx?origen=real|interno|prueba|todas`.

## PDF enlazados del portal (23 nov 2026)

Las páginas públicas enlazan unos 1,250 PDF (circulares, guías, manuales, resoluciones) que antes el bot no leía.

    .venv/bin/python herramientas/bajar_pdfs.py     # baja lo que falte (1 s entre descargas) y lo pasa a texto
    .venv/bin/python herramientas/base_publica.py   # los agrega a datos/sat_publico.sqlite

- La conversión usa `pdftotext` (poppler): es local, determinista y no consume tokens de ningún modelo.
- Archivos: `datos/publico/pdf/<huella>.pdf`, texto en `datos/publico/pdf_txt/<huella>.txt`, índice en `datos/publico/pdfs.jsonl`.
- En la base, cada PDF es un documento de clase `pdf` con sus fragmentos, las normas y formularios que cita, y una fila en
  `pdfs` (páginas, caracteres, escaneado, páginas que lo enlazan).
- Los PDF escaneados (sin capa de texto) quedan marcados y sin fragmentos: necesitarían OCR (tesseract, no instalado).

## Interfaz para el operador (23 nov 2026)

Aplicadas las mejoras M1 a M6 de `docs/mejoras_interfaz_operador.md`: encabezado compacto y buscador fijo; cabecera de
ficha (trámite, variantes, fuente con fecha, formulario, costo, dónde, plazo y acciones); contexto normativo en una línea
cuando no hay norma; requisitos numerados, con contador de revisados, nota de terceros aparte y enlace a casos especiales;
teclado (foco tras cada respuesta, números para las opciones, `/`, `c`, `i`, `j`, `p`, `?`); y estados claros (cargando,
falla de conexión, ley no disponible, escalar, sistema interno, sin respaldo).

## Preguntas frecuentes en la barra de búsqueda (24 nov 2026)

- `GET /api/faq`: las 899 preguntas frecuentes del portal (sin repetidas), con subtema, página y enlace, leídas de
  `datos/sat_publico.sqlite`.
- Barra única (sin desplegable «Preguntas» ni selector de canal): al tocar la barra salen las palabras clave; al escribir,
  las claves que coinciden, hasta 6 preguntas parecidas (palabras + `/api/faq/buscar`) y «Ver opciones para…» (Enter).
  Una palabra clave elegida muestra todas sus preguntas sin cerrar el panel.
- Una pregunta elegida manda `faq` (su página) a `/api/consultar`; `faq_fija()` en `servidor.py` responde con esa misma
  pregunta y une sus trozos quitando el solape. Si la respuesta enlaza un trámite, se muestran la respuesta y la ficha.
- Medido con `pruebas/probar_faq_todas.py` → `evaluacion/faq_todas.json`: 899 de 899 dan su respuesta exacta, sin errores.
  `pruebas/probar_temas_todos.py` → `evaluacion/temas_todos.json`: 10 temas del inicio, 140 trámites y 4 consultas guiadas,
  todos con ficha, requisitos o pasos.

## Siglas, «Atrás» y cronómetro (24 nov 2026)

- `opciones_tramite`: para FEL, DTE, SOFI, OEA, CUI, DUCA e ISO (`SIGLA_EN_TITULO`) solo entran trámites cuyo título dice
  la sigla o su nombre; para todas las palabras se quitó el relleno «los 8 más cercanos» (traía traspasos con FEL/DTE,
  contadores con SOFI…). El respaldo por título de `/api/opciones` corre solo mientras carga el buscador, por palabra entera.
- `app/variantes.json`: se aplicaron de la propuesta `fel` (nueva), `fel_contrasena` (disparador más estrecho),
  `solvencia` (+ `sofi`) y `consulta_nit` (+ `cui`). Las otras 8 propuestas siguen pendientes. El ajuste de «enfoque +
  consulta» en `variantes.py` NO se aplicó: bajaba el banco de 12/13 a 11/13.
- `pruebas/probar_siglas.py`: 17 siglas y palabras sin trámites ajenos.
- Página: botón «Atrás» (tecla `b`, y la flecha del navegador) vuelve a la etapa de la última decisión; el recorrido
  va en un panel azul claro de 252 px con letra mayor y, arriba, el cronómetro de la atención con hora de inicio y hora.

## Categorías, inicio y «Terminar consulta» (24 nov 2026)

- Palabras clave en 8 categorías (`CATEGORIAS` y `CATEGORIA_FIJA` en `claves_faq.py`, por el tema de la página de
  preguntas frecuentes). La barra muestra categorías → palabras clave → preguntas; formularios y siglas solo al escribir.
- Inicio: fila «Trámites» (temas de siempre), «Lo más consultado» (`/api/populares`: consultas reales repetidas por al
  menos dos dudas, sin datos tapados ni las que nunca tuvieron respuesta) y una tarjeta por categoría.
- Atención (desde 0.8 sin botón): empieza con la primera búsqueda y se envía sola al volver a Inicio o cerrar la página. Se envía a `/api/cierre`
  la ruta con el minuto de cada paso, el desenlace (resuelta, no resuelta, se escaló), el código de operador opcional,
  la nota (tapada), los requisitos marcados, los casos especiales abiertos y la duración. Tabla `atenciones` en
  `datos/dudas.sqlite`; `dudas.atencion` agrupa las dudas de una misma atención (las que no se terminan cuentan como
  «sin terminar»). «Dudas registradas» muestra cada atención con su ruta y el Excel trae la hoja «Atenciones».
- «Dudas registradas» (`/dudas`) pide la clave `SATBOT_CLAVE_DUDAS` o la de `datos/clave_dudas.txt` (cookie de 30 días); ya no se enlaza
  desde la página pública.

## Buscador nuevo, etapas y voz (24 nov 2026)

- `app/buscador_nuevo.py`: búsqueda abierta sobre `datos/sat_publico.sqlite` (páginas, preguntas frecuentes, trámites y
  461 PDF). Combina palabras (BM25 con raíces de 5 letras, números de formulario, sinónimos del habla diaria y corrección de
  errores) y significado (modelo local paraphrase-multilingual-MiniLM-L12-v2, vectores en `datos/vectores_*`). Pondera lo raro
  de la consulta y premia títulos que coinciden. `SATBOT_ABIERTA=viejo` vuelve al buscador anterior.
- Medición (`pruebas/evaluar_buscador.py`, `evaluacion/banco_parafraseado.json`): ver `docs/`. Las preguntas de precisión
  (variantes) no cambian: 20/20 y 12/13.
- `GET /api/opciones?q=palabra`: trámites, consultas guiadas y preguntas frecuentes de una palabra suelta. La página las muestra
  por etapas, con el recorrido a la izquierda; teclas Q…P y A…L.
- `GET /api/claves`, `GET /api/faq/buscar`: biblioteca de 168 palabras clave y búsqueda dentro de las preguntas frecuentes.
- `POST /api/voz`: audio del navegador → texto con faster-whisper «small» (local). El audio no se guarda.
- Diagramas de pago revisados con `herramientas/verificar_flujos.py` (docs/verificacion_flujos.md): 1 de 51 con un aviso.
