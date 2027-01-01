# PoC 2: resultados

> **Actualización del 31-12-2026:** la auditoría ciega no aprueba las etiquetas de E1 y corrige sus cifras. La clase B baja del 82 al 61 % y la cobertura sube del 79,1
> al 80,9 %. Las cifras de esta página son las anteriores y se conservan. Detalle en [AUDIT_CLOSING.md](AUDIT_CLOSING.md).

Datos del 30-12-2026. Criterios en [PLAN.md](PLAN.md), sin cambios; conclusión en [DECISION.md](DECISION.md). La validación final está en
[Cierre](#cierre) y corrige algunas lecturas de las secciones anteriores, que se conservan para comparar. Tablas completas en
[results/poc2/](../../results/poc2/). Los márgenes son intervalos de confianza al 95 %.

## Resumen

| | Experimento | Criterio | Resultado | |
|---|---|---|---|---|
| E1 | Cobertura por temporadas | Acierto ≥ 95 % por clase | 100 %, 95 % y 95 %. Al separar las preguntas, la clase B baja al **82 %** | **No cumple en B**; [ver cierre](#revisión-de-temporadas-con-dos-preguntas) |
| E2 | Aportación de Annict | ≥ 10 puntos y ≥ 95 % en total | +20 puntos; 98,8 % | Cumple, con ID y no con datos |
| E3 | Calidad de Annict | – | Adaptador corregido y medición preparada | **Pendiente de token** |
| E4 | Modelo | 100 % de los casos | 25 de 25; 104 preguntas | Cumple |
| E4 | Estructura automática | ≥ 90 % con serie, ≥ 80 % con orden | 94,8 % y 97,2 % | Cumple |
| E5 | Nuevo servicio de Wikidata | ≥ 99,5 % igual y ≤ 2 veces el tiempo | Primera medida: 99,99 % y 3,1 veces. Cierre: 99,94 % y **1,05 veces** | **Cumple** |
| E6 | Actualización incremental | Igual que una carga completa | Idéntica | Cumple |
| E7 | Recuperación | Conservar datos y reanudar | Los 4 fallos superados | Cumple |
| E8 | Costes | ≤ 10 h/semana | 7,3 en el caso central | Cumple como estimación |
| E9 | Imágenes | Una vía con tres permisos escritos | TVmaze los da, sin acreditar que pueda concederlos | **Cumple solo en la letra** |

## E1 y E2. Cobertura por temporadas [M]

Se comparan 5.374 temporadas de TV de しょぼいカレンダー con la línea base (Wikidata + MADB).

| Época | Temporadas | Línea base | Conoce al menos la serie | Con ID de Annict | Base + Annict |
|---|---|---|---|---|---|
| 1960–1989 | 218 | 97,7 % | 98,6 % | 98,2 % | 99,5 % |
| 1990–2004 | 587 | 96,8 % | 98,6 % | 99,0 % | 99,5 % |
| 2005–2019 | 2.729 | 90,6 % | 95,2 % | 98,9 % | 99,6 % |
| **2020–2026** | **1.840** | **78,5 %** | **90,9 %** | **98,2 %** | **98,8 %** |

- **El problema son las continuaciones:** la línea base solo tiene el 52,6 % de las posteriores a 2020 (202 de 384).
- **Desde 2020 todo lo aporta Wikidata.** MADB, ninguna.
- Annict tiene 374 de las 396 temporadas recientes que faltan: 94,4 %.
- La clasificación acertó 40 de 40, 38 de 40 y 38 de 40. Con muestras tan pequeñas, el acierto real de B y C podría bajar al 83 %.
- Corrigiendo los errores vistos en la muestra, la línea base estaría en el 79,1 % (71,8–81,3 %).

La PoC 1 daba un 93 % en TV reciente porque contaba **obras**, no temporadas, y usaba una lista de Wikipedia.

### Otros tipos, 2020–2026 [M]

Universo: entradas presentes a la vez en MyAnimeList y AniList. Incluye obras chinas y piezas muy breves.

| | Entradas | Wikidata | Annict | Cualquiera |
|---|---|---|---|---|
| TV | 1.651 | 80,2 % | 96,6 % | 96,9 % |
| Películas | 508 | 40,7 % | 79,1 % | 79,3 % |
| OVA | 65 | 20,0 % | 89,2 % | 89,2 % |
| ONA | 1.454 | 8,3 % | 38,9 % | 39,1 % |
| Especiales | 1.054 | 1,6 % | 15,6 % | 15,6 % |

**Un catálogo así compite en TV, se acerca en películas y OVA, y no compite en ONA ni especiales.** *Lectura corregida: casi todo lo que
falta en ONA y especiales es animación china y vídeos musicales. Ver [cierre](#películas-ova-ona-y-especiales).*

### Límites
- Tener un ID de Annict no dice nada de la **calidad** de sus datos.
- Annict se sincroniza en parte con しょぼいカレンダー, así que esta lista le favorece. En contraste, los ID de MyAnimeList de
  Wikidata dan un resultado parecido: 992 de 995 obras de TV desde 2020 están también en Annict.
- La lista incluye series extranjeras emitidas en Japón, que bajan algo la línea base.

## E4. Modelo de datos

- **25 casos reales** con respuestas escritas antes de cargarlos. Todos se representan y responden bien. Detalle en [MODEL.md](MODEL.md).
- 39 de los 40 recuentos de episodios coinciden con una base externa. La diferencia es un «episodio 0» que esa base separa.
- **Límite:** modelo y casos los hizo el mismo agente. Mide que el modelo puede expresarlos, no que los datos lleguen bien.

| Temporadas de Wikidata [V] | Todas (1.504) | Desde 2020 (449) |
|---|---|---|
| Con serie de anime conocida | 94,8 % | 99,3 % |
| Con orden | 97,2 % | 99,3 % |
| Con franquicia | 39,0 % | 38,1 % |

**El 86,6 % (1.303) se coloca sin ninguna decisión.** El resto tiene varias series, números repetidos o ninguno. La franquicia
es el punto débil: habrá que crearla a mano o deducirla.

## E5. Wikidata sin su servicio actual

| Vía | Igualdad de valores | Tiempo |
|---|---|---|
| Servicio nuevo | 99,991 %; 9 fichas distintas | 211 s, frente a 68 s |
| Servicio nuevo, con reparación | 99,997 %; 5 fichas distintas | Igual, más una consulta |
| Buscador + API de entidades | 100 % en 200 fichas | Unos 5–10 minutos para todo [E] |

- **El servicio nuevo estropea algunos caracteres raros**, como «𠮷»: los devuelve como «��». Afecta a 5 fichas. El código lo detecta
  y relee la ficha por otra vía.
- El buscador encuentra 9.403 fichas, frente a 9.401. No falta ninguna.
- Tardar 3,1 veces más incumple el criterio, pero son tres minutos y medio por carga. Se midió una sola vez.

## E6. Qué cambia

200 fichas de Wikidata al azar [M]:

| | 30 días | 365 días |
|---|---|---|
| Algún valor usado cambia | 10,0 % (6,6–14,9 %) | 61,9 % (54,6–68,8 %) |
| Cambia algo más que los ID externos | 2,5 % | 30,7 % |
| **Se sustituye o se pierde un valor** | 0 % (0–1,9 %) | **12,5 %** (8,4–18,2 %) |

- Casi todo son datos añadidos. Lo que más se corrige es la fecha de estreno: 4,5 % al año.
- **MADB no cambió nada** en los campos usados entre tres versiones (1.2.6, 1.2.7 y 1.2.23).
- La muestra parte de fichas que existen hoy. Aparte, 1.508 fichas antiguas redirigen a otras del catálogo: las fusiones son
  frecuentes y los ID propios necesitan redirecciones.

## E7. Fallos provocados

| Fallo | Resultado |
|---|---|
| Error del servidor | Solo se repiten las páginas que faltan |
| Descarga cortada | Los datos anteriores no se tocan |
| Proceso interrumpido | La transacción se deshace entera |
| Borrado masivo en origen | Se rechaza por encima del 2 % |

Además apareció un fallo real: Wikidata envía algunos errores con código 200 y se guardaban en caché. Corregido y con prueba.

## E8 y E9

Costes en [OPERATIONS.md](OPERATIONS.md#costes-e) e imágenes en [IMAGES.md](IMAGES.md). Presencia de imagen en TVmaze para obras de
Wikidata desde 2020 [V]: TV 81,7 % (1.059 de 1.296), ONA 59,0 %, películas 0 de 304.

## Cierre

Validación final del 30-12-2026. Los criterios del plan no han cambiado.

### Revisión de temporadas, con dos preguntas

**Qué fallaba.** La categoría A de la guía juntaba «el sistema acertó» con «el revisor encontró otra ficha». Lo primero es un acierto del
sistema; lo segundo, un fallo suyo y un acierto de la fuente. Además, la guía daba por buena una ficha que abarca dos mitades de
temporada, y el plan no.

**Qué se ha hecho.** Cada fila responde por separado si la propuesta es correcta y si la ficha existe. El agente ha vuelto a etiquetar las
mismas 120 filas, buscando en todo Wikidata las 80 sin ficha propia.

| Precisión del sistema [M] | Resultado | IC 95 % | Dudosas |
|---|---|---|---|
| Cuando dice «esta es la temporada» | 40 de 40 | 91–100 % | 0 |
| Cuando dice «esta es la obra, falta la temporada» | **33 de 38 (87 %)** | 73–94 % | 2 |

| Cobertura de las fuentes, TV 2020–2026 [M] | Resultado | IC 95 % |
|---|---|---|
| Temporada con ficha propia (definición del plan) | 79,1 % | 72–81 % |
| Sumando fichas que abarcan dos mitades | **82,1 %** | 74–85 % |
| Se conoce al menos la obra | 89,5 % | 81–91 % |

| Fallos en 120 filas | |
|---|---|
| Obra equivocada, casi siempre un *spin-off* | 5 |
| La temporada tenía ficha en nuestros datos y no se reconoció | 2 |
| La obra estaba en nuestros datos y no se encontró | 1 |
| Existe en Wikidata, pero fuera de las clases que leemos | 17 |
| Ambiguas | 4 |

- **La clase B no cumple el 95 % exigido:** acierta 31 de 38. Fallan las 5 obras equivocadas y las 2 temporadas no reconocidas. La cifra
  principal apenas se mueve, porque depende sobre todo de la clase A.
- **9 de las 40 «temporadas que faltan» de la clase B son segundas mitades** ya incluidas en la ficha existente. No hay que crearlas,
  sino dividirlas.
- De las 17 que quedan fuera de nuestras clases, casi todas son animación china o europea emitida en Japón.
- **La regla no se ha tocado:** corregirla exige otra muestra.
- **Tiempo de resolución: sin medir.** El de un agente no sirve. Lo dará la persona revisora, con dos tiempos por fila.
- **Límite:** es el mismo agente que etiquetó la primera vez, y veía la propuesta del sistema. La [auditoría ciega](AUDIT_CLOSING.md) encontró después 7 registros
  que este etiquetado había pasado por alto.

### Películas, OVA, ONA y especiales

Mismas entradas que la [primera medición](#otros-tipos-20202026-m), separadas por origen y contenido. 2020–2026, en Wikidata o Annict:

| | Todo | Solo japonesas | **Japonesas con historia** | Estas, solo en Wikidata |
|---|---|---|---|---|
| Películas | 79,3 % de 508 | 88,5 % de 436 | **87,6 % de 370** | 50,0 % |
| OVA | 89,2 % de 65 | 89,2 % de 65 | **90,5 % de 63** | 20,6 % |
| ONA | 39,1 % de 1.454 | 85,2 % de 575 | **87,8 % de 477** | 22,0 % |
| Especiales | 15,6 % de 1.054 | 18,8 % de 860 | **76,1 % de 138** | 11,6 % |

«Con historia» excluye vídeos musicales, promociones, recopilaciones, obras para adultos y las no estrenadas.

**Por qué falta lo que falta:**

| | Faltan | Extranjeras | Vídeos musicales | Origen dudoso, no musical | **Japonesas con historia** | Otras |
|---|---|---|---|---|---|---|
| Películas | 105 | 38 | 0 | 17 | **46** | 4 |
| OVA | 7 | 0 | 1 | 0 | **6** | 0 |
| ONA | 886 | 782 | 15 | 16 | **58** | 15 |
| Especiales | 890 | 7 | 821 | 2 | **33** | 27 |

- **En ONA y especiales, la baja cobertura es de alcance, no una deficiencia:** el 88 % de las ONA que faltan son extranjeras y el 92 % de
  los especiales, vídeos musicales. Annict apenas recoge estos últimos (4 %).
- **En películas hay un hueco real:** 46 de 105. En los cuatro formatos quedan **143 obras japonesas con historia sin cubrir**; 88 duran
  cinco minutos o menos.
- **Wikidata sola sí es deficiente** fuera de la TV: entre el 12 y el 50 %. La cobertura depende de Annict, cuyos datos aún no hemos visto.
- Si todo lo de origen dudoso y con historia fuese japonés, quedarían en 83,8 %, 90,5 %, 85,8 % y 75,0 %.
- El universo de costes (485 obras al año) incluye lo extranjero y lo musical. Japonesas con historia son **167 al año**: el coste de
  estos formatos está sobrestimado. No se ha recalculado.

**Cómo se decide el origen.** Etiquetas de la propia lista, luego el estudio y por último el título en kana. Nunca se mira Wikidata ni Annict:
usar las fuentes evaluadas para decidir qué cuenta inflaría su cobertura.

| Comprobación | Extranjeras | Japonesas | Sin origen claro |
|---|---|---|---|
| 120 entradas juzgadas a ciegas por el agente | 40 de 40 bien | 36 de 38 bien, 2 sin decidir | 28 eran japonesas, 2 no, 8 sin decidir |

Frente al país que da Wikidata, 2.040 de 2.069 «japonesas» lo son, 28 son coproducciones y 1 es extranjera. El **contenido** procede de las
etiquetas de la lista y no se ha comprobado a mano.

### Wikidata: transición completada

Las tres vías, leídas a la vez y comparadas con la API de entidades, que responde desde la base original [V]:

| Vía | Fichas | Valores iguales a la API | Tiempo | Temporadas 2020–2026 cubiertas |
|---|---|---|---|---|
| Servicio antiguo | 9.401 | 99,99 % | 64–70 s | 1.444 |
| **Servicio nuevo, reparado** | 9.401 | 99,94 % | **68–77 s** | 1.444 |
| API de entidades, sin SPARQL | 9.401 | – | 308 s | 1.444 |

- **La lentitud venía de nuestros lotes.** El servicio nuevo tarda unos 8 s en dar las fechas de 400 fichas o de 3.000. Con lotes grandes solo
  para las fechas, pasa de 3,1 a 1,05 veces el tiempo del antiguo (mediana de tres lecturas).
- **El daño del texto afecta a todos los formatos de respuesta** (JSON, XML, TSV y CSV): no se evita pidiendo otro. Las fichas dañadas se
  releen solas y no queda ninguna.
- **Diferencias que quedan:** el nombre secundario de un género (91 fichas), otro género (2), un estudio (1) y espacios invisibles o grafías
  en 7. Son retrasos de copia, sin efecto en la cobertura.
- **Corrección:** las 5 diferencias que en E5 se atribuían al servicio nuevo eran textos desfasados del **antiguo**.
- **Reserva probada:** lectura completa sin SPARQL, no solo de 200 fichas. Una prueba automática comprueba que entra sola si el servicio falla.
- **Reproducibilidad:** con los datos archivados, `evaluate` repite todas las cifras de ambas PoC; solo cambian los tiempos.

### Annict: todo preparado, sin datos

> **Actualización:** ya se ha medido con datos reales y supera el criterio. Resultados en [EXTENSION.md](EXTENSION.md). Este apartado describe el cierre anterior.

No había token, así que **no se midió nada**. Quedó listo lo siguiente:
- **Un fallo corregido antes de usarlo:** se tomaba como estreno la primera emisión registrada, que en obras antiguas suele ser una
  reposición. Ahora debe encajar con la temporada que declara la obra.
- Descarga en sesiones que se reanudan, a una petición cada 20 segundos.
- Medición de cobertura, integridad, actualidad y consistencia, y contraste con la estimación por ID.
- **Lectura del criterio, fijada antes de ver datos:** «fecha» es el día exacto de estreno. El resultado con solo el trimestre se dará aparte.

## Desviaciones del plan

1. **E1: la regla cambió dos veces.** Las dos primeras no llegaban al 95 %: en la segunda, 37 de 40 en B y 28 de 40 en C. Cada
   versión se midió con una muestra nueva. Solo se conservan las etiquetas de la tercera.
2. **E2:** la presencia en Annict se mide con mapas de ID, como estaba previsto. No hay ningún dato de Annict.
3. **E4:** al cargar los casos por primera vez falló un error de sintaxis del esquema, no una regla. El archivo de casos no
   se ha tocado desde entonces; su huella está en `results/poc2/model_cases_first_sha256.txt`.
4. **Añadido:** colocación sin ambigüedad, reparación de texto y recuento de obras con imagen en TVmaze. Este último es el
   único dato que usa TVmaze.
5. **Seguimiento del 01-01-2027.** Al faltar las descargas de diciembre en el equipo de la alfa, se
   [reconstruyó la hoja ciega](../mvp/RESEARCH.md#desviaciones-del-plan) con los mismos 120 identificadores
   y candidatas. Los textos y las fechas de Wikidata y del calendario se volvieron a consultar.
   La revisión humana sigue pendiente. No se cambiaron el plan, las etiquetas ni las cifras de esta PoC.

5. **E1, cierre:** se sustituye el veredicto único por dos preguntas. Motivo: mezclaba aciertos del sistema y de la fuente. Las etiquetas
   originales no se tocan; las nuevas están en `season_labels_v2.csv`.
6. **E2, cierre:** se añade el desglose por origen y contenido. `other_formats.csv` conserva la primera medición y las tablas nuevas parten de
   las mismas entradas.
7. **E5, cierre:** lotes de fechas mayores en el servicio nuevo. El umbral de tiempo sigue siendo el doble.

## Reproducir

```powershell
python -m anime_poc.cli poc2 collect     # descarga las entradas, fuera del repositorio
python -m anime_poc.cli poc2 evaluate    # regenera results/poc2, medio minuto
```

Requiere las ingestas de la PoC 1. Con los mismos datos, salen los mismos resultados; las huellas están en `summary.json`. Las fuentes
cambian a diario: una descarga nueva dará cifras algo distintas.

**Fuentes de medición:** [しょぼいカレンダー](https://docs.cal.syoboi.jp/),
[arm](https://github.com/kawaiioverflow/arm) (MIT) y
[anime-offline-database](https://github.com/manami-project/anime-offline-database) (ODbL). Solo se publican ID y estadísticas.
