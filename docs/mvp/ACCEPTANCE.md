# Criterios de aceptación de la alfa local

Fijados el 01-01-2027 antes de programar nuevas funciones. Referencia de partida `83c1c11`.
Este documento registra una prueba de producto acotada. No cambia el plan, las etiquetas ni los umbrales de
las PoC. Las condiciones de avance comercial siguen vigentes aunque pase toda la verificación local.

## Qué se pone a prueba

Poder encontrar una producción de anime televisivo por distintos nombres, reconocer una temporada concreta
dentro de su serie, guardar el progreso correcto y recuperarlo. Se comprueban también los casos de datos
incompletos. El [plan](../poc2/PLAN.md), las [decisiones](../poc2/DECISION.md) y la
[carta 3](../poc2/LETTERS.md) sustentan el alcance. La lista y sus estados son una interpretación reversible
del registro de visionado. La prueba con espectadores es posterior y no se da por hecha.

## Comprobaciones obligatorias

| ID | Resultado exigido | Cómo comprobarlo |
|---|---|---|
| A1 | Una instalación limpia con Python ≥3.12 genera el catálogo con datos reales y sin credenciales. Arranca en la interfaz de bucle local y vuelve a arrancar sin red. | Instalación aislada, preparación, petición HTTP real y reinicio. |
| A2 | Catálogo manejable con series de varias épocas. Al menos 1.000 series de TV con inicio en 2020–2026 y 1.000 temporadas explícitas con serie y orden inequívocos en total, entre ellas al menos 250 con inicio en ese período. | Recuento sobre lo **navegable** en SQLite, con denominadores, fecha y huella. Informar también las omisiones, los conflictos, las fechas exactas, los títulos japoneses y la disponibilidad de episodios. |
| A3 | Cada ficha navegable identifica el título, formato y origen. Ningún dato mostrado sin proveedor, campo y licencia. Respeto a precisión temporal y texto. Ninguna colocación repetida por serie y número, ni fusión nueva. | Auditoría de todo el catálogo y casos de fechas parciales, variantes, títulos iguales, relaciones ambiguas, caracteres dañados y exclusión de fuentes. |
| A4 | Se encuentra la misma ficha por título internacional, japonés o alias cuando constan. Funcionan las diferencias de ancho, signos y mayúsculas, los filtros por año y tipo, el orden, las páginas, el estado vacío y la vuelta a resultados. | Pruebas sintéticas y recorrido sobre el servicio real. Medir latencia de consulta local con un objetivo de p95 < 500 ms, sin contar la primera preparación. |
| A5 | La ficha muestra los datos disponibles, el alcance, títulos y fuente. Distingue el total de una serie del de una temporada. Permite pasar a otras temporadas y seguir relaciones explícitas de secuela y franquicia cuando existen. | Recorrido en navegador y pruebas de vínculos. Si el desglose se desconoce se indica y no se inventan temporadas ni episodios. |
| A6 | Añadir, actualizar, terminar y quitar de la lista. Progreso independiente por temporada. Rechazar negativos y superar un total conocido. Con total desconocido se permite registrar sin deducir el final. | Verificación en navegador, pruebas de persistencia tras reinicio y reconstrucción, entradas erróneas y conflictos de escritura. |
| A7 | Una entrada que desaparece no hace perder progreso. Ante error de red, corte o caída de más del 2 % de registros, la última copia buena sigue disponible. | Pruebas con fallos provocados y copias locales independientes. |
| A8 | Interfaz en español, usable con teclado, foco visible, etiquetas, errores comprensibles, sin solapamientos ni desplazamiento horizontal a 360 y 1280 px. Ningún recurso remoto al navegar. | Inspección visual, recorrido automatizado de escritorio y móvil, comprobación de teclado y peticiones. |
| A9 | Sin servicio público, credenciales, datos externos ni datos personales en Git. Formularios locales protegidos, valores escapados y errores controlados. | Pruebas de entradas, orígenes, escrituras y revisión de los archivos versionados. |
| A10 | La suite anterior sigue pasando sin red. Instalación, uso, arquitectura, límites, resultados y reanudación quedan documentados, con puntos de recuperación locales. | Pruebas completas, compilación del paquete, revisión del árbol y de la documentación. |

Los umbrales de volumen permiten probar navegación y seguimiento con una parte sustancial de las 1.296 series
recientes y 1.303 colocaciones claras observadas en la PoC 2. No estiman cobertura de la oferta ni precisión
estadística. Medir por separado los títulos sin desglose evita contar una serie entera como temporada.

## Condiciones externas que siguen abiertas

La [decisión de la PoC 2](../poc2/DECISION.md) exige comprobar con la API de Annict la presencia de ≥95 % de
las temporadas de la lista y ≥95 % con título, tipo y fecha. Además requiere que una persona experta haga la
[revisión ciega de 120 fichas](../poc2/REVIEW_GUIDE.md) y mida su tiempo. No se usará la estimación de 98,8 %
por identificadores como cobertura real. Las comprobaciones internas no son una nueva muestra de validación.

Sin estas evidencias se puede construir y probar la parte independiente de la alfa con Wikidata. Quedan
pendientes la decisión de ampliar el catálogo, la validación con personas y cualquier lanzamiento. El objetivo
comercial de ≥95 % de cobertura de temporadas sigue siendo el del plan. El 78,5 % anterior se refiere a la
línea base y su propia metodología. Para el lanzamiento hacen falta también derechos de imágenes y evaluación
jurídica. No se envían cartas, contratan servicios ni publican datos.
