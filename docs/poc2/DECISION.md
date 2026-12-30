# PoC 2: ¿es viable un catálogo comercial de anime?

30-12-2026. Las cifras salen de [RESULTS.md](RESULTS.md) y los criterios se fijaron antes en [PLAN.md](PLAN.md). No es
asesoramiento jurídico.

**[V]** recuento o lectura directa; **[M]** medido en una muestra o frente a una lista; **[E]** estimación; **[H]** hipótesis;
**[?]** sin verificar.

## Recomendación: continuar con condiciones

**Es viable construir y mantener un catálogo competitivo de series de TV japonesas**, siempre que Annict confirme con datos
reales lo que indican los mapas públicos de identificadores. **No está demostrado** para ONA y especiales, y **los
pósteres siguen sin una vía cerrada**: hoy bastaría para la alfa privada, no para el lanzamiento.

| Criterio del plan | Resultado | Veredicto |
|---|---|---|
| Temporadas de TV 2020–2026 en fuentes de uso comercial claro | 78,5 % sin Annict; al menos **98,8 %** con él, sin confirmar con sus datos [M] | **Con condiciones** |
| Modelo de datos | 25 de 25 casos difíciles resueltos [M] | Continuar |
| Mantenimiento, máximo 10 h/semana | 2, **7** y 28 h/semana en los tres escenarios [E] | Continuar, con reservas |
| Imágenes | Hay vías por escrito (TVmaze, TMDB), pero ninguna acredita los derechos de los titulares [V] | **Con condiciones** |

El plan toma la peor fila, así que el resultado es **continuar con condiciones**.

## Qué base usar

| Fuente | Papel | Por qué |
|---|---|---|
| **Wikidata** | Identidad, estructura y relaciones | CC0. Coloca sola el 87 % de sus temporadas en su serie [V] |
| **Annict** | Temporadas desde 2005 y novedades | Tiene el 94 % de las temporadas recientes que faltan [M]. Uso comercial permitido [V] |
| **MADB** | Archivo histórico | Sin obras nuevas desde 2019: no aporta ninguna temporada desde 2020 [V] |
| **TVmaze** | Experimental, fuera del catálogo | Compartir igual. Interesa por las imágenes: existe para el 82 % de la TV desde 2020 [V] |

## Condiciones

**Antes de seguir desarrollando** (días)
1. **Medir Annict con un token.** Hace falta una cuenta tuya. **Se confirma si** aparece al menos el 95 % de las temporadas de la lista y
   el 95 % tiene título, tipo y fecha.
2. **Que una persona experta revise las 120 fichas preparadas** y anote el tiempo ([REVIEW_GUIDE.md](REVIEW_GUIDE.md)).
   Hasta ahora ha etiquetado un agente de IA, y los minutos por revisión son un supuesto.

**Antes del lanzamiento comercial**
1. **Una vía de imágenes por escrito** ([IMAGES.md](IMAGES.md)). Plan paralelo: diseño que funcione sin póster.
2. **Consulta jurídica** sobre imágenes, condiciones de Annict y derecho sobre bases de datos en la UE.
3. **Pasar al nuevo servicio de Wikidata.** El actual se cierra el 30-06-2027 y perderá capacidad desde febrero [V].

## Cuándo habría que replantearlo

- Con datos reales, Wikidata y Annict juntas no llegan al 85 % de las temporadas de TV desde 2020.
- El producto necesita ofrecer una API o vender datos: Annict lo prohíbe sin acuerdo [V].
- El producto necesita ONA y especiales casi completos: hoy se cubriría el 39 % y el 16 % [M].
- Ni agregadores ni titulares autorizan las imágenes y el producto no se sostiene sin ellas.

## Riesgos

| Riesgo | Probabilidad [E] | Efecto | Qué lo reduce |
|---|---|---|---|
| Annict cierra o cambia las condiciones | Media: gratuito y con un colaborador principal | Se detiene lo nuevo | Aviso de un año para retirar la API; se puede conservar lo guardado [V]. Alternativa: しょぼいカレンダー, si lo autoriza |
| Reclamación por una imagen | Alta sin contrato | Retirada, coste legal | Licencia escrita, registro por imagen y retirada inmediata |
| Los datos de Annict son peores de lo previsto | Media [?] | Más revisión | Medir antes de seguir |
| Vandalismo o error masivo en una fuente | Media | Datos falsos | Freno al 2 % de bajas, historial y revisión de cambios |
| El trabajo humano supera lo previsto | Media | 28 h/semana en el caso adverso | Medir tiempos; limitar películas, OVA y ONA al inicio |

## Coste [E]

| | Favorable | Central | Adverso |
|---|---|---|---|
| Horas por semana | 2 | **7** | 28 |
| Sin la gestión de imágenes | 2 | 5 | 17 |
| Coste anual del trabajo y servidores | 1.900 € | **10.000 €** | 61.000 € |
| Cola inicial, una sola vez | 53 h | 133 h | 267 h |

No incluye abogados ni licencias de imágenes, cuyos precios no están publicados. Supuestos en [OPERATIONS.md](OPERATIONS.md#costes-e).

## Lo que necesito de ti

1. Un token de Annict, que pones tú en la variable `ANNICT_TOKEN`.
2. Una persona que lea japonés y conozca el anime, unas 4–8 horas.
3. Decidir qué [cartas](LETTERS.md) se envían. Son borradores: no se ha enviado ninguna.
