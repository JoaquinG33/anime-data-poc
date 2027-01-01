# PoC 2.1: qué es una temporada y cuándo dos registros son la misma

Escrito el 31-12-2026, **antes de programar la regla nueva**. Huella en `results/poc2_1/frozen_sha256.txt`. Si algo cambia después, se anota en
[RESULTS.md](RESULTS.md#desviaciones), no aquí.

Completa las definiciones de [REVIEW_GUIDE.md](../poc2/REVIEW_GUIDE.md) y resuelve las [tres lagunas](../poc2/AUDIT_CLOSING.md#las-15-discrepancias) de la auditoría.

## Orden de las pruebas

Ante una duda, manda la primera que exista:

1. **Clasificación oficial:** cómo lo presenta la productora, la web de la obra o la cadena («第2期», «続編», «新シリーズ», «再放送»).
2. **Relaciones documentadas** entre registros: serie a la que pertenece y número de orden, anterior y siguiente.
3. **Numeración** del título y de los episodios.
4. **Título.** Nunca decide solo.

**Un cambio de título no implica una serie distinta, y un título igual no implica la misma obra.**

## Definiciones

| Caso | Es | Se reconoce por |
|---|---|---|
| **Temporada** | La unidad del catálogo | Una tanda de episodios que la productora presenta como tal |
| **Temporada con título propio** | Temporada de la misma serie | La clasificación oficial o las relaciones la sitúan en la serie, aunque el título cambie |
| **Temporada dividida** | **Una** temporada con partes | Se anuncia como una sola, con una pausa. «Part 2» o «第2クール» de la misma temporada |
| **Continuación** | Otra serie de la misma franquicia | La productora la presenta como serie nueva y continúa la historia |
| **Nueva adaptación** | Otra obra | Vuelve a contar el mismo material desde el principio |
| **Derivada** | Otra obra | Otros protagonistas, formato en miniatura o parodia |
| **Reemisión simple** | Otra exhibición del original | Mismo contenido. También con mejor imagen, recortes de tiempo, otra canción o presentaciones añadidas |
| **Remontaje sustancial** | **Edición propia**, ligada al original; no es una temporada nueva | Se anuncia como versión nueva **y** cambia el contenido: otra división o número de episodios, metraje nuevo equivalente a un episodio o más, u otro desenlace |
| **Obra de una sola entrega** | Obra y temporada a la vez | No tiene otras temporadas |

## Lagunas resueltas

| Laguna | Criterio |
|---|---|
| Serie nueva que continúa otra | Decide la clasificación oficial. Sin ella, las relaciones documentadas. Sin ninguna, **indeterminado**. El título distinto no basta |
| Remontaje de un remontaje | Se compara con su antecesor inmediato: si los cambios no son sustanciales, es una exhibición de este; si lo son, una edición más. Todas apuntan a la obra original |
| «Segunda temporada» con numeración continua | Prevalece la denominación oficial. Los episodios 13–24 pueden ser la temporada 2 |
| El registro no dice hasta dónde llega | **Alcance indeterminado.** Una sola fecha de inicio no demuestra que abarque la segunda mitad |

## Cuándo un registro corresponde a una temporada

| Respuesta | Significado |
|---|---|
| `same` | Describe exactamente esa temporada, o la obra entera si solo tiene una |
| `spans` | Describe una temporada dividida, y la consultada es una de sus partes |
| `none` | No hay registro de esa temporada, aunque lo haya de la serie. **Un registro de una serie con varias temporadas no es el de ninguna, tampoco el de la primera** |
| `?` | La evidencia no permite decidir |

- **Reemisión simple:** `same` con el registro del original.
- **Remontaje sustancial:** `none` con el registro del original; `same` solo con su propio registro.
- Una fecha distinta por estreno anticipado, en streaming o en otro país no impide `same`.

**Dos cambios respecto a la guía anterior:** antes, la ficha de toda la serie valía como `same` para la primera temporada, y cualquier remontaje como `same` del original.

## Evidencias

Se agrupan por **qué dicen**, no por cuántos campos las repiten:

| Grupo | Contenido |
|---|---|
| **Texto** | Título completo, lectura, o nombre de la serie más número de temporada |
| **Tiempo** | Fecha de estreno |
| **Identificador** | ID de otra base que comparten ambos registros |
| **Extensión** | Episodios. Refuerza o contradice; nunca cuenta como prueba, porque 12 y 13 son lo habitual |

**Una unión automática exige dos grupos independientes y ninguna contradicción sin explicar.**

### Cuándo dos evidencias no son independientes

- **Mismo grupo.** Título en cinco idiomas, lectura y número leído del título: una sola evidencia.
- **Mismo origen declarado.** Si la fecha de Wikidata cita MyAnimeList y el ID compartido es de MyAnimeList, cuenta como una.
- **Mismo intermediario.** MyAnimeList y AniList se tratan como un solo origen: sus correspondencias se copian entre bases.
- **Annict y しょぼいカレンダー** se tratan como un solo origen: Annict se sincroniza en parte con él.
- **Origen sin declarar.** Es lo normal: el 90 % de las fechas de inicio de Wikidata no cita ninguno [V]. No se puede afirmar que sean independientes, así que se anota como `unstated` y las
  uniones que dependan de ello se cuentan y se publican aparte.

## Casos límite

Ejemplos de estructura, tomados de los [casos del modelo](../poc2/MODEL.md#casos-probados):

| Caso | Criterio |
|---|---|
| Temporada emitida en dos mitades | Una temporada, dos partes. El registro común es `spans` para cada mitad |
| Final en tres partes, con años entre ellas | Lo que diga la productora: si es «temporada final, parte 3», una temporada |
| Película troceada para TV | Edición de la película si añade contenido; si no, exhibición |
| Remake con el mismo título | Otra obra. El año manda sobre el título |
| Serie de 50 años sin numerar | Una serie; cada etapa solo es temporada si la fuente oficial la separa |
| Serie larga dividida en arcos por una fuente | Los arcos no son temporadas si las demás la muestran continua |
| Derivada emitida entre dos mitades | Otra obra, aunque coincida la fecha |
| Lote web y después emisión en TV | La misma temporada, dos exhibiciones |
| Episodio 0 o avance | No es una temporada |

**No se fuerza ninguna clasificación.** Sin evidencia suficiente, `?`, y la ficha pasa a revisión.

## Revisar clasificaciones anteriores

Una etiqueta anterior se puede cambiar si se cumple una de estas dos condiciones:

1. Un registro comprobable la contradice: serie, orden, fecha, episodios o identificador.
2. Estos criterios cambian la definición que se aplicó.

Cada cambio se anota con la etiqueta anterior, la nueva, el motivo y la evidencia. **Los archivos anteriores no se modifican.** El detalle por ficha queda fuera del
repositorio, porque publicarlo estropearía una revisión ciega; aquí solo se publican recuentos. Un cambio **nunca** se justifica porque favorezca a la regla nueva, y las cifras de regresión
se dan con las etiquetas antiguas y con las revisadas.
