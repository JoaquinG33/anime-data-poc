# Cierre de la PoC 2: resultado de la auditoría ciega

31-12-2026. **Es una auditoría hecha por una IA, no una validación humana experta.** Criterios en [AUDIT_CRITERIA.md](AUDIT_CRITERIA.md), congelados antes de
empezar. Tablas en [results/poc2/ai_audit_closing/](../../results/poc2/ai_audit_closing/). El detalle por ficha está fuera del repositorio: publicarlo
estropearía cualquier revisión ciega posterior.

**[V]** recuento o lectura directa; **[M]** medido en una muestra.

## Resultado: no aprobada

| Criterio | Acuerdo [M] | IC 95 % | Mínimo | |
|---|---|---|---|---|
| C1. Propuesta, 120 fichas | 114 (95,0 %) | 90–98 % | 114 | Cumple, sin margen |
| **C2.** Propuesta, 80 fichas con candidato | **74 (92,5 %)** | 85–97 % | 76 | **No cumple** |
| **C3.** Cobertura, 120 fichas | **105 (87,5 %)** | 80–92 % | 114 | **No cumple** |

- C1 incluye 40 fichas en las que solo cabía una respuesta. Por eso C2 es más informativo.
- El acuerdo corregido por azar (kappa de Cohen) es de 0,88 en la propuesta y 0,81 en la cobertura.
- **El propietario ha prescindido de la segunda auditoría.** Los criterios exigían dos: con una sola no se podía aprobar, aunque hubiera cumplido los tres.
- Aunque se dieran por buenas todas las fichas discutibles, C3 se quedaría en 109. El veredicto no depende de ellas.

## Dónde se coincide y dónde no

| Grupo | Propuesta | Cobertura |
|---|---|---|
| A, temporada encontrada | 40 de 40 | 40 de 40 |
| **B, solo la serie** | **34 de 40 (85 %)** | **29 de 40 (72,5 %)** |
| C, desconocida | – | 36 de 40 (90 %) |
| Confianza alta del auditor | 64 de 65 (98 %) | 92 de 100 (92 %) |
| Confianza media | 10 de 15 (67 %) | 13 de 20 (65 %) |

Por respuesta original, el problema está en `work` («está la obra, falta la temporada»): en cobertura solo se confirman 18 de 28. `same`, `own` y `spans` se
confirman siempre. El auditor no usó `low` ni `?`.

## Las 15 discrepancias

Se revisaron una a una contra los registros y fuentes externas, sin dar la razón a nadie de antemano.

| Causa | Fichas | Qué apoya la evidencia |
|---|---|---|
| La clasificación original no encontró un registro que sí existe | 7 | Auditor |
| La original dejó `?` y hay datos para decidir | 3 | Auditor |
| Regla de reemisiones sin aplicar | 1 | Auditor |
| **La guía no resuelve el caso** | **4** | **Nadie: quedan abiertas** |

Los registros omitidos se crearon entre 2019 y diciembre de 2025: no son cambios posteriores de Wikidata. La fecha de uno no se pudo consultar.

**Las tres lagunas de la guía:** si una serie nueva que continúa otra es la misma obra o una adaptación; qué hacer con el remontaje de un remontaje; y qué prevalece
cuando una «segunda temporada» sigue la numeración de la primera, o cuando la ficha no dice hasta dónde llega.

### Un error que compartían los dos

Coincidir no prueba que se acierte, así que se buscaron registros de las 120 fichas por identificador externo y por serie, sin usar títulos. Apareció **una
temporada que ni la clasificación original ni el auditor habían visto**, y este la había marcado con confianza alta. Está en nuestros datos, etiquetada solo en
español y alemán. La búsqueda solo alcanza registros bien enlazados: puede haber más.

## Métricas de la PoC 2, antes y después

«Después» usa las discrepancias resueltas y el error compartido. El rango recoge las dos formas de leer las 4 fichas abiertas.

| Medida, TV 2020–2026 [M] | Publicado | Después | Rango |
|---|---|---|---|
| Temporada con ficha propia | 79,1 % | **80,9 %** | 80,7–81,0 % |
| Sumando fichas que abarcan dos mitades | 82,1 % | **84,0 %** | 83,6–84,1 % |
| Se conoce al menos la obra | 89,5 % | **90,0 %** | 89,8–90,1 % |
| El sistema acierta la obra (clase B) | 33 de 38 (87 %) | **31 de 36 (86 %)** | 85–87 % |
| «Falta la temporada» es la respuesta correcta (clase B) | 31 de 38 (82 %) | **22 de 36 (61 %)** | 60–64 % |
| El sistema acierta la temporada (clase A) | 40 de 40 | 40 de 40 | – |
| Temporadas dadas por ausentes con registro en nuestros datos | 2 | **7** | 7–8 |

**La cobertura sale algo mejor; el sistema, bastante peor.** Las fuentes tenían más de lo que se creía y nosotros no lo encontrábamos.

- El 61 % incluye 2 fichas cuyo registro está fuera de las clases que leemos: el sistema no podía verlas.
- La muestra es la misma. Los márgenes siguen siendo amplios: 73–84 % para la primera fila.
- **No cambian** las cifras con Annict (98,6 %, 96,8 % y 99,2 %), ni el modelo, los costes o la resistencia: no usan estas etiquetas.

### Efecto en la regla nueva de identificación

**X4 no mide este fallo.** Da por buena la respuesta «es esta obra, falta la temporada» si la obra es correcta, aunque la temporada tenga registro. En **cinco de las 120
fichas** la regla nueva también la da por ausente estando en nuestros datos [V]. Su 93,9 % sigue siendo válido para «¿es la obra correcta?», no para «¿falta
de verdad la temporada?». Causas visibles:

- El registro no tiene título en un idioma que leamos: 38 de las 1.504 temporadas de Wikidata, 16 de las 449 desde 2020 [V].
- El número de temporada y la relación con la serie están en los datos, pero no bastan para proponerlo.
- La fecha de la fuente es errónea.
- Una reemisión se toma por una temporada nueva.

No se ha tocado ninguna regla.

## Qué fiabilidad tiene esto

| Limitación | Efecto | Peso |
|---|---|---|
| **El auditor es de la misma familia de IA que quien etiquetó** | Errores compartidos, como el ya visto. El acuerdo es un techo, no una medida de acierto | **Alto** |
| **Quien resolvió las discrepancias es la misma sesión que hizo la auditoría** | Le favorece en 11 de 15 y en ninguna a la original. 10 se apoyan en un registro comprobable y 1 en una regla escrita, pero no hubo árbitro independiente | **Alto** |
| Una sola auditoría de las dos previstas | No se puede distinguir un error del auditor de uno de la original | Alto |
| Buscaba en japonés, inglés y a veces italiano | `work` y `none` son mínimos: puede haber registros sin encontrar. Así ocurrió el error compartido, en un lote ya entregado | Medio-alto |
| しょぼいカレンダー bloqueado en las 120 fichas | Bajo: sus datos principales venían en la ficha y se contrastó con otras fuentes | Bajo |
| Consultas por API y agrupadas, no página a página | Incumple las instrucciones; los datos son los mismos que en la web | Bajo |
| Independencia declarada, no comprobable | La ruta del archivo entregado mostraba el nombre del proyecto, y las respuestas estaban en el mismo ordenador. El auditor declara no haberlas visto | Medio |
| 120 fichas | Márgenes de unos 5 a 15 puntos | Medio |

**Conclusiones sólidas:** la auditoría no se aprueba, las etiquetas de la clase B no eran fiables y el sistema da por ausentes temporadas que tiene.
**Conclusiones frágiles:** los porcentajes exactos de «después» y el reparto de razón entre auditor y original.

## Qué implica

Se aplica la consecuencia escrita antes de empezar: **corregir la identificación, medir con una muestra nueva y no iniciar la PoC 3**.

**Hay un obstáculo práctico:** las 228 temporadas de la clase B desde 2020 ya se han usado para etiquetar (40, 120 y 68) [V]. La muestra nueva tiene que
salir de otro sitio: estrenos posteriores, otra lista de referencia u otros formatos.

## Desviaciones

1. **Un auditor en lugar de dos,** por decisión del propietario posterior a la congelación. El comando `audit` sigue exigiendo ambos y no se ha tocado.
2. **La comprobación por identificador y serie** no estaba prevista.
3. En `work_known`, una propuesta correcta cuenta como obra conocida aunque el revisor anotase además un registro que no leemos. No altera la cifra original.

## Reproducir

`python -m anime_poc.cli poc2 audit-closing` necesita, fuera del repositorio, la auditoría en `returned/claude/` y `private/resolutions.csv`.
