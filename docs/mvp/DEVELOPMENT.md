# Desarrollo de la alfa local

## Entorno

Python 3.12 o posterior. Usa un entorno editable en la raíz del repositorio para desarrollar o reproducir
las investigaciones. El paquete de aplicación contiene las plantillas y los recursos estáticos. Los
experimentos de `scripts/` necesitan además el árbol de trabajo y sus ficheros de referencia.

```powershell
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
$env:PYTHONIOENCODING = 'utf-8'
& $python -m pip install -c requirements-tested.txt -e ".[dev,browser]"
& $python -m pip check
& $python -m pytest
.\.venv\Scripts\ruff.exe check src/anime_project tests/mvp scripts
.\.venv\Scripts\ruff.exe format --check --line-length 110 src/anime_project tests/mvp scripts
& $python -m anime_project prepare
& $python -m anime_project serve
```

`requirements-tested.txt` fija las versiones probadas como restricciones. El extra `browser` añade Playwright
sin instalar navegadores en el sistema. Una modificación de Python, CSS o HTML requiere reiniciar el
servicio en modo editable. En una instalación normal se debe volver a instalar el paquete.

## Flujo de datos

```text
Wikidata  →  HttpClient y caché  →  SourceRecord  →  sources/wikidata.sqlite
                                          ↓
                                 proyección y auditoría
                                          ↓
                                    catalog.sqlite
                                          ↓ solo lectura
navegador local  ↔  Waitress + Flask  ↔  consultas  ↔  library.sqlite
```

La [arquitectura original](../ARCHITECTURE.md) sigue disponible para las PoC. La aplicación utiliza
una sola fuente para evitar introducir reglas de fusión pendientes de medición. La lista se guarda aparte
para poder reemplazar el índice sin tocar los episodios vistos. El servidor renderiza HTML para conservar
enlaces directos, filtros en la URL y formularios sin depender de JavaScript. No se requiere un gestor
de bases de datos, una compilación de frontend ni un servicio remoto propio.

| Módulo de `src/anime_project/` | Responsabilidad |
|---|---|
| `source.py` | Lee las clases y lotes del adaptador de Wikidata con WDQS v2. Repara Unicode, añade etiquetas y alias en español, calificadores de orden y nombres de franquicia. De otras bases conserva solo el identificador de MyAnimeList y AniList que declara Wikidata, para leer listas exportadas |
| `projection.py` | Decide qué puede navegarse. Utiliza el catálogo de la PoC con un solo proveedor, crea índices y conserva dudas y motivos de exclusión |
| `placement.py` | Lee del título el número o la serie que falta. **Congelado**: su huella está en `results/phase2/` |
| `consistency.py` | Contradicciones entre una serie y sus temporadas, separadas en aviso y nota |
| `inventory.py` | Inventario de errores, avisos y candidatos del catálogo activo |
| `audit.py` | Verifica estructura, claves, procedencia, títulos indexados, fecha y precisión, mínimos y pérdidas frente a la copia anterior |
| `release.py` | Serializa la preparación y cambia una referencia pequeña entre dos ubicaciones. Permite una recuperación voluntaria y verificada |
| `queries.py` | Filtros permitidos, ranking, páginas, detalle, secuelas, franquicias y accesos a temporadas. No hace peticiones remotas |
| `library.py` | Registro por ficha, revisiones de escritura, alcance, límites, versión del esquema, copias y recuperación |
| `transfer/` | Importar y exportar listas. Ver [LIBRARY_IMPORT.md](../phase2/LIBRARY_IMPORT.md) |
| `discovery.py` | Lo que enseña la portada: estrenos próximos, aniversarios, géneros, estudios, duración y los estrenos por año. Solo lee el catálogo |
| `art.py` | Dibuja las tarjetas y los paisajes en SVG a partir del identificador, el género y el título. Sin imágenes ni red |
| `presentation.py` | Etiquetas en español, fecha según precisión, alias, nombres de estudio y género, y cuánto se colorea cada tarjeta |
| `web.py` y `templates/` | Rutas HTML, sesiones, protección de escritura, errores y redirección tras enviar |
| `static/app.css` y `static/app.js` | Sistema visual, movimiento y mejoras opcionales. Ver [DESIGN.md](../../DESIGN.md) |
| `static/paint.css` | Una clase por cada porcentaje de color, porque la política de seguridad no admite estilos en línea |
| `static/fonts/` | Dela Gothic One y Murecho, recortadas a latín y japonés, con su licencia OFL |
| `cli.py` | Preparación, auditoría, recuperación, medición y servidor de bucle local |

### Fuente y procedencia

- Se reutilizan `scope_queries` y los lotes del adaptador: hasta 400 ID, o 3.000 en la consulta de fechas.
  Hay un solo cliente secuencial y un intervalo mínimo de un segundo. La caché normal dura siete días. Se hacen por separado las consultas de nombres
  y alias en español. El contacto es la URL del repositorio. Una petición de pausa al servicio SPARQL
  interrumpe la actualización y evita volver a consultar fragmentos del lote.
- Se usa el [servicio nuevo de Wikidata](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/WDQS_backend_update)
  y `wikidata_entities.repair` para releer textos dañados. Se preservan los recuentos originales cuando
  discrepan. Antes de alterar el ritmo de descarga, consultar las [pautas de Wikimedia](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits).
- `fact` conserva proveedor, identificador, propiedad, idioma, calificador, transformación y licencia.
  `origin` guarda la versión y el momento de lectura local. La caché puede contener respuestas de días
  anteriores. El momento de lectura no es la fecha de modificación de la entidad.
  Se utiliza la [licencia de datos estructurados de Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing).
  El régimen del código del repositorio permanece sin cambios.
- `entry` es un índice reconstruible. `review` registra los motivos de exclusión y `caution` los avisos.
  El identificador interno se obtiene de `entity_id` con el par de Wikidata original. Un segundo nombre
  produce una clave de búsqueda, nunca una nueva ficha. La búsqueda de una temporada por alias de la serie
  no convierte ese alias en un dato original de la temporada.
- Los nombres se priorizan en español, inglés, multilingüe y japonés según disponibilidad y propiedad.
  Los campos ausentes se omiten. Los valores normalizados o calculados se marcan con `derived=True`.
  `timePrecision` limita las fechas al año, mes o día declarado. Se prefiere P580 y se admite P577 para
  el estreno. Los avisos entre fechas comparan solo la precisión compartida.
- Una temporada requiere un único progenitor P179 navegable de TV y un ordinal positivo P1545 inequívoco,
  vinculado al mismo progenitor. Se comprueban colisiones incluso con aspirantes ocultos. Si falta uno de los dos datos, se lee del título con
  `placement.py`, solo si un único resultado es coherente, y la ficha lo dice. El año y el número de episodios nunca deciden el orden.
  Ver [ALGORITHM_EVALUATION.md](../phase2/ALGORITHM_EVALUATION.md). P155 y P156 expresan continuidad y P8345 franquicia.
  Las fuentes de contraste y Annict permanecen fuera de la aplicación.
- `season_number` y `franchise_title` se registran en `anime_project/__init__.py`. No los muevas a
  `anime_poc/models.py`: ese archivo está congelado por la auditoría de la [PoC 2.1](../poc2_1/RESULTS.md).

### Actualización y recuperación

`prepare` usa un bloqueo de archivo y construye en un directorio temporal del mismo volumen. Verifica la
copia antes de reemplazar los dos archivos de la ubicación inactiva y, al final, `current`. Si se interrumpe
antes del último paso, el lector conserva la copia anterior. El cambio visible es atómico en un sistema
de archivos local que soporte reemplazo atómico. No garantiza supervivencia a la pérdida física del disco.

Se comprueba la desaparición de más de un 2 % de los ID de origen, fichas o temporadas previos aunque haya
altas compensatorias. Se comprueba también la pérdida de estrenos, recuentos y títulos japoneses o en español
cuando la colección del campo alcanza 50 fichas. No se relajan los mínimos [A2](ACCEPTANCE.md). El freno
protege de truncamientos, pero no garantiza la veracidad de un dato que sigue presente.

`prepare --offline` reconstruye desde los registros filtrados de la ubicación activa. `recover a` o
`recover b` es una elección expresa de la persona operadora. Comprueba que el índice pasa la auditoría y
que su huella coincide con la fuente de esa ubicación antes de activarla. Conserva ambas copias y la lista.
La huella de `input_manifest` identifica valores, idioma, calificadores, nivel y formato. No sustituye la
comprobación de procedencia ni es una firma de autenticidad.

### Lectura, edición y límites

- Cada petición abre `library.sqlite` como base principal y adjunta el catálogo en modo de lectura.
  Se sirven `/`, `/anime/<id>`, `/list`, `/about`, `/export` y las páginas de `/import`. Solo `POST /list/<id>` y los `POST` de
  `/import` escriben, siempre en la base personal. `library.write` es el único punto que guarda un registro.
  Los filtros se validan y se pasan como parámetros SQL. El orden proviene de una tabla cerrada.
- Se normaliza con `title_key`. La consulta admite 300 caracteres y devuelve páginas de 20 fichas.
  Se priorizan ID y coincidencias exactas, después prefijos y subcadenas. Un sufijo de temporada añade
  una vía de búsqueda. Una coincidencia de nombre completo sigue disponible. Sin texto se favorecen
  series con desglose y en la lista se ordena por última actividad.
- `tracking` identifica el nivel, fuente, progenitor y ordinal guardados. Si cambian, se conserva la
  información anterior aparte. La comprobación transaccional de la revisión impide sumar dos veces
  con el mismo formulario. También se comprueba la huella del catálogo al guardar. El progreso acepta
  enteros de 0 a 999.999 y nunca supera un total conocido. Un total desconocido no activa el cierre automático.
- Se escucha solo en `127.0.0.1`, sin depurador, túnel, CORS abierto ni autenticación. Se limitan Host,
  origen, tamaño y tipo de formulario. Se verifica un token aleatorio ligado a la sesión. Los formularios
  caducan al reiniciar. Las plantillas escapan los valores. La política de contenido solo permite recursos
  propios y evita el enmarcado. `Referrer-Policy: same-origin` conserva el origen de los formularios locales.
  Ver [recomendaciones de Flask](https://flask.palletsprojects.com/en/stable/web-security/).
  Un proceso local con acceso a los archivos o un usuario del equipo no está aislado por estas medidas.

## Comprobar de extremo a extremo

`pytest` utiliza registros sintéticos y transportes simulados. Los dos programas siguientes se ejecutan
aparte. Exigen una preparación previa real. No escriben en la lista personal. Usa una ruta ignorada para
las capturas, porque incluyen datos de terceros.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m anime_project audit
& $python -m anime_project benchmark --titles
& $python tests\mvp\browser_check.py --channel chrome
```

Para repetir los análisis de accesibilidad de esta entrega se usaron Node y axe-core locales.
Firefox y WebKit de Playwright pueden descargarse en la carpeta temporal del proyecto.

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD 'var\playwright'
& $python -m playwright install firefox webkit
npm.cmd install --prefix var/access --no-package-lock --no-save --no-audit --no-fund --ignore-scripts axe-core@4.14.1
$axe = 'var/access/node_modules/axe-core/axe.min.js'
# --part 1280, 360 o sizes reparte el recorrido en procesos paralelos
foreach ($channel in 'chrome','firefox','webkit') {
    & $python tests\mvp\browser_check.py --channel $channel --axe $axe --screenshots "var/review-$channel"
    if ($LASTEXITCODE -ne 0) { throw "Fallo del navegador $channel" }
}
```

Para probar el paquete fuera del árbol de fuentes, prepara las ruedas con conexión y después instala
solo desde la carpeta de ruedas. El programa copia la caché HTTP vigente a un perfil temporal sin bases
de datos, restringe los proxies de salida y comprueba cero peticiones al proveedor. Ejecuta dos procesos
locales y una reconstrucción entre ambos. Si la caché tiene más de siete días, repite `prepare` con conexión.

```powershell
& $python -m pip wheel --wheel-dir var/wheels -c requirements-tested.txt .
py -3.12 -m venv var/package-test
$installed = '.\var\package-test\Scripts\python.exe'
& $installed -m pip install --no-index --find-links=var/wheels anime-data-poc==0.2.0a1
& $installed -m pip check
& $installed -I -X utf8 tests\mvp\installed_check.py
```

No regenerar muestras para probar la aplicación. Si se modifica una regla de emparejamiento de las PoC,
aplicar [AGENTS.md](../../AGENTS.md) y validar con una muestra independiente. El seguimiento de Annict
y la revisión experta se explican en [RESEARCH.md](RESEARCH.md).
