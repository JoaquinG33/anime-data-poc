# Inventario del catálogo

Copia `f959a1acfbf2`. Generado por `audit --details`.

## Errores: 0

Ninguno.

## Avisos: 53

| Código | Casos | Impacto | Lo resuelve una regla | Qué ocurre |
|---|---:|---|---|---|
| `fast_broadcast` | 15 | bajo | en parte | Más de un episodio por día entre el estreno y el final |
| `sequel_before` | 10 | bajo | no | La continuación se estrenó antes que la obra a la que sigue |
| `season_after_end` | 9 | bajo | no | Una temporada es posterior al final de su serie, sin explicación |
| `same_title_date` | 7 | alto | no | Dos fichas con un título, el formato y el estreno iguales |
| `episode_count` | 5 | medio | no | La ficha declara varios totales de episodios |
| `season_episode_sum` | 4 | bajo | no | Las temporadas suman más episodios que la serie, sin explicación |
| `number_against_title` | 2 | alto | no | El número declarado no es el que dice el título |
| `relation_cycle` | 1 | bajo | no | Dos fichas dicen ser cada una la continuación de la otra |

## Candidatos a revisión: 272

| Código | Casos | Impacto | Lo resuelve una regla | Qué ocurre |
|---|---:|---|---|---|
| `relation_out_of_reach` | 73 | bajo | no | La obra anterior o siguiente no está en la copia |
| `ordinal_from_title` | 42 | medio | sí | El número de temporada se leyó del título |
| `sequel_as_work` | 38 | medio | no | El título parece una temporada de otra serie, pero es una obra aparte |
| `series_episodes_outdated` | 19 | bajo | sí | El total de la serie es el de sus primeras temporadas |
| `numbering_gap` | 17 | alto | no | Faltan temporadas intermedias |
| `same_title_undated` | 17 | medio | no | Un título principal y el formato iguales, sin fecha para distinguirlas |
| `series_end_outdated` | 16 | bajo | sí | El final de la serie es el de una temporada anterior |
| `ordinal_over_total` | 12 | bajo | sí | Hay más temporadas que las que declara la serie |
| `fewer_than_declared` | 11 | medio | no | La serie declara más temporadas que las identificadas |
| `series_from_title` | 9 | medio | sí | La serie se leyó del título |
| `same_title_other_kind` | 7 | medio | no | Un título y el estreno iguales, con otro formato |
| `twin_season` | 6 | bajo | sí | Otra ficha de la fuente describe la misma temporada |
| `long_run_without_seasons` | 5 | bajo | no | Muchos años en emisión y ninguna temporada identificada |

## Fichas ocultas: 450

| Motivo | Fichas | Impacto | Qué ocurre |
|---|---:|---|---|
| `hybrid` | 209 | alto | La ficha mezcla el anime con su franquicia o su origen |
| `missing_format` | 76 | medio | Sin formato |
| `unavailable_parent` | 41 | medio | La serie no está en la copia o no admite temporadas |
| `out_of_scope` | 36 | ninguno | Franquicia o colección: no es una obra |
| `missing_parent` | 28 | medio | Temporada sin serie |
| `uncertain_ordinal` | 28 | alto | Temporada sin un número fiable |
| `duplicate_ordinal` | 12 | alto | Varias fichas para un mismo número de temporada |
| `multiple_parents` | 12 | medio | Temporada con varias series |
| `duplicate_season` | 6 | bajo | Ficha repetida de una temporada que sí se muestra |
| `reversed_dates` | 2 | medio | Final anterior al estreno |
