# Rediseño integral

02-01-2027. Rama `feature/visual-redesign`, creada desde `feature/phase-2`. **Implementado en la aplicación. Pendiente de la aprobación del
propietario.** El sistema resultante está en [DESIGN.md](../../DESIGN.md). Las capturas llevan datos del catálogo y se guardan fuera del repositorio,
en `var/redesign/`.

## Dirección elegida: fondo y celuloide

En la animación tradicional el fondo se pinta aparte y el personaje se dibuja a línea en un celuloide que después se colorea.

- **El fondo es el tiempo.** Explorar se abre con el paisaje de la estación en curso. Cada cima es un año y su altura son los estrenos del catálogo.
- **El celuloide es la obra.** Cada una tiene un rótulo generado, con el título japonés si la fuente lo da. En la lista empieza a línea y toma color con
  cada episodio.

El progreso deja de ser una barra junto a la obra: es la obra.

## Investigación

Principios observados, sin copiar composiciones:

| Referencia | Qué se tomó | Qué se evitó |
| --- | --- | --- |
| AniList | Densidad útil y estado siempre visible | Su dependencia de las carátulas |
| MyAnimeList | La temporada como puerta de entrada | Tablas y bloques sin jerarquía |
| Trakt, Serializd | Marcar el episodio siguiente con un toque | Pedir cuenta y mostrar actividad ajena |
| Apple TV | Una obra ocupa la pantalla; lo demás calla | Fondos fotográficos que aquí no existen |
| Letterboxd (por artículos) | La colección personal como objeto bonito | Notas y popularidad de otros usuarios |
| Rotulación de anime de los años 60 a 90 | Contorno de tinta, líneas ajustadas al mismo ancho, escritura vertical | Imitar logotipos concretos |

Se vieron en el navegador AniList, MyAnimeList, Trakt, Serializd y Apple TV. **No se pudieron ver:** Letterboxd (control de seguridad), Anime-Planet y
Crunchyroll (403) y MUBI (503). **No se visitaron** Spotify, Awwwards, Behance ni Dribbble.

Lecturas: [opiniones sobre AniList y MyAnimeList](https://lemmy.world/post/47387472),
[otra comparación](https://myanimelist.net/blog.php?eid=884756), [crítica de Letterboxd](https://ixd.prattsi.org/2026/09/design-critique-letterboxd-ios-app/),
[su sistema visual](https://blakecrosley.com/guides/design/letterboxd), [la tipografía de Evangelion](https://fontsinuse.com/uses/28760/neon-genesis-evangelion),
[Tsuyoshi Kusano y el diseño gráfico para anime](https://tokion.jp/en/2021/03/10/tsuyoshi-kusano-graphic-design-for-anime/) y
[tipografía y cruces culturales](https://arthistory.hku.hk/index.php/typography-and-cultural-intersections-a-case-study-on-neon-genesis-evangelion-part-one/).
Son opiniones y análisis sueltos, no un estudio de usuarios.

## Tres direcciones comparadas

Cada una se dibujó con las mismas obras y las tres pantallas principales.

| | 1. Cielo | 2. Editorial | 3. Celuloide |
| --- | --- | --- | --- |
| Idea | Paisaje pintado en toda la página | Revista japonesa: kanji gigante y retícula dura | Una tarjeta de título por obra |
| A favor | La más bella al abrir | La más llamativa | Cada obra se reconoce. Explica el progreso sola |
| En contra | Las obras siguen siendo texto | No se entiende sin leer japonés. No caben 33 temporadas | La portada quedaba sin aire |
| Resultado | Es el fondo de la elegida | Descartada | **Elegida** |

## Qué cambió

- **Explorar.** Paisaje, buscador, «Seguir viendo», próximos estrenos, aniversarios de hoy, géneros, duración, estudios y catálogo completo. Todo sale de
  fechas, géneros, estudios y totales de la fuente: no hay popularidad ni tendencias.
- **Ficha.** La escena se pinta con el progreso. Casillas de episodio, temporadas con número gigante y huecos de numeración a la vista. Estudio y género
  llevan a su colección.
- **Mi lista.** Cabecera hecha con las obras propias, estantes por estado y orden.
- **Importar, pendientes, sobre el catálogo, vacíos y errores.** Mismo sistema. Lo que falta se dibuja a línea.
- **Tema de día y de noche**, elegible sin JavaScript.
- **Cambio de orden:** sin buscar nada, Mi lista se agrupa por estado. El orden anterior, por actividad reciente, sigue a un toque.
- **Sin cambios:** reglas del catálogo, colocación de temporadas, búsqueda, identificación, formato de la lista, copias y exportación.

## Crítica independiente y respuesta

Otra instancia de IA recorrió la aplicación sin conocer las decisiones previas. No es una prueba con personas. Dio entre 6 y 9 según el aspecto (identidad,
9; móvil y geometría, 6).

| Problema señalado | Respuesta |
| --- | --- |
| Rótulo vertical roto | No era un fallo: se cruzaron un servidor arrancado antes y una hoja de estilos nueva. Comprobado en tres navegadores |
| Palabras y años partidos en móvil | El tamaño depende de la palabra más larga. Medido en 298 páginas; quedan partidos unos signos japoneses |
| Una película se contaba en episodios | «Marcar como vista» y «Ya la vi» |
| El botón de marcar se movía 88 px | No se mueve: medido tras tres pulsaciones seguidas en móvil y escritorio |
| El color significaba dos cosas en una serie | En lo que es tuyo, color significa visto. La serie toma color de sus temporadas |
| «Seguir viendo» quedaba fuera de la primera pantalla en móvil | Cabecera más baja y filas compactas: el primer botón pasa de 888 a 535 px |
| Sellos sobre los rótulos | Pasan a la línea de estado |
| Contornos escalonados | Trazo real en lugar de sombras |
| Kanji pequeños empastados | Otra fuente por debajo de 20 px |
| Ficha técnica desalineada y géneros en dos idiomas | Alineada, con nombres propios en español. El texto original sigue en «Procedencia» |
| 33 temporadas sin jerarquía | Rejilla compacta a todo el ancho |
| Terminar no llevaba a ningún sitio | «Seguir con la temporada 3» |
| El amarillo significaba varias cosas | Solo acción y filo de la pintura |
| Filas desniveladas, filtros cortados, signo de otoño en páginas de año | Corregido |

## Comprobaciones

| Qué | Resultado |
| --- | --- |
| Pruebas automáticas | 827 superadas: 352 de la investigación y 475 de la aplicación, 50 de ellas del diseño |
| Recorrido completo en Chrome 159 | Sin fallos a 1280 y 360 px, y 132 vistas de 320 a 1920 px y con el texto al 200 %. 82 análisis de accesibilidad sin infracciones (WCAG 2.2 AA) |
| Recorrido completo en Firefox y WebKit 27.2 | Sin fallos a 1280 y 360 px. La prueba de todos los anchos solo se hizo en Chrome |
| Tema de noche | Accesibilidad sin infracciones en todas las pantallas, a 1280 px |
| Sin JavaScript | Marcar, deshacer, buscar, corregir, ordenar y cambiar de tema |
| Solicitudes externas y errores de JavaScript | Ninguno |
| Archivos congelados | Sin cambios |

**Rendimiento** frente a la versión anterior (mediana del servidor y tamaño de la página):

| | Antes | Ahora |
| --- | --- | --- |
| Explorar | 18,9 ms, 39 KB | 33,8 ms, 159 KB |
| Búsqueda | 24,2 ms, 24 KB | 27,5 ms, 53 KB |
| Mi lista | 6,0 ms, 21 KB | 9,9 ms, 70 KB |
| Ficha | 3,3 ms, 12 KB | 4,3 ms, 23 KB |

En Chrome a 390 px y con el procesador cuatro veces más lento: 1,6 s hasta el elemento principal en la primera visita (1,5 MB, casi todo fuentes japonesas)
y entre 0,2 y 0,4 s después, sin volver a descargar nada. Ningún salto de contenido.

## Límites

- **Ninguna persona ajena lo ha probado.** La [guía de primer uso](../phase2/FIRST_USE_GUIDE.md) sigue pendiente.
- Dela Gothic One y el contorno piden títulos cortos. Los muy largos bajan a un tamaño discreto.
- Los dibujos son abstractos: ayudan a reconocer una obra, no la representan. Sin género en la fuente, el motivo es neutro.
- La transición entre tarjeta y ficha solo existe en navegadores que la admiten. En los demás la página cambia sin más.
- Los nombres de género en español son nuestros y cubren los más frecuentes. El resto aparece como lo da la fuente.
- No se encontró documentación de TQS v1.0 en el repositorio ni en el equipo, así que no se aplicó.
- Portadas oficiales: el sitio está preparado en `presentation.cover`, pero no hay ninguna fuente autorizada. Véase [IMAGES.md](../poc2/IMAGES.md).
