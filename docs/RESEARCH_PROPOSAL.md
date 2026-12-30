# Propuesta de investigación: segunda etapa

30-12-2026. **Sustituida por la [PoC 2](poc2/DECISION.md)**, que ejecutó parte de estas líneas. Se conserva como antecedente. Parte de los
resultados de [VALIDATION.md](VALIDATION.md).
No incluye la aplicación final ni servicios de pago. No es asesoramiento jurídico.

**[V]** = leído en la página oficial o medido por nosotros; **[E]** = estimación; **[?]** = sin confirmar.

## Resumen

- **Pregunta de la etapa:** ¿se puede tener un catálogo de anime reciente, completo y con contenidos que se puedan usar
  legalmente, sin depender solo de Wikidata ni de miles de revisiones manuales?
- **Primera apuesta: Annict**, una base japonesa. Desde el 25-11-2026 sus condiciones permiten el uso comercial de la
  API sin permiso previo [V], con límites que hay que contrastar con el producto.
- **Imágenes: ninguna base de datos consultada resuelve los derechos**, ni siquiera pagando. Hay que pedirlos a sus
  titulares o diseñar un producto que no dependa de pósteres.
- **Sinopsis:** la vía más prometedora es escribir textos propios a partir de hechos.
- **Coincidencias ambiguas:** con los datos actuales se puede automatizar poco. Hace falta una fuente más y distinguir
  mejor entre temporada y serie.

## Punto de partida

| Limitación | Medida actual |
|---|---|
| Producciones desde 2020 | Dependen de Wikidata: MADB no aporta ninguna. Cubre el 87,7 % de la lista de referencia |
| Dónde falla lo reciente | TV 93 %; películas 78 %; ONA 75 %; OVA 14 de 24 |
| Título japonés, fecha exacta y tipo, desde 2020 | 84,8 % (sin TVmaze) |
| Imágenes | Ninguna fuente con licencia clara |
| Sinopsis | Solo TVmaze, en inglés y con origen incierto |
| Enlaces ambiguos | 2.444 en cola, más 137 fusiones con alcance dudoso |

La lista de referencia sale de Wikipedia en inglés, así que probablemente **sobrestima** la cobertura de Wikidata.

## Línea 1. Producciones recientes

**Hipótesis.** Annict cubre lo emitido en Japón desde 2020 mejor que Wikidata y separa las temporadas.

**Qué permite Annict** ([condiciones de la API](https://annict.com/terms/api)) [V]

| Permitido | Prohibido o con permiso previo |
|---|---|
| Uso comercial, gratuito y sin permiso individual | Ofrecer los datos de forma que un tercero pueda extraerlos, **también mediante una API propia** |
| Guardar los datos de obras sin límite de tiempo ni cantidad | Uso comercial en IA o aprendizaje automático, sin permiso |
| 600 peticiones por minuto; hace falta un token (corregido: antes decía que se podía consultar sin cuenta) | Redistribuir o modificar sus imágenes, sobre las que no concede licencia |

**Experimentos**
1. **Lista de contraste independiente de Wikipedia.** Ampliar a 300 títulos la muestra de emisiones japonesas de MADB
   posteriores a 2020. Con 60, el margen era de 85 a 98 %. Para películas y ONA hay que buscar otra lista [?].
2. **Adaptador de Annict**, siguiendo el diseño actual y excluible igual que TVmaze. Medir cobertura, campos y
   actualidad. En el repositorio solo se publicarían estadísticas.
3. **Enlace con Wikidata.** El 76 % de sus producciones desde 2020 tiene ID de MyAnimeList [V]. Comprobar si Annict
   también lo ofrece [?], porque evitaría muchas comparaciones por título.
4. **Ampliar las clases de Wikidata** a las películas mal clasificadas: 13 de los 109 títulos recientes que faltan.

**Se considera resuelto si**, frente a la lista independiente, la cobertura es ≥ 95 % en TV y ≥ 90 % en el resto, y el 95 % de
las obras tiene título japonés, fecha exacta y tipo.

**Riesgo principal.** Si el producto va a ofrecer una API pública o vender datos, Annict no sirve sin un acuerdo.

## Línea 2. Imágenes y sinopsis

### Imágenes

Pagar a un agregador da acceso a los ficheros, **no necesariamente el derecho a usarlos**. TMDB y TheTVDB declaran que no
son dueños de las imágenes [V], y Annict, que no puede autorizar su uso [V].

| Vía | Derechos | Qué probar |
|---|---|---|
| A. Diseño sin pósteres: color, tipografía, datos | Sin dependencia de terceros | Punto de partida: ¿es aceptable para el producto? |
| B. Permiso de estudios y distribuidoras | Los más sólidos | Preparar 10 solicitudes y medir respuestas, plazos y precio |
| C. Tráiler oficial incrustado de YouTube | Según sus [normas](https://developers.google.com/youtube/terms/developer-policies): sin cobrar por verlo y citando YouTube | Qué parte del catálogo tiene tráiler oficial; revisar las normas completas |
| D. Agregador con contrato (TMDB, TheTVDB) | Dudosos: hay que preguntar qué garantizan | Pedir las condiciones por escrito, sin contratar |

**Recomendación:** A como base, con B y C como mejoras.

### Sinopsis

| Vía | Ventaja | Problema |
|---|---|---|
| A. Texto propio a partir de hechos | Sin licencias ajenas, en español | Coste de redacción y revisión |
| B. Wikipedia | [Uso comercial permitido](https://en.wikipedia.org/wiki/Wikipedia:Reusing_Wikipedia_content) | CC BY-SA: atribución y compartir igual; suele destripar el argumento |
| C. Textos oficiales con permiso | Calidad | Depende de cada titular |
| D. TVmaze de pago | Inmediato | No sabemos si los textos son originales |

**Piloto de la vía A:** 50 obras de distintas épocas y popularidad. Se redactan solo con hechos documentados y nunca
reescribiendo otra sinopsis. Se mide el tiempo por texto, los errores de hecho y la opinión de un lector.
**Se considera viable si** no más de 1 de 50 tiene un error de hecho tras la revisión y el tiempo por texto es asumible.
Riesgo: en obras poco conocidas puede no haber hechos suficientes sobre el argumento; entonces se deja vacía.

## Línea 3. Fuentes alternativas

Condiciones consultadas el 30-12-2026.

| Fuente | Uso comercial | Valoración |
|---|---|---|
| **[Annict](https://annict.com/terms/api)** | Sí, con límites [V] | **Probar** |
| **[アニメ大全](https://animedb.jp/terms)** (asociación japonesa de animación) | Solo con consentimiento [V] | **Preguntar.** Declaraba [14.710 títulos](https://current.ndl.go.jp/e2563) en 2022, desde 1917 |
| [しょぼいカレンダー](https://docs.cal.syoboi.jp/rule/bot/) (programación de TV) | No lo indica; admite bots a una petición por segundo [V] | **Preguntar.** Útil para fechas y emisiones |
| [Anime News Network](https://www.animenewsnetwork.com/encyclopedia/api.php) | No lo indica; exige citar y enlazar [V] | **Preguntar** |
| [TMDB](https://www.themoviedb.org/api-terms-of-use) | Solo con contrato; caché de 6 meses como máximo [V] | Reserva. Precio no publicado |
| [TheTVDB](https://thetvdb.com/api-information) | Con licencia comercial; precio a consultar [V] | Reserva |
| [EIDR](https://www.eidr.org/pricing) (identificadores) | Desde 6.000 USD al año [V] | Descartar por coste |
| [AniList](https://anilist.gitbook.io/anilist-apiv2-docs/docs/guide/terms-of-use) | Gratis por debajo de 150 USD al mes; prohíbe la recogida masiva [V] | Descartar como base |
| [MyAnimeList](https://myanimelist.net/static/apiagreement.html) | Ingresos solo con autorización escrita [V] | Descartar como base |
| [anime-offline-database](https://github.com/manami-project/anime-offline-database) | Licencia ODbL (compartir igual); archivada en julio de 2026 [V] | Descartar |
| [Bangumi Archive](https://github.com/bangumi/Archive) | Sin licencia visible [V] | Descartar mientras no la haya |
| AniDB, Kitsu | No pudimos leer sus condiciones [?] | Sin valorar |

Una fuente solo se incorpora si su licencia está clara por escrito, aporta algo medible y se puede excluir sin cambiar
código.

## Línea 4. Coincidencias ambiguas

**Qué hay en la cola [V].** De 2.444 enlaces, 1.633 (67 %) tienen un solo motivo de duda y 1.236 (51 %) ya coinciden en la
fecha de estreno. Pero solo 430 (18 %) tienen número de episodios en ambas fuentes, y apenas 76 coinciden en estreno y
episodios. **Una regla basada en episodios resolvería muy poco**: falta información, no solo mejores reglas.

**Experimentos, del más barato al más caro**
1. **Separar temporada y serie.** Cuando el alcance no esté claro, registrar «forma parte de» en lugar de elegir entre
   fusionar o no. Aplicarlo también a los 137 enlaces dudosos.
2. **Calendario como prueba.** Comprobar si episodios y fechas son coherentes con una emisión semanal, aunque solo una
   fuente dé los episodios.
3. **Tercera fuente como testigo.** Ver cuántos casos desempata Annict. Puede ayudar poco en MADB–Wikidata, con 1.601
   enlaces, todos anteriores a 2020 [?].
4. **Modelo estadístico calibrado**, entrenado con las etiquetas propias, que se abstenga si no está seguro.
5. **Modelo de lenguaje como ayudante**, solo para ordenar y explicar los casos restantes. No fusionaría por sí solo: en
   [un estudio con productos comerciales](https://arxiv.org/pdf/2305.03423), sin ajustes, su precisión rondó el 71 %.
   Tendría que ser un modelo local, porque no se contratan servicios. **No se le darían datos de Annict** sin permiso.

**Cómo se mide**
- Etiquetas nuevas de una persona. Las actuales las hizo un agente y ya sirvieron para ajustar reglas.
- Una parte para ajustar y otra, que no se mira hasta el final, para medir.
- Una regla solo puede fusionar sola si el **límite inferior** de su IC al 95 % llega al 98 %: por ejemplo, 189 aciertos de 189, o
  990 de 1.000.

**Se considera resuelto si** la cola se reduce al menos a la mitad cumpliendo ese límite.

## Orden de trabajo

| Fase | Contenido | Para seguir hace falta |
|---|---|---|
| 0. Preparación | Cartas a Annict, MADB, アニメ大全, しょぼいカレンダー y ANN; consulta jurídica; revisión humana de 100 etiquetas; probar el nuevo SPARQL de Wikidata | Que las etiquetas humanas confirmen en lo esencial las del agente |
| 1. Recientes | Lista independiente y adaptador de Annict | Mejora medible de cobertura y condiciones compatibles con el producto |
| 2. Ambigüedad | Experimentos 1 a 3; los 4 y 5 solo si no bastan | Límite inferior ≥ 98 % en la muestra reservada |
| 3. Contenidos | Piloto de 50 sinopsis; 10 solicitudes de imágenes; recuento de tráileres | Una vía legal para textos y una decisión sobre imágenes |
| 4. Decisión | Informe final: seguir, cambiar o parar | – |

Las fases 1 y 3 pueden avanzar a la vez. El cambio de SPARQL tiene fecha límite: el servicio actual se cierra el **30-06-2027** [V].

**Trabajo humano [E].** Revisar 100 etiquetas: de 2 a 3,5 horas. Etiquetar cada regla nueva: al menos 189 pares, de 3 a
6,5 horas. Los plazos de respuesta de terceros no dependen de nosotros.

**Coste.** Cero en servicios. La consulta jurídica no está presupuestada y requiere una decisión aparte.

## Cuándo parar

- Wikidata y Annict juntas no llegan al 90 % de cobertura en la lista independiente.
- Annict o el asesor jurídico consideran incompatible el uso previsto, y no hay otra fuente reciente.
- El producto necesita pósteres desde el primer día y ningún titular los autoriza.

## Decisiones que necesito

1. **¿El producto ofrecerá una API o venderá datos?** Si es que sí, Annict requiere un acuerdo previo.
2. **¿La unidad del catálogo es la temporada o la serie?** Recomiendo la temporada, agrupada en series: es lo que mejor encaja
   con MADB y evita la mayoría de los errores vistos.
3. **¿Sería aceptable lanzar sin pósteres?**
4. **¿Quién revisará las etiquetas?** Conviene alguien que conozca el anime y lea japonés.
5. **¿Autorizas preparar las cartas?** Las redactaría para tu revisión; el envío lo harías tú.
