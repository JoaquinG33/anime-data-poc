# Anime Project

Alfa local para buscar anime, distinguir temporadas y retomar el visionado. Se apoya en dos pruebas de
concepto sobre la viabilidad de un catálogo comercial. La aplicación usa únicamente datos estructurados de
Wikidata. Las dos investigaciones conservan sus datos, criterios y conclusiones por separado.

**Estado al 02-01-2027.** La [fase 2](docs/phase2/PHASE_2_DECISION.md) está técnicamente completada, pendiente de validación
independiente. La copia verificada tiene 8.951 fichas, incluidas 1.376 temporadas asociadas a 481 series.
Otras series solo permiten registrar la obra completa. El catálogo es parcial y la lista es privada para esta
instalación. Se puede importar una lista de MyAnimeList y exportar la propia. Annict ya se ha medido con [datos reales](docs/poc2/EXTENSION.md). Siguen
pendientes la auditoría ciega de la [PoC 2.1](docs/poc2_1/RESULTS.md), la revisión por una persona experta y
las condiciones de lanzamiento de la [PoC 2](docs/poc2/DECISION.md).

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
4. Si ya tienes una lista en MyAnimeList, [impórtala](docs/phase2/LIBRARY_IMPORT.md) desde **Mi lista → Importar**.

| Documento | Cuándo usarlo |
|---|---|
| [Guía de uso](docs/mvp/USAGE.md) | Instalar en otros sistemas, actualizar, guardar una copia o resolver errores |
| [Alcance](PRODUCT.md) y [criterios](docs/mvp/ACCEPTANCE.md) | Entender qué se quería probar |
| [Seguimiento](docs/mvp/STATUS.md) y [verificación](docs/mvp/VALIDATION.md) | Consultar resultados, limitaciones y siguientes decisiones |
| [Desarrollo](docs/mvp/DEVELOPMENT.md) y [diseño](DESIGN.md) | Modificar la aplicación y repetir las pruebas |
| [Comprobaciones pendientes](docs/mvp/RESEARCH.md) | Revisión experta pendiente y medición de Annict |

## Fase 2: consolidación del catálogo

| Documento | Contenido |
|---|---|
| [PHASE_2_DECISION.md](docs/phase2/PHASE_2_DECISION.md) | **Dictamen** y lo que falta |
| [CATALOG_AUDIT.md](docs/phase2/CATALOG_AUDIT.md) y [CATALOG_COVERAGE.md](docs/phase2/CATALOG_COVERAGE.md) | Errores, dudas y cobertura |
| [ALGORITHM_EVALUATION.md](docs/phase2/ALGORITHM_EVALUATION.md) | Mejoras aceptadas y rechazadas, con su medida |
| [LIBRARY_IMPORT.md](docs/phase2/LIBRARY_IMPORT.md) | Importar y exportar la lista |
| [REDESIGN.md](docs/redesign/REDESIGN.md) y [DESIGN.md](DESIGN.md) | Rediseño integral de la interfaz y su sistema visual |
| [UI_REFINEMENT.md](docs/phase2/UI_REFINEMENT.md) y [FIRST_USE_GUIDE.md](docs/phase2/FIRST_USE_GUIDE.md) | Interfaz anterior y guía para probarla con personas |
| [PHASE_2_VALIDATION.md](docs/phase2/PHASE_2_VALIDATION.md) y [PHASE_2_PLAN.md](docs/phase2/PHASE_2_PLAN.md) | Comprobaciones y seguimiento |

## Investigaciones de partida

### PoC 2.1: identidad de las temporadas

**En curso:** regla y paquetes listos, sin veredicto. Falta la auditoría ciega.

| Documento | Contenido |
|---|---|
| [RESULTS.md](docs/poc2_1/RESULTS.md) | Estado, regresión, 55 parejas sospechosas, desviaciones y límites |
| [CRITERIA.md](docs/poc2_1/CRITERIA.md) y [PROTOCOL.md](docs/poc2_1/PROTOCOL.md) | Criterios y método, congelados antes de programar |
| [AUDIT_HOWTO.md](docs/poc2_1/AUDIT_HOWTO.md) | Pasos con Claude, GPT y Gemini |

### PoC 2: Annict, temporadas, imágenes y costes

| Documento | Contenido |
|---|---|
| [DECISION.md](docs/poc2/DECISION.md) | Recomendación, condiciones, riesgos y coste |
| [RESULTS.md](docs/poc2/RESULTS.md) | Resultados y desviaciones del plan |
| [EXTENSION.md](docs/poc2/EXTENSION.md) | **Ampliación:** Annict con datos reales, catálogo unificado, resistencia y doce meses de mantenimiento |
| [PLAN.md](docs/poc2/PLAN.md) y [PLAN_EXTENSION.md](docs/poc2/PLAN_EXTENSION.md) | Planes y criterios, escritos antes de medir |
| [SOURCES.md](docs/poc2/SOURCES.md) | Annict y otras fuentes |
| [MODEL.md](docs/poc2/MODEL.md) | Modelo de franquicias, series y temporadas |
| [IMAGES.md](docs/poc2/IMAGES.md) | Imágenes y derechos |
| [OPERATIONS.md](docs/poc2/OPERATIONS.md) | Actualización, recuperación y costes |
| [LETTERS.md](docs/poc2/LETTERS.md) | Cartas a proveedores y canales oficiales, sin enviar |
| [AUDIT_CLOSING.md](docs/poc2/AUDIT_CLOSING.md) | **Cierre:** resultado de la auditoría ciega de IA, no aprobada, y métricas corregidas |
| [AUDIT_CRITERIA.md](docs/poc2/AUDIT_CRITERIA.md) | Criterios de la auditoría, escritos antes |
| [REVIEW_GUIDE.md](docs/poc2/REVIEW_GUIDE.md) | Guía para la revisión humana |

### PoC 3: valoraciones (solo propuesta)

[PROPOSAL.md](docs/poc3/PROPOSAL.md): sistema de notas resistente a la manipulación. Nada implementado.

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
python -m anime_poc.cli ingest wikidata            # algo más de un minuto; --service v1 usa el servicio antiguo
python -m anime_poc.cli ingest madb                # segundos
python -m anime_poc.cli ingest tvmaze              # unos 4 minutos, por el límite de la API
python -m anime_poc.cli ingest tvmaze --details    # alias y temporadas de las series seleccionadas
python -m anime_poc.cli build                      # catálogo con las tres fuentes
python -m anime_poc.cli build --exclude tvmaze     # catálogo sin TVmaze
python -m anime_poc.cli evaluate                   # regenera results/

python -m anime_poc.cli poc2 collect               # entradas de la PoC 2, unos 15 minutos
python -m anime_poc.cli poc2 evaluate              # regenera results/poc2/, medio minuto
python -m anime_poc.cli poc2 packet                # hoja para la persona revisora
python -m anime_poc.cli poc2 review                # mide la hoja ya rellenada
python -m anime_poc.cli poc2 audit-closing         # cierre con una sola auditoría de IA
python -m anime_poc.cli poc2 annict                # mide los datos de Annict, tras su ingesta
python -m anime_poc.cli poc21 evaluate             # regenera las tablas de results/poc2_1/, medio minuto
python -m anime_poc.cli poc2 extension             # regenera results/poc2/extension/, unos minutos
python -m anime_poc.cli restore annict             # copias archivadas de una fuente
```

Las descargas quedan en caché: si se interrumpe un proceso, basta con repetirlo.

| Variable | Uso | Valor por defecto |
|---|---|---|
| `ANIME_POC_DATA_DIR` | Datos descargados y bases SQLite | `%LOCALAPPDATA%\anime-data-poc\data` |
| `ANIME_POC_CONTACT` | URL de contacto del User-Agent | URL de este repositorio |
| `ANNICT_TOKEN` | Token de Annict, solo para `ingest annict` | – |

Salvo Annict, ninguna fuente necesita claves ni cuentas. No guardes el token en el repositorio: cómo obtenerlo y protegerlo, en
[SOURCES.md](docs/poc2/SOURCES.md#probarlo).

## Estructura

```
src/anime_project/  aplicación privada y construcción de su índice
src/anime_poc/      código de las PoC (adaptadores en providers/, segunda prueba en poc2/, identidad de temporadas en poc21/)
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
