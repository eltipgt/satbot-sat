# Verificación de la «Ruta de formularios y pago»

Generado por `herramientas/verificar_flujos.py`. Cada diagrama (`ficha.flujo`) se compara con los pasos de su propia página con expresiones independientes de las de `ficha.py`. Una fila = un problema; la evidencia es una cita literal de los pasos (o de los requisitos, si así se indica). F4 es de `estructurar()` y se cuenta en todas las páginas.

## Totales

| Medida | Valor |
|---|---:|
| Páginas de trámite con estructura | 273 |
| Con diagrama | 51 |
| Sin diagrama | 222 |
| Páginas con ≥1 problema firme (todo salvo C3 y F4, que son avisos) | 1 |
| Diagramas con ≥1 problema (sin contar F4) | 1 |

| Código | Problema | Páginas |
|---|---|---:|
| A1 | Formulario del diagrama que no aparece en el texto | 0 |
| A2 | Número de formulario partido («SAT-893 3») | 0 |
| A3 | Formulario citado como documento o condición, no como formulario a llenar | 0 |
| B1 | Orden de nodos distinto al de la primera mención en los pasos | 0 |
| B2 | Boleta antes del formulario que la genera | 0 |
| C1 | Nodo de pago/boleta sin mención de pago en los pasos | 0 |
| C2 | Sin diagrama aunque los pasos piden pago (mención fuerte) | 0 |
| C3 | Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | 7 |
| D1 | Formulario de la ruta que falta en los nodos | 0 |
| D2 | Paso de la ruta omitido (pago, oficina, Agencia Virtual o anexo) | 0 |
| E1 | Conteo de requisitos del inicio distinto del que muestra la lista | 0 |
| E2 | «Mismos requisitos» falso | 0 |
| E3 | Inicio de persona que no corresponde | 0 |
| E4 | Diagrama sin inicio | 0 |
| E5 | «Mismos formularios» dudoso | 0 |
| F1 | Nodo duplicado (mismo formulario dos veces) | 0 |
| F2 | Oficina y Agencia Virtual a la vez contra lo que dice la página | 1 |
| F3 | Nodo sacado de un paso condicional o de un subpaso | 0 |
| F4 | Costos o celdas de tabla guardados como pasos | 0 |
| F5 | Página con varias rutas fundidas en una sola cadena | 0 |

## Trámites con problemas

| Trámite | Problema | Evidencia | Diagrama (inicios ⇒ nodos) |
|---|---|---|---|
| [Entrega de Distintivos de Control de Productos Importados en SAT a…](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/despacho-de-distintivos-de-control-de-productos-importados-a-los-fabricantes-o-importadores-domiciliados-en-el-pais-y-a-las-personas-individuales-y-juridicas/) | F2 · Oficina y Agencia Virtual a la vez contra lo que dice la página | la columna lateral dice «Gestión a través de Agencia Virtual» y hay nodos de oficina y de Agencia Virtual | Persona individual (3 requisitos) \| Persona jurídica (mismos requisitos) ⇒ Declaraguate [8028] → Boleta de pago [2000] → Pago en banco → Agencia Virtual → Oficina o agencia · mismos formularios |
| [Activación de Vehículos por Retiro Definitivo](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/activacion-de-vehiculos-por-retiro-definitivo/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria con los Requisitos y pagos realizados. | — |
| [Activación de Vehículos por Retiro Definitivo Aseguradora](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/activacion-de-vehiculos-por-retiro-definitivo-aseguradora/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria con los requisitos y pagos realizados. | — |
| [Activación de Vehículos por Robo o Hurto](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/activacion-de-vehiculos-por-robo-o-hurto/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria, se te requerirá que realices el pago por reposición de distintivos: | — |
| [Actualización de Distintivos (placas)](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/actualizacion-de-distintivos/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria con los requisitos y pagos realizados. | — |
| [Inactivación de Vehículos por Retiro Definitivo Aseguradora](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/inactivacion-de-vehiculos-por-retiro-definitivo-aseguradora/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria con los Requisitos y pagos realizados. | — |
| [Inactivación de Vehículos por Retiro Temporal Aseguradora](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/inactivacion-de-vehiculos-por-retiro-temporal-aseguradora/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …Agencia Tributaria con los Requisitos y pagos realizados. | — |
| [Inscripción de Vehículos Para Funcionario, Diplomático, Misión…](https://portal.sat.gob.gt/portal/requisitos-tramites-agencias/inscripcion-de-vehiculos-para-funcionario-diplomatico-mision-diplomatica-cuerpo-consular-organismo-y-mision-internacional-agencias-proyectos-y-programas-de-cooperacion/) | C3 · Sin diagrama; los pasos solo aluden a «pagos realizados» (mención débil) | …aciones Exteriores con los requisitos y pagos realizados. | — |
