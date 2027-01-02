# Validación de la fase 2

Estado al 02-01-2027, en la rama `feature/phase-2`. Qué se comprobó, con qué resultado y qué **no** se ha comprobado. El dictamen está en
[PHASE_2_DECISION.md](PHASE_2_DECISION.md).

## Resumen

| Comprobación | Resultado |
|---|---|
| Pruebas automáticas, sin red | **777 correctas**, ninguna fallida |
| Navegadores: Chrome, Firefox y WebKit | 190 vistas y 82 análisis de accesibilidad en cada uno, sin infracciones |
| Auditoría del catálogo | 0 errores, 53 avisos, 272 candidatos |
| Datos perdidos respecto a la versión anterior | Ninguna ficha perdida ni movida |
| Actualización desde la versión anterior | 300 registros de prueba idénticos después |
| Instalación limpia, sin red | Misma huella; importación y progreso conservados |
| Auditoría ciega de la PoC 2.1 | **No realizada**: falta el material en este equipo |
| Revisión por una persona experta | **No realizada** |
| Prueba con usuarios | **No realizada** |

## Pruebas automáticas

Al empezar había 464. Ahora son 777: 352 de las PoC y 425 de la alfa. Ninguna usa la red ni la lista personal.

| Tipo | Qué cubre |
|---|---|
| Regresión | Las 352 pruebas de las PoC siguen igual. Una comprueba la huella de los archivos congelados |
| Reglas | Casos correctos, ambiguos y trampas de la colocación de temporadas, y huella de la regla |
| Generativas | 3.000 archivos de importación dañados al azar, 150 listas inventadas con datos contradictorios y secuencias al azar de acciones sobre la lista, comparadas con un modelo sencillo |
| Volumen | Listas sintéticas de 0, 1, 40, 700 y 2.000 obras |
| Fallos simulados | Cortes al actualizar, al importar y al adaptar la lista antigua; archivos dañados; escrituras simultáneas |
| Extremo a extremo | Recorrido completo en tres navegadores, con y sin JavaScript, incluida una lista de 1.500 obras |

**¿Las pruebas detectan fallos?** Se quitaron 28 reglas de una en una, en copias. En todos los casos falló alguna prueba.

## Mismo catálogo, antes y después

| | Antes | Ahora |
|---|---:|---:|
| Fichas visibles | 8.871 | 8.951 |
| Temporadas | 1.303 | 1.376 |
| Fichas ocultas | 530 | 450 |
| Fichas perdidas o cambiadas de serie | – | 0 |

La tabla completa está en [CATALOG_AUDIT.md](CATALOG_AUDIT.md) y los aciertos de cada regla en [ALGORITHM_EVALUATION.md](ALGORITHM_EVALUATION.md).

## Rendimiento

Programa antiguo y nuevo, alternados tres veces en el mismo equipo, con 300 consultas de cada tipo. Milisegundos, intervalo de las tres pasadas.

| | Antes, mediana | Ahora, mediana | Antes, p95 | Ahora, p95 |
|---|---:|---:|---:|---:|
| Búsqueda | 20–25 | 18–22 | 22–32 | 23–32 |
| Filtros | 1,3–1,4 | 1,3–1,6 | 1,8–2,5 | 1,9–3,2 |
| Ficha | 0,4–0,5 | 0,4–0,5 | 0,7–1,0 | 0,7–1,2 |

Sin diferencia apreciable, aunque ahora también se buscan errores de escritura. Ese caso tarda unos 46 ms. Importar 5.000 obras lleva 0,6 s para la vista previa y 0,6 s
para guardar.

## Reproducibilidad

- Dos procesos con distinta semilla de Python dan el mismo inventario y la misma base de datos.
- El paquete instalado en un entorno limpio, sin red, da la misma huella que el código de desarrollo: `f959a1acfbf210a3…`.
- `results/phase2/` se regenera con `scripts/phase2_evaluate.py`, `phase2_import.py` y `phase2_coverage.py`.

## Ensayo de la actualización

Se hizo sobre **copias**. La lista personal no se ha abierto para escribir.

1. Se creó una lista con 300 registros inventados usando el programa antiguo y el catálogo antiguo.
2. Se abrió con el programa nuevo. Reconstruyó el catálogo sin red en unos 6 s.
3. Los 300 registros quedaron idénticos, con una copia previa guardada y ninguno desvinculado. Todas las páginas respondieron.

## Segunda revisión

La hizo otra instancia de IA, sin ver el razonamiento de la primera, en una copia del código y sin acceso a la lista ni al catálogo reales. **Es independiente de quien
programó, pero no es una revisión humana.** Encontró un fallo crítico y cuatro graves que las pruebas no habían visto.

| | Hallazgo | Corrección |
|---|---|---|
| **Crítico** | Desde el navegador, una lista de más de 16 KB (unas 40 obras) se rechazaba. Tampoco se podía reimportar la lista exportada | El límite de los formularios ya no se aplica al archivo. Se prueba con 2.000 obras por HTTP |
| Grave | Tras un corte mientras se guardaba, la lista se daba por dañada sin estarlo | Se recupera sola al abrir |
| Grave | Una sola obra con datos imposibles impedía importar las demás | Queda pendiente esa obra. Una fecha que no existe se omite y se avisa |
| Grave | Dos temporadas con fechas invertidas en una misma serie detenían toda actualización | Un solo aviso por serie. No había ningún caso en el catálogo actual |
| Grave | Una temporada posterior podía vincularse a la serie entera, y una nueva versión a la antigua | Las dos situaciones quedan pendientes |
| Medio | Deshacer o vincular podía mover el progreso a otra temporada; un cambio hecho tras la vista previa se perdía; las copias de las importaciones desplazaban a las diarias; un mensaje negaba una temporada que sí está; títulos enormes bloqueaban una página | Corregidos, cada uno con su prueba |
| Leve | Siete detalles: estado preseleccionado, números fuera de rango, motivos vacíos, memoria con archivos hostiles… | Corregidos |

El fallo crítico se escapó porque las pruebas de tamaño no pasaban por el navegador y las del navegador usaban listas de tres obras. Ahora las dos usan listas grandes.

**También corrigió una conclusión:** la coincidencia entre vincular por título y por identificador no es una prueba independiente, porque ambas vías comparten señales. Se ha
retirado de las medidas.

**Segunda pasada.** El mismo revisor comprobó las correcciones con sus propios ejemplos. Dio por resueltos todos los hallazgos medios y casi todos los demás. Señaló lo que
quedaba, y también se corrigió:

| | Hallazgo | Corrección |
|---|---|---|
| Grave | Un arco sin número podía guardarse como la primera temporada, si Wikidata reúne varios identificadores en una ficha | En esas fichas hacen falta identificador, título y episodios. Con las reglas anteriores, 55 de 5.835 vínculos pasan a pendientes |
| Medio | Una lista abierta por otro programa se daba por dañada | Mensaje propio, sin aconsejar volver a una copia |
| Leve | Restos de una recuperación fallida, un botón que siempre daba error, lentitud con títulos hostiles | Corregidos |
| Leve | De 48 arranques simultáneos, 9 fallaban | Dos procesos usaban el mismo archivo temporal. Ahora, 0 de 96 |

Estas últimas correcciones las comprobó la misma IA que las programó, con pruebas y midiendo otra vez. El revisor no las ha visto.

**Se acepta sin corregir:** un XML hostil de 7 MB puede ocupar unos 490 MB de memoria mientras se lee. Una lista real enorme tiene la misma forma, y el archivo lo elige la propia persona.

## Qué no está validado

1. **La regla de la PoC 2.1.** Sin la auditoría ciega no puede aprobarse. El catálogo no la usa.
2. **Si los datos son ciertos.** «0 errores» quiere decir que no se contradicen. Hace falta una persona experta con una muestra.
3. **Un archivo real de MyAnimeList.** El formato se implementó a partir de documentación y programas públicos, y se probó con listas sintéticas.
4. **Si la interfaz se entiende.** Nadie ajeno la ha usado. Está lista la [guía de evaluación](FIRST_USE_GUIDE.md).
5. **Lectores de pantalla reales.** Solo se ha comprobado la estructura.
6. **Otros sistemas.** Todo se probó en Windows 11 con Python 3.12.
