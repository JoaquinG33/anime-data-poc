# Licencias, restricciones e incertidumbres

> Análisis técnico, no asesoramiento jurídico. Consultado el 30-12-2026. Las licencias pueden cambiar:
> hay que volver a comprobarlas antes de cualquier uso comercial.

Annict y las vías para imágenes se analizan en la PoC 2: [fuentes](poc2/SOURCES.md) e [imágenes](poc2/IMAGES.md).

Cada afirmación lleva una marca:

- **[V] Verificado**: consta en una fuente oficial enlazada.
- **[I] Interpretación**: conclusión nuestra a partir de textos verificados.
- **[?] Incertidumbre**: no está resuelto; requiere respuesta del proveedor o de un abogado.

## Resumen

| | MADB | TVmaze (API gratuita) | Wikidata |
|---|---|---|---|
| Licencia de los datos | Términos propios, compatibles con CC BY 4.0 [V] | CC BY-SA 4.0 [V] | CC0 1.0 [V] |
| Uso comercial | Permitido expresamente [V] | Permitido [V] | Permitido [V] |
| Atribución | Obligatoria, con texto indicado [V] | Obligatoria, por ejemplo con enlace [V] | No obligatoria [V] |
| Compartir igual | No [V] | **Sí** [V] | No [V] |
| Indicar modificaciones | Sí [V] | Sí, por CC BY-SA 4.0 [V] | No |
| Alternativa de pago | No encontrada | Sí, ver más abajo [V] | Wikimedia Enterprise, por volumen o SLA [V] |

## MADB

- [V] Los [términos del sitio](https://mediaarts-db.artmuseums.go.jp/terms) permiten copiar, difundir y
  adaptar el contenido, **también con fines comerciales**. Declaran compatibilidad con CC BY 4.0.
- [V] Exigen citar la fuente, avisar si los datos se han editado y no presentarlos como si los hubiera
  elaborado MADB. Se rigen por el derecho japonés.
- [V] Excluyen símbolos, logotipos y diseños de personajes. Advierten de que parte del contenido puede
  tener derechos de terceros, **no siempre señalados**, y que verificarlo es responsabilidad del usuario.
- [V] El [README del dataset](https://github.com/mediaarts-db/dataset) dice que admite «libre
  reutilización», sin nombrar una licencia. El repositorio de GitHub no declara ninguna.
- [I] Los términos del sitio cubren también el dataset, porque este publica los metadatos del sitio.
- [?] **Conviene una confirmación escrita** de que los términos se aplican a los ficheros de GitHub.
- [?] Muchos registros citan fuentes de terceros en `ma:source` o `ma:dataPublisher` (asociaciones,
  publicaciones, ATAC, CCC). No sabemos si esas entidades conservan derechos sobre sus datos.

Atribución que usa la PoC (el texto obligatorio para datos modificados):

> 独立行政法人国立美術館国立アートリサーチセンター「メディア芸術データベース」（https://mediaarts-db.artmuseums.go.jp/）を加工して作成

## TVmaze

- [V] La [API](https://www.tvmaze.com/api) se ofrece bajo CC BY-SA 4.0 «para cualquier propósito», con
  atribución y respetando *ShareAlike*. Un enlace a TVmaze satisface la atribución.
- [V] Un administrador [confirmó en el foro](https://www.tvmaze.com/threads/6552/using-posters-and-data-from-tvmaze-api-on-a-commercial-website)
  el uso comercial con atribución.
- [V] [Planes de pago](https://www.tvmaze.com/api/plans):

| Plan | Precio | Licencia | Límite |
|---|---|---|---|
| Free | 0 | CC BY-SA | 20 llamadas / 10 s por IP |
| Startup | 250 USD/mes, facturación anual | CC BY | 40 / 10 s |
| Small Business | 500 USD/mes, mensual o anual | Licencia TVmaze, sin atribución | 80 / 10 s |
| Enterprise | A consultar | A medida | Sin límite |

### El riesgo de *ShareAlike*

- [I] Una base que incorpore una parte sustancial de TVmaze puede considerarse material adaptado y tener
  que distribuirse bajo CC BY-SA. Eso permitiría a un competidor copiarla.
- [I] No obliga a publicar el código ni impide cobrar por el servicio.
- [?] No está claro dónde acaba una «colección» de bases independientes y dónde empieza una «adaptación».
  Depende de la jurisdicción y, en la UE, del derecho *sui generis* sobre bases de datos.
- [?] No sabemos si usar TVmaze solo para **decidir** una coincidencia, sin copiar sus valores, arrastra la
  licencia. Por prudencia, el perfil `no_tvmaze` tampoco usa esas coincidencias.

La arquitectura no resuelve esta duda, pero permite cumplir cualquiera de las respuestas: ver
[ARCHITECTURE.md](ARCHITECTURE.md).

### Sinopsis

- [V] Las escriben voluntarios sujetos a la [política de copyright](https://www.tvmaze.com/site/copyright),
  que admite también textos promocionales.
- [V] TVmaze [no reclama copyright](https://www.tvmaze.com/site/tos) sobre lo que aportan los usuarios.
- [V] Según un [colaborador del foro](https://www.tvmaze.com/threads/6950/planned-text-only-import-third-party-exceptions-and-deletion-tracking),
  la web permite marcar una descripción como procedente de una fuente oficial, pero **la API no lo expone**.
- [?] Por tanto, no podemos distinguir de forma automática un texto propio de uno copiado. Es el atributo con
  más riesgo del catálogo.

## Wikidata

- [V] Los datos estructurados son [CC0](https://www.wikidata.org/wiki/Wikidata:Licensing).
- [V] El texto de otras páginas de Wikidata, y Wikipedia, son CC BY-SA. La PoC no los incorpora al catálogo.
- [V] El uso intensivo está sujeto a [límites](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits) y se
  recomienda Wikimedia Enterprise para grandes consumidores comerciales.
- [?] Wikidata acepta aportaciones de cualquiera. Si alguien importó datos protegidos, CC0 no lo sanea. El
  riesgo es bajo para hechos aislados y mayor para copias masivas.
- [I] Los identificadores de MyAnimeList, AniList, AniDB o ANN que contiene Wikidata son CC0, pero **no dan
  ningún derecho a usar los datos de esos servicios**.

## Hechos, textos e imágenes

| Contenido | Situación |
|---|---|
| Títulos, fechas, número de episodios | Hechos; en general no protegibles de forma aislada [I]. Una extracción masiva sí puede afectar a derechos sobre la base de datos [?] |
| Sinopsis | Texto protegido; siempre con licencia y atribución |
| Pósteres, fotogramas, logotipos | Derechos de estudios y productoras. **Ninguna de las tres fuentes concede una licencia clara** [I] |
| Nombres de obras y personajes | Pueden ser marcas; afecta a la promoción del producto [?] |

Sobre imágenes, TVmaze recomienda enlazar a sus URL porque quien las aloja asume la responsabilidad [V].
La PoC **no descarga ni guarda imágenes**. Un producto comercial necesitaría acuerdos con los titulares o un
proveedor con licencia.

## Obligaciones mínimas si se usan las tres fuentes

1. Guardar proveedor, licencia y fecha de cada dato (hecho en la PoC).
2. Mostrar la atribución de MADB y de TVmaze, con enlace a la ficha de TVmaze.
3. Indicar que los datos se han modificado.
4. Ofrecer la base derivada bajo CC BY-SA, o contratar un plan de TVmaze, según el criterio del abogado.
5. Tener un procedimiento de retirada de contenidos.

## Preguntas para el asesor jurídico y los proveedores

1. ¿Es material adaptado un catálogo que combina las tres fuentes con procedencia por campo?
2. ¿Puede una API propia servir los campos de TVmaze bajo CC BY-SA y el resto con otras condiciones?
3. ¿Cubren los términos de MADB los ficheros de GitHub, incluidos los datos con fuente de terceros?
4. ¿Qué garantías da TVmaze, en los planes de pago, sobre el origen de sus sinopsis?
5. Si se cancela un plan de pago, ¿qué ocurre con los datos ya obtenidos?
