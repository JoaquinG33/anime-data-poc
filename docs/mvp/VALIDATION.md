# Verificación de la alfa local 0.2.0a1

**Resultado del 01-01-2027.** La copia instalada permite probar, de principio a fin, la búsqueda de
una serie, la identificación de una temporada y la recuperación de lo visto. Superó los diez
[criterios locales](ACCEPTANCE.md). El principal límite es el desglose. De 4.741 series, 449 tienen
temporadas navegables. Las otras 4.292 solo permiten registrar la serie entera. No hay una estimación
independiente de cobertura comercial ni una prueba de utilidad con espectadores.

## Aceptación

| Criterio | Resultado | Evidencia |
|---|---|---|
| A1. Instalar y reiniciar | Cumple | Python 3.12.14 en Windows. Preparación con datos reales de Wikidata. Instalación del paquete en entorno nuevo, dos arranques HTTP en bucle local y reconstrucción sin red con la misma huella |
| A2. Volumen | Cumple | 1.171 series recientes de 1.000 exigidas, 1.303 temporadas de 1.000 y 406 temporadas recientes de 250. Las tres cifras cuentan solo las fichas visibles |
| A3. Procedencia e identidad | Cumple | La auditoría completa no encontró incumplimientos estructurales, fusiones ni ordinales duplicados en una misma serie. Los casos dudosos se detallan abajo |
| A4. Encontrar | Cumple | Pruebas de variantes, japonés, alias, filtros, páginas, orden, vuelta, errores y resultados vacíos. El p95 de búsqueda fue 26,79 ms frente al límite de 500 ms |
| A5. Distinguir | Cumple | Se recorrieron serie, temporada, ficha sin desglose y procedencia. Pruebas de vínculos de continuidad y franquicia, precisión de fechas y totales separados |
| A6. Registrar | Cumple | Altas, edición, avance, finalización y retirada. Progreso por temporada, límites, total desconocido y reinicio. De cuatro escrituras simultáneas sobre la misma revisión solo se aceptó una |
| A7. Recuperar | Cumple | Pruebas de desaparición y reaparición, cambio de alcance, corte, caída superior al 2 %, pérdidas ocultas por altas, copia dañada y recuperación de la anterior |
| A8. Usar | Cumple | Revisión visual y pruebas de teclado, foco, tamaños, formularios, recursos y errores en tres motores, con JavaScript y sin él. Detalle de alcance más abajo |
| A9. Proteger | Cumple | Solo se escucha en `127.0.0.1`. Se comprobaron origen, host, sesión, token, campos, escape y contenido local. Ningún cambio destinado a Git contiene la base, la lista, credenciales ni capturas |
| A10. Reproducir | Cumple | 258 pruebas sin red, instalación aislada y revisión de los 48 archivos de código y recursos del paquete. [Uso](USAGE.md), [desarrollo](DEVELOPMENT.md) y [seguimiento](STATUS.md) disponibles |

## Qué contiene la copia comprobada

La preparación inicial consultó Wikidata. Al reutilizar la caché volvió a procesar 9.401 elementos y
reparó el texto de cinco. La copia local se construyó el 01-01-2027 a las 11:27:07 UTC. Su huella lógica
SHA-256 es `6277b7b178c4aaa9675fb97628a873adeafbf324b152bc0ebd3b934074f92e98`.
Identifica los datos de entrada procesados. Los resultados pueden variar con otra descarga.

Se aceptaron 8.871 fichas y se apartaron 530. Las fichas contienen 125.493 valores con procedencia,
entre ellos 33.430 valores de títulos que pueden repetirse. De los 7.755 estrenos que tienen alguna
fecha, 6.970 llegan al día. «ES» cuenta una etiqueta de Wikidata en español, incluso si su texto
coincide con otro idioma. No incluye un alias por sí solo. «JA» cuenta un título en japonés.
«Episodios» indica que se dispone de una cifra sin conflicto en esa ficha. Una ausencia no equivale
a cero. El campo no tiene la misma utilidad en películas y series.

| Formato | Fichas | JA | ES | Día exacto | JA y día | Episodios |
|---|---:|---:|---:|---:|---:|---:|
| Serie de TV | 4.741 | 4.370 | 1.224 | 4.322 | 3.973 | 3.655 |
| Temporada de TV | 1.303 | 943 | 433 | 795 | 701 | 903 |
| Película | 1.360 | 1.267 | 685 | 906 | 861 | 2 |
| OVA | 983 | 852 | 162 | 645 | 581 | 438 |
| ONA | 259 | 222 | 52 | 176 | 151 | 123 |
| Corto | 141 | 107 | 38 | 57 | 46 | 0 |
| Especial | 84 | 78 | 13 | 69 | 64 | 19 |
| **Total** | **8.871** | **7.839** | **2.607** | **6.970** | **6.377** | **5.140** |

El período reciente corresponde a estrenos de 2020 a 2026, ambos años incluidos. Se toma el inicio de
cada ficha, de modo que una temporada reciente puede pertenecer a una serie anterior. Tienen desglose
177 de las 1.171 series recientes. De las 4.292 series sin desglose del catálogo completo, 160 declaran
más de una temporada. No se generan fichas para suplirlas. Se encontraron 1.183 fichas con nombre de
franquicia propio y 774 con una relación directa de continuidad hacia otra ficha visible.

### Exclusiones y avisos

| Motivo principal de exclusión | Fichas |
|---|---:|
| Clasificación híbrida | 209 |
| Sin formato | 76 |
| Serie no disponible | 51 |
| Orden incierto | 49 |
| Número de temporada repetido en la misma serie | 42 |
| Fuera de alcance | 36 |
| Sin título | 31 |
| Sin serie de referencia | 19 |
| Varias series posibles | 15 |
| Fecha de fin anterior al inicio | 2 |

Hay avisos sobre **78 fichas distintas**. Se solapan. Cinco tienen recuentos de episodios incompatibles,
por lo que se muestran las discrepancias y se evita fijar un límite. En 12 series hay 18 temporadas
cuyo ordinal supera el total declarado por la serie. Seis fichas forman tres parejas con igual título
normalizado, formato y día de estreno. Permanecen separadas a la espera de confirmar su identidad.

En 29 series hay temporadas que empiezan o terminan después del final declarado por la serie. En 21
de ellas ya el estreno es posterior. En 15 series hay temporadas anteriores al inicio y en 21 la suma
de episodios excede el total de la serie. La comprobación utiliza la precisión común de ambas fechas.
Una alerta señala una discrepancia por investigar. No permite decidir qué dato es correcto.

### Rendimiento local

`benchmark --titles` usa el catálogo de solo lectura y una lista vacía en memoria. La mezcla ordinaria
selecciona 30 fichas con reemplazo y semilla `20270101`. Busca por los primeros diez caracteres,
filtra por formato y año, y abre los detalles. El p95 es el valor de orden superior que alcanza el 95 %.
Se mide el tiempo de consulta en el proceso, sin descarga inicial, red, plantilla ni navegador.

| Operación | Consultas | Mediana en ms | p95 en ms |
|---|---:|---:|---:|
| Búsqueda | 30 | 18,71 | 26,79 |
| Formato y año | 30 | 1,08 | 2,85 |
| Detalle | 30 | 0,36 | 0,99 |
| Nombres largos o con posible sufijo de temporada | 1.851 | 19,37 | 30,30 |

La última fila es una regresión dirigida sobre pares distintos de título y ficha. Comprueba nombres
de más de 120 caracteres o con forma de consulta de temporada. Ninguno superó el límite actual de 300.
La ficha correspondiente apareció en la primera página en los 1.851 casos. Estos nombres proceden del
propio índice y motivaron ajustes del buscador. No miden la capacidad de responder a búsquedas libres.

## Pruebas y revisión final

Se ejecutó `pytest` antes de los cambios con 145 pruebas correctas y al final con 258. El último pase
bloqueó conexiones y resolución de nombres en el proceso de Python. Se conservaron intactos los resultados,
los casos reservados y el plan de investigación. Coinciden las huellas publicadas del plan y los casos.
No se modificaron reglas de emparejamiento ni se usaron etiquetas para ajustarlas.

El paquete `anime_data_poc-0.2.0a1-py3-none-any.whl` se instaló sin consultar un índice remoto, desde
ruedas locales. `pip check` pasó. Su SHA-256 en esta entrega es
`c0f0224ded65c222a3d271152fd93f3a145ed24c7ec3b17370e46aba0f1cdc45`.
Se compararon los archivos incluidos con los de `src/`. La prueba aislada `installed_check.py` partió
solo de una copia vigente de la caché HTTP, sin base de catálogo. Preparó la aplicación sin peticiones
al proveedor, guardó progreso de prueba, reconstruyó desde los registros locales y volvió a leerlo tras
reiniciar. Se usaron perfiles temporales independientes de la lista personal.

| Motor de prueba | Comprobaciones de vista | Análisis de accesibilidad | Envíos de formulario | Peticiones externas | Errores de JavaScript |
|---|---:|---:|---:|---:|---:|
| Chrome 159.0.8154.113 | 55 | 28 | 14 | 0 | 0 |
| Firefox 162.0.1 | 55 | 28 | 14 | 0 | 0 |
| WebKit 27.2 | 55 | 28 | 14 | 0 | 0 |

`browser_check.py` usa Playwright contra Waitress y una copia del índice real. Se recorrió el flujo a
360 y 1.280 px, con comprobaciones adicionales a 320, 390, 768, 1.024 y 1.536 px. Se corrigieron
la política que impedía guardar, la etiqueta del botón para avanzar, el solapamiento de avisos, el foco
en WebKit y un caso de fechas contradictorias. La revisión visual final de ese caso se aprobó en ambos
anchos. El subconjunto automático de WCAG A y AA de axe-core 4.14.1 no detectó infracciones en los
84 análisis. Quedan sin probar lectores de pantalla con personas, composición real de texto japonés,
dispositivos físicos y sistemas operativos distintos de Windows.

Ruff pasó en los archivos Python nuevos y modificados. La comprobación global todavía señala 17
diagnósticos en archivos de las PoC sin modificar. Se conservó el alcance de esta entrega. Los pasos
para repetir las pruebas, incluida la instalación independiente, están en [Desarrollo](DEVELOPMENT.md).

## Integración con la PoC 2.1

Comprobación del 01-01-2027 tras unir la alfa con el trabajo de la PoC 2.1. Las secciones anteriores describen
la entrega original y no se han recalculado. Se usó Windows con Python 3.13.17 y una descarga nueva de Wikidata.

| Comprobación | Resultado |
|---|---|
| Descarga | 9.401 elementos, 5 textos reparados, 91 solicitudes de red |
| Catálogo | 8.872 fichas, 1.171 series recientes, 1.303 temporadas (406 recientes). Sin incumplimientos ni mínimos sin alcanzar |
| Pruebas sin red | 464 correctas: 352 de las PoC y 112 de la alfa |
| Chrome, Firefox 162.0.1 y WebKit | 55 vistas, 28 análisis axe y 14 envíos en cada uno. Sin solicitudes externas ni errores de JavaScript |
| Paquete en un entorno nuevo | Dos arranques, reconstrucción con la misma huella y progreso conservado, sin red |
| p95 de búsqueda, filtros y detalle | 27,56, 2,30 y 1,05 ms |
| Títulos largos o con sufijo | 1.851 de 1.851 en la primera página, p95 de 28,92 ms |

La huella lógica de esta copia es `1f38c154c017d8158aa55e553f32c39c7dbde6088e94d15a522e6d7291a48411`.

- `anime_poc/models.py` conserva su versión congelada. La alfa registra sus dos atributos en su propio paquete.
- En Chrome y WebKit el comprobador imprime un `WinError 10038` al cerrar su servidor temporal. Cierra los
  sockets desde otro hilo. No afecta al resultado ni ocurre en la prueba del paquete instalado.

## Qué falta para una decisión de producto

Los recuentos del índice sirven para probar navegación y registro. No tienen por denominador todas las
emisiones existentes. El 78,5 % de la primera línea base y la estimación del 98,8 % con mapas de ID
pertenecen al experimento anterior. Ninguna de estas cifras describe la cobertura de esta aplicación.

Annict ya se ha medido. Falta la revisión ciega cronometrada por una persona experta.
La hoja privada tiene las 120 filas previstas y ninguna respuesta. [Investigación pendiente](RESEARCH.md)
describe la reconstrucción, los umbrales y los pasos para reanudar. Antes de ampliar o lanzar el producto
se debe volver al [dictamen de la PoC 2](../poc2/DECISION.md), comprobar la utilidad con espectadores,
revisar los costes y resolver las condiciones de derechos y uso. No se ha publicado la aplicación.
