# PoC 2, ampliación: Annict con datos reales y catálogo unificado

30-12-2026. Los criterios se escribieron antes, en [PLAN_EXTENSION.md](PLAN_EXTENSION.md). Todas las tablas están en
[results/poc2/extension/](../../results/poc2/extension/) y solo contienen ID, etiquetas propias y estadísticas.

**[V]** recuento o lectura directa; **[M]** medido en una muestra o frente a una lista; **[E]** estimación; **[S]** simulado;
**[H]** hipótesis; **[?]** sin verificar. **Las etiquetas las puso un agente de IA: no equivalen a una validación humana.**

## Resumen

**Annict cumple el criterio original.** Tiene el 98,6 % de las temporadas de TV desde 2020 y el 96,8 % de ellas trae título, tipo y día [M]. Con él,
la cobertura de las tres fuentes sube del 78,5 % al 99,2 %.

**El catálogo compite en series de TV, no en el resto.** Películas, OVA y ONA japonesas están en un 88–90 %, pero de muchas solo se conoce el
**trimestre** de estreno, no el día [M]. Las tres fuentes juntas no cumplen el 90 % de fichas completas.

**La dependencia de Annict es alta:** sin él se pierde el 61 % de las fichas desde 2020 [S].

**La PoC 3 no debería empezar todavía.** Falta una de las dos condiciones que se fijaron: la revisión por una persona experta. *Actualización del 31-12-2026: la auditoría
ciega que la sustituía provisionalmente [no se aprueba](AUDIT_CLOSING.md).*

| | Criterio | Resultado | ¿Cumple? |
|---|---|---|---|
| X1 | Copia completa, sin repetidos ni huecos | 374 de 374 rangos, 18.106 obras, 0 repetidas; la segunda ejecución no hace peticiones [V] | **Sí** |
| X2 | ≥ 95 % de presencia y ≥ 95 % con título, tipo y día | 98,6 % y 96,8 % [M] | **Sí** |
| X3 | Uniones con Annict correctas ≥ 98 % | 248 de 248 [M] (intervalo: 98,5–100 %) | **Sí** |
| X3 | Fichas con título, tipo y día ≥ 90 % | 52,9 % en todo el catálogo; 85,7 % en la TV desde 2020 [V] | **No** |
| X3 | Procedencia, reconstrucción idéntica e ID estables | 359.362 de 359.362 valores; idéntico; ningún ID sin destino [V] | **Sí** |
| X4 | Precisión al identificar la obra ≥ 95 % | 46 de 49 respuestas exactas (93,9 %); 47 de 49 obras (95,9 %) [M] | **No demostrado** |
| X5 | Datos protegidos ante fallos | 19 de 19 escenarios [S] | **Sí** |
| X6 | ≤ 10 h/semana en el caso central | 5,6 h; hasta 7,4 h con la definición anterior [E] | **Sí** |
| X7 | Competir por formato | Solo la TV | **TV sí; resto no** |

## Antes y después de Annict

| Medida, desde 2020 | MADB + Wikidata | Con Annict |
|---|---|---|
| Temporadas de TV de la lista de referencia | 78,5 % | **99,2 %** [M] |
| Películas japonesas con historia | 50 % | **88 %** [M] |
| OVA | 21 % | **90 %** [M] |
| ONA | 22 % | **88 %** [M] |
| Especiales | 12 % | **76 %** [M] |
| Fichas en el catálogo | 1.992 | **5.421** [V] |
| Fichas con título, tipo y día | 1.655 | **2.664** [V] |

**Las estimaciones por mapas de ID eran buenas.** Predecían un 98,2 % de TV en Annict, un 88–90 % en películas, OVA y ONA y un 76 % en especiales.
Las 1.807 temporadas estimadas existen de verdad.

## X1. La copia

- 375 peticiones, una cada 20 segundos, en 2 h 5 min. ID más alto: 18.656 [V].
- Con el método antiguo (páginas) se habían visto 268 obras: están todas. También están las 17.858 del mapa público [V].
- La segunda ejecución usó solo la caché: 0 peticiones y 0 cambios [V].

## X2. Calidad de Annict

**Fuerte en lo reciente.** La presencia es estable en todas las épocas: 99,1 % (1960–1989), 99,2 % (1990–2004), 99,3 % (2005–2019) y 98,6 %
(2020–2026) [M]. Están las 162 temporadas de los últimos seis meses y las 64 que se anuncian para los próximos [M].

**De las 25 temporadas que faltan, 13 sí tienen ficha** con el mismo título, pero sin el ID que las enlaza [V].

| Completitud | TV desde 2020 | Las 18.106 obras |
|---|---|---|
| Título y tipo | 100 % | 98,7 % |
| **Día de estreno** | **96,8 %** | **19,4 %** |
| Al menos el trimestre | 99,9 % | 95,2 % |
| Episodios | 98,9 % | 44,8 % |
| Título en inglés | 93,6 % | 68,7 % |
| Lectura en kana | 97,7 % | 66,4 % |
| Serie a la que pertenece | 64,1 % | 60,6 % |

**El día casi no existe fuera de la TV reciente:** sale de las emisiones, y Annict no las tiene antes de 2014, ni casi nunca para cine (4 de 758 películas desde 2020) u OVA (1 de 184) [V]. Se probó otra
vía, el campo `released_on` de su API REST: viene vacío en las 200 obras consultadas [M]. No merece la pena volver a intentarlo.

**Consistencia [M]**

| Frente a | Resultado |
|---|---|
| Wikidata, desde 2020 | Mismo día en el 86,2 %; un día de diferencia como mucho en el 92,6 %. Muchas emisiones son de madrugada |
| Wikidata, desde 2020 | Mismo número de episodios en el 91,3 % |
| MADB, todas las épocas | Mismo número de episodios en el 69,4 %: MADB suele contar segmentos |
| Lista de emisiones, TV desde 2020 | Mismo mes en el 98,1 %; mismo número de episodios en el 90,4 % |

**Defectos encontrados [V]**

- **ID de MyAnimeList compartidos** por 389 obras (2,9 %) y con años que no cuadran en 251 (1,9 %). Por eso un ID solo no basta para unir.
- **59 ID de しょぼいカレンダー compartidos**, casi todos de bloques con varios cortos.
- **El 90 % de los títulos «en inglés» que se pueden comparar son la transcripción** del japonés, no una traducción.
- **Sin tipo para especiales:** los archiva como TV.
- **Corta algunas temporadas en dos mitades** que Wikidata trata como una (61 casos, a revisión).
- **Reposiciones:** la primera emisión registrada es una reposición en 421 obras y queda fuera de su trimestre en otras 150. El adaptador las descarta.
- **Duplicados exactos: ninguno.** Los 82 pares de título casi igual en el mismo trimestre que se examinaron por encima son partes o capítulos distintos.

**Qué cifras no prueban nada por sí solas**

- Annict se sincroniza en parte con しょぼいカレンダー, y el mapa público sale de Annict: sus acuerdos del 98–100 % no son independientes.
- La presencia sí se confirma con otra lista: Annict tiene el 99,3 % de las 1.437 series de TV de anime-offline-database.
- El tipo coincide porque se exige para unir.

## X3. El catálogo unificado

**Contenido [V]:** 23.117 fichas (temporadas, películas, OVA…), 913 series que las agrupan, 291 arcos de series largas y 359.362 valores en 56 MB.
Se construye en unos 15 segundos. Está fuera del repositorio porque contiene datos de las fuentes.

### Reglas

1. **Cada ficha es una temporada.** Una página que abarca la obra completa pasa a ser *serie* y nunca se une a una temporada.
2. **Nada se une por una sola pista dudosa.** Título e ID deben encajar con fecha, tipo y número de temporada. Si no, va a revisión.
3. **Todos los valores se guardan,** con proveedor, campo y licencia. Solo uno por campo se marca como elegido.
4. **Orden de prioridad:** la fecha más exacta; después, lo que digan dos fuentes; después, la fuente más fiable en ese campo:

| Campo | Orden | Coincidencia con la lista de referencia [M] |
|---|---|---|
| Título japonés | Annict, Wikidata, MADB | 93 %, 85 %, 78 % |
| Estreno | MADB, Wikidata, Annict | 98 %, 97 %, 98 % |
| Final | Wikidata, MADB | 95 %, 91 % |
| Episodios | Wikidata, Annict, MADB | 93 %, 87 %, 72 % |
| Tipo | Annict, Wikidata, MADB; «especial» gana al «TV» de Annict | 97–100 % |

En el estreno, MADB va delante de Annict con cifras iguales porque es independiente de la lista.

### Precisión

| Uniones | Correctas |
|---|---|
| **Con Annict, muestra nueva y a ciegas** | **248 de 248** [M] |
| MADB–Wikidata por título parecido (41 en todo el catálogo) | 27 de 29 (93 %) [M] |

**Un 100 % exige desconfiar,** así que se buscó una prueba ajena a la regla: los ID de AniList, AniDB y ANN que guarda Wikidata, que la regla no lee.
Confirman 6.137 de las 6.146 uniones Annict–Wikidata que permiten comprobarlo (99,85 %). En las unidas **solo por título**, las más
expuestas, confirman 174 de 180 (96,7 %); parte de esos seis casos son ID erróneos en la fuente. Las uniones Annict–MADB no tienen una prueba parecida.

**Los dos fallos de la segunda fila** unen una parte con el conjunto. La regla no se ha retocado después de verlos. Se recomienda mandar esas
41 uniones a revisión.

### Lo que queda por resolver

- **Duplicados:** el 5 % de las fichas de Annict tiene otra ficha equivalente sin unir (intervalo: 2,7–9,0 % en las ya unidas; 2,0–12,2 % en las solas) [M]. Es el
  precio de preferir la revisión al error.
- **Cola:** 1.519 parejas dudosas. La causa más común es un tipo distinto entre fuentes (438) [V].
- **Conflictos graves** (año, mes o tipo): 336 fichas, el 1,5 % [V].
- **Completitud:** falta sobre todo el día. Con el trimestre, el 90,2 % de todo el catálogo y el 99,1 % desde 2020 tiene fecha de estreno utilizable [V].

| Desde 2020 | Fichas | Título, tipo y día | Con trimestre al menos |
|---|---|---|---|
| TV | 2.206 | 85,7 % | 99,7 % |
| Películas | 799 | 33,9 % | 98,2 % |
| ONA | 1.813 | 20,4 % | 99,0 % |
| OVA | 193 | 10,4 % | 99,0 % |

La TV baja aquí al 85,7 % porque el catálogo incluye cortos y series extranjeras que la lista de X2 no recoge.

## X4. Identificar la obra cuando falta la temporada

**Por qué fallaba.** De las 24 obras mal asignadas por la primera regla [V]:

| Causa | Casos | Con la segunda regla |
|---|---|---|
| Subtítulo libre tomado por una secuela | 11 | 6 se abstiene, 2 acierta, 3 siguen mal |
| Película u OVA asignada a una temporada de TV | 6 | 5 se abstiene, 1 acierta |
| Solo coincide la marca | 5 | 5 se abstiene |
| Obra derivada o nueva versión | 2 | 2 se abstiene |

**Resultado en temporadas nunca vistas [M]:**

| Regla | Muestra | Respuestas exactas | Afirma en |
|---|---|---|---|
| Primera | Rondas 1 y 2 | 160 de 179 (89,4 %) | 100 % |
| Segunda, revisión 1 | Rondas 1 y 2 | 129 de 133 (97,0 %) | 72 % |
| **Segunda, revisión 2 (la actual)** | Ronda 2 | **46 de 49 (93,9 %)** | 74 % |

La segunda regla es mejor, pero **la versión actual no demuestra el 95 %** y la muestra es pequeña. A cambio, deja sin responder uno de cada cuatro casos. Annict
reduce mucho el problema: ya aporta la mayoría de las temporadas que faltaban.

**Lo que esta medida no ve** (añadido el 31-12-2026): cuenta como acierto «es esta obra, falta la temporada» aunque la temporada tenga registro. La auditoría encontró cinco casos
así en nuestros propios datos ([detalle](AUDIT_CLOSING.md#efecto-en-la-regla-nueva-de-identificación)).

## X5. Resistencia

19 fallos provocados sobre una copia de las 18.106 obras reales: datos a medias, cortes de red, ID cambiados, texto japonés dañado, duplicación
masiva, servicio caído, cambio de formato, bajas y fusiones en origen. **En los 19 se conservan los datos y se demuestra cómo volver atrás** [S].

**Límite conocido:** tres fechas falsas pero verosímiles **se aplican**. Ninguna regla automática puede distinguirlas de una corrección; el historial
permite deshacerlas.

## X6. Doce meses de mantenimiento

### Lo ocurrido de verdad en 2026 [V]

Se reproducen por mes las obras con estreno en 2026, sobre los datos actuales. Entran 1.172 registros, que dan 858 fichas nuevas, 30 dudas y 18 conflictos
graves. El trabajo se concentra en enero, abril, julio y octubre.

### Año sintético [S]

| | Tasas medidas | Tasas triples | Annict caído tres meses |
|---|---|---|---|
| Correcciones | 1.565 | 4.567 | 1.565 |
| Fusiones y bajas en origen | 1.058 | 3.138 | 1.058 |
| Dudas y conflictos nuevos | 382 | 981 | 383 |
| ID sin destino | **0** | **0** | **0** |
| Registros que cambian de ficha | 3 | 11 | 3 |

La tasa de fusiones (1,5 % al año) está medida en Wikidata. La de bajas es un **supuesto**: se usa la misma. Aplicar esas tasas a Annict también lo es.

### Coste [E]

| Horas por semana | Favorable | Central | Adverso |
|---|---|---|---|
| Estimación anterior | 2,2 | 7,3 | 28,4 |
| **Con los datos nuevos** | **1,9** | **5,6** | **21,0** |

**La bajada no se debe a Annict.** Casi toda viene de contar mejor las correcciones: antes, cualquier valor sustituido (12,5 % de las fichas al año); ahora, solo
las que **contradicen** un título, una fecha o un número de episodios (4 de 176, el 2,3 %; intervalo: 0,9–5,7 %) [M]. Con el extremo alto serían 6,4 h y con cualquier
contradicción, 7,4 h. Los minutos por tarea **siguen siendo un supuesto**.

- **Cola:** con 5 h/semana se vacía antes de un año en el caso central; con 2 h/semana no se vacía nunca [S].
- **Carga técnica:** 16–19 s por actualización mensual, 23 MB la copia de Annict y 56 MB el catálogo [V].

### Perder una fuente [S]

| Se pierde | Fichas perdidas | Desde 2020 | Estrenos de los últimos 6 meses que nadie más tiene |
|---|---|---|---|
| **Annict** | 9.437 | **3.326 de 5.421 (61 %)** | **64 %** |
| MADB | 3.566 | 0 | 0 % |
| Wikidata | 1.711 | 166 | 5 % |

Si la pérdida es temporal, los ID vuelven a ser los mismos. Si Annict cierra, se conserva lo guardado, pero se detiene la entrada de novedades.

## X7. Frente al sector

Referencia: anime-offline-database, que reúne los grandes catálogos occidentales. Solo obras **japonesas con historia** desde 2020 [M]:

| Formato | Obras | Presencia | Título, tipo y día | Con trimestre | Lectura estricta | Aceptando el trimestre |
|---|---|---|---|---|---|---|
| **TV** | 1.437 | **99,5 %** | **98,6 %** | 100 % | **Compite** | Compite |
| Películas | 370 | 87,6 % | 62,0 % | 99,4 % | No incluir todavía | Aceptable, avisando |
| OVA | 63 | 90,5 % | 21,1 % | 94,7 % | No incluir todavía | Aceptable, avisando |
| ONA de más de 5 min | 269 | 91,8 % | 53,4 % | 99,6 % | No incluir todavía | Aceptable, avisando |
| ONA de menos de 5 min | 208 | 82,7 % | 39,0 % | 99,4 % | No incluir todavía | No incluir todavía |
| Especiales | 138 | 76,1 % | 18,1 % | 98,1 % | No incluir todavía | No incluir todavía |

La columna estricta es el criterio. La última es información, no un sustituto.

**Lo que echaría en falta un usuario habitual, incluso en TV:**

| | TV | Películas |
|---|---|---|
| Sinopsis | **0 %** | **0 %** |
| Imagen | **0 %** | **0 %** |
| Género | 40 % | 40 % |
| Estudio | 55 % | 39 % |
| Fecha final | 69 % | – |
| Agrupada con sus otras temporadas | 41 % | 0 % |
| Episodios | 99 % | – |
| Título inglés o transcrito | 97 % | 90 % |

**Dónde se puede competir:** temporadas de TV japonesas de cualquier época (98–99 % de presencia) y novedades, con títulos originales, lecturas y
procedencia de cada dato. **Dónde no:** animación china, vídeos musicales, cortos y fichas ricas en texto e imagen.

**Orden para un MVP:**

1. **Series de TV.** Es lo único listo.
2. **Películas,** si se acepta mostrar «verano de 2024» cuando no se sepa el día. Son pocas al año: completar el día a mano es asumible.
3. **ONA de más de 5 minutos,** con la misma condición.
4. OVA, por su bajo volumen. Especiales y cortos, después.

## Problemas encontrados y corregidos

| Problema | Cómo se vio | Solución |
|---|---|---|
| Las páginas de Annict repetían obras y omitían otras (32 de 300) | Al comprobar la primera descarga | Lectura por rangos de ID |
| Una carga dañada o incompleta se aplicaba sin avisar | Escenarios de resistencia | Freno previo, cuarentena y `restore` |
| Una página de error con código 200 quedaba en la caché | Escenarios | Solo se guarda una respuesta válida |
| El detector no veía el japonés mal decodificado | Una prueba nueva | Patrón corregido |
| Una fecha con solo el año ocultaba conflictos de día y mes | Una prueba nueva | Se compara hasta donde llega cada una |
| Una corrección en origen separaba fichas ya unidas | Año sintético: 76 registros cambiaban de ID | La unión se conserva y va a revisión |
| Una ficha de un capítulo, o de media temporada, se unía a la temporada | Segunda muestra de desarrollo | Dos comprobaciones nuevas |
| **El archivo del catálogo no era idéntico entre ejecuciones** | Al comparar dos huellas. La prueba inicial no lo detectaba porque reconstruía en el mismo proceso | Orden fijo, y la prueba reconstruye en otro proceso. Las fichas y los valores ya eran iguales: variaba el motivo anotado de 32 uniones |
| Una métrica daba siempre 0: «obras con varias temporadas» | Resultado demasiado perfecto | Retirada: Annict solo guarda un ID por obra |

## Pruebas

- La suite completa pasa: 259 pruebas en 6 segundos. Incluye 30 de resistencia, 38 del catálogo unificado y 16 de identificación, todas sin red.
- `poc2 evaluate` repite sus archivos byte a byte y `evaluate` (PoC 1) solo cambia los tiempos de ejecución.
- Las reglas de identificación y de unión están **congeladas**: una prueba falla si cambian sin una muestra nueva.

## Criterios originales de la PoC 2

| Criterio | Estado |
|---|---|
| Cobertura de TV 2020–2026 | **Cumplido** con datos reales de Annict |
| Annict: ≥ 95 % presente y ≥ 95 % completo | **Cumplido** |
| Modelo de datos | Cumplido, sin cambios (25 de 25 casos) |
| Mantenimiento ≤ 10 h/semana | Cumplido en el caso central; no en el adverso |
| Imágenes | **Con condiciones:** sin vía escrita |
| Revisión, ≥ 95 % de acuerdo | **No cumplida** con una auditoría de IA (92,5 % y 87,5 %); la humana, pendiente |

## Lo que solo puede hacer una persona

1. **Revisar las 120 fichas** ([guía](REVIEW_GUIDE.md)): lee japonés y conoce el anime, 4–8 horas. **Bloquea la PoC 3.** De paso, mediría los minutos por tarea.
2. **Decidir si se envían las [cartas](LETTERS.md)** y quién las firma.
3. **Vía de imágenes y consulta jurídica.** Bloquean el lanzamiento, no la PoC 3.

## Riesgos que quedan

| Riesgo | Efecto | Qué lo reduce |
|---|---|---|
| Annict cierra o cambia | Sin él se pierde el 61 % de lo reciente | Copia propia, ID propios y, si lo autoriza, しょぼいカレンダー |
| Todas las etiquetas son de la misma IA que escribió las reglas | Precisión sobrestimada | La revisión humana. La comprobación por ID solo cubre parte |
| Se confunde trimestre con día | Fechas falsas en cine, OVA y ONA | Mostrar el trimestre; nunca inventar el día |
| Los minutos por tarea no están medidos | 5,6 h podrían ser 21 | Cronometrar la revisión |
| Errores verosímiles en origen | Se aplican | Historial, y contraste entre fuentes |

## Recomendación sobre la PoC 3

**No empezar todavía, por una sola condición.** La regla fijada pide que Annict supere el 95 % (**cumplido**) **y** que una persona revisora coincida
con el agente en al menos el 95 % (**pendiente**). Los resultados no justifican saltársela: X4 no alcanza su umbral y todas las etiquetas proceden de una IA.

La [propuesta](../poc3/PROPOSAL.md) está escrita y no depende técnicamente del catálogo, porque se prueba con datos sintéticos. Hay un punto de contacto: impedir votos antes del estreno
exige conocer el **día**. Se sabe en el 98,6 % de la TV desde 2020 y en el 62 % de las películas.

**Si la revisión sale bien,** empezar con series de TV. **Si queda por debajo del 95 %,** corregir primero la identificación.

## Desviaciones

1. **X2:** «fecha» se lee como **día**, según se fijó en [RESULTS.md](RESULTS.md) antes de tener datos.
2. **X3, desarrollo:** se usaron los ID de Annict hasta 3300 y todos los acabados en 0. La validación excluye esos y cualquier ficha vista al escribir las reglas.
3. **X3, muestra:** se sortearon 200 fichas, que dan 248 pares. Se añadieron 80 fichas sin pareja y 30 uniones por título parecido; se querían 60, pero no quedaban más sin ver.
4. **X3, tras la validación:** el código cambió una vez, para fijar el orden. Se comprobó que fichas, ID, valores y conflictos son los mismos. Las dos huellas están en
   [unify_rule_sha256.txt](../../results/poc2/unify_rule_sha256.txt).
5. **X3, comprobación por ID:** no estaba en el plan. Se añadió porque la muestra dio un 100 %.
6. **X4:** la muestra de la revisión 1 reveló un defecto. La revisión 2 se midió con una segunda ronda, más pequeña. Durante el desarrollo se vieron los 127 casos de 2005–2019.
7. **X6:** la regla que conserva las uniones se añadió al ver el resultado de una primera simulación. El cambio en la tasa de correcciones está explicado arriba.
8. **API REST de Annict:** cuatro peticiones de prueba fuera del plan, con el mismo token y ritmo.

## Reproducir

```powershell
python -m anime_poc.cli ingest annict             # con ANNICT_TOKEN, unas dos horas; ver SOURCES.md
python -m anime_poc.cli poc2 annict               # criterio original
python -m anime_poc.cli poc2 extension            # todo lo de esta página, unos 12 minutos
python -m anime_poc.cli poc2 extension unified    # un solo paso
```

Pasos: `identify`, `annict`, `unified`, `failures`, `replay`, `synthetic`, `loss`, `costs`, `rivals`. `costs` necesita antes `replay` y `synthetic`. Con otra copia
de Annict las cifras cambiarán algo.
