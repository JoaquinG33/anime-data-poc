# Evaluación de las reglas

Estado al 02-01-2027. Qué se propuso, cómo se midió y qué se aceptó. Cifras en [evaluation.json](../../results/phase2/evaluation.json), repetibles con
`python scripts/phase2_evaluate.py`.

## Método

- **Dos mitades.** [`split.py`](../../src/anime_poc/poc21/split.py) reparte las obras por familia. Las reglas se ajustaron solo con la mitad de **desarrollo**. De la
  otra se leyeron recuentos, una vez fijada cada regla.
- **Umbral fijado antes de medir:** el límite inferior del intervalo del 95 % debe ser de al menos 0,98 de acierto en la mitad apartada.
- **Medida sin etiquetas.** Se oculta un dato que la fuente sí declara y se pide a la regla que lo deduzca. El valor declarado es la respuesta.
- **Archivos congelados de la PoC 2.1:** ninguno se ha modificado.

**Límite del método.** Los casos ocultados proceden de fichas bien documentadas. Las fichas que de verdad carecen del dato pueden ser peores. Por eso la ficha avisa
cuando el número se leyó del título. La mitad apartada ya está usada: no sirve para medir otra versión de la regla.

## Resumen

| Mejora | Problema | Resultado en la mitad apartada | Decisión |
|---|---|---|---|
| Leer del título el número o la serie | Temporadas ocultas por un dato que falta | 613 de 613 y 538 de 539 | **Aceptada** |
| Explicar contradicciones | Alarmas falsas | Medida sobre todo el catálogo, no por mitades | **Aceptada** |
| Estreno más preciso | Años sin mes ni día | 103 fichas más con día | **Aceptada** |
| Búsqueda con «ou» | Romanizaciones sin encontrar | – (desarrollo: del 60,3 al 99,8 %) | **Aceptada** |
| Búsqueda por parecido | Errores al escribir | 148 de 150 con un error, 146 de 150 con dos | **Aceptada** |
| Cinco ideas más | – | – | **Rechazadas** |

## Mejoras aceptadas

### 1. Colocar la temporada con ayuda del título

**Hipótesis.** Si falta el número o la serie, el título suele decirlo: «Segunda temporada de X».

**Regla** ([`placement.py`](../../src/anime_project/placement.py), huella en [placement_rule_sha256.txt](../../results/phase2/placement_rule_sha256.txt)):

- Solo actúa si todos los títulos dicen el mismo número y ninguno nombra una parte.
- La serie tiene que ser la única con ese nombre y no empezar después.
- El resultado no puede chocar con las fechas ni los números de sus hermanas.
- Un número declarado y sin conflicto **nunca** se cambia. Ante la duda, la ficha sigue oculta.

| Mitad | Dato ocultado | Casos | Acierta | Falla | Calla | Acierto (95 %) |
|---|---|---:|---:|---:|---:|---|
| Desarrollo | Número | 646 | 578 | 0 | 68 | 99,3–100 % |
| Desarrollo | Número y serie | 646 | 549 | 0 | 97 | 99,3–100 % |
| **Apartada** | Número | 688 | 613 | 0 | 75 | **99,4–100 %** |
| **Apartada** | Número y serie | 688 | 538 | 1 | 149 | **99,0–100 %** |

Un acierto perfecto pide desconfianza. Se explica porque la regla calla en uno de cada diez casos, y en uno de cada cinco cuando faltan los dos datos. El caso fallado no se miró para no
ajustar con la mitad apartada.

**Efecto:** 73 temporadas más. 42 con el número leído del título y 9 con la serie leída del título. Ninguna ficha anterior desapareció ni cambió de sitio.

### 2. Explicar las contradicciones

**Hipótesis.** Muchas «contradicciones» son horarios de madrugada o fichas de serie que nadie actualizó tras la primera temporada.

**Regla** ([`consistency.py`](../../src/anime_project/consistency.py)): una semana de margen entre días exactos; si el final de la serie es el de una temporada anterior, es un dato
atrasado. Lo explicado pasa a nota y lo demás sigue como aviso. **No se cambia ningún valor.**

| Aviso | Antes | Ahora |
|---|---:|---:|
| Temporada anterior al estreno de la serie | 15 | 0: las 15 diferían en un día |
| Temporada posterior al final de la serie | 29 | 9, más 16 notas |
| Suma de episodios superior al total | 21 | 4, más 19 notas |
| Mismo título, formato y estreno | 6 fichas | 13 fichas: ahora también se avisa a la otra |

### 3. Estreno más preciso

Cuando la fuente da varias fechas compatibles, se usa la más precisa en lugar de la primera. No se combina ni se inventa nada.

### 4. Búsqueda

Tres vías en orden: texto exacto o sonido equivalente, todas las palabras y, por último, parecido. Las dos últimas **lo avisan**.

- El umbral de parecido, 78, se eligió en desarrollo. Con dos errores encontraba 145 de 150, frente a 146 con 74, 139 con 82 y 124 con 86.
- Coste: de 40 nombres que no son anime, 7 devuelven algo y 1 por parecido.
- Regresión: 1.915 títulos largos o con sufijo de temporada, **todos** en la primera página.

Las cifras de un lanzamiento a otro varían un poco en la mitad de desarrollo (143–146 de 150) porque el catálogo cambió entre medidas. La última es la del archivo.

## Ideas rechazadas o aplazadas

| Idea | Por qué no |
|---|---|
| Mostrar las 209 fichas que mezclan el anime con su franquicia | No hay forma fiable de saber de qué obra son el número de episodios o la fecha. Sigue siendo el mayor grupo oculto |
| Corregir el estreno con la fecha de publicación (P577) | A veces es la de otro país o la del DVD |
| Tratar el 1 de enero como fecha desconocida | `timePrecision` ya lo dice. Hay estrenos reales ese día |
| Unir solas las fichas con el mismo título y estreno | 7 pares. Alguno puede ser dos obras. Se avisa y se enlazan |
| Temporadas dentro de temporadas (*Monogatari*) | Exige otro modelo de datos para muy pocos casos |
| Equiparar «oh» con «ō» al buscar | Cruza títulos distintos. Ganancia no medida |

## Emparejamiento de listas importadas

Reglas nuevas, medidas aparte en [LIBRARY_IMPORT.md](LIBRARY_IMPORT.md). Se fijaron antes de medir y no se han cambiado después.

## Qué falta

1. Una muestra nueva revisada por una persona, con temporadas colocadas por el título. Es la única medida que no comparte el límite del método.
2. La [auditoría ciega de la PoC 2.1](../poc2_1/AUDIT_HOWTO.md), que no se pudo hacer: ver [CATALOG_AUDIT.md](CATALOG_AUDIT.md#poc-21).
