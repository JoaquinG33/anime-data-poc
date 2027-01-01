# Guía para la persona revisora

**Para:** alguien que lea japonés y conozca el anime. No hace falta saber programar. **Tiempo:** de 4 a 8 horas, en varias sesiones.

**Objetivo.** Responder a dos preguntas distintas por cada fila, y medir cuánto se tarda:
1. **¿Acertó el sistema** con la ficha que propone?
2. **¿Existe la ficha correcta**, la haya encontrado el sistema o tú?

## Preparación

Quien lleve el proyecto genera la hoja con `python -m anime_poc.cli poc2 packet` y te entrega `review_packet_v2.csv`, con 120 filas.
Contiene datos de terceros: no la publiques. No mires los archivos `season_labels*.csv`: son las respuestas del agente.

Cada fila describe una temporada emitida en Japón (`title`, `broadcast_start`, `url`) y la ficha propuesta (`candidate`, con sus fechas
y episodios). Algunas no tienen propuesta.

## 1. La propuesta: columna `proposal`

Juzga **solo** la ficha de `candidate`, aunque conozcas otra mejor.

| Escribe | Cuando la ficha propuesta |
|---|---|
| `same` | Es de esa misma temporada |
| `spans` | Es de una temporada emitida en dos mitades y abarca también la de la fila |
| `work` | Es de la misma obra, pero de otra temporada o de la serie entera |
| `wrong` | Es de otra obra, incluido un *spin-off* o una adaptación distinta |
| `none` | No hay propuesta |
| `?` | No puedes decidirlo |

Apunta en `minutes_proposal` lo que tardas en esto.

## 2. La fuente: columna `coverage`

Si `proposal` es `same`, escribe `own` y pasa a la fila siguiente. Si no, busca el título en Wikidata.

| Escribe | Cuando en Wikidata |
|---|---|
| `own` | Hay una ficha de esa temporada. **Pega su enlace en `other_record`** |
| `spans` | Hay una ficha que abarca las dos mitades de la temporada |
| `work` | Está la obra, pero no esa temporada |
| `none` | No está la obra. Que exista el manga o la novela no cuenta |
| `?` | No puedes decidirlo |

Apunta en `minutes_search` lo que tardas en buscar. En `notes`, el enlace que lo demuestra o la duda.

## Dudas frecuentes

- **Una ficha para toda la serie:** es `same` si la fila es la primera temporada; si es posterior, `work`.
- **Dos mitades separadas por unos meses:** `spans` si las fechas o los episodios de la ficha abarcan ambas.
- **Reemisión o remontaje:** `same` si la ficha es de la temporada original.
- **Fecha distinta por estreno en streaming o cine:** no importa si la temporada es la misma.
- **Minutos:** el tiempo real, también medio minuto (`0,5`). Si no lo mediste, déjalo vacío: no cuenta como cero.

## Qué haremos con ello

`python -m anime_poc.cli poc2 review` avisa de las respuestas contradictorias y calcula por separado:

| Resultado | De dónde sale |
|---|---|
| **Precisión del sistema** | `proposal`, solo en las filas con propuesta |
| **Cobertura de las fuentes** | `coverage`, ponderada por el tamaño de cada grupo |
| **Errores** | Cada fallo con su nombre: temporada falsa, obra equivocada, ficha existente no encontrada |
| **Casos ambiguos** | Las filas con `?`, con el resultado en el peor y en el mejor caso |
| **Tiempo** | Mediana, media y percentil 90 de cada tarea |

También se compara contigo lo que respondió el agente. Si coincidís en menos del 95 %, se corregirá la regla y se medirá con una
muestra nueva.
