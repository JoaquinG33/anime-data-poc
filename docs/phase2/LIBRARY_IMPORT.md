# Importar y exportar la lista personal

Estado al 02-01-2027. Funciona con el archivo de **MyAnimeList** (XML y XML.GZ) y con el **formato abierto** de esta
aplicación. Todo ocurre en el equipo: no se piden contraseñas ni se llama a ningún servicio.

**Límite principal:** se ha probado con archivos inventados, no con una exportación real. El formato se reconstruyó a
partir de documentación de terceros, porque MyAnimeList no publica un esquema. Falta probarlo con el archivo de una persona.

## Cuánto se reconoce

Medido con las 30.553 obras de [anime-offline-database](https://github.com/manami-project/anime-offline-database) (ODbL) que tienen
un identificador único de MyAnimeList. Se usa solo para medir. Repetible con `scripts/phase2_import.py`; detalle en
[import_coverage.json](../../results/phase2/import_coverage.json).

| Obras de MyAnimeList | Total | Vinculadas solas | Sin ninguna ficha |
|---|---|---|---|
| Series de TV desde 2020 | 2.052 | **61,5 %** | 30,1 % |
| Todas las series de TV | 8.713 | **48,3 %** | 43,8 % |
| OVA | 4.267 | 14,7 % | 80,5 % |
| Películas | 5.059 | 11,6 % | 77,7 % |
| ONA | 4.416 | 4,4 % | 93,3 % |
| Especiales | 8.066 | 1,9 % | 96,4 % |
| **Todas** | 30.553 | **18,9 %** | 75,6 % |

- El límite es el catálogo, no el emparejador: casi todo lo pendiente no tiene ficha aquí.
- **No es lo que verá una persona.** Cada obra cuenta igual, sea famosa o desconocida, e incluye producciones no japonesas. Una lista
  normal tendrá más series conocidas, pero no hay datos para decir cuánto.
- Lo que no se reconoce **no se pierde**: queda en «Obras por identificar» con todos sus datos.

**¿Se equivoca al vincular?** El emparejador no mira el año de estreno, así que el año sirve de contraste. De 5.390 vínculos con año en
las dos partes, 5.288 coinciden, 80 difieren en un año y 22 (0,4 %) en más. Se miraron 9 de esos casos, todos de la mitad de desarrollo: eran la
misma obra con una fecha discutible en Wikidata. Los demás están sin mirar. Este contraste no detecta una confusión entre dos obras del mismo año.
Otras 4 obras se vinculan si llegan solas, pero chocan con otra si van en la misma lista: ahí alguna sobra.

## Plataformas

| Plataforma | ¿Ofrece archivo? | Estado aquí |
|---|---|---|
| **MyAnimeList** | Sí. XML comprimido, con la sesión iniciada, en `myanimelist.net/panel.php?go=export` | **Compatible** |
| **Anime-Planet** | Sí, [JSON oficial](https://www.anime-planet.com/forum/threads/new-feature-export-list-v1.329903/) | No. Según un conversor de terceros, no incluye identificadores de otros sitios: casi todo quedaría pendiente. Hay [conversores](https://github.com/ballgoesvroomvroom/AP_MALPorter) al formato de MyAnimeList |
| **AniList** | No se pudo confirmar una exportación oficial | Por conversión. Hay [herramientas](https://github.com/nathanwentworth/anilist-to-mal) que generan el XML de MyAnimeList |
| **Kitsu** | No se pudo confirmar | Por conversión, por ejemplo con [animeManga-autoBackup](https://github.com/bokusu/animeManga-autoBackup) |
| **Annict** | Por su API, con la clave de cada persona | No. Exigiría pedir una credencial |

Las herramientas de terceros no se han probado ni revisado. Enlazarlas aquí no es recomendarlas: piden acceso a la lista.

### Condiciones

- **MyAnimeList.** Sus [condiciones](https://myanimelist.net/membership/terms_of_use) dan una licencia personal y no comercial y prohíben extraer
  datos del sitio. El [acuerdo de la API](https://myanimelist.net/static/apiagreement.html) prohíbe ingresos comerciales sin permiso. Aquí no se usa ni lo uno ni lo otro: se lee
  un archivo que la persona descargó de su cuenta. No hay una cláusula expresa sobre ese uso. **Antes de un producto comercial, consultarlo con
  una persona jurista.**
- **AniList.** Sus [condiciones](https://docs.anilist.co/guide/terms-of-use) prohíben usar la API como copia de seguridad o almacenamiento. Por eso no se hizo
  una conexión directa.
- **Annict.** Ver [fuentes de la PoC 2](../poc2/SOURCES.md).
- Importar una lista **no autoriza** a añadir datos de otro sitio al catálogo. Los títulos y recuentos del archivo se quedan en la base personal y nunca
  llegan al catálogo.

## Cómo se decide la ficha

Hacen falta **dos señales independientes y ninguna contradicción**. Si no, decide la persona.

| Señales | Ejemplo | Resultado |
|---|---|---|
| Identificador y título | El identificador de Wikidata y el mismo nombre | Se vincula |
| Identificador y número de episodios | Otro nombre, mismos episodios | Se vincula |
| Título idéntico y número de episodios, con más de uno | Ficha sin identificador | Se vincula |
| Solo identificador o solo título | – | Pendiente |
| Otro formato, otra temporada, otros episodios, segunda mitad | 24 episodios frente a 26 | Pendiente |
| El título dice «temporada 3» y la ficha es la serie entera | – | Pendiente |
| La ficha ya tiene otro identificador del mismo sitio | Una nueva versión con igual título y episodios | Pendiente |
| La ficha tiene varios identificadores del mismo sitio | Agrupa una serie y su versión web | Solo se vincula si coinciden identificador, título y episodios |
| Dos obras del archivo para una ficha | Dos mitades de una temporada | Pendientes las dos |

- El identificador solo no basta: en Wikidata puede apuntar a otra obra o a una ficha que agrupa varias temporadas.
- Si el identificador está en la serie completa, se entiende la primera temporada solo cuando coincide el número de episodios.
- El número de temporada se lee con el motor de la PoC 2.1 (`names.parse`), sin modificarlo.
- Los identificadores salen de Wikidata (propiedades P4086 y P8729, CC0): 6.922 de MyAnimeList y 6.863 de AniList. No se usa ninguna tabla de equivalencias ajena.
- Las reglas se fijaron **antes** de medir. Después se endurecieron tres, por la [revisión independiente](PHASE_2_VALIDATION.md#segunda-revisión) y no para mejorar la cifra: 55 de
  5.835 vínculos pasaron a pendientes y no apareció ninguno nuevo.

## Recorrido

1. **Mi lista → Importar.** Se elige el archivo.
2. **Vista previa**, sin guardar nada: nuevas, con novedades, cambiadas aquí, por identificar, sin novedades y descartadas.
3. **Importar.** Antes se guarda una copia de la lista. Todo se escribe en una sola operación: o entra entero o no entra nada.
4. **Obras por identificar.** Para cada una se propone la ficha más parecida o se busca a mano. También se puede descartar y recuperar.

| Situación | Qué ocurre |
|---|---|
| Mismo archivo otra vez | No cambia nada. Si editaste o quitaste algo aquí, lo enseña y por defecto conserva lo tuyo |
| La lista cambia entre la vista previa y la confirmación | No se importa hasta mirar la vista previa otra vez |
| Archivo más reciente | Se actualiza lo que no se tocó aquí |
| La persona cambió algo aquí | Se conserva lo suyo, salvo que elija «Usar los datos del archivo» |
| La persona quitó la obra de su lista | No vuelve sola |
| Ya se eligió la ficha una vez | Se recuerda en las siguientes importaciones |
| El archivo dice más episodios vistos de los que tiene la ficha | Solo esa obra queda pendiente; las demás se importan |

**Qué se guarda:** estado, episodios vistos, nota (décimas), fechas de inicio y fin con la precisión conocida y veces revista. Lo demás, como etiquetas o
comentarios, se conserva con el registro original y se incluye al exportar si la obra sigue pendiente, aunque no se muestra. El nombre de la cuenta no se guarda.

**Ajustes que se avisan en la vista previa:** «Por ver» con episodios vistos pasa a «En pausa»; «Completado» cuenta todos los episodios; las fechas
invertidas no se copian. El valor original se conserva.

## Archivos dañados o malintencionados

| Riesgo | Defensa |
|---|---|
| Entidades XML, lectura de archivos o de red | Se rechaza cualquier tipo de documento o entidad antes de interpretarlo |
| Archivo que se expande sin límite | 8 MB subidos y 32 MB descomprimidos, comprobados mientras se descomprime |
| Demasiadas obras, niveles o texto | 50.000 obras, 8 niveles, 300 caracteres por título y 20.000 por cualquier otro valor |
| Archivo pequeño que ocupa mucha memoria | Los elementos se cuentan antes de interpretarlo |
| Fechas que no existen | Se avisa y se importa la obra sin esa fecha |
| JSON manipulado | Se comprueba campo por campo |
| Archivo cortado o de otro tipo | Mensaje que dice qué pasa y qué hacer; no se guarda nada |
| Envío desde otra web | Mismo control de origen y token que el resto de formularios |

Una prueba altera 3.000 archivos al azar: cada uno se lee o se rechaza con explicación, sin ningún otro error. Otra encadena acciones al azar (añadir, marcar,
deshacer, quitar, importar) y comprueba tras cada una que la lista dice lo esperado.

## Formato abierto de exportación

**Mi lista → Exportar**, o `python -m anime_project export mi-lista.json`. JSON en UTF-8, versión 1.

```json
{
 "format": "anime-project-list",
 "version": 1,
 "exported_at": "2027-01-02T10:00:00+00:00",
 "entries": [
  {
   "wikidata": "Q130377145",
   "title": "Frieren: Tras finalizar el viaje · Temporada 1",
   "kind": "season",
   "series": "Q115792176",
   "ordinal": 1,
   "state": "watching",
   "seen": 7,
   "score": 8.5,
   "started": "2024-01",
   "finished": null,
   "rewatches": 0,
   "updated_at": "2027-01-02T09:58:12.000000+00:00",
   "other_ids": {"myanimelist": ["52991"]}
  }
 ],
 "unresolved": []
}
```

| Campo | Valor |
|---|---|
| `wikidata` | Identificador de la ficha. Es la identidad |
| `title` | Solo para leerlo. No se usa para identificar |
| `kind` | `tv`, `season`, `movie`, `ova`, `ona`, `special` o `short` |
| `series`, `ordinal` | Serie y número, si es una temporada |
| `state` | `watching`, `planned`, `paused`, `completed` o `dropped` |
| `seen`, `rewatches` | Enteros desde 0 |
| `score` | De 0,1 a 10, o `null` |
| `started`, `finished` | Año, año-mes o año-mes-día, o `null` |
| `other_ids` | Identificadores de otros sitios según Wikidata. Informativo |
| `unresolved` | Obras importadas que siguen pendientes o descartadas, con su registro original |

Exportar e importar en otra instalación devuelve la misma lista y las mismas obras pendientes. Una prueba lo comprueba campo por campo.

## Añadir otro formato

Una clase con `source`, `label`, `detect` y `read` en [`formats.py`](../../src/anime_project/transfer/formats.py), añadida a `FORMATS`. Un lector solo dice lo que dice
el archivo: no mira el catálogo ni supone. Lo que no sabe expresar va a `raw`.

| Módulo | Responsabilidad |
|---|---|
| `formats.py` | Leer y validar |
| `matching.py` | Encontrar la ficha |
| `importing.py` | Vista previa, confirmación y pendientes |
| `exporting.py` | Formato abierto |

## Rendimiento

Sobre el catálogo real: preparar la vista previa de 5.000 obras tarda 0,6 s y confirmarla otros 0,6 s. La página de vista previa
responde en 0,45 s y la de obras por identificar en 0,2 s.

## Pendiente

1. **Probar con exportaciones reales** de varias personas. Es lo más importante.
2. Confirmar si los códigos numéricos de estado y las fechas parciales aparecen de verdad: se aceptan por precaución, sin haber visto un ejemplo oficial.
3. Decidir sobre Anime-Planet cuando mejore la cobertura por título.
4. Consulta jurídica antes de cualquier uso comercial.

Fuentes del formato: [myanimelist-export](https://hackage.haskell.org/package/myanimelist-export-0.3.0.0/docs/src/MyAnimeList.Export.html) y
[un generador de terceros](https://gist.github.com/yutsuku/8f8751e63746b891fd55).
