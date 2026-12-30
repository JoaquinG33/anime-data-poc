# Validación: metodología y resultados

Datos del 30-12-2026. **[V]** = recuento sobre todos los datos descargados; **[M]** = medido en una muestra o frente a
una lista, válido solo dentro de su margen; **[E]** = estimación; **[?]** = sin confirmar. Las tablas completas están en
`results/`; cómo rehacerlas se explica en [Reproducir](#reproducir). La conclusión está en [DECISION.md](DECISION.md).

**Ninguna cifra de precisión o cobertura es una garantía.** Los intervalos (IC) solo recogen el azar del muestreo, no
los posibles errores de quien etiquetó ni los sesgos de la lista de referencia.

## Resultado frente a los objetivos

| Objetivo preliminar | Resultado | ¿Se cumple? |
|---|---|---|
| Precisión de fusión automática ≥ 98 % | 98,5 % (197 de 200; IC 95 %: 95,7–99,5 %) | Sí en el valor medido; la muestra no basta para garantizarlo |
| Cobertura combinada ≥ 90 % | 87,2 % de la lista de referencia; **92,8 % en series de TV** | Solo en TV, y frente a esa lista |
| Título japonés + fecha exacta + tipo ≥ 90 % | 77,8 % sin TVmaze, 74,3 % con las tres; 85,5 % en TV sin TVmaze | No |

## Limitaciones de esta validación

1. **Quien etiquetó fue un agente de IA**, no una persona experta independiente. Conviene que alguien revise una
   parte de `data/validation/` antes de basar una inversión en estas cifras. Las fusiones de las rondas 2 y 3 se
   revisaron con los datos de ambas fuentes, no consultando una tercera.
2. **La lista de referencia no es independiente de Wikidata.** Procede de las categorías por año de Wikipedia en
   inglés, y cada artículo tiene un elemento en Wikidata. Favorece además las obras conocidas fuera de Japón.
3. **Nadie sabe cuántos animes existen**, así que la cobertura es siempre relativa a una lista.
4. En TVmaze, alias, temporadas y episodios se miden sobre 500 series al azar. El detalle completo no se descargó.
5. **La precisión se refiere a los datos y reglas del 30-12-2026.** Con otra ingesta, otras reglas u otra fuente hay
   que volver a medirla.

## Tamaño y solapamiento [V]

| | MADB | TVmaze | Wikidata |
|---|---|---|---|
| Producciones | 8.807 | 4.372 | 7.861 |
| Desde 2020 | **0** | 1.415 | 1.753 |
| Duplicados internos | 58 (0,7 %) | 0 | 7 (0,1 %) |
| También en otra fuente, confirmado | 25 % | 79 % | 55 % |
| Lo mismo, sumando enlaces por revisar | 43 % | 88 % | 70 % |

MADB aporta miles de obras sin enlace con las otras dos: cortos, películas educativas y series antiguas.
Hasta que se resuelvan los 1.601 enlaces MADB–Wikidata en revisión, muchas de esas obras aparecen **dos veces**
en el catálogo integrado.

## Cobertura [M]

Lista de referencia: 2.286 títulos de 12 años entre 1980 y 2025. TVmaze solo cubre televisión y web.

| Tipo | Títulos | TVmaze | Wikidata | Wikidata + MADB | Las tres |
|---|---|---|---|---|---|
| Series de TV | 1.469 | 64,9 % | 91,8 % | 92,0 % | **92,8 %** |
| Películas | 389 | 5,9 % | 78,1 % | 78,9 % | 79,2 % |
| OVA | 294 | 22,1 % | 71,1 % | 71,8 % | 71,8 % |
| ONA | 134 | 63,4 % | 77,6 % | 77,6 % | 83,6 % |
| **Total** | 2.286 | 49,3 % | 86,0 % | 86,3 % | **87,2 %** |

| Año | 1980 | 1990 | 1998 | 2004 | 2008 | 2012 | 2016 | 2019 | 2021 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Las tres (%) | 81 | 83 | 92 | 91 | 87 | 81 | 86 | 86 | 83 | 91 | 89 | 92 |

- **TVmaze solo añade 0,9 puntos** a Wikidata y MADB, sobre todo en ONA (6 puntos).
- La cifra de MADB es un mínimo: solo cuenta si el título coincide o si hay un enlace automático.
- **Qué falta (292 títulos, en `coverage_gaps.csv`):** en 217 el artículo trata de otra cosa, casi siempre el manga, el
  juego o la novela, y no encontramos un elemento propio del anime. Otros 37 están en Wikidata, clasificados solo como
  «película»; recuperarlos subiría el total a cerca del 89 % [E]. 34 artículos no tienen elemento y 4 elementos no
  tienen clase.
- **Desde 2020** (973 títulos de 4 años) las tres fuentes cubren el 88,8 %, y Wikidata sola el 87,7 %: 93 % en TV, 78 %
  en películas, 75 % en ONA y 14 de 24 OVA.

**Contraste desde Japón.** De 60 títulos al azar de la parrilla japonesa posterior a 2020, 55 eran anime japonés y
52 de ellos están en Wikidata: 94,5 % (IC 95 %: 85–98 %). En 3 casos solo consta la serie, no la temporada.

## Completitud por fuente [V]

Porcentaje de producciones con el dato. La fecha solo cuenta si incluye el día.

| Atributo | MADB | TVmaze | Wikidata |
|---|---|---|---|
| Título japonés | 93 | 56 | 91 |
| Título internacional | 2 | 100 | 96 |
| Lectura en kana | 90 | 0 | 0 |
| Título romanizado identificado | 0 | 55 | 0 |
| Fecha de inicio | 92 | 98 | 79 |
| Fecha de fin | 50 | 79 | 53 |
| Número de episodios | 49 | 47 | 54 |
| Número de temporadas | 0 | 100 | 33 |
| Estudio | 31 | 0 | 61 |
| Géneros | 0 | 85 | 60 |
| Sinopsis (inglés) | 0 | 93 | 0 |
| Estado de emisión | 0 | 100 | 0 |
| Relaciones | 90 | 0 | 74 |
| ID externos | 0 | 94 | 94 |

La fecha de fin no aplica a las películas; por eso los totales son bajos. En MADB, «relaciones» es solo el ID de
la obra a la que pertenece el registro.

## Completitud del catálogo integrado [V]

Título japonés, fecha exacta y tipo a la vez, en %:

| Perfil y tipo | Total | ≤ 1989 | 1990–2004 | 2005–2019 | 2020+ | Sin fecha |
|---|---|---|---|---|---|---|
| Sin TVmaze, todo | **77,8** | 90,5 | 84,2 | 88,1 | 84,8 | 0 |
| · Series de TV | 85,5 | 97,1 | 90,0 | 91,6 | 85,2 | 0 |
| · Películas | 71,4 | 89,7 | 80,6 | 82,7 | 85,9 | 0 |
| · OVA | 52,6 | 74,6 | 66,6 | 76,3 | 90,5 | 0 |
| · ONA | 55,4 | – | 50,0 | 69,1 | 83,8 | 0 |
| Con las tres, todo | **74,3** | 88,4 | 81,5 | 83,3 | 75,6 | 0 |

- Unos **1.500 registros no tienen fecha, ni siquiera el año** (718 en MADB y 803 en Wikidata). Son la
  principal causa del incumplimiento.
- Con TVmaze baja porque entran fichas sin título japonés: ese dato exige una llamada por serie y solo se hizo
  para unas 900. La cifra real con el detalle completo sería algo mayor [E].
- En el catálogo sin TVmaze: episodios 52 %, estudio 46 %, géneros 32 % y **ninguna sinopsis ni estado de emisión**.

## Resolución de entidades

### Precisión de las fusiones automáticas [M]

| Muestra | Obra correcta | Obra y alcance correctos |
|---|---|---|
| Ronda 2: 150 pares sin apoyo de ID | 150 de 150 | 149 (99,3 %; IC 96,3–99,9 %) |
| **Ronda 3: 200 pares al azar de todos los métodos** | 200 de 200 | **197 (98,5 %; IC 95,7–99,5 %)** |

La ronda 3 es la cifra principal: se extrajo después del último cambio de reglas. Es una muestra aleatoria simple de
5.938 de las 6.169 fusiones; se excluyeron los pares y registros ya usados para ajustar las reglas. De sus 3 fallos, 2 son
errores de alcance (una serie unida a una ficha que agrupa también sus continuaciones) y 1 es dudoso; se cuenta como
fallo. No apareció ninguna fusión entre obras distintas: eso es compatible con una tasa real de hasta el 1,9 % (IC 95 %),
es decir, **no demuestra que no haya ninguna**.

### Los 137 enlaces de alcance dudoso [V]

**Qué ocurre.** Los 2 errores de alcance de la ronda 3 comparten patrón: la ficha de TVmaze abarca más de un año, pero
Wikidata no tiene fecha de fin. El sistema no puede saber si el elemento describe la serie completa o solo una parte, y
aun así fusiona, porque un ID directo sin contradicciones le basta. Hay 137 enlaces así entre los 3.411 automáticos
TVmaze–Wikidata. Están uno a uno, con sus ID, en
[`scope_risk_links.csv`](../results/scope_risk_links.csv).

**Efecto.** La obra es la correcta, pero la entidad puede mezclar datos de una temporada con los de toda la serie:
fecha de fin, episodios, estado o sinopsis. **Solo afecta al catálogo con TVmaze**; el recomendado no los contiene.

**Cuántos son erróneos: no lo sabemos.** La ronda 3 contenía 6 y fallaban 2. Con tan pocos casos, la tasa real puede
estar entre el 10 y el 70 %: de unos 13 a unos 96 enlaces.

| Indicio en los datos | Enlaces | Revisados | Fallos | Orden de revisión |
|---|---|---|---|---|
| Otro elemento de Wikidata apunta a la misma ficha | 11 | 1 | 1 | 1.º |
| Sin indicios | 61 | 2 | 1 | 2.º |
| Wikidata declara varias temporadas | 65 | 3 | 0 | 3.º |

El indicio solo sirve para ordenar la revisión; no está validado. Por tipo: 126 son series de TV, 8 ONA y 3 OVA.
En 130, el ID de TVmaze lo declara Wikidata.

**No son los únicos sin comprobar.** El alcance solo se contrasta cuando ambas fuentes tienen fecha de fin:

| Fechas de fin disponibles | Enlaces | Revisados en la ronda 3 | Fallos |
|---|---|---|---|
| Las dos | 2.374 | 79 | 0 |
| Solo Wikidata; TVmaze sigue abierta | 446 | 7 | 0 |
| Ninguna | 243 | 8 | 0 |
| Solo TVmaze, un año o menos | 211 | 6 | 1 (el dudoso) |
| **Solo TVmaze, más de un año (los 137)** | 137 | 6 | 2 |

Los grupos de 446, 243 y 211 tienen muy pocos casos revisados para descartar el problema. El de 446 merece atención:
Wikidata da la obra por terminada y TVmaze no.

**Tratamiento.** No se han corregido: cambiar la regla invalidaría la medición de la ronda 3. El ajuste propuesto es
enviarlos a revisión y medir de nuevo con otra muestra. Mientras tanto, no debe darse por bueno su alcance.

### Cuántas coincidencias encuentra [M]

Las 144 producciones de la muestra se etiquetaron a mano contra las otras dos fuentes, sin ver lo que decidía el
sistema:

| | Fusionadas solas | Solas o en revisión |
|---|---|---|
| TVmaze–Wikidata | 46 de 55 (84 %) | 55 de 55 |
| MADB–Wikidata | 27 de 49 (55 %) | 44 de 49 (90 %) |
| MADB–TVmaze | 8 de 12 (67 %) | 9 de 12 (75 %) |
| **Total** | **81 de 116 (70 %)** | **108 de 116 (93 %)** |

En esta muestra la precisión es 81 de 81, pero **esa cifra no es válida como medida**: antes del último cambio era
85 de 87 (97,7 %) y fue esta muestra la que destapó el fallo.

### Contraste con los identificadores de Wikidata [M]

Se ocultan todos los ID, se empareja solo por título y fecha y se compara con los ID que declara Wikidata:

| | Coincide con el ID declarado | Encuentra solo | Con revisión |
|---|---|---|---|
| Wikidata–TVmaze (mitad de prueba) | 99,7 % | 79,5 % | 90,1 % |
| Wikidata–MADB (mitad de prueba) | 96,7 % | 58,2 % | 84,4 % |

Las 35 contradicciones se revisaron una a una. En las 35, según esa revisión, el sistema había elegido la obra correcta. El ID de
Wikidata apuntaba a otra obra o a un registro que no está en los conjuntos de MADB usados. **Los ID de Wikidata son muy útiles,
pero no infalibles.**

### Trabajo pendiente [V]

| Par | Automáticos | Misma obra, por revisar |
|---|---|---|
| TVmaze–Wikidata | 3.411 | 515 |
| MADB–Wikidata | 2.160 | 1.601 |
| MADB–TVmaze | 598 | 328 |
| **Total** | **6.169** | **2.444** |

El motivo más frecuente es que falta una fecha de fin para confirmar si es una temporada o la serie completa.

## Concordancia entre fuentes [V]

| Dato | MADB–Wikidata | TVmaze–Wikidata |
|---|---|---|
| Fecha de inicio idéntica | 76,6 % | 71,6 % |
| Número de episodios igual | 80,1 % | 95,8 % |
| Fecha de fin a ≤ 7 días | 93,7 % | 93,5 % |

Buena parte de las diferencias de inicio es de un día, por la forma de anotar las emisiones de madrugada. Las fechas a
menos de 7 días superan el 97 %, pero **no es un mérito**: las reglas ya exigen fechas próximas para fusionar.
El catálogo con las tres fuentes registra 484 conflictos y conserva los valores de cada una.

## Rendimiento y mantenimiento [V]

| Operación | Tiempo |
|---|---|
| Consultar una entidad completa, un título exacto o un ID | < 0,2 ms (p95) |
| Buscar parte de un título | 7 ms (p95) |
| Construir el catálogo completo | 6 s |
| Ingesta de MADB / Wikidata / índice de TVmaze | 8 s / 2–4 min / 218 s |

Son medidas en un PC con SQLite, sin concurrencia.

**Exclusión de TVmaze.** El catálogo sin TVmaze se construye con una opción y no contiene ningún valor, enlace ni
licencia suyos. Solo quedan 3.661 ID de TVmaze que publica la propia Wikidata bajo CC0.

## Errores detectados durante la validación

| Error | Cómo se detectó | Corrección |
|---|---|---|
| Precisión falsa del 100 % | Resultado demasiado bueno | La métrica ignoraba 49 contradicciones; ahora las cuenta |
| Primera temporada de MADB unida a la serie completa | Revisión manual, ronda 1 | Exigir fechas de fin compatibles |
| Lo mismo en TVmaze, incluso con ID directo | Muestra etiquetada | La regla se extendió a todos los pares: 214 fusiones menos |
| Cálculos hechos con scripts fuera del repositorio | Repaso final de reproducibilidad | El sorteo de la ronda 3, los 137 enlaces y los 292 huecos ya salen de `evaluate` |
| Una tabla cambiaba de orden en cada ejecución | Comparar dos ejecuciones | Se ordena siempre igual |

## Reproducir

`data/validation/` contiene la muestra (`sample.csv`: 108 al azar por época y tipo, más 36 casos difíciles), las
etiquetas (`labels.csv`), las fusiones revisadas (`merge_review.csv`) y las emisiones (`broadcast_review.csv`).
Los ID `broadcast:` contienen el título normalizado de la emisión en MADB.

**Con los mismos datos, `evaluate` da los mismos resultados.** Se comprobó repitiéndolo con distintas semillas internas de
Python: solo cambian los tiempos (`query_performance.csv` y los segundos de `summary.json`).

| Qué | Cómo se comprueba |
|---|---|
| Que los datos de partida son los mismos | `inputs.json`: número de registros y huella SHA-256 de cada fuente |
| Que la muestra principal no se eligió a mano | `summary.json` vuelve a sortear la ronda 3 e indica si coincide (`matches_reviewed_pairs`) |
| Versiones de Python y bibliotecas | `inputs.json` |

**Lo que no se puede reproducir desde cero**
- **Los datos exactos de TVmaze y Wikidata.** Son servicios vivos y no publicamos copias. Una ingesta nueva dará otra
  huella y cifras algo distintas. Solo MADB tiene versiones fijas (1.2.23), aunque `ingest` descarga siempre la última.
- **El sorteo de la ronda 2**, hecho con reglas anteriores. Se conservan sus pares y veredictos.
- **Los juicios manuales**: se pueden revisar, no recalcular.
- Si cambian las reglas o los datos, `matches_reviewed_pairs` pasará a `false`: será la señal de que la precisión
  publicada ya no describe el sistema y hace falta otra muestra.
