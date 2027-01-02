# Cobertura del catálogo

Estado al 02-01-2027. Cifras en [coverage.json](../../results/phase2/coverage.json), repetibles con `python scripts/phase2_coverage.py`.

Son **dos preguntas distintas** y no se suman: qué parte de las obras que existen está aquí, y qué datos tiene lo que está.

## Respuesta corta

- **Bien:** series de TV, recientes y antiguas, con título japonés y fecha.
- **A medias:** temporadas posteriores. De las emitidas desde 2020, **algo más de la mitad** se puede abrir por separado.
- **Mal:** ONA, especiales y OVA recientes. La selección no está pensada para ellos.
- **No llega al 95 %** de temporadas que pide el [plan](../poc2/PLAN.md) para un producto.

## Televisión: cuántas emisiones se pueden abrir aquí

Referencia: las emisiones de la PoC 2 ([season_table.csv](../../results/poc2/season_table.csv)), sacadas de un calendario japonés que solo se usa para medir.

| | Estrenos 2020–2026 | **Posteriores 2020–2026** | Estrenos 2003–2019 | Posteriores 2003–2019 |
|---|---:|---:|---:|---:|
| Emisiones | 1.456 | 384 | 3.188 | 346 |
| **Con ficha propia** | **1.234 (85 %)** | **202 (53 %)** | **2.238 (70 %)** | **142 (41 %)** |
| Solo la serie, sin esa temporada | 44 | 126 | 37 | 34 |
| Ficha oculta por dudas | 9 | 0 | 37 | 2 |
| Solo en otra fuente (MADB) | 38 | 19 | 756 | 147 |
| No encontrada en la PoC 2 | 131 | 37 | 120 | 21 |

- «Posteriores» son las que la PoC 2 reconoció como continuación. «Con ficha propia» suma obra, temporada y serie con desglose.
- **Demostrado:** la correspondencia con ficha propia. La auditoría cerrada de la PoC 2 acertó 40 de 40 en esa clase.
- **Estimado:** «solo la serie». Aquella auditoría solo confirmó la ausencia en el 61 % de los casos: parte de esas temporadas sí está.
- Esta fase añadió 73 temporadas al catálogo, 47 de ellas posteriores. En esta tabla solo se notan 12 de las posteriores (5 recientes y 7 anteriores): de las demás,
  25 no figuran en la referencia y 10 figuran como estreno.
- **El límite ya no es la regla: es que Wikidata no tiene la ficha.**
- Añadir MADB cubriría sobre todo emisiones de 2003 a 2019. Exige la unión de fuentes que la PoC 2.1 no tiene aprobada.

## Otros formatos

Referencia: las obras con identificador de MyAnimeList en anime-offline-database. Incluye producciones no japonesas y piezas menores, así que **subestima**.

| Formato | Obras | Con alguna ficha parecida aquí |
|---|---:|---:|
| Series de TV desde 2020 | 2.052 | 70 % |
| Series de TV, todas | 8.713 | 56 % |
| Películas | 5.059 | 22 % |
| OVA | 4.267 | 20 % |
| ONA | 4.416 | 7 % |
| Especiales | 8.066 | 4 % |

La [ampliación de la PoC 2](../poc2/EXTENSION.md) ya midió estos formatos solo con obras japonesas con historia.

## Datos de lo que está

Porcentaje de fichas que tienen cada dato.

| Formato | Fichas | Día de estreno | Episodios | Título japonés | Inglés | **Español** |
|---|---:|---:|---:|---:|---:|---:|
| Serie de TV | 4.743 | 91 | 77 | 92 | 95 | **26** |
| Temporada | 1.376 | 61 | 69 | 72 | 99 | **33** |
| Película | 1.362 | 71 | – | 93 | 98 | **50** |
| OVA | 984 | 66 | 45 | 87 | 98 | **16** |
| ONA | 261 | 67 | 47 | 85 | 93 | **20** |
| Cortometraje | 141 | 41 | – | 76 | 94 | **27** |
| Especial | 84 | 82 | 23 | 93 | 96 | **15** |

| Por época, series de TV | Fichas | Día | Episodios | Español |
|---|---:|---:|---:|---:|
| Hasta 1999 | 901 | 98 | 86 | 34 |
| 2000–2019 | 2.275 | 99 | 84 | 27 |
| Desde 2020 | 1.296 | 92 | 72 | 23 |
| Sin fecha | 271 | 0 | 9 | 4 |

- **482 de las 1.376 temporadas no tienen ninguna fecha**, así que no aparecen al filtrar por año.
- «Título español» incluye nombres sin traducir que Wikidata marca como español.
- **Relaciones:** solo el 6 % de las series y el 26 % de las películas dicen cuál es su continuación. 73 enlaces apuntan a obras que no están aquí.
- Los recuentos en conflicto se cuentan como desconocidos.

## Qué mejoraría más

1. **Temporadas recientes:** completar la ficha en Wikidata de las que faltan, empezando por las 126 con serie y sin temporada. Trabajo manual y abierto.
2. **Aprobar la PoC 2.1**, que permitiría sumar MADB y, con sus condiciones, Annict.
3. **Títulos en español:** ninguna fuente libre conocida los tiene. Habría que escribirlos.
