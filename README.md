# anime-data-poc

Investigación para saber si es viable construir y mantener un catálogo comercial de anime, en dos pruebas de concepto.

Es solo investigación y validación técnica: no incluye producto final ni interfaz gráfica.

**Empieza por la conclusión: [PoC 2](docs/poc2/DECISION.md)**, que parte de la [PoC 1](docs/DECISION.md).

## Documentación

### PoC 2: Annict, temporadas, imágenes y costes

| Documento | Contenido |
|---|---|
| [DECISION.md](docs/poc2/DECISION.md) | Recomendación, condiciones, riesgos y coste |
| [RESULTS.md](docs/poc2/RESULTS.md) | Resultados y desviaciones del plan |
| [PLAN.md](docs/poc2/PLAN.md) | Plan y criterios, escritos antes de medir |
| [SOURCES.md](docs/poc2/SOURCES.md) | Annict y otras fuentes |
| [MODEL.md](docs/poc2/MODEL.md) | Modelo de franquicias, series y temporadas |
| [IMAGES.md](docs/poc2/IMAGES.md) | Imágenes y derechos |
| [OPERATIONS.md](docs/poc2/OPERATIONS.md) | Actualización, recuperación y costes |
| [LETTERS.md](docs/poc2/LETTERS.md) | Borradores de cartas a proveedores, sin enviar |
| [REVIEW_GUIDE.md](docs/poc2/REVIEW_GUIDE.md) | Guía para la revisión humana |

### PoC 1: MADB, TVmaze y Wikidata

| Documento | Contenido |
|---|---|
| [DECISION.md](docs/DECISION.md) | Conclusión, condiciones y siguientes pasos |
| [VALIDATION.md](docs/VALIDATION.md) | Metodología y resultados medidos |
| [SOURCES.md](docs/SOURCES.md) | Análisis de cada fuente y costes |
| [LICENSING.md](docs/LICENSING.md) | Licencias, restricciones e incertidumbres |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Arquitectura y decisiones |
| [DATA_MODEL.md](docs/DATA_MODEL.md) | Modelo de datos y reglas de coincidencia |
| [RESEARCH_PROPOSAL.md](docs/RESEARCH_PROPOSAL.md) | Propuesta que dio lugar a la PoC 2 |
| [AGENTS.md](AGENTS.md) | Instrucciones para agentes de desarrollo |

## Instalación

Requiere Python 3.12 o posterior. En PowerShell:

```powershell
$venv = "$env:LOCALAPPDATA\anime-data-poc\venv"      # fuera de OneDrive
py -3.13 -m venv $venv
& "$venv\Scripts\Activate.ps1"
python -m pip install -e ".[dev]"
python -m pytest
```

## Ejecución

```powershell
python -m anime_poc.cli ingest wikidata            # unos minutos
python -m anime_poc.cli ingest madb                # segundos
python -m anime_poc.cli ingest tvmaze              # unos 4 minutos, por el límite de la API
python -m anime_poc.cli sample                     # hoja de candidatos para etiquetar
python -m anime_poc.cli ingest tvmaze --details    # alias y temporadas de las series seleccionadas
python -m anime_poc.cli build                      # catálogo con las tres fuentes
python -m anime_poc.cli build --exclude tvmaze     # catálogo sin TVmaze
python -m anime_poc.cli evaluate                   # regenera results/

python -m anime_poc.cli poc2 collect               # entradas de la PoC 2, unos 15 minutos
python -m anime_poc.cli poc2 evaluate              # regenera results/poc2/
python -m anime_poc.cli poc2 packet                # hoja para la persona revisora
```

Las descargas quedan en caché: si se interrumpe un proceso, basta con repetirlo.

| Variable | Uso | Valor por defecto |
|---|---|---|
| `ANIME_POC_DATA_DIR` | Datos descargados y bases SQLite | `%LOCALAPPDATA%\anime-data-poc\data` |
| `ANIME_POC_CONTACT` | URL de contacto del User-Agent | URL de este repositorio |
| `ANNICT_TOKEN` | Token de Annict, solo para `ingest annict` | – |

Salvo Annict, ninguna fuente necesita claves ni cuentas. No guardes el token en el repositorio.

## Estructura

```
src/anime_poc/      código (adaptadores en providers/, segunda prueba en poc2/)
tests/              pruebas sin red
data/validation/    muestra e identificadores etiquetados a mano
results/            tablas generadas por «evaluate»
docs/               documentación
```

## Reproducibilidad

Las cifras de `results/` corresponden a los datos del 30-12-2026, identificados por su huella en `results/inputs.json`.
Con esos mismos datos, `evaluate` repite los resultados, salvo los tiempos. Las fuentes cambian a diario, así que una
ingesta nueva dará cifras algo distintas. Detalles en [VALIDATION.md](docs/VALIDATION.md#reproducir).

## Atribución

- 独立行政法人国立美術館国立アートリサーチセンター「メディア芸術データベース」（https://mediaarts-db.artmuseums.go.jp/）を加工して作成
- Datos de [TVmaze](https://www.tvmaze.com), CC BY-SA 4.0, modificados.
- [Wikidata](https://www.wikidata.org), CC0 1.0.

El código no tiene licencia pública: todos los derechos reservados.
