# Análisis técnico de las fuentes

Consultado y medido el 30-12-2026. **[V]** = documentación oficial o medición directa; **[E]** = estimación;
**[?]** = sin confirmar. Las licencias están en [LICENSING.md](LICENSING.md).

## Resumen

| | MADB | TVmaze | Wikidata |
|---|---|---|---|
| Responsable | National Center for Art Research, Japón | Empresa, con datos de voluntarios | Fundación Wikimedia y comunidad |
| Acceso usado | Releases de GitHub (JSON-LD) | API REST | SPARQL (WDQS) |
| Autenticación | No | No (API pública) | No |
| Límite | No publicado [?] | ≥ 20 llamadas / 10 s por IP | 60 s por consulta, 60 s de cómputo por minuto, 5 en paralelo |
| Producciones obtenidas | 8.807 | 4.372 | 7.861, más 1.504 temporadas |
| Actualización | Release mensual | Continua; caché de 1 h, índice 24 h | Continua |
| Mejor uso | TV y cine japoneses hasta 2017–2019 | Series: fechas, estado, sinopsis | Eje del catálogo e identificadores |

## MADB

**Acceso [V].** [Releases mensuales](https://github.com/mediaarts-db/dataset/releases) en JSON-LD y Turtle, y
un endpoint SPARQL en `https://mediaarts-db.artmuseums.go.jp/sparql`. La PoC usa la release 1.2.23
(18-12-2026): son ficheros versionados y reproducibles.

**Actualidad [V].** Es su mayor problema. Las releases son mensuales, pero los conjuntos de obras no avanzan:

| Conjunto | Registros | Fecha más reciente |
|---|---|---|
| 207 Series de TV | 6.176 | 27-12-2019 |
| 208 Especiales de TV | 55 | 29-12-2019 |
| 210 Películas | 2.576 | 19-11-2017 |
| 209 Paquetes de vídeo | 60.567 | 13-09-2017 |
| 201 Programas de TV | 200.506 | 30-06-2026 |

- De 2018 y 2019 solo hay 90 y 72 fechas de series, frente a 879 en 2016: el declive empieza en 2017.
- Ningún registro de 207 a 210 se ha modificado desde noviembre de 2024. El endpoint en vivo da el mismo resultado.
- En las cinco últimas releases solo cambia el tamaño del conjunto 201.

**Emisiones desde 2020 [V].** Hay 60.811 y ninguna enlaza con una serie ni indica el estudio. El campo de título
contiene a menudo el del episodio, avances o textos de la guía. Entre abril y diciembre de 2020 casi no hay
datos. La PoC las agrupa por título (mínimo tres días distintos) y las usa solo como evidencia.

**Otras limitaciones [V]**
- El conjunto 209 describe **volúmenes de DVD y VHS**, no obras, y no distingue OVA de series. Se excluye.
- No hay campo de país: aparecen películas de Disney y programas infantiles extranjeros.
- El README describe un conjunto de «obras» (an211) que no está en las releases revisadas. Se conservan sus ID
  en `isPartOf`, pero no sus nombres.
- No tiene sinopsis, géneros temáticos ni enlaces a otras bases.
- Los créditos son texto libre: `[アニメーション制作]マッドハウス ／ [製作]...`.

**A favor.** Título original y lectura en kana, fechas exactas y créditos basados en publicaciones del sector.

## TVmaze

**Acceso [V].** [API REST](https://www.tvmaze.com/api). El índice completo ocupa 388 páginas; los alias y las
temporadas exigen una llamada por serie.

**Coste medido [V].** Índice: 389 peticiones y 218 s. Detalle de las 4.372 series: unos **40 minutos** al ritmo
permitido [E]. Después basta con `/updates/shows`: en la última semana cambiaron 1.537 series de todo tipo, y en
nuestra muestra del 10 % del índice, 10 de 536 series de anime (alrededor del 2 %) [E].

**Cobertura [V].** Solo programas de televisión y web. No incluye películas. No tiene un tipo «anime»: se usa el
género *Anime* o animación en japonés, por lo que también entran algunas producciones chinas.

**Granularidad [V].** Una ficha reúne todas las temporadas: *Attack on Titan* va de 2013 a 2023.

**No ofrece** estudios, relaciones entre obras ni un campo de título original; el japonés aparece como alias.

**Riesgo de proveedor.** Es una empresa pequeña, con «mejor esfuerzo» en el plan gratuito. Sus límites pueden
endurecerse temporalmente, según su documentación.

## Wikidata

**Acceso [V].** [SPARQL](https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual), API y volcados. El
User-Agent debe [incluir un contacto](https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy);
usamos la URL pública del repositorio. Los límites de las API de Wikimedia se están desplegando durante 2026: 200
peticiones por minuto con User-Agent válido y 10 sin identificar.

**Coste medido [V].** 9.401 elementos en unas 50 consultas y entre 2 y 4 minutos. Hubo lotes que se quedaron
bloqueados; dividirlos lo resolvió.

**Modelado [V].** Es la fuente más completa, pero también la menos uniforme:
- El anime se reparte en al menos 15 clases, además de clases genéricas de animación con país Japón.
- 218 elementos mezclan el anime con su manga o su franquicia.
- Conviven series completas (4.767 de TV) y temporadas con entidad propia (1.504).
- Hay identificadores equivocados. Por ejemplo, *Yatterman* de 1977 apunta en TVmaze a la serie de 2008.

**Actividad [V].** 6.245 elementos de anime se modificaron en el último mes y 4.490 en la última semana. Es
señal de mantenimiento, pero también de que los datos pueden cambiar sin aviso.

**Cambio obligado [V].** Wikimedia [sustituye el motor de WDQS](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/WDQS_backend_update).
La dirección que usa la PoC funcionará **hasta el 30-06-2027** y puede ir más lenta desde febrero. La nueva es
`query-next.wikidata.org`. El servicio de etiquetas no cambia, pero es más estricta con las fechas. No la hemos probado.

## Costes operativos y dependencias comerciales

| Concepto | Coste | Estado |
|---|---|---|
| Datos de MADB y Wikidata | 0 | [V] |
| TVmaze gratuito | 0, con CC BY-SA | [V] |
| TVmaze sin *ShareAlike* | 3.000 USD/año (Startup, CC BY) | [V] |
| TVmaze sin atribución | 6.000 USD/año (Small Business) | [V] |
| Wikimedia Enterprise | Gratis hasta cierto volumen; tarifa a consultar | [V] / [?] |
| Imágenes con licencia | Desconocido | [?] |
| Asesoría jurídica | Desconocido | [?] |
| Revisión manual de coincidencias | Ver [DECISION.md](DECISION.md) | [E] |
| Infraestructura | Muy baja: menos de 100 MB de datos normalizados y procesos de minutos | [E] |

Los precios de TVmaze son los publicados, sin impuestos. No se ha contratado ni pagado nada.
