# Arquitectura y decisiones técnicas

## Vista general

```
 MADB (GitHub)   TVmaze (REST)   Wikidata (SPARQL)
      |               |                |
  adaptador       adaptador        adaptador        providers/*.py
      |               |                |
 madb.sqlite    tvmaze.sqlite   wikidata.sqlite     store.py   <- fuente de verdad, una por proveedor
      \_______________|________________/
                      |
          resolución por pares                      matching.py
                      |
          catalog-<perfil>.sqlite                   catalog.py <- derivado y desechable
                      |
            experimentos -> results/                evaluation.py, report.py
```

| Módulo | Responsabilidad |
|---|---|
| `http_client.py` | Caché en disco, ritmo de peticiones, reintentos y `Retry-After` |
| `models.py` | Registro y atributo normalizados; rechaza valores vacíos o atributos desconocidos |
| `licensing.py` | Licencias y textos de atribución |
| `normalize.py` | Títulos, kana, marcadores de temporada y fechas |
| `providers/` | Un adaptador por fuente, sin referencias entre ellos |
| `store.py` | Una base SQLite por proveedor, con archivo y restauración |
| `guard.py` | Decide si una copia nueva es segura |
| `matching.py` | Candidatos, reglas y estados `auto` o `review` |
| `catalog.py` | Agrupación, selección de valores, conflictos y perfiles |
| `sampling.py`, `evaluation.py`, `report.py`, `reference_frame.py` | Validación |

## Decisiones

### D1. Una base de datos física por proveedor
Es la decisión central. Borrar `tvmaze.sqlite`, o construir con `--exclude tvmaze`, elimina la fuente sin
tocar las demás ni cambiar código. Una prueba automática recorre todas las tablas del catálogo reducido y
comprueba que no queda ni un valor, enlace o licencia de TVmaze. Con datos reales solo permanecen los ID de
TVmaze que publica la propia Wikidata bajo CC0.

### D2. El catálogo integrado es derivado
Se reconstruye en segundos a partir de las bases de origen, así que no hay que «deshacer» fusiones: se
corrigen las reglas y se vuelve a generar.

### D3. Identificadores propios anclados en Wikidata
El ID de una entidad se deriva de su miembro prioritario: Wikidata, luego MADB y por último TVmaze. Excluir
TVmaze no cambia el ID de ninguna entidad que tenga otra fuente.
Límite: el ID cambia si una entidad que solo estaba en TVmaze aparece después en Wikidata. Un producto
necesitaría una tabla de redirecciones.

### D4. Coincidencias por pares
Los enlaces se calculan entre dos proveedores. Un enlace MADB–Wikidata nunca depende de TVmaze.

### D5. Precisión antes que volumen
Una fusión errónea contamina el catálogo y cuesta detectarla; una pendiente solo es trabajo. Por eso solo se
fusiona con pruebas completas. Las reglas están en [DATA_MODEL.md](DATA_MODEL.md#resolución-de-entidades).

### D6. Nada se corrige ni se promedia
Si dos fuentes discrepan, se guardan ambos valores, se elige uno para mostrar según una prioridad explícita y
se registra el conflicto.

### D7. SQLite y pocas dependencias
Unos 25.000 registros caben de sobra en SQLite. Solo se añaden `httpx` (HTTP), `rapidfuzz` (búsqueda de
candidatos para la revisión manual) y `pytest`.

### D8. Datos fuera del repositorio
El repositorio es público y está en una carpeta de OneDrive. Los datos descargados se guardan en
`%LOCALAPPDATA%\anime-data-poc` (configurable con `ANIME_POC_DATA_DIR`). En Git solo hay identificadores,
etiquetas propias y estadísticas.

### D9. Wikidata por lotes que se dividen
La primera versión hacía una consulta por propiedad sobre todo el conjunto y el servicio la dejaba bloqueada.
Ahora obtiene la lista de elementos y pide lotes de 400; si uno falla o tarda más de 25 s, se parte por la
mitad.

### D10. Sin red dentro de una transacción
Los registros se reúnen antes de abrir la transacción. Si la descarga falla, se conservan los datos anteriores.

### D11. Tres vías para leer Wikidata
Por defecto se usa el servicio nuevo, que repara el texto dañado; si falla del todo, entra la API de entidades. El servicio antiguo queda
como opción para repetir la PoC 1. Las tres pasan por el mismo analizador y cada registro guarda su vía. Antes de cada ingesta se archiva
la base anterior. Mediciones en [RESULTS.md](poc2/RESULTS.md#wikidata-transición-completada).

### D12. Las fuentes se comprueban antes de guardar
`guard.py` compara cada copia nueva con la guardada. Los fallos que se ven, como perder fichas, son los menos peligrosos: un campo renombrado, texto
dañado o los ID movidos una posición conservan el recuento y estropean el contenido. Los pocos sospechosos se apartan; si son muchos, no se aplica nada.

### D13. Catálogo unificado experimental, con memoria
`poc2/unify.py` une MADB, Wikidata y Annict **por temporada**, y las fichas de obra completa pasan a ser series, nunca temporadas. Amplía D2 y D3:
- **Desde cero, siempre sale lo mismo.** Con el registro de ID anterior, además, ningún ID cambia.
- **Los ID antiguos llevan a algún sitio:** a la ficha que los absorbió o a una baja explicada. Resuelve el límite de D3.
- **Una corrección en origen no separa lo ya unido:** conserva la unión y pide revisión.
- Orden para dar un ID nuevo: Wikidata, MADB, Annict. Las fuentes abiertas primero, para que el ID sobreviva a las demás.
- Se escribe en un único SQLite, fuera del repositorio, con proveedor, campo y licencia en cada valor.

Mediciones en [EXTENSION.md](poc2/EXTENSION.md).

**Regla propuesta (PoC 2.1), aún sin aprobar:** `poc21/` decide a qué registro de Wikidata corresponde cada temporada de Annict. Exige dos grupos independientes de evidencia y duda en lo demás.
No alimenta el catálogo. Ver [RESULTS.md](poc2_1/RESULTS.md).

## Añadir otro proveedor

1. Crear `providers/<nombre>.py` con `name`, `license_id`, `min_interval` y `fetch()`.
2. Registrar su licencia en `licensing.py` y el adaptador en `providers/__init__.py`.
3. Traducir sus campos al vocabulario de `models.ATTRIBUTES`.
4. Añadir pruebas con un ejemplo sintético.

El emparejador lo compara automáticamente con los demás. Sin configurar nada más, sus valores tienen la
prioridad más baja.

## Fuera del alcance

No hay API, interfaz, autenticación, planificador ni despliegue. Tampoco una herramienta para resolver la
cola de revisión: un producto la necesitaría.
