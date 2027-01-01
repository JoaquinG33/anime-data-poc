# PoC 2.1: resultados

31-12-2026. **Estado: preparada para la auditoría ciega. Aún no hay veredicto.** La PoC 3 no ha empezado.

- La regla nueva reconoce temporadas que la anterior daba por inexistentes y no empeora ningún acierto **con los criterios nuevos**. Con las etiquetas originales, tres aciertos pasarían a error.
- **Nada de esto mide su precisión.** La regla se ajustó con estos casos. Solo la muestra reservada puede medirla.
- El catálogo unificado **no se ha reconstruido:** sigue con la regla de la PoC 2 hasta que haya veredicto.

Definiciones en [CRITERIA.md](CRITERIA.md), método en [PROTOCOL.md](PROTOCOL.md), pasos en [AUDIT_HOWTO.md](AUDIT_HOWTO.md).

## Qué cambió en la identificación

| Antes | Ahora |
|---|---|
| Etiquetas en japonés, inglés y común | Todos los idiomas: «Staffel 2», «Segunda temporada de…», «第二季» |
| Relaciones sin usar | Serie, número de orden, anterior y siguiente |
| Un indicio podía bastar | Dos **grupos** independientes de evidencia: texto, tiempo e identificadores |
| Sin coincidencia: «no existe» | Si queda un registro libre parecido, **duda** y lo enseña |
| Ficha de la serie válida para su primera temporada | No lo es |
| Mitades sin distinguir | Se unen al registro de la temporada completa, como parte |

Se aplica **de Annict a Wikidata**. MADB conserva la regla de la PoC 2: sus títulos tienen otra forma y no se ha estudiado.

### Causas de los cinco fallos conocidos

| Causa | Casos |
|---|---:|
| El registro existía, pero nunca llegó a ser candidato | 3 |
| Fecha errónea en la fuente | 1 |
| Título sin relación con el de la obra | 1 |

## Regresión

120 fichas auditadas en la PoC 2. **No miden el acierto.**

| De → a | Etiquetas publicadas | Tras la auditoría | Criterios nuevos |
|---|---:|---:|---:|
| Acierto → error | **3** | 1 | **0** |
| Acierto → duda | 12 | 11 | 11 |
| Error → acierto | 0 | 2 | 3 |
| Error → duda | 3 | 5 | 5 |
| Error → error | 0 | 1 | 1 |
| Duda → acierto | 9 | 7 | 7 |
| Acierto → acierto | 89 | 89 | 89 |
| Indecidible | 4 | 4 | 4 |

- **M6 se cumple solo con los criterios nuevos.** Depende de las 15 reclasificaciones siguientes; por eso se publican las tres columnas.
- **El precio son 11 aciertos que ahora son dudas.** Es lo que pide el criterio: con un solo grupo de evidencia no se une.
- El error que queda tiene su registro solo en MADB, que esta regla no consulta.

| Pares Annict–Wikidata ya etiquetados | |
|---|---:|
| Acierto → acierto | 624 |
| Acierto → duda | 9 |
| Acierto → error | 0 |
| Error → duda, acierto o error | 6, 2 y 1 |

### Clasificaciones reconsideradas: 15

| De → a | Motivo | Fichas |
|---|---|---:|
| `none` → `same` | Registro que no vio ninguno de los dos, o solo la primera revisión | 1 y 6 |
| `none` → `same` | Criterio mal aplicado | 1 |
| `none` → `?` | Laguna del criterio | 3 |
| `?` → `same` o `none` | Duda resuelta con pruebas | 2 y 1 |
| `same` → `same` | La temporada tiene registro propio, distinto del de la serie | 1 |

Catorce proceden de la resolución de la auditoría anterior y una de los criterios nuevos. Las etiquetas originales no se han tocado. El detalle por ficha es privado.

## Las 55 parejas sospechosas

| | En la cola de la PoC 2 | Ausentes de ella |
|---|---:|---:|
| Parejas | 22 | **33** |
| Se unen solas | 9 | 16 |
| Son parte de un registro más largo | 6 | 0 |
| Pasan a revisión | 7 | 17 |
| **Siguen en silencio** | 0 | **0** |

- **Por qué faltaban 33:** en 30, Wikidata no tenía ningún título en los idiomas que leía la PoC 2. Sin título no había comparación, y sin comparación no había aviso.
- **No todas son duplicados.** Lectura de una IA, la misma que escribió la regla: unas 39 son la misma temporada, 10 son mitades, 4 tienen distinto alcance (una ficha de Annict cubre
  varias temporadas de Wikidata) y 2 son falsas sospechas.
- El catálogo de la PoC 2 **contiene por tanto duplicados que no avisaba**. Se corregirá al reconstruirlo.

## ¿Son independientes las evidencias?

Dos fuentes que copian de la misma cuentan una sola vez. Se comprueba con las referencias que declara Wikidata.

| Origen declarado de las evidencias, en 1.573 uniones de la reserva | |
|---|---:|
| Distinto | 22 |
| Compartido | 7 |
| **No declarado** | **1.544 (98,2 %)** |

- **La independencia no se puede demostrar casi nunca:** el 90 % de las fechas de inicio de Wikidata no cita fuente. Se marca, pero no se da por probada.
- MyAnimeList y AniList cuentan como un origen, y Annict y しょぼいカレンダー como otro.
- **Cautela sobre la PoC 2:** el 99,85 % «confirmado por identificadores» de [EXTENSION.md](../poc2/EXTENSION.md) puede no ser una comprobación independiente.

## La muestra

| Marco directo: 3.085 temporadas | Total | Sorteadas |
|---|---:|---:|
| Uniones evidentes | 1.259 | 125 |
| Uniones difíciles | 314 | 125 |
| Falta la temporada | 178 | 70 |
| Obra desconocida | 1.126 | 70 |
| Dudas | 208 | 60 |

- **M5a = 6,7 %** (límite, 15 %), contado sobre todo el marco. En la muestra las dudas son el 13 %: es el error que tenía el plan.
- Marco inverso: 262 temporadas, 200 sorteadas. El sistema une 252, avisa en 8 y calla en 2. **No dice si esas uniones son correctas.**
- **M7:** las métricas detectan los nueve errores introducidos a propósito y dan por buena la muestra limpia.

| Comprobación del paquete | Resultado |
|---|---|
| Mismo sorteo y mismos bytes en otro proceso | Sí |
| Todas las fichas, de la reserva; los controles, fuera de ella | Sí |
| Seis registros en todas las fichas directas | Sí |
| Datos de Annict, estratos, respuestas o marcas de control | Ninguno |
| Ensayo completo con auditores simulados y otra semilla | Aprueba una regla buena y rechaza una con un 10 % de uniones erróneas |

Huellas SHA-256: paquete `4db488a42d2b5f369a58359c180631f979beb9dd9497f0b701c9fbf4eceea2c1`, clave `54340cea299fd35645d94c42fd12608338436ccef9bb867f02bc42cd2a4b215e`, respuestas del sistema
`3fa12ba65a66f3aafd18c5a3bbf24356f754e3b74806bcc26dc1b298aa87a1ff`.

## Desviaciones

Los criterios y el protocolo no se han modificado. Precisiones posteriores a su congelación y **anteriores al sorteo**, salvo la última:

| Precisión | Motivo |
|---|---|
| Familias vistas: 1.120, no 1.115 | Cinco más al estudiar los fallos. Todas quedan en desarrollo |
| Si la obra y su única temporada tienen registros distintos, el correcto es el de la temporada | El criterio no decía cuál elegir |
| Los registros repetidos en Wikidata se anotan, y vale cualquiera de ellos | Un duplicado de la fuente no es un error del sistema |
| Dos auditores coinciden si dan la misma respuesta y comparten algún registro | Por lo anterior |
| En el marco inverso, los auditores buscan en MyAnimeList y un programa lo traduce a Annict | Las condiciones de Annict |
| Una ficha de Annict sin ese identificador y con el mismo título cuenta como indecidible | No se puede comprobar sin mirar Annict |
| Se congela también una copia de los datos | Actualizar una fuente no debe alterar la muestra |
| El arbitraje conserva los números de ficha | Renumerarlos no ocultaba nada más: Gemini no ve los de los otros |
| **Después del sorteo:** el registro del sistema cae más en las posiciones 4 a 6 (161 de 260) | Azar: 3.000 semillas no muestran sesgo y solo el 0,4 % es tan desigual. **No se repite el sorteo** |

## Límites

1. **El marco directo solo cubre obras con ID único de MyAnimeList.** Las demás pueden comportarse peor.
2. Los tres auditores son IA y pueden compartir errores. Gemini lo mide solo en parte.
3. Wikidata puede cambiar antes de la auditoría. `check` acepta los datos de nuestra copia y los actuales.
4. Wikidata no distingue siempre entre obra y temporada, y muchas mitades no dicen su alcance: acaban en revisión.
5. Los controles los validó una IA.

**Pendiente:** auditoría de los tres modelos, estrenos de enero de 2027, revisión humana especializada y, solo si se aprueba, reconstruir el catálogo.
