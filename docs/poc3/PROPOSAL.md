# PoC 3 (propuesta): valoraciones que resistan la manipulación

Propuesta escrita el 30-12-2026. **No hay nada implementado ni medido.** No forma parte de los resultados de la PoC 2, y nada de lo que dice
aquí sirve como prueba de ellos. **Estado a 31-12-2026: no se inicia.** La PoC 2 no cumple la condición de revisión ([cierre](../poc2/AUDIT_CLOSING.md)). Si se aprueba, este documento se convierte en plan: se cierran los umbrales, se calcula su huella y solo
entonces se programa.

Marcas: **[V]** comprobado en la fuente enlazada, **[H]** hipótesis por probar, **[D]** decisión de diseño propuesta, **[?]** sin verificar.

## 1. Pregunta

¿Puede un catálogo pequeño mostrar notas que un grupo organizado no mueva de forma apreciable, **sin** castigar a quien vota de buena fe,
aunque sea nuevo, opine distinto o llegue en oleada porque acaba de terminar la temporada?

La segunda mitad importa tanto como la primera. Cualquier sistema resiste si ignora a casi todo el mundo.

## 2. Qué hacen otros

| Servicio | Lo que se sabe | Qué enseña |
|---|---|---|
| IMDb | Media ponderada; si detecta votos inusuales aplica otro cálculo, avisa en la ficha y no explica los detalles ([preguntas frecuentes](https://help.imdb.com/article/imdb/track-movies-tv/faq-for-imdb-ratings/G67Y87TFYYP6TWAV)) [V] | El aviso es buena idea. El secreto total generó acusaciones de parcialidad ([Variety](https://variety.com/2023/film/news/little-mermaid-review-bombing-imdb-ratings-change-1235630089)) |
| Steam | Desde 2019 detecta periodos anómalos, una persona los revisa y **todas** las reseñas del periodo dejan de contar. Siguen visibles y cada usuario puede volver a incluirlas ([PC Gamer](https://www.pcgamer.com/valve-takes-steps-against-steam-review-bombs)) [V] | Reversible y visible, pero paga justo por pecador |
| MyAnimeList | Media ponderada con un mínimo de votos. Las cifras exactas solo aparecen en foros y se contradicen [?] | No copiar umbrales sin fuente |
| Literatura | Hay encuestas de ataques y detección ([Gunes y otros](https://www.doi.org/10.1007/S10462-012-9364-9)) y métodos que miran al grupo y no a la cuenta ([Zhou y otros](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5942815/)) [V] | El atacante aprende: hay que probar con ataques que el diseño no conocía |

## 3. Amenazas

| Clave | Ataque | Rasgo que lo distingue | Caso legítimo que se le parece |
|---|---|---|---|
| A1 | Bombardeo negativo | Muchas notas mínimas en poco tiempo | Final decepcionante, polémica real sobre la obra |
| A2 | Bombardeo positivo | Muchas notas máximas en poco tiempo | Capítulo excepcional que se hace viral |
| A3 | Campaña de fans | Cuentas reales que suben una obra **y** bajan a su rival | Aficionados con gustos parecidos |
| A4 | Cuentas múltiples | Altas cercanas, poca actividad, los mismos objetivos | Llegada masiva desde un vídeo o una noticia |
| A5 | Goteo | Pocas notas al día durante semanas, sin picos | Público normal de una obra pequeña |
| A6 | Voto prematuro | Nota antes del estreno o tras un solo capítulo | Pase previo, festival, quien abandona con motivo |
| A7 | Camuflaje | Cuentas que votan con normalidad y atacan una vez | Usuario habitual con una opinión extrema |
| A8 | Abuso de la defensa | Provocar un pico falso para que se congele la nota de un rival | Cualquiera de los anteriores |

Queda fuera el robo de cuentas y el ataque a la infraestructura.

## 4. Diseño por capas

Cada capa se prueba sola y acumulada. Si una no mejora nada, **se elimina**.

| Capa | Qué hace [D] | Riesgo propio |
|---|---|---|
| L0 | Media simple | Es la línea base |
| L1 | Pocas notas: acerca la media a la del catálogo y muestra un intervalo; bajo un mínimo no hay nota, solo recuento | Favorece lo popular; perjudica a obras de nicho muy buenas |
| L2 | Elegibilidad: no se vota antes del estreno; durante la emisión la nota es «provisional» y se separa de la final | Necesita el **día** de estreno. El catálogo no siempre lo tiene |
| L3 | Peso por cuenta, entre un mínimo y 1, según antigüedad y variedad de actividad, **nunca** según si coincide con la mayoría | Trata peor a quien acaba de llegar |
| L4 | Picos y grupos: los votos sospechosos **esperan**, no se borran, hasta que se aclara el caso | Falsos positivos en estrenos y finales |
| L5 | Estimador robusto sobre toda la distribución de notas | Puede ocultar una división real de opiniones |

Reglas que no dependen de los resultados [D]:

- Coincidir con la mayoría no da peso. Discrepar no lo quita.
- La nota personal siempre se guarda y se muestra a su autor, cuente o no.
- Ninguna medida es irreversible ni automática para siempre: caduca o la confirma una persona.
- Se valora la **temporada**, la unidad del catálogo. La nota de la serie se calcula y se marca como calculada.
- Una obra dividida ampliamente entre notas altas y bajas se enseña como tal, no como una media de 5.

## 5. Hipótesis

| Clave | Hipótesis [H] | Se descarta si… |
|---|---|---|
| H1 | L1–L5 reducen el efecto de A1–A3 al menos un 80 % frente a L0 | La reducción es menor en la muestra de validación |
| H2 | Los finales de temporada legítimos no se confunden con ataques | Más del 5 % de los picos legítimos quedan retenidos más de 24 h |
| H3 | El peso por cuenta (L3) no perjudica a los nuevos de forma apreciable | La nota de obras con público mayoritariamente nuevo se desvía más de 0,10 |
| H4 | Mirar grupos detecta A5 y A7, que mirar cuentas no ve | No mejora la detección a igual tasa de falsos positivos |
| H5 | En obras con menos de 30 notas, el intervalo dice la verdad | El intervalo del 90 % contiene el valor real menos del 85 % de las veces |
| H6 | Publicar los principios, sin umbrales, no facilita el ataque | El atacante informado consigue más del doble que el ciego |

## 6. Datos sintéticos

No se usarán valoraciones copiadas de otros servicios. Los datos se generan con semilla fija, y su parecido con la realidad es un **supuesto** que
habrá que contrastar cuando haya usuarios.

- **Obras:** calidad oculta, popularidad muy desigual, género, emisión semanal y grado de división de opiniones.
- **Personas:** severidad propia, gustos, constancia, momento de llegada, abandono y tendencia a votar solo lo que gusta.
- **Tiempo:** picos legítimos por estreno, final, viralidad y polémica. Son los **casos difíciles** y deben ser frecuentes.
- **Atacantes:** número de cuentas, antigüedad, dinero, coordinación y conocimiento (ciego, conoce los principios, conoce el código).
- **Tres mundos** con parámetros distintos: comunidad pequeña (5.000 personas), mediana (100.000) y una con gustos muy polarizados. Una regla que
  solo funciona en uno no vale.

La verdad se conoce porque se genera: la calidad oculta, quién ataca y qué nota habría sin ataque. Ningún módulo de detección puede leerla.

## 7. Experimentos

| Clave | Experimento | Compara |
|---|---|---|
| E1 | Mundo sin ataques | Cuánto deforma cada capa una nota honrada |
| E2 | A1 y A2 con 1, 5 y 20 % de votos falsos, en obras de 30, 300 y 3.000 notas | L0 a L5 |
| E3 | A3 y A8 sobre pares de obras rivales | Cambio de nota y de puesto |
| E4 | A4, A5 y A7 con presupuesto creciente | Coste de mover 0,1 puntos |
| E5 | Picos legítimos sin ningún atacante | Votos y personas retenidos por error |
| E6 | Obras con 1 a 50 notas | Error y acierto del intervalo |
| E7 | Trato por grupos: nuevos, poco activos, gustos minoritarios, críticos severos | Peso medio y retenciones de cada grupo |
| E8 | Ataques **escritos después** de congelar el sistema, por alguien que no lo diseñó | Lo que de verdad resiste |

**Orden:** se ajusta con semillas de desarrollo, se congela con huella, se valida con otras semillas y después se ejecuta E8 una sola vez. Es
el método de la PoC 2: una muestra usada para corregir no sirve para medir.

## 8. Métricas y criterios de éxito

Escala de 1 a 10. Los umbrales son una propuesta [D] y se cierran antes de programar.

| Métrica | Éxito | No seguir así |
|---|---|---|
| Desplazamiento a los 7 días, 5 % de votos falsos, ≥ 300 notas | ≤ 0,10 puntos | > 0,30 |
| Lo mismo con 30–299 notas | ≤ 0,25 | > 0,60 |
| Entradas falsas en los 50 primeros puestos | 0 de media por ataque, máximo 1 | ≥ 3 |
| Deformación sin ataque (E1), media por obra | ≤ 0,05 | > 0,15 |
| Votos legítimos con menos de la mitad de su peso | ≤ 1 % | > 5 % |
| Retención errónea más larga | ≤ 72 h | > 7 días |
| Diferencia de retención entre el grupo peor y el mejor tratado | ≤ 1,25 veces | > 2 veces |
| Intervalo del 90 % en obras con pocas notas | Contiene el valor real el 88–92 % de las veces | < 80 % |
| Casos que debe mirar una persona | ≤ 10 por semana en el mundo mediano | > 40 |
| Ataques de E8 por debajo del límite de desplazamiento | ≥ 80 % | < 50 % |

Se publican todos, también los que fallen, con intervalo y por mundo. **La media no oculta al peor caso:** se da siempre el percentil 95.

## 9. Trato justo y transparencia

- **Aviso público** en la obra: «hay votos en revisión», cuántos son y desde cuándo. Nunca quién.
- **Aviso privado** a la persona afectada, con el motivo general y una forma de reclamar que atienda un humano.
- **Registro** de cada retención: regla, fecha, efecto en la nota y desenlace. Permite auditar y deshacer.
- **Principios públicos, umbrales privados.** H6 mide si eso debilita el sistema.
- **Privacidad:** la PoC no usa huella del dispositivo, IP ni contactos. Si las capas no bastan sin esos datos, se dice y se decide aparte.
- **Derecho:** en la UE, quien muestra reseñas debe informar de si comprueba que vienen de usuarios reales, y cómo
  ([Directiva 2019/2161](https://www.legislation.gov.uk/eudr/2019/2161/article/3/data.htm)) [V]. Si además hay que motivar cada restricción según
  el Reglamento de Servicios Digitales depende del tamaño y del tipo de servicio [?]. Lo tiene que ver un abogado.

## 10. Sesgos que puede introducir la propia defensa

| Protección | A quién puede perjudicar | Cómo se vigila |
|---|---|---|
| Acercar a la media (L1) | Obras de nicho | E6, por popularidad |
| Peso por antigüedad (L3) | Recién llegados y regiones que se incorporan tarde | E7 |
| Detección de picos (L4) | Comunidades unidas que votan a la vez | E5 y E7 |
| Estimador robusto (L5) | Minorías con opinión firme | E1 en el mundo polarizado |
| No votar antes del estreno (L2) | Quien vio un pase previo, u obras con la fecha mal | Tasa de fechas dudosas del catálogo |

## 11. Qué necesita de la PoC 2

1. **ID estables** por temporada: una nota no puede perderse cuando dos fichas se fusionan. El catálogo experimental ya redirige los ID antiguos, pero
   falta decidir cómo se **suman dos conjuntos de votos** y qué pasa si después se separan.
2. **Día de estreno fiable** para L2. Con solo el trimestre, la regla será «desde el primer día del trimestre siguiente» o una confirmación manual.
3. **Formato y serie** correctos, para no mezclar notas de una película con las de su serie.
4. **Que no se creen temporadas repetidas.** El cierre de la PoC 2 halló temporadas dadas por ausentes que ya tenían ficha. Dos fichas de la misma temporada **reparten sus
   votos**: cada una tiene menos y es más fácil de manipular. Conviene añadir a los experimentos obras con los votos partidos en dos.

La simulación no usa datos de terceros y, técnicamente, no necesita el catálogo. Aun así, la regla fijada la hace esperar: adelantarla sería **cambiar un criterio después de
ver el resultado**. Solo puede decidirlo el propietario, y habría que dejarlo escrito.

## 12. Entregables y límite

Generador, sistema por capas, tablas de los ocho experimentos, informe y pruebas automáticas. Sin interfaz, cuentas reales ni despliegue.

**Se detiene** si, tras dos revisiones, H2 o H3 siguen sin cumplirse: un sistema que calla a usuarios honrados es peor que una media simple
con un aviso. En ese caso se recomendaría L1 y L2 más revisión humana.
**No demostrará** que los usuarios reales se comporten como los sintéticos. Eso solo lo dirá una prueba con personas.
