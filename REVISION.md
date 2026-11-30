# Revisión antes de subir · satBOT v0.10

Lista para la persona encargada (Carlos Tórtola). El repositorio es una copia ordenada de la carpeta de trabajo
del hackatón. No cambia lo que hace el programa: solo dónde están los archivos y cómo se configura.

## Qué cambió respecto al original

- **Ordenado en carpetas.** Los scripts de datos pasaron de `app/` a `herramientas/`. Las pruebas de `app/` y
  `notas/` pasaron a `pruebas/`. El entorno de Python ahora va en `.venv/`, en la raíz, y ya no en `app/.venv/`.
- **Los registros de uso van en `datos/`.** Antes estaban en `evaluacion/` y en `notas/`. Son la bitácora de
  consultas, las calificaciones y la clave de `/dudas`. `SATBOT_REGISTROS` permite moverlos a otra carpeta.
- **La clave de `/dudas` se puede dar por entorno** (`SATBOT_CLAVE_DUDAS`). Si no se da, se genera como antes en un
  archivo con permiso 600, que ahora es `datos/clave_dudas.txt`.
- **El banco de 20 preguntas de la SAT es opcional.** Si no está, el servidor arranca igual y `/api/banco` devuelve
  una lista vacía. `pruebas/evaluar.py` y `pruebas/probar_variantes.py` avisan que falta y se detienen.
- **Las pruebas contra el servidor leen la dirección de `SATBOT_URL`.** Antes la tenían fija en el puerto 8840.
- **Scripts nuevos:**
  - `herramientas/bajar_corpus.py`: el original bajó `corpus/crudo/` a mano, sin script.
  - `herramientas/calcular_vectores.py`.
  - `herramientas/bajar_modelos.py`.
  - `herramientas/rehacer_datos.sh`.
  - `deploy/instalar.sh` e `deploy/iniciar.sh`.
  - Los ejemplos de systemd y nginx, con marcadores en lugar de rutas del servidor de SEGEPLAN.
- **Documentos:**
  - `docs/historial_tecnico.md` sale del README original, con las rutas puestas al día.
  - `docs/mejoras_interfaz_operador.md` y `docs/verificacion_flujos.md`.
  - `CAMBIOS.md`, con la tabla de versiones.

## Qué se dejó fuera

- `datos/dudas.sqlite`, la bitácora de consultas, las calificaciones y la clave de `/dudas`: son uso real del evento.
- `insumos/`: fichas, anexos, encuesta de 385 registros (con nombre, correo y NIT), banco de 20 preguntas e informe
  final. Es material de la SAT y de EL TIP.
- `evaluacion/banco_depurado.json`: es el banco de la SAT depurado; trae el texto literal de sus preguntas. También
  la lista de control en Excel que sale de él (`app/lista_control.py`).
- `notas/`: lectura de los insumos (resume material interno de la SAT), estudio de partición, propuestas sin aprobar
  (12 consultas guiadas, sugerencias visuales, portal de colaboradores), logs y PID.
- `deploy/` original: `eventos_innovacon.py`, `sincronizar_eventos.sh`, la ruta de MINEDUC y los instaladores de nginx
  del servidor de SEGEPLAN. Son propios de ese servidor y del tablero, no del bot.
- Datos pesados (base pública, 1,248 PDF, vectores, modelos): se rehacen con `herramientas/`.

## Preguntas abiertas

1. **¿Puede ir el banco de 20 preguntas de la SAT?** Sin él no corren dos de las seis pruebas. Si la SAT lo permite,
   basta con quitar `evaluacion/banco_depurado.json` del `.gitignore`.
2. **¿Puede ir el logo de la SAT (`app/static/logo_sat_blanco.png`)?** Está tomado del portal público. La franja dice
   «Prototipo… no es servicio oficial», pero si el repositorio va a ser público, conviene confirmarlo con la SAT.
3. **¿Licencia?** No se puso ninguna. Sin licencia, nadie más puede reutilizar el código legalmente. La decide quien
   entrega.
4. **¿Sale `/dudas` en la entrega?** Guarda consultas de los operadores, tapadas, en `datos/` del servidor donde se
   instale. Si no se quiere, basta con no publicar esa ruta en nginx.

## Prueba de instalación desde cero (30 nov 2026)

Se hizo en una copia aparte, con un entorno nuevo, en el puerto 8851. La instalación con `deploy/instalar.sh`
tomó 8 min 40 s en total: entorno, modelos, datos bajados del portal ese día sin PDF, y vectores. Ocupó 1.7 GB de
entorno, 0.9 GB de modelos y 70 MB de datos.

| Prueba | Resultado |
|---|---|
| Base pública | 751 documentos, 273 trámites en 64 familias, 3,296 fragmentos (sin PDF) |
| `probar_siglas.py` | 20/20 sin trámites ajenos |
| `probar_temas_todos.py` | 10 temas, 122 trámites, 4 consultas guiadas, 0 errores, 0 sin ficha |
| `probar_faq_todas.py` | 899/899 con respuesta literal correcta, 0 errores |
| `evaluar_buscador.py` (nuevo) | palabras propias: 39/56 exactas; preguntas frecuentes: 878/899 exactas, 891/899 en las 3 primeras |
| `verificar_flujos.py` | 273 trámites, 51 con diagrama, 1 con un problema; igual que el 24 nov |
| `catalogo_formularios.py` | los mismos 20 formularios |
| `evaluar.py`, `probar_variantes.py` | no corren: falta el banco de la SAT (pregunta 1) |

Los temas dan 122 trámites, contra 140 en la nota del 24 nov. La diferencia sale de que los datos son de otro día y
de que esta prueba no incluyó los PDF. No hubo errores.
