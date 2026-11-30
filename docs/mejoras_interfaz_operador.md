# Mejoras de la interfaz para el operador

Consulta normativa al instante · reto H-03 · revisión del 23/11/2026, 19:40

Documento de diseño del 23 nov 2026. Las mejoras M1 a M6 se aplicaron en la versión 0.2; M7 no se aprobó. Se conserva como registro de decisiones.

---

## 1. Cómo se revisó

- **Capturas** de la versión servida en 127.0.0.1:8840, todas con `origen=prueba`:
  - en 1366 px: inicio, pregunta de precisión, respuesta de inactivación, cambio de motor (ruta de pago), domicilio con persona jurídica, ley no disponible, falla del sistema (escalar), «requiere el sistema de la SAT», posible falla y consulta sin resultado;
  - la respuesta y el cambio de motor también en 1920 y 390 px;
  - la página de dudas.
- **Dónde quedaron:** en una carpeta temporal de trabajo; no se conservan en este repositorio.
- **Lo que el capturador no muestra** (clic, cursor, teclado, estados de error) se revisó en el código de `index.html`, `servidor.py`, `ficha.py` y `variantes.json`.
- **Medida de referencia:**
  - la SAT pide 25 a 30 preguntas en 5 minutos o menos (ficha del desafío), es decir, de 10 a 12 segundos por pregunta;
  - una pantalla de 1366×768 deja unos 640 px de alto útil, una vez descontadas la barra de tareas y la del navegador. Es una estimación.

## 2. Diagnóstico en breve

1. **Sin desplazarse no se ven requisitos.**
   - Franja, barra y buscador ocupan 368 px antes del primer resultado.
   - El título «Requisitos» empieza en y = 589 px (inactivación), 665 px (cambio de motor) y 667 px (domicilio).
   - El primer requisito queda entre 650 y 800 px, debajo de los 640 px útiles.
2. **La ficha no tiene título.**
   - El trámite solo aparece en la línea gris de 13 px («trámite: Inactivación de vehículo», junto a «16.3 ms»).
   - La fecha de actualización de la fuente está al pie de los requisitos, en 12 px gris.
   - Justo lo que el operador debe confirmar primero (que el trámite es el correcto, cuál es la fuente y si sigue vigente) es lo que menos se ve.
3. **Los datos que más se dictan quedan al final.**
   - Formulario, costo, dónde se gestiona y plazo están en el bloque 3.
   - En cambio de motor, la fila «Costo o pago» aparece a unos 2 120 px del borde superior.
4. **La jerarquía de letra está invertida.**
   - El título fijo de la página mide 38 px.
   - Los títulos de bloque miden 12 px, en mayúsculas espaciadas.
   - Los requisitos, que son el contenido principal, miden 14 px.
5. **Con teclado se pierde el foco.**
   - Cada respuesta a una pregunta de precisión redibuja la sección y el foco vuelve al inicio del documento.
   - Del buscador a «Copiar requisitos» hay 21 tabulaciones (cambio de motor).
6. **Los estados se confunden.**
   - Si falla la conexión, la ficha anterior sigue visible bajo la consulta nueva.
   - «Ley no disponible», «Falla del sistema» y «Requiere el sistema de la SAT» tienen el mismo estilo que una nota informativa.
   - «Sin resultado» muestra tres bloques vacíos.
7. **La persona individual por defecto no se cumple.** La última elección se guarda en el navegador y pasa a la consulta siguiente, aunque sea de otro contribuyente.

## 3. Decisiones ya tomadas

| Decisión | Cómo queda en esta propuesta |
|---|---|
| Fondo blanco | Se mantiene. Además, propongo sacar de la barra el botón «Tema» (modo oscuro); ver M14. |
| Paleta SAT y Open Sans | Se mantiene. **Cambio explícito:** el anillo de foco pasa de cian a #145faa sobre blanco, porque el cian sobre blanco tiene un contraste de 2.66:1, por debajo del mínimo de 3:1. El cian se conserva dentro de la barra marina (4.65:1). |
| Una columna de bloques parejos | Se mantiene: una sola columna. La cabecera de ficha (M2) no es un bloque, sino el título de la respuesta. |
| Sin «propuesta de respuesta» | Se mantiene. «Copiar ficha» (M10) copia texto extraído, no redacta. Sugiero borrar `bloquePropuesta()` y las reglas `.propuesta`, que siguen en el archivo sin usarse. |
| Contexto normativo arriba | Sigue siendo el primer bloque. **Cambio explícito:** la cabecera de ficha va encima. Si la SAT pide que nada preceda a la normativa, dejar arriba solo el título, las variantes y la fuente, y pasar los datos clave a la primera fila del bloque 3 (M2). |
| Persona individual por defecto | Se refuerza: hoy no se cumple (M7). |

## 4. Disposición recomendada en 1366 px

Una sola columna de unos 860 px, alineada con el buscador. El buscador queda fijo arriba al desplazarse. Ejemplo con la respuesta de inactivación; los textos de requisitos son los literales, recortados.

```
+--------------------------------------------------------------------------------------------------+
| Prototipo InnovaCon 2026 · no es un servicio oficial de la SAT · solo usa páginas públicas      |  24 px
+--------------------------------------------------------------------------------------------------+
| [SAT] | Consulta normativa al instante      Consulta  Trámites  Formularios  Novedades  Dudas    |  56 px
|       | Prototipo InnovaCon 2026 · H-03                       Puesto: Contact center v  Corte 23/11|
+--------------------------------------------------------------------------------------------------+
| [ Escriba la consulta tal como la planteó el contribuyente ............ ] [Consultar] [Prueba v] |  64 px, fija
+--------------------------------------------------------------------------------------------------+  y ≈ 144
|  Inactivación de vehículo                                    [Copiar requisitos] [Imprimir] [?]  |
|  Retiro definitivo · No · Cambiar                                                                |
|  Fuente: Inactivación de Vehículos por Retiro Definitivo (abrir) · actualizada 24/08/2026        |
|  SAT-452 Declaración Jurada para Inactivación... | Costo: Q30.00 | Con cita · 38 oficinas        |
|--------------------------------------------------------------------------------------------------|  y ≈ 270
|  (1) Contexto normativo · Las fuentes encontradas no citan ley ni artículo.                      |  una línea
|--------------------------------------------------------------------------------------------------|  y ≈ 310
|  (2) Requisitos   [ Persona individual | Persona jurídica ]                 0 de 7 revisados     |
|   1 [ ] Documento de identificación vigente: DPI o pasaporte en caso de ser extranjero (propie...|
|   2 [ ] Contar con Agencia Virtual y datos actualizados en RTU digital (propietario, mandata...  |
|   3 [ ] Estar solvente en el pago del Impuesto Sobre Circulación de Vehículos Terrestres de ...  |
|   4 [ ] Llenar el Formulario SAT-452, Declaración Jurada para Inactivación y/o Activación de ... |
|   5 [ ] Tarjeta de circulación original, en caso de no poseerla ver casos especiales (enlace)    |
|   6 [ ] Certificado de propiedad original, en caso de no poseerlo indicarlo en el formulario ... |
|   7 [ ] Placas de circulación, en caso de no poseerlas indicarlo en el formulario SAT-452.      |
|   Nota: Si la gestión es realizada por un tercero autorizado... (requisitos de terceros, enlace) |
|...................................................................... límite visible ≈ 640 px ...|
|  (3) Ventanillas y acciones inmediatas                                                           |
|   FORMULARIO   SAT-452 · Declaración Jurada para Inactivación y/o Activación de Vehículos ...    |
|   COSTO        ...           PLAZO  ...          DÓNDE SE GESTIONA  Gestión con cita · 38 ...    |
|   PASOS        1. ...  2. ...                                                                    |
|   QUÉ OBTIENE  ...          CASOS ESPECIALES  > Ver 6 casos                                      |
|  > Cómo se obtuvo (consulta, páginas, ms, tabla de fuentes)                                      |
+--------------------------------------------------------------------------------------------------+
```

**Qué se gana:**
- el contenido empieza en unos 144 px, en vez de 368;
- trámite, fuente, vigencia, formulario y costo quedan a la vista de inmediato;
- en inactivación caben los siete requisitos sin desplazarse.

**Alternativa B, solo con visto bueno.**
- Qué es: una columna lateral estrecha y fija, de unos 240 px, con índice de bloques, datos clave y acciones. Aprovecharía los 400 px que hoy quedan vacíos a la derecha en 1366.
- Inconveniente: es un recuadro de otro tamaño y se aparta de la «suavidad visual», así que no la recomiendo como primera opción.

---

## 5. Propuestas, ordenadas por impacto en el tiempo de atención

Cada propuesta indica el problema, el cambio, el esfuerzo y cuándo hacerla: hoy, durante el hackatón (24 y 25 de noviembre) o después.

### M1. Encabezado compacto y buscador fijo

- **Problema:** 368 px de encabezado antes del primer resultado. Nada de la respuesta útil se ve sin desplazarse en 1366×768. Además, el título grande se repite en cada consulta y no aporta nada.
- **Cambio:**
  - Pasar «Consulta normativa al instante» a `.marca .nombre b`, en 17 px. Dejar «Prototipo InnovaCon 2026 · H-03» en el `span`.
  - Quitar `.heroe h1`, `.heroe .sub` y `#info`.
  - Barra: `.nav .cont{min-height:56px}`, `.marca img{height:34px}`, `.aviso{padding:4px 16px;font-size:12px}`.
  - Buscador fijo en una sola fila:
    - `.heroe{padding:10px 0;position:sticky;top:0;z-index:40}`;
    - `.heroe .cont{display:flex;gap:12px;align-items:center}`;
    - `.busca{flex:1;max-width:none}`;
    - `.bajo{margin:0;flex-wrap:nowrap}`.
  - Igualar el ancho de `.cont` al de la columna de lectura (unos 900 px), para que barra, buscador y ficha compartan bordes. En 1920 px hoy la barra mide 1 120 px y la ficha 820, y la página se ve corrida a la izquierda.
- **Esfuerzo:** bajo. **Cuándo:** hoy.

### M2. Cabecera de ficha: trámite, variante, fuente, vigencia, datos clave y acciones

- **Problema:**
  - La respuesta no tiene título.
  - La vigencia aparece al pie de los requisitos en 12 px gris (`bloqueRequisitos`, línea 297).
  - Formulario, costo y dónde se gestiona están al final.
  - La línea `#estado` (`.traza`) muestra datos técnicos («16.3 ms», «3,046 fragmentos revisados») que el operador no necesita.
- **Cambio:** crear la función `cabeceraFicha(f, pr, r)` y llamarla en `pintar()` antes de `.rejilla`. Contenido:
  1. Título `<h2 class="ficha-titulo" tabindex="-1">`, en 22 px marino. Toma `pr.nombre`; en la búsqueda abierta, `f.tramite.titulo` o `f.principal.titulo`.
  2. Variantes elegidas y «Cambiar», traídas de `.precision .resumen`.
  3. «Fuente: <título> · actualizada dd/mm/aaaa», en 13.5 px color tinta (no gris).
  4. Datos clave en una línea, solo los que existan:
     - formulario principal con su nombre;
     - costo;
     - dónde se gestiona;
     - plazo.

     Conviene que `ficha.py` devuelva un campo `clave` ya armado. Hoy el costo a veces solo está dentro de «Qué obtiene»: en inactivación, «(Costo de Q30.00)», porque `montos` descarta lo que ya figura en `obtengo`.
  5. Acciones: «Copiar requisitos», «Imprimir» y, más adelante, «Escuchar».
  - Llevar los milisegundos y los fragmentos revisados a «Cómo se obtuvo» y quitar `.traza` de la vista principal.
- **Decisión:** queda encima del contexto normativo. Ver la tabla del apartado 3.
- **Esfuerzo:** medio. **Cuándo:** el título, las variantes y la fuente hoy; los datos clave durante el hackatón.

### M3. Contexto normativo compacto, siempre arriba

- **Problema:**
  - Cuando no hay norma (inactivación, sin resultado), el bloque ocupa unos 95 px para decir que no la hay.
  - `ficha.py` admite hasta 8 normas (`norm[:8]`), cada una con su cita; con tantas, los requisitos bajarían mucho.
- **Cambio:** en `bloqueNormativa(f)`:
  - si no hay normas, una sola línea `<section class="bloque min">`, con el título y el texto en la misma fila: `.bloque.min{padding:10px 0}`, `.bloque.min h2{margin:0}`;
  - si hay más de dos, mostrar dos y plegar el resto en `<details class="mas">Ver N normas más</details>`.
- **Esfuerzo:** bajo. **Cuándo:** hoy.

### M4. Requisitos para dictar y revisar

- **Problemas:**
  - Están en 14 px y sin números. El texto copiado sí va numerado (`textoCopia`: «1. …»), así que lo que el operador ve no coincide con lo que pega.
  - «Si la gestión es realizada por un tercero autorizado…» aparece como casilla, aunque es una nota (inactivación y cambio de motor).
  - Hay requisitos de varias líneas con enumeraciones internas: el tercero de domicilio trae «3.1 … 3.2 …» en cinco líneas.
  - «ver casos especiales» remite a algo plegado en el bloque 3, sin enlace.
  - La casilla mide 16 px.
- **Cambio:**
  - Numeración y tamaño:
    - `.check{counter-reset:req}`;
    - `.check li::before{counter-increment:req;content:counter(req);min-width:1.5em;font-weight:700;color:var(--primario);font-variant-numeric:tabular-nums}`;
    - `.check li{font-size:15.5px;line-height:1.5;padding:8px 0}`;
    - `.check input{width:20px;height:20px}`.
  - En `pintarRequisitos(f)`, sacar de la lista los ítems que cumplan `/^si la gesti[oó]n es realizada por un tercero/i` y mostrarlos como `<p class="nota">`, con enlace a `res.complementos[0]` cuando exista. `ficha.py` ya excluye ese mismo patrón al armar la propuesta. En `textoCopia` ese ítem va como línea final, sin número.
  - En `textoReq(it)`, partir las enumeraciones del tipo `\s\d\.\d\s` en una sublista `<ul class="sub">`.
  - Convertir «casos especiales» en un enlace que abra y muestre el `details.mas` de esa fila; requiere `id="casos"` en `bloqueAcciones`.
  - Contador «0 de 7 revisados» junto al título, actualizado en `c.onchange`. Sirve sobre todo en ventanilla.
  - Para después, y probándolo antes con los datos: poner en negrita el tramo previo al primer «:» o «,» cuando tenga 60 caracteres o menos («Documento de identificación vigente:»), para escanear la lista más rápido.
- **Esfuerzo:** bajo (números, tamaño, nota, enlace); medio (sublistas). **Cuándo:** hoy; las sublistas, durante el hackatón.

### M5. Uso con teclado

- **Problemas:**
  - En `pintar()`, `$('#res').innerHTML=h` reemplaza el botón que se acaba de pulsar. El foco vuelve al documento, y para llegar a la siguiente pregunta hacen falta unas seis tabulaciones.
  - Hay 21 tabulaciones del buscador a «Copiar requisitos». Cada mención SAT-#### dentro del texto suma una parada (`conForms` pone `tabindex="0"`).
  - No hay atajos.
  - `#banco` declara `role="listbox"` y `role="option"` pero no responde a las flechas.
  - El campo de búsqueda quita el contorno de foco (`.busca input:focus-visible{outline:0}`) y solo cambia el borde de 1 px.
- **Cambio:**
  - Al final de `pintar()`:
    - si `pr && !pr.completo`, enfocar el primer botón de la primera pregunta sin `elegida`;
    - si hay ficha, enfocar `.ficha-titulo`.
  - Precisión con números: mostrar `<kbd>1</kbd>`, `<kbd>2</kbd>`… en cada opción. Con el foco fuera de un campo de texto, el dígito n elige la opción n de la primera pregunta pendiente, y «0» equivale a «Ninguna de estas».
  - Atajos generales, activos solo fuera de los campos de texto y con la opción de apagarlos (criterio 2.1.4 de WCAG):

    | Tecla | Acción |
    |---|---|
    | / | Va al buscador y selecciona el texto |
    | Esc (en el buscador) | Limpia el campo |
    | c | Copiar requisitos |
    | i / j | Persona individual o jurídica |
    | p | Imprimir |
    | ? | Muestra la lista de atajos |

  - Quitar `tabindex="0"` de `.conform-t` dentro del texto y dejarlo solo en los chips de la fila «Formulario». Con M8 el nombre del formulario queda visible.
  - En `#banco`, quitar los roles o implementar el movimiento con ↑ y ↓.
  - `.busca:focus-within{outline:3px solid var(--primario);outline-offset:2px}`.
  - Enlace de salto «Ir a requisitos», visible al recibir el foco.
- **Esfuerzo:** medio. **Cuándo:** hoy el foco, los números y la tecla «/»; el resto durante el hackatón.

### M6. Estados claros y sin restos de la consulta anterior

- **Problemas** (capturas `escalar`, `interno`, `leyno`, `sinresultado` y `falla`):
  - Mientras carga, solo cambia la línea gris «Buscando…». La ficha anterior sigue visible.
  - Si falla la conexión, el `catch` de `consultar()` escribe «No se pudo consultar» en 13 px gris y deja la ficha anterior debajo de la consulta nueva. El operador puede dictar la respuesta equivocada.
  - «Ley no disponible», «Falla del sistema» y «Requiere el sistema de la SAT» usan `.nota`, el mismo celeste de una nota informativa, y no ofrecen ninguna acción.
  - «Falla del sistema. Es una falla del sistema: corresponde reportarla a soporte.» repite la idea.
  - En «interno» aparecen dos mensajes contradictorios: el ámbar dice «la información de abajo es orientativa» y abajo no hay información.
  - Sin resultado: alerta roja y tres bloques vacíos.
- **Cambio:**
  - **Cargando:** en `consultar()`, `#res` con `aria-busy="true"` y la clase `.cargando{opacity:.4;pointer-events:none}`; texto «Buscando «…»». Se quita al pintar.
  - **Falla de conexión:** en el `catch`, reemplazar `#res` por un panel «No hubo respuesta del servidor. Se retiró la ficha anterior.» con el botón «Reintentar» enfocado.
  - **Paneles de estado:** sustituir el mapa `AVISO` por un mapa `ESTADO` con `{clase, titulo, cuerpo, accion}`:

    | Estado | Estilo | Acción |
    |---|---|---|
    | Ley no disponible | Borde izquierdo #145faa | Referencia en 17 px y «Copiar referencia» |
    | Falla del sistema | Ámbar | «Escalar a soporte»: qué registrar (consulta, opción elegida, fecha y hora) y «Copiar para el reporte» |
    | Requiere el sistema de la SAT | Neutro | Una línea |
    | Sin fuente | Neutro | Una línea |

  - **Sin resultado:** un solo panel, «Sin respaldo en el portal», con las tres fuentes más cercanas de `r.resultados` (título, fecha y enlace, marcadas como «no verificadas»), y los botones «Reformular» y «Ver detalle».
  - **Posible falla:** en `pintar()` (línea 415), mostrar el aviso ámbar solo cuando hay ficha: `if(r.incidencia && f)`.
- **Esfuerzo:** medio. **Cuándo:** hoy lo de cargando y la falla de conexión (bajo); los paneles durante el hackatón.

### M7. Tipo de persona: individual en cada consulta nueva

- **Problemas:**
  - `PERSONA` se lee de `localStorage` (línea 366) y `consultar()` hereda `estado.persona||PERSONA` (línea 395). Si un operador eligió «Persona jurídica», el siguiente contribuyente arranca en jurídica, con riesgo de dictarle requisitos que no le corresponden.
  - Al cambiar de persona, la ruta de pago no se actualiza: `.ini.act` solo se marca al pintar (`bloqueFlujo`).
  - El estado pulsado (#f0f9ff sobre blanco) apenas se distingue.
  - En domicilio, el selector de persona y los botones de grupo («Persona Jurídica», «Persona Jurídica no Lucrativa») repiten la misma etiqueta en dos filas casi iguales.
- **Cambio:**
  - En `consultar()`, con `opc.nueva`, usar `persona:'individual'`. Dejar de guardar `satbot-persona` (línea 430). El parámetro `persona` de la URL sigue sirviendo para las demostraciones.
  - Agregar `data-persona` a `.ini` y alternar `.act` en el manejador de clic de `.persona button` (línea 429).
  - `.persona button[aria-pressed="true"]{background:var(--primario);color:#fff}`.
  - Poner los grupos en la misma fila que la persona, como segundo tramo del selector, y no repetir la etiqueta cuando coincide con la persona.
- **Esfuerzo:** bajo. **Cuándo:** hoy.

### M8. Formularios: principales separados de los de casos especiales, con el nombre visible

- **Problemas:**
  - En cambio de motor, la fila «Formulario» lista SAT-2000, SAT-2430, SAT-8370 y SAT-8933.
    - SAT-2430 y SAT-8370 solo aparecen en «Casos especiales», como alternativa en papel; se comprobó en la respuesta de `/api/consultar`.
    - Así, el operador puede pedir cuatro formularios cuando la ruta usa dos.
  - El nombre del formulario solo se ve al pasar el cursor. El operador lo dicta, y en una hoja impresa no hay cursor.
  - Sale un globo doble: `title` del navegador más el `::after` propio (`chipForm`, `conForms`).
  - La nota «Pase el cursor…» no tiene sentido en 390 px ni en pantalla táctil.
- **Cambio:** en `bloqueAcciones`:
  - Separar los formularios en dos grupos:
    - **principales:** los de `f.flujo.nodos[].formularios` más los mencionados en requisitos o pasos;
    - **el resto:** una línea «Solo en casos especiales: SAT-2430, SAT-8370».
  - Mostrar el nombre junto a cada chip principal, a partir de `infoForm(n)`.
  - Quitar el atributo `title` y conservar un solo globo.
  - Quitar la nota «Pase el cursor…» de `bloqueFlujo`.
- **Esfuerzo:** bajo. **Cuándo:** hoy.

### M9. Ruta de formularios y pago sin saltos de línea engañosos

- **Problemas:**
  - En 1366 px, la cadena de seis pasos se parte en dos filas.
  - La segunda fila («Oficina o agencia → Agencia Virtual») queda junto a «Persona jurídica» y parece la ruta de la persona jurídica, aunque la página dice que ambas usan los mismos formularios (`mismos_formularios: true`).
  - Las cajas de inicio (`.ini`) parecen botones y no responden al clic.
- **Cambio:**
  - Poner los inicios encima de la cadena, como ya se hace en móvil: `.flujo{flex-direction:column;align-items:flex-start;gap:10px}`, `.inicios{flex-direction:row;padding-right:0}` y sin los pseudoelementos de llave.
  - Así la cadena tiene los 820 px; los seis pasos ocupan unos 740.
  - Las cajas de inicio, o se convierten en el selector de persona (enlazado con M7), o se dejan como etiquetas sin borde.
- **Esfuerzo:** bajo. **Cuándo:** hoy.

### M10. «Copiar ficha» en texto plano

- **Problema:** `textoCopia(f)` solo copia requisitos. En el contact center se pega en un caso, un chat o un correo, donde también hacen falta el formulario, el costo, dónde se gestiona y la fuente.
- **Cambio:**
  - Nueva función `textoFicha(f)`, que copia en orden:
    1. trámite y variante;
    2. formularios con su nombre;
    3. costo, dónde se gestiona y plazo;
    4. requisitos numerados de la persona visible;
    5. la nota del tercero;
    6. la fuente, con la fecha de actualización y el enlace.
  - Botón «Copiar ficha» en la cabecera; «Copiar requisitos» se mantiene.
  - Es texto extraído, no una propuesta de respuesta.
- **Esfuerzo:** bajo. **Cuándo:** durante el hackatón.

### M11. Vista de impresión para ventanilla

- **Problema:** no hay `@media print`. Si se imprime hoy, salen la franja, la barra, el buscador, los botones «Sí» y «No» y las secciones plegadas cerradas (casos especiales y oficinas no aparecen).
- **Cambio:**
  - **Hoja de estilos de impresión:**
    - `@media print{.aviso,.nav,.heroe,.calif,.acciones-fila,.obtencion,.pie{display:none} body{font-size:11pt} .check input{appearance:none;border:1.5px solid #000;width:12px;height:12px}}`.
    - Encabezado de impresión: trámite, variante, persona y fecha de impresión.
    - Pie: fuente con enlace y fecha de actualización, más la leyenda «Verifique la vigencia en portal.sat.gob.gt».
  - **Secciones plegadas:** con `beforeprint` y `afterprint`, abrir los `details` de casos especiales y luego devolverlos a su estado. Las oficinas se imprimen como número, no como lista, salvo que estén abiertas.
  - **Botón:** «Imprimir requisitos», que llama a `window.print()`; atajo «p».
- **Boceto de la hoja:**

```
+------------------------------------------------------------+
| Requisitos · prototipo SAT H-03          Impreso 23/11/2026|
| Inactivación de vehículo · Retiro definitivo · No           |
| Persona individual                                          |
| Formulario: SAT-452 Declaración Jurada para Inactivación... |
| Dónde: Gestión con cita · 38 oficinas o agencias            |
|  1 [ ] Documento de identificación vigente: DPI o pasap...  |
|  2 [ ] Contar con Agencia Virtual y datos actualizados...   |
|  ...                                                        |
| Si la gestión es realizada por un tercero autorizado: ...   |
| Fuente: Inactivación de Vehículos por Retiro Definitivo,    |
| actualizada 24/08/2026. <enlace de la fuente>               |
| Verifique la vigencia en portal.sat.gob.gt.                 |
+------------------------------------------------------------+
```

- **Esfuerzo:** medio. **Cuándo:** durante el hackatón.

### M12. El canal como puesto fijo que adapta las acciones

- **Problemas:**
  - En el inicio, ninguno de los dos botones aparece marcado.
  - El canal solo se manda al registro (`servidor.py`, líneas 38 y 117) y no cambia nada en pantalla, pero ocupa el lugar más visible, junto al buscador.
  - Tras la primera consulta, el botón deja de cambiar el canal (error 20 del apartado 6).
- **Cambio:**
  - Preguntar una vez, en la primera visita, «¿Dónde atiende?», y guardarlo.
  - Mostrarlo en la barra como «Puesto: Contact center», con la opción de cambiarlo.
  - Con `document.body.dataset.canal`, adaptar la pantalla:
    - en ventanilla, «Imprimir» pasa a ser el botón principal y se ve el contador de revisados;
    - en contact center, «Copiar» es el principal y queda disponible el modo dictado (M15).
- **Esfuerzo:** bajo a medio. **Cuándo:** durante el hackatón.

### M13. Accesibilidad

- **Foco:** `:focus-visible{outline:3px solid var(--cian)}` da 2.66:1 sobre blanco, por debajo del mínimo de 3:1. Usar `outline-color:var(--primario)` (6.47:1) sobre blanco y `.nav :focus-visible{outline-color:var(--cian)}` en la barra marina.
- **Tamaños mínimos de 13 px para los datos de trabajo.** Hoy están por debajo:

  | Elemento | Tamaño actual |
  |---|---|
  | Fuente y fecha (`.norma .src`) | 12 px |
  | Línea de fuente de requisitos (estilo en línea) | 12 px |
  | `.fchip` | 12 px |
  | `.ini small` y `.n small` | 11.5 px |
  | `.solo` | 11 px |

- **Estados pulsados:** #f0f9ff sobre blanco no se distingue. Rellenar con #145faa y letra blanca en `.persona`, `.opciones` y `.grupos`, con `aria-pressed="true"`.
- **Globos de formulario:** el contenido de `::after` no lo leen los lectores de pantalla. Se resuelve mostrando el nombre (M8).
- **Esfuerzo:** bajo. **Cuándo:** hoy el foco y los estados pulsados; los tamaños durante el hackatón.

### M14. Jerarquía de letra y textos que sobran

- **Problemas:**
  - Los títulos de bloque (`.bloque h2 .ceja`) miden 12 px, en mayúsculas espaciadas: son lo más pequeño de la página.
  - Hay textos que explican cómo funciona la herramienta, algo que el perfil pide evitar: «Bot de asistencia para el colaborador tributario», «Si la consulta admite variantes, primero se precisa cuál aplica», «Orden tomado de los pasos de la página…» y las descripciones de los tres bloques en la pantalla inicial.
- **Cambio:**
  - Títulos de bloque en 16 px, seminegrita, marino, en minúsculas normales; se mantienen los números.
  - Quitar esos textos.
  - En la pantalla inicial, sustituir los tres bloques vacíos por «Trámites más consultados», tomados de `api/dudas`, como botones de acceso directo.
  - Sacar «Tema» de la barra, porque la decisión es fondo blanco y el modo oscuro no se revisó en la ruta de pago ni en los globos.
- **Esfuerzo:** bajo. **Cuándo:** hoy; la pantalla inicial con trámites frecuentes, durante el hackatón.

### M15. Modo dictado y botón de audio

- **Problema:**
  - En contact center, la lectura en voz sintética sonaría en los audífonos del operador, encima de la voz del contribuyente.
  - Lo que de verdad ayuda en llamada es no perder el renglón mientras se dicta.
- **Cambio:**
  - **Modo dictado:**
    - resalta el requisito n;
    - Espacio o ↓ avanzan y marcan la casilla, ↑ retrocede;
    - un contador indica «Requisito 3 de 7».
  - **Botón de audio:** «Escuchar requisitos», dentro del grupo de acciones de la cabecera, sin bloque nuevo.
    - Usa `speechSynthesis` con `lang='es'`, lee el título y los requisitos numerados, y se detiene con Esc.
    - Sirve más en ventanilla, por el parlante, o como apoyo de accesibilidad.
    - Falta comprobar que los equipos de la SAT tengan una voz en español instalada.
- **Esfuerzo:** medio. **Cuándo:** después; si sobra tiempo, el modo dictado durante el hackatón.

### M16. Secciones Trámites, Formularios, Novedades y Dudas

- **Cambio:** enlaces de texto en la barra marina («Consulta · Trámites · Formularios · Novedades · Dudas»), con Consulta marcada. Cada sección va en su propia página, como `dudas.html`, para que la pantalla de consulta no crezca.

  | Sección | Contenido y fuente de datos |
  |---|---|
  | Formularios | `/api/formularios` ya entrega 20 formularios con nombre y uso tomados del corpus. Tabla por número; desde la ficha, cada SAT-#### abre su fila. |
  | Trámites | `datos/sat_publico.sqlite` tiene 273 trámites en 64 familias. Índice por familia; elegir uno lleva a la ficha y se salta la precisión. |
  | Novedades | Tablas `entradas` y `versiones` (historial). En la ficha, una marca «La página cambió el dd/mm» si la fuente cambió en los últimos 30 días: es el mejor indicio de vigencia. |
  | Dudas | Hoy solo se llega desde el pie. Pasarlo a la barra. Cuando el operador responda «No» a «¿Le sirvió?», pedirle opcionalmente un motivo corto: falta el dato, el dato es distinto u otro. |

  En 390 px, los enlaces van en un menú.
- **Esfuerzo:** medio a alto. **Cuándo:** el enlace a Dudas en la barra, hoy; el resto, después.

### M17. Estado de la ficha en la dirección

- **Problema:**
  - No hay `history.pushState`: «Atrás» no regresa a la ficha anterior.
  - No se puede pasar el enlace de una ficha a un supervisor.
- **Cambio:**
  - Guardar en la dirección solo `t`, `e` y `persona`, con el nombre del trámite como `q`.
  - No guardar el texto libre de la consulta: puede traer NIT o DPI, y `dudas.tapar` protege el registro del servidor, pero no el historial del navegador ni la bitácora de nginx.
- **Esfuerzo:** bajo. **Cuándo:** durante el hackatón o después.

### M18. Ancho de 390 px

- **Problemas** (captura `respuesta_390`):
  - el campo corta la consulta («Requisitos de inactiva») y el botón nativo de borrar se monta sobre el texto;
  - «Consultar» ocupa el 40 % del ancho;
  - la franja usa dos líneas y la barra tres.
- **Cambio:**
  - en `@media (max-width:560px)`: botón con ícono o debajo del campo, franja en una línea y barra en una sola fila;
  - no es el ancho del operador, así que la prioridad es baja.
- **Esfuerzo:** bajo. **Cuándo:** después.

---

## 6. Errores e incoherencias vistos en las capturas o el código

| # | Dónde | Qué pasa | Arreglo |
|---|---|---|---|
| 1 | `motor_1366` | La fila «Formulario» incluye SAT-2430 y SAT-8370, que solo aparecen en «Casos especiales». | M8 |
| 2 | `motor_1366` | La ruta partida en dos filas parece la ruta de la persona jurídica. | M9 |
| 3 | `motor_1366` | «Costo o pago: Q60.00 — Q60.00 y certificado de propiedad Q 60.00..»: el valor se repite y hay doble punto. | En `ficha.py`, no anteponer el valor cuando el contexto empieza por él y recortar los puntos finales. |
| 4 | `motor_1366`, `domicilio_1366` | «Pasos» numera los subpasos como pasos (motor: el 5 termina en «siguientes pasos:» y sigue con 6 a 9; domicilio: 2 → 3 a 7). En motor, los pasos 2 y 3 son costos. | En la extracción de `est["pasos"]`, anidar lo que sigue a un paso que termina en «:». |
| 5 | `domicilio_1366` | «Ver 1 casos». | En `bloqueAcciones`, singular cuando hay un solo caso. |
| 6 | Inactivación, motor | La nota del tercero aparece como casilla. | M4 |
| 7 | `escalar_1366` | «Falla del sistema. Es una falla del sistema: …»: la idea se repite y el estilo es de nota informativa. | M6 |
| 8 | `interno_1366` | El aviso ámbar dice «la información de abajo es orientativa» y abajo solo está «Requiere el sistema de la SAT». | M6 |
| 9 | `falla_1366` | «No me deja entrar a Agencia Virtual, sale error» lleva a «Usuario de Agencia Virtual» y pregunta «¿Cómo lo tramita?», mientras el aviso habla de una posible falla. | Revisar los disparadores en `variantes.json`: el de `contrasena_agencia` es «banca virtual\|contrasena\|clave\|password» y no cubre «no me deja entrar». |
| 10 | Código, líneas 366, 395 y 430 | La persona elegida pasa a la consulta siguiente. | M7 |
| 11 | Código, línea 429 | Al cambiar de persona no se actualiza la ruta de pago. | M7 |
| 12 | Código, `consultar()` | Si falla la conexión, la ficha anterior sigue visible. | M6 |
| 13 | Código, `chipForm` y `conForms` | Globo doble (`title` más `::after`). | M8 |
| 14 | Inicio | El canal aparece sin selección y no cambia nada en pantalla. | M12 |
| 15 | Inactivación, motor | Los requisitos remiten a «casos especiales» sin enlace. | M4 |
| 16 | `motor_1366` | El plazo de «veinte (20) días hábiles» solo está en la cita normativa y en «Casos especiales»; no hay fila «Plazo». | Que `ficha.py` busque también el plazo en la normativa y en los casos (M2, datos clave). |
| 17 | Código | `bloquePropuesta()` y `.propuesta` siguen en el archivo sin usarse. Además, su botón usa `id="bcopiar"`, el mismo que el de requisitos. | Borrarlos. |
| 18 | Barra y franja | «Prototipo InnovaCon 2026» aparece dos veces. | M1 |
| 19 | `respuesta_1920` | La barra mide 1 120 px y la ficha 820: los bordes no coinciden y la página se ve corrida a la izquierda. | M1 |
| 20 | Código, líneas 429 y 431 | **El canal deja de funcionar tras la primera consulta.** Los botones del canal están dentro de `.persona.canal`, así que `document.querySelectorAll('.persona button')` en `pintar()` les cambia el manejador de clic. Después de la primera ficha, pulsar «Contact center»: (a) no cambia `CANAL`, y el registro de dudas recibe el canal anterior; (b) lo marca como pulsado aunque no se guardó; (c) guarda `undefined` en `satbot-persona` y deja la ruta de pago sin ningún inicio marcado. | Usar `.persona:not(.canal) button` o `[data-persona]` en las líneas 429 y 431. Esfuerzo bajo; hoy. |

## 7. Página de dudas (`dudas.html`)

- El código acepta `origen=prueba`, pero no hay botón para verlo: esas filas solo aparecen en «Todas». Además, el pie explica «Uso real» y «Pruebas internas», pero no «Pruebas a mano». Agregar el botón y una línea de explicación.
- «Más frecuentes» cuenta textos literales, así que «Cambio de motor» y «Cambio de motor de un vehículo» se cuentan por separado. Para después: agrupar por trámite cuando lo haya.
- Para la integración, ver M16 (enlace en la barra).

## 8. Calendario y esfuerzo

| Cuándo | Propuestas | Esfuerzo |
|---|---|---|
| Hoy | Error 20 (canal), M1, M2 (título, variantes y fuente), M3, M4 (números, tamaño, nota, enlace), M5 (foco, números en la precisión, tecla «/»), M6 (cargando y falla de conexión), M7, M8, M9, M13 (foco y estados pulsados), M14, enlace a Dudas en la barra; errores 3, 5 y 17 | Bajo cada una |
| Hackatón | M2 (datos clave), M4 (sublistas), M5 (resto), M6 (paneles de estado), M10, M11, M12, M13 (tamaños), M17; errores 4, 9 y 16 | Bajo a medio |
| Después | M15, M16 (Trámites, Formularios, Novedades), M18, negritas en requisitos, agrupación en Dudas | Medio a alto |

Si solo hay tiempo para cinco cambios esta noche: el error 20 junto con M7 (canal y persona, ambos de una línea), M1, M3, M4 (números y nota) y M6 (falla de conexión). Juntos ponen los requisitos a la vista sin desplazarse, evitan dos errores que pueden llevar a dictar una respuesta equivocada y corrigen el canal que llega al registro de dudas.
