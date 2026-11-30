# Cambios

La versión va en `VERSION` y en el pie de la página. Cada cambio publicado sube el número y se anota aquí.

| Versión | Fecha | Cambios |
|---|---|---|
| 0.10 | 24 nov 2026 | La escena de objetos del inicio se sustituye por un tutorial animado en gris: la barra escribe una consulta real, aparecen tres opciones reales, se marca una y se arma el resultado con sus requisitos (inscripción NIT, reposición de placas, omisos); se detiene con el panel abierto o con texto escrito; quieta si el equipo pide reducir movimiento; en celular va arriba de los accesos |
| 0.9 | 24 nov 2026 | Enlaces directos a 12 herramientas del portal en la ficha y en la barra (`HERRAMIENTAS` en `index.html`: Verificador Integrado, Declaraguate, Agencia Virtual y su solicitud de usuario, RTU Digital, Impresión de RTU, Consulta CUI/NIT, Citas para NIT, Solvencia fiscal, verificadores de declaraciones y de factura, turno de expertaje PNC), tres como máximo, con la dirección completa; inicio sin tarjetas por categoría (quedan «Trámites» y «Lo más consultado») y con una escena animada en gris al estilo del SIBE (documento con requisitos, lupa, identificación, factura, placa), quieta si el equipo pide reducir movimiento y oculta en pantallas angostas |
| 0.8 | 24 nov 2026 | «omisos» (en frase y plural) lleva al Verificador Integrado: alias en `claves_faq.py`, sinónimo en `buscador_nuevo.py`, palabras clave reconocidas dentro de la frase en `/api/opciones`; «consultar», «revisar» y «averiguar» ya no identifican trámites; si lo único que hay son preguntas frecuentes, se listan para elegir (primero las que contienen lo escrito); fuera el cronómetro y la hora del recorrido; fuera el botón «Terminar consulta»: la atención (ruta, requisitos marcados, duración) se envía sola a `/api/cierre` al volver a Inicio o cerrar la página |
| 0.7 | 24 nov 2026 | «Asiste Libros» lleva a la página de la herramienta («AsisteLibros» escrito junto, sinónimo en `buscador_nuevo.py`); las respuestas que no son trámite ya no muestran bloques vacíos de requisitos ni de acciones; número de versión en el pie |
| 0.6 | 24 nov 2026 | «Terminar consulta» con la ruta para el analista (tabla `atenciones`, `/dudas` con clave); siglas sin trámites ajenos; consultas guiadas FEL, solvencia y consulta de NIT; botón «Atrás»; recorrido en panel con cronómetro |
| 0.5 | 24 nov 2026 | Barra única (palabras clave y preguntas debajo del buscador), 8 categorías, inicio con tarjetas y «Lo más consultado»; las 899 preguntas frecuentes con su respuesta exacta |
| 0.4 | 24 nov 2026 | Flujo por etapas con recorrido, teclas por ficha, casos especiales bajo cada requisito, normativa en cajón lateral, validador de persona |
| 0.3 | 24 nov 2026 | Buscador nuevo (palabras + significado), dictado por voz, preguntas frecuentes en la página |
| 0.2 | 23 nov 2026 | Mejoras de interfaz, PDFs del portal convertidos a texto, registro de dudas |
| 0.1 | 23 nov 2026 | Buscador, ficha con requisitos, ventanillas y normativa; preguntas de precisión (variantes) |
