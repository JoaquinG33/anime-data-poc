# Anime Project

Alfa local para buscar anime, distinguir temporadas y retomar el visionado. Se apoya en dos pruebas de
concepto sobre la viabilidad de un catálogo comercial. La aplicación usa únicamente datos estructurados de
Wikidata. Las dos investigaciones conservan sus datos, criterios y conclusiones por separado.

**Estado al 01-01-2027.** La copia verificada tiene 8.871 fichas, incluidas 1.303 temporadas asociadas
a 449 series. Otras series solo permiten registrar la obra completa. El catálogo es parcial y la lista
es privada para esta instalación. Siguen pendientes la medición real de Annict, la revisión ciega por
una persona experta y las condiciones de lanzamiento de la [PoC 2](docs/poc2/DECISION.md).

## Empezar en Windows

Si ya tienes el entorno de esta entrega, abre `start.cmd` desde el Explorador de archivos. Para instalar
desde cero necesitas Python 3.12 o posterior, PowerShell y conexión para las dependencias y la primera copia.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-tested.txt .
.\.venv\Scripts\python.exe -m anime_project serve --open
```

El primer inicio prepara y audita los datos. Puede tardar varios minutos. Después funciona sin conexión.
Abre [Anime Project en este equipo](http://127.0.0.1:8765/) y deja la consola abierta. Para detenerlo usa
**Ctrl+C**. Si falla la conexión, repite la orden de arranque. La caché conserva los lotes ya recibidos.

1. Busca por título o alias en español, inglés o japonés. También puedes probar un identificador de Wikidata.
2. Elige una temporada con los enlaces T1, T2 o abre la ficha de la serie para ver el desglose.
3. Guarda tu estado y los episodios vistos. En **Mi lista**, usa el botón de un episodio para avanzar.

| Documento | Cuándo usarlo |
|---|---|
| [Guía de uso](docs/mvp/USAGE.md) | Instalar en otros sistemas, actualizar, guardar una copia o resolver errores |
| [Alcance](PRODUCT.md) y [criterios](docs/mvp/ACCEPTANCE.md) | Entender qué se quería probar |
| [Seguimiento](docs/mvp/STATUS.md) y [verificación](docs/mvp/VALIDATION.md) | Consultar resultados, limitaciones y siguientes decisiones |
| [Desarrollo](docs/mvp/DEVELOPMENT.md) y [diseño](DESIGN.md) | Modificar la aplicación y repetir las pruebas |
| [Comprobaciones pendientes](docs/mvp/RESEARCH.md) | Preparar la revisión experta y medir Annict cuando haya acceso |

## Investigaciones de partida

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

## Entorno de investigación y desarrollo

Para trabajar con el código de este repositorio en Windows, instala en modo editable.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-tested.txt -e ".[dev,browser]"
.\.venv\Scripts\python.exe -m pytest
```

## Reproducción de las PoC

Estas órdenes históricas son independientes de la aplicación. En los ejemplos, `python` es el intérprete
del entorno de desarrollo. Las evaluaciones regeneran archivos publicados. Hazlas sobre una copia si
quieres conservar las mediciones de referencia. Las muestras y etiquetas manuales están congeladas.

```powershell
python -m anime_poc.cli ingest wikidata            # unos minutos
python -m anime_poc.cli ingest madb                # segundos
python -m anime_poc.cli ingest tvmaze              # unos 4 minutos, por el límite de la API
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
src/anime_project/  aplicación privada y construcción de su índice
src/anime_poc/      adaptadores en providers/ y segunda prueba en poc2/
tests/              pruebas sin red y comprobaciones de navegador en tests/mvp/
scripts/            herramientas de investigación fuera de la aplicación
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
