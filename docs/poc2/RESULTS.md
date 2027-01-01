# PoC 2: resultados

Datos del 30-12-2026. Criterios en [PLAN.md](PLAN.md); conclusión en [DECISION.md](DECISION.md). Tablas completas en
[results/poc2/](../../results/poc2/). Los márgenes son intervalos de confianza al 95 %.

## Resumen

| | Experimento | Criterio | Resultado | |
|---|---|---|---|---|
| E1 | Cobertura por temporadas | Acierto ≥ 95 % por clase | 100 %, 95 % y 95 % | Cumple, a la tercera regla |
| E2 | Aportación de Annict | ≥ 10 puntos y ≥ 95 % en total | +20 puntos; 98,8 % | Cumple, con ID y no con datos |
| E3 | Calidad de Annict | – | Adaptador listo | **Pendiente de token** |
| E4 | Modelo | 100 % de los casos | 25 de 25; 104 preguntas | Cumple |
| E4 | Estructura automática | ≥ 90 % con serie, ≥ 80 % con orden | 94,8 % y 97,2 % | Cumple |
| E5 | Nuevo servicio de Wikidata | ≥ 99,5 % igual y ≤ 2 veces el tiempo | 99,99 %; **3,1 veces** | **Cumple a medias** |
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

**Un catálogo así compite en TV, se acerca en películas y OVA, y no compite en ONA ni especiales.** Falta saber cuántas de
esas ONA y especiales son japonesas y le importan al producto.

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

## Reproducir

```powershell
python -m anime_poc.cli poc2 collect     # descarga las entradas, fuera del repositorio
python -m anime_poc.cli poc2 evaluate    # regenera results/poc2, unos 15 s
```

Requiere las ingestas de la PoC 1. Con los mismos datos, salen los mismos resultados; las huellas están en `summary.json`. Las fuentes
cambian a diario: una descarga nueva dará cifras algo distintas.

**Fuentes de medición:** [しょぼいカレンダー](https://docs.cal.syoboi.jp/),
[arm](https://github.com/kawaiioverflow/arm) (MIT) y
[anime-offline-database](https://github.com/manami-project/anime-offline-database) (ODbL). Solo se publican ID y estadísticas.
