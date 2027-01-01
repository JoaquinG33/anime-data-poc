# PoC 2: imágenes y derechos

Condiciones leídas el 30-12-2026. Análisis técnico, no asesoramiento jurídico. No se ha descargado ninguna imagen.

**[V]** leído en la fuente; **[I]** interpretación nuestra; **[?]** sin verificar.

## Lo esencial

- **Un póster tiene dueño**, normalmente el comité de producción o el estudio. Que una web lo muestre o lo ofrezca por API
  no transmite ese derecho.
- **Ninguna base consultada acredita que pueda licenciar los pósteres.** Dos los ofrecen para uso comercial: TVmaze y TMDB.
- **Recomendación:** diseño que funcione sin póster, **licencia de TMDB** como vía principal si responde bien a las
  preguntas de la carta, y permisos directos para las obras más vistas.

## Matriz de permisos

| Vía | Acceso técnico | Guardar copia | Mostrar en producto comercial | Redistribuir |
|---|---|---|---|---|
| **TVmaze** | Sí, API [V] | Sí, sin límite de tiempo [V] | Sí, según un administrador en el foro; aconseja enlazar [V] | Dudoso: CC BY-SA en la API, sin mención a imágenes [?] |
| **TMDB con contrato** | Sí, API [V] | Máximo 6 meses y borrar al terminar, salvo que se pacte otra cosa [V] | Sí, es lo que ofrece [V] | No sin acuerdo [I] |
| TMDB gratuito | Sí [V] | Igual | **No** [V] | No |
| TheTVDB | Sí, con licencia [V] | – | **No: excluye las imágenes expresamente** [V] | No |
| Annict | Enlaces externos [V] | No concede licencia [V] | No concede licencia [V] | **Prohibido** [V] |
| **Titular de los derechos** | Archivo que entregue | Lo que se pacte | Lo que se pacte | Lo que se pacte |
| Tráiler incrustado de YouTube | Sí [V] | No el vídeo [V] | Sí, con condiciones [V] | No |
| Apple, búsqueda de iTunes | Sí, unas 20 llamadas/min [V] | Solo para promocionar [V] | Solo junto al enlace a su tienda y sin garantía [V] | No |
| Amazon Afiliados | Con cuenta | No las imágenes [?] | Solo como enlace de afiliado en el propio sitio [?] | No [?] |
| Wikimedia Commons | Sí | Sí | Sí, si el archivo es libre | Sí |

Commons no admite archivos de «uso legítimo» [V], así que casi no tiene pósteres. Las páginas de Amazon se leyeron en parte; las de
DMM y Rakuten no se pudieron abrir [?].

## Las dos vías ofrecidas

**TMDB** ([API for Business](https://www.themoviedb.org/api-for-business), [condiciones](https://www.themoviedb.org/api-terms-of-use))
- Anuncia el uso de «our data and images» en productos comerciales [V].
- En sus condiciones generales no reclama la propiedad de las imágenes, las da «tal cual» y **quien las usa responde ante
  reclamaciones** [V]. El contrato comercial no es público: podría cambiarlo [?].
- El precio no es público. Los 149 USD al mes que citan terceros no están confirmados [?].

**TVmaze** ([API](https://www.tvmaze.com/api),
[foro](https://www.tvmaze.com/threads/6552/using-posters-and-data-from-tvmaze-api-on-a-commercial-website))
- La API recomienda guardar copia en el propio servidor. El administrador aconseja lo contrario: enlazar, porque así **ellos
  gestionan las retiradas**; quien aloja la copia asume la responsabilidad [V].
- Dice que trabajan «con cadenas y estudios», sin precisar con cuáles ni si incluye anime [V].
- Tiene imagen para el 82 % de las series de TV desde 2020, **ninguna película**, y una ficha por serie [V].
- **Hay planes de pago sin compartir igual** ([planes](https://www.tvmaze.com/api/plans)): 250 USD al mes con licencia CC BY y 500 USD con
  licencia propia sin atribución [V]. No dicen si incluyen las imágenes [?].
- Su [política](https://www.tvmaze.com/site/copyright) solo admite imágenes hechas para difundirse, como las de prensa, pero las suben los
  usuarios [V].
- Con la API gratuita, enlazar solo la imagen evita copiar su base, pero compartir igual requiere consulta [?].

## ¿Y las excepciones legales?

No conviene basar el producto en ellas [I]:
- **Japón:** permite [citar](https://www.cric.or.jp/english/clj/cl2.html) (art. 32), mostrar un bien al venderlo (47-2) y usos menores
  ligados a una búsqueda (47-5). Un catálogo con pósteres no encaja con claridad.
- **EE. UU.:** el [uso legítimo](https://www.copyright.gov/fair-use/) se decide caso por caso.
- **UE y España:** no se pudo leer la norma. Pregunta para el abogado [?].

## Plan

1. **Alfa privada:** sin pósteres. Color, tipografía y, como prueba, el tráiler oficial incrustado.
2. **Enviar tres cartas** ([LETTERS.md](LETTERS.md)): TMDB, TVmaze y diez titulares.
3. **Consulta jurídica** con las respuestas delante.
4. **Antes de lanzar:** registrar por imagen su origen, titular, permiso, territorio y caducidad, y poder retirarla en horas.

La vía queda cerrada cuando alguien confirme **por escrito** los derechos sobre las imágenes o asuma la responsabilidad.
