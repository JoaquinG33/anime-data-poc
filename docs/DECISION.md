# Decisión: ¿sirven MADB, TVmaze y Wikidata como base?

30-12-2026. **Primera PoC finalizada.** Las cifras proceden de [VALIDATION.md](VALIDATION.md): las de precisión y cobertura
son mediciones sobre muestras y listas concretas, no garantías. No es asesoramiento jurídico.

## Conclusión

**Sí, con condiciones: sirven como base técnica, pero no bastan por sí solas para un catálogo comercial completo.**

- **Recomendación:** construir el núcleo con **Wikidata y MADB**, que permiten uso comercial sin *ShareAlike*.
- **TVmaze, como complemento opcional.** Solo añadió 0,9 puntos de cobertura en nuestra lista, pero es la única fuente con sinopsis y
  estado de emisión. Su versión gratuita exige compartir igual (CC BY-SA).
- **Hay que resolver antes** la dependencia de Wikidata para todo lo posterior a 2019, los datos que faltan y
  las dudas legales de más abajo.

## Objetivos

| Objetivo | Las tres fuentes | Sin TVmaze | Veredicto |
|---|---|---|---|
| Precisión de fusión ≥ 98 % | 98,5 % (197/200; IC 95 %: 95,7–99,5 %) | 71 de 71 (IC 95 %: 94,9–100 %) | Alcanzado en la muestra, sin garantía estadística |
| Cobertura combinada ≥ 90 % | 87,2 % | 86,3 % | No alcanzado; en series de TV sí, frente a la lista usada: 92,8 % y 92,0 % |
| Título japonés, fecha y tipo ≥ 90 % | 74,3 % | 77,8 % | No alcanzado |

Para respaldar un 98 % con un 95 % de confianza haría falta revisar unas 1.000 fusiones y acertar el 99 %. La lista de
cobertura procede de Wikipedia en inglés: favorece a Wikidata y a las obras conocidas fuera de Japón.

## Qué está verificado, estimado o sin resolver

### Verificado
- Las tres fuentes permiten uso comercial según sus condiciones publicadas.
- **MADB está detenida para obras nuevas**: series hasta diciembre de 2019 y películas hasta noviembre de 2017. Lo
  posterior son emisiones sueltas, sin serie ni estudio.
- Desde 2020, la identidad de cada obra depende de Wikidata: 1.753 producciones, frente a 1.415 de TVmaze.
- TVmaze se puede excluir con una opción, sin cambiar código ni los ID de las demás entidades.
- Sin TVmaze no hay sinopsis ni estado de emisión; hay géneros en el 32 %, estudio en el 46 % y episodios en el 52 %.

### Medido en muestras
- En 200 fusiones revisadas no apareció ninguna entre obras distintas; la tasa real podría llegar al 1,9 %. Los fallos
  vistos son de alcance: temporada o serie.
- De 55 animes al azar emitidos en Japón desde 2020, 52 están en Wikidata: 94,5 % (IC 95 %: 85–98 %).
- El sistema encontró solo el 70 % de las coincidencias etiquetadas, y el 93 % contando las que deja en revisión.

### Estimado
- La cola inicial de revisión tiene 2.444 enlaces: de **40 a 80 horas**, a 1–2 minutos por enlace. Sin TVmaze son 1.601:
  de 27 a 53 horas. Es sobre todo un esfuerzo único, porque MADB apenas cambia.
- Unas 250 obras nuevas al año, según las altas de Wikidata de 2024 a 2026.
- Ampliar las clases de Wikidata a películas mal clasificadas subiría la cobertura a cerca del 89 %.
- La infraestructura cuesta muy poco: el catálogo ocupa 62 MB y se construye en 6 s.

### Incierto
- Si un catálogo que combina TVmaze con otras fuentes debe publicarse entero bajo CC BY-SA.
- Si los términos de MADB cubren sus ficheros de GitHub y los datos que atribuyen a terceros.
- Si las sinopsis de TVmaze son originales: la API no distingue las copiadas de material promocional.
- Si MADB volverá a publicar obras nuevas.
- La precisión según una persona experta: el etiquetado lo hizo un agente de IA.

## Estrategias posibles

| | A. Wikidata + MADB | B. A + TVmaze de pago | C. Las tres, TVmaze gratuito |
|---|---|---|---|
| Cobertura | 86,3 % | 87,2 % | 87,2 % |
| Sinopsis y estado | No | Sí, en inglés | Sí, en inglés |
| Licencia más exigente | Atribución (MADB) | CC BY o licencia TVmaze | **CC BY-SA** |
| Coste de licencias al año | 0 | 3.000 o 6.000 USD | 0 |
| Riesgo principal | Faltan contenidos | Un proveedor pequeño | Tener que compartir la base |

**Se recomienda A**, y pasar a B solo si el producto necesita sinopsis o estado de emisión. C no se recomienda sin
un dictamen jurídico previo.

## Condiciones antes de un producto comercial

**Legales**
1. Consulta jurídica sobre las preguntas de [LICENSING.md](LICENSING.md#preguntas-para-el-asesor-jurídico-y-los-proveedores).
2. Confirmación escrita de MADB sobre los ficheros de GitHub.
3. Una fuente con licencia para imágenes: ninguna de las tres la ofrece con claridad.

**Técnicas**
1. Si se usa TVmaze, corregir el [patrón de alcance conocido](VALIDATION.md#los-137-enlaces-de-alcance-dudoso-v) (137
   enlaces, y otros 900 con el alcance sin comprobar) y repetir la medición con una muestra nueva.
2. Resolver la cola de revisión. Mientras tanto, muchas obras aparecen duplicadas.
3. Completar fechas: unas 1.500 producciones no tienen ni el año.
4. Vigilar los cambios de Wikidata, que cualquiera puede editar.
5. Adaptar la descarga de Wikidata al nuevo servicio SPARQL: el actual se cierra el 30-06-2027.
6. Una tabla de redirecciones para los ID propios que cambien.

**De producto**
1. Decidir la unidad del catálogo: temporada (MADB) o serie completa (TVmaze). Wikidata mezcla ambas, y es el
   origen de casi todos los errores.
2. Decidir si OVA y películas son imprescindibles: ahí la cobertura baja al 72 y al 79 %.

## Costes y dependencias

| Dependencia | Coste | Si falla |
|---|---|---|
| Wikidata | 0 | **Crítica**: sin ella no hay identidad para obras desde 2020. Hay volcados para tener copia |
| MADB | 0 | Baja: ya está detenida y se conserva la última versión |
| TVmaze | 0, 3.000 o 6.000 USD/año | Baja en la opción A |
| Revisión manual, asesoría jurídica, imágenes | Sin presupuestar | – |

Detalle en [SOURCES.md](SOURCES.md#costes-operativos-y-dependencias-comerciales).

## Siguiente paso propuesto

1. Que una persona revise unas 100 etiquetas de `data/validation/`, para contrastar las del agente.
2. Enviar las preguntas a MADB y a un abogado. Son lo que más puede cambiar la decisión.
3. Si las respuestas son favorables, corregir el patrón de alcance y resolver la cola MADB–Wikidata.

La recomendación cambiaría a **no seguir** si se descarta el uso comercial de los ficheros de MADB **y** el producto no
puede apoyarse solo en Wikidata (86,0 % de cobertura).
