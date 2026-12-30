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
| `store.py` | Una base SQLite por proveedor |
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
