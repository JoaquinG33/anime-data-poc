# PoC 2: ¿es viable un catálogo comercial de anime?

30-12-2026, con los datos reales de Annict; actualizado el 31-12-2026 con la auditoría ciega ([AUDIT_CLOSING.md](AUDIT_CLOSING.md)). Las cifras salen de [RESULTS.md](RESULTS.md) y [EXTENSION.md](EXTENSION.md); los criterios se fijaron antes en
[PLAN.md](PLAN.md) y [PLAN_EXTENSION.md](PLAN_EXTENSION.md). No es asesoramiento jurídico.

**[V]** recuento o lectura directa; **[M]** medido en una muestra o frente a una lista; **[E]** estimación; **[H]** hipótesis;
**[?]** sin verificar.

## Recomendación: continuar con condiciones

**Es viable construir y mantener un catálogo competitivo de series de TV japonesas.** Annict lo confirma con datos reales: 98,6 % de las temporadas desde
2020 y 96,8 % con título, tipo y día. En películas, OVA y ONA japonesas la cobertura es del 88–90 %, pero de muchas **solo se sabe el trimestre de estreno**. **El catálogo depende de Annict**
(el 61 % de lo posterior a 2020) y **los pósteres siguen sin una vía cerrada**: hoy bastaría para la alfa privada, no para el lanzamiento.

## ¿Empezar la PoC 3? Todavía no

**De las dos condiciones fijadas, una no se cumple.** La revisión experta se sustituyó de forma provisional por una auditoría ciega de IA, y **no alcanza el 95 %** en dos de
sus tres criterios. No es una validación humana. Los criterios congelados mandan corregir la identificación y medir con otra muestra antes de empezar.

| Condición | Estado |
|---|---|
| Medir Annict con datos reales | **Resuelta:** 98,6 % de presencia y 96,8 % de fichas completas, por encima del 95 % ([detalle](EXTENSION.md#x2-calidad-de-annict)) |
| Revisión: ≥ 95 % de acuerdo | **No cumplida:** 95,0 % en la propuesta, 92,5 % donde había candidato y 87,5 % en la cobertura. La hizo una IA; la revisión humana sigue pendiente |
| Pasar al nuevo servicio de Wikidata | **Resuelta** |
| Aclarar la baja cobertura en ONA y especiales | **Resuelta:** es sobre todo de alcance |
| Preparar las cartas | **Resuelta.** Enviarlas es decisión tuya |
| Vía de imágenes por escrito | Pendiente. Bloquea el lanzamiento, no la PoC 3 |
| Consulta jurídica | Pendiente. Bloquea el lanzamiento, no la PoC 3 |

**Se puede empezar si** Annict supera el 95 % en presencia y en datos completos, y la persona revisora coincide con el agente en al menos el
95 %. **Si Annict se queda entre el 85 y el 95 %,** se empieza limitando el alcance. **Por debajo del 85 % junto con Wikidata,** se replantea.

| Criterio del plan | Resultado | Veredicto |
|---|---|---|
| Temporadas de TV 2020–2026 en fuentes de uso comercial claro | 78,5 % sin Annict; **99,2 %** con él, con sus datos reales [M] | **Continuar** |
| Modelo de datos | 25 de 25 casos difíciles resueltos [M] | Continuar |
| Mantenimiento, máximo 10 h/semana | 2, **6** y 21 h/semana en los tres escenarios [E] | Continuar, con reservas |
| Imágenes | Hay vías por escrito (TVmaze, con planes desde 250 USD al mes, y TMDB), pero ninguna acredita los derechos de los titulares [V] | **Con condiciones** |

El plan toma la peor fila, así que el resultado es **continuar con condiciones**. La auditoría no cambia ninguna de estas filas, pero descubre un problema que ninguna
mide: de cada 10 temporadas que el sistema da por ausentes en obras conocidas, solo unas 6 lo están ([detalle](AUDIT_CLOSING.md)) [M].

## Qué base usar

| Fuente | Papel | Por qué |
|---|---|---|
| **Wikidata** | Identidad, estructura y relaciones | CC0. Coloca sola el 87 % de sus temporadas en su serie [V] |
| **Annict** | Temporadas desde 2005 y novedades | Tiene el 94 % de las temporadas recientes que faltan [M]. Uso comercial permitido [V] |
| **MADB** | Archivo histórico | Sin obras nuevas desde 2019: no aporta ninguna temporada desde 2020 [V] |
| **TVmaze** | Experimental, fuera del catálogo | Compartir igual. Interesa por las imágenes: existe para el 82 % de la TV desde 2020 [V] |

## Condiciones

**Antes de seguir desarrollando** (días)
1. ~~Medir Annict con un token.~~ **Hecho y superado.**
2. **Corregir la identificación de temporadas** y completar la guía, que tiene tres lagunas ([detalle](AUDIT_CLOSING.md#las-15-discrepancias)).
3. **Medir con una muestra nueva.** Las temporadas recientes de la clase débil ya se han usado todas: hará falta otra lista o estrenos posteriores.
4. **Que una persona experta revise esa muestra** y anote el tiempo ([REVIEW_GUIDE.md](REVIEW_GUIDE.md)).
   Hasta ahora ha etiquetado un agente de IA, y los minutos por revisión son un supuesto. Importa más que antes: al separar
   las preguntas, el sistema acertaba la obra en el 87 % de los casos en que no encuentra la temporada. La regla nueva da un 94 % de respuestas exactas, a cambio de no contestar
   uno de cada cuatro casos: **sigue sin demostrar el 95 %**.

**Antes del lanzamiento comercial**
1. **Una vía de imágenes por escrito** ([IMAGES.md](IMAGES.md)). Plan paralelo: diseño que funcione sin póster.
2. **Consulta jurídica** sobre imágenes, condiciones de Annict y derecho sobre bases de datos en la UE.
3. ~~Pasar al nuevo servicio de Wikidata.~~ **Hecho**, con reserva automática ([detalle](OPERATIONS.md#sustituir-el-servicio-de-consultas-de-wikidata)).

## Cuándo habría que replantearlo

- Con datos reales, Wikidata y Annict juntas no llegan al 85 % de las temporadas de TV desde 2020.
- El producto necesita ofrecer una API o vender datos: Annict lo prohíbe sin acuerdo [V].
- El producto necesita animación china o vídeos musicales: estas fuentes apenas los recogen [M]. En obras japonesas con historia se cubriría el
  88 % de las ONA y el 76 % de los especiales [M].
- Ni agregadores ni titulares autorizan las imágenes y el producto no se sostiene sin ellas.

## Riesgos

| Riesgo | Probabilidad [E] | Efecto | Qué lo reduce |
|---|---|---|---|
| Annict cierra o cambia las condiciones | Media: gratuito y con un colaborador principal | Se detiene lo nuevo: el 64 % de los estrenos recientes solo está ahí [V] | Aviso de un año para retirar la API; se puede conservar lo guardado [V]. Alternativa: しょぼいカレンダー, si lo autoriza |
| Reclamación por una imagen | Alta sin contrato | Retirada, coste legal | Licencia escrita, registro por imagen y retirada inmediata |
| Falta el día de estreno en cine, OVA y ONA | Segura [V] | Fichas incompletas | Mostrar el trimestre o completar a mano las películas del año |
| Vandalismo o error masivo en una fuente | Media | Datos falsos | Freno al 2 % de bajas, historial y revisión de cambios |
| Se dan por ausentes temporadas que ya tienen ficha | Alta: ya ocurre [M] | Fichas duplicadas si se crean solas | Usar número de temporada y relaciones, no solo títulos; revisión antes de crear |
| El trabajo humano supera lo previsto | Media | 21 h/semana en el caso adverso | Medir tiempos; limitar películas, OVA y ONA al inicio |

## Coste [E]

| | Favorable | Central | Adverso |
|---|---|---|---|
| Horas por semana | 2 | **6** | 21 |
| Sin la gestión de imágenes | 2 | 4 | 10 |
| Coste anual del trabajo y servidores | 1.700 € | **7.800 €** | 45.000 € |
| Cola inicial, una sola vez | 51 h | 127 h | 253 h |

La estimación anterior era de 2, 7 y 28 horas. Baja por contar mejor las correcciones, no por Annict ([motivo](EXTENSION.md#coste-e)).

No incluye abogados ni licencias de imágenes, cuyos precios no están publicados. Supuestos en [OPERATIONS.md](OPERATIONS.md#costes-e).

## Lo que necesito de ti

1. **Autorizar la corrección de la identificación** y decidir de dónde sale la muestra nueva. Es lo que bloquea la PoC 3.
2. **Una persona que lea japonés y conozca el anime,** unas 4–8 horas, para revisar esa muestra.
3. Decidir qué [cartas](LETTERS.md) se envían y quién las firma. Las de TMDB, TVmaze y Annict están terminadas; no se ha enviado ninguna.
