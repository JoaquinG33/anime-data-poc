# Modelo de datos

## Bases de origen (`<proveedor>.sqlite`)

**`record`**: `source_id`, `level`, `format`, `url`, `dataset_version`, `retrieved_at`.

**`attribute`**: un valor por fila.

| Columna | Significado |
|---|---|
| `name`, `value` | Atributo del vocabulario común y su valor |
| `lang` | Idioma, si la fuente lo indica |
| `qualifier` | Precisión de la fecha, esquema del ID, tipo de relación o elemento de origen |
| `source_field` | Campo original, p. ej. `P580` o `schema:startDate` |
| `derived` | 1 si lo calculó la PoC en lugar de copiarlo |
| `license_id` | Licencia que se aplica a ese valor |

Si falta un dato, **no hay fila**. El modelo rechaza valores vacíos.

### Nivel

| `level` | Qué describe |
|---|---|
| `work` | Una producción: serie, película, OVA... |
| `season` | Una temporada con entidad propia (solo Wikidata) |
| `franchise` | Una saga o serie de películas |
| `broadcast` | Título visto en la parrilla de TV; es evidencia, no una producción |

Nunca se fusionan registros de niveles distintos.

## Disponibilidad por fuente

| Atributo | MADB | TVmaze | Wikidata |
|---|---|---|---|
| `title_ja` | `schema:name` | alias de Japón | `P1476`, etiqueta `ja` |
| `title_kana` | `schema:name@ja-hrkt` | – | – |
| `title_romaji` | casi nunca | alias de Japón en alfabeto latino | casi nunca de forma explícita |
| `title_intl` | rara vez | `name` | etiqueta `en` |
| `title_alt` | nombre sin escritura japonesa | otros alias | alias `ja`/`en`, etiqueta `mul` |
| `start_date`, `end_date` | `schema:startDate`, `endDate` | `premiered`, `ended` | `P580`/`P577`, `P582` |
| `format` | conjunto de origen | derivado del canal | clase `P31` |
| `season_count` | – | derivado | `P2437` |
| `episode_count` | `numberOfEpisodes` | derivado, si todas las temporadas lo indican | `P1113` |
| `studio` | rol «アニメーション制作» en texto libre | – | `P272` |
| `genre` | – | `genres` | `P136` |
| `synopsis` | – | `summary` (inglés) | – |
| `status` | – | `status` | – |
| `relation` | `isPartOf` (franquicia) | – | `P179`, `P155`, `P156`, `P144`, `P8345`... |
| `external_id` | – | TheTVDB, IMDb | MADB, TVmaze, TheTVDB, IMDb, MAL, AniList, AniDB, ANN |

### Precauciones

- **Fechas:** Wikidata rellena con `01` el mes o el día desconocidos. Se recorta al nivel de precisión real; un
  año no se convierte en `AAAA-01-01`.
- **Romanización:** los nombres romanizados de Wikidata suelen estar en la etiqueta inglesa, mezclados con
  traducciones. No se clasifican como romaji porque no se puede asegurar.
- **`format` en TVmaze:** solo distingue canal de TV y web. Una serie con canal web se marca como `ona` y
  derivada, aunque pueda haberse emitido también por televisión.
- **`note_flag`:** `hybrid_item` (el elemento de Wikidata mezcla anime con manga o franquicia), `single_run`
  (cada serie de MADB es una emisión, normalmente una temporada) y `airing_dates_observed`.
- **Emisiones de MADB desde 2020:** la fecha es la primera emisión observada y puede ser una reposición.

## Catálogo integrado (`catalog-<perfil>.sqlite`)

| Tabla | Contenido |
|---|---|
| `entity` | Entidad con ID propio, título y fecha mostrados |
| `member` | Registros de origen que la forman (máximo uno por proveedor) |
| `fact` | Todos los valores con proveedor, campo y licencia; `selected` indica el mostrado |
| `link` | Enlaces propuestos, con estado, confianza, método y motivos |
| `conflict` | Discrepancias entre fuentes |
| `license`, `meta` | Licencias presentes y resumen de la construcción |

## Resolución de entidades

Se generan candidatos por ID directo, ID externo compartido (IMDb, TheTVDB), título normalizado o lectura
romanizada. Los títulos se comparan sin espacios, signos ni diferencias de anchura; el kana de MADB se
romaniza para compararlo con TVmaze.

| Situación | Resultado |
|---|---|
| ID directo de Wikidata, sin contradicciones | `auto`, 0,99 |
| ID externo compartido y fechas a ≤ 31 días | `auto`, 0,97 |
| Título idéntico, formato compatible y estreno a ≤ 7 días con día exacto | `auto`, 0,95 |
| Lo mismo, pero solo coincide la lectura romanizada | `auto`, 0,92 |
| Falta la fecha o no es exacta, formato distinto, otra temporada, título muy corto | `review` |
| Varios candidatos igual de buenos | `review` todos |
| ID que contradice fecha y título | `review` |
| Finales a más de 180 días, aunque haya ID directo: puede ser una temporada frente a la serie | `review` |
| Serie de MADB (una emisión) si falta alguna de las dos fechas de fin | `review` |
| Temporada frente a serie completa | `part_of`, nunca fusión |
| Mismo título y más de un año de diferencia, sin ID | descartado (remake u homónimo) |

La «confianza» es un orden entre métodos, **no una probabilidad calibrada**. La precisión medida está en
[VALIDATION.md](VALIDATION.md).

Al agrupar se rechaza cualquier unión que dejaría dos registros del mismo proveedor en una entidad.
