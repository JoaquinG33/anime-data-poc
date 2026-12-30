# Guía para la persona revisora

**Para:** alguien que lea japonés y conozca el anime. No hace falta saber programar. **Tiempo:** de 4 a 8 horas, en varias sesiones.

**Objetivo.** Comprobar si nuestro sistema sabe reconocer cada temporada, y cuánto tarda una persona en hacerlo.

## Preparación

Quien lleve el proyecto genera la hoja con `python -m anime_poc.cli poc2 packet` y te entrega `review_packet.csv`, con 120 filas.
Contiene datos de terceros: no la publiques. No mires `data/validation/poc2/season_labels.csv`: son las respuestas del agente.

## Qué hacer en cada fila

La fila describe una temporada emitida en Japón (`title`, `broadcast_start`, `url`) y la ficha que propone el sistema (`candidate`).

| Escribe en `verdict` | Cuando |
|---|---|
| **A** | La ficha propuesta es de **esa misma temporada**, o existe otra ficha en Wikidata que lo es |
| **B** | Wikidata tiene la obra, pero ninguna ficha de esa temporada |
| **C** | Wikidata no tiene la obra |
| **?** | No puedes decidirlo |

- En `minutes`, el tiempo real, también cuando sea medio minuto.
- En `notes`, el enlace que lo demuestra, o la duda.
- Si no hay candidata, busca el título en Wikidata antes de poner C.

## Dudas frecuentes

- **Una ficha para toda la serie:** es A si la temporada de la fila es la primera; si es posterior, B.
- **Dos mitades separadas por unos meses:** si la ficha abarca ambas, es A.
- **Reemisión o remontaje:** es A si existe la ficha de la temporada original.
- **Fecha distinta por estreno en streaming o cine:** no importa si la temporada es la misma.

## Qué haremos con ello

Comparar tus respuestas con las del agente y sustituir los minutos supuestos por los medidos. Si coincidís en menos del 95 %, se
corregirá la regla y se medirá con una muestra nueva.
