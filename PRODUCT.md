# Anime Project

<!-- impeccable:product-schema 1 -->

## Platform

web

## Producto y público

La [PoC 2](docs/poc2/PLAN.md) define la temporada dentro de la serie y la franquicia como unidad del catálogo.
La [carta 3](docs/poc2/LETTERS.md) plantea buscar obras y registrar lo visto. El encargo del 01-01-2027
amplía el alcance de las PoC a una primera aplicación ejecutable en local, con interfaz y persistencia.

**Hipótesis de uso a contrastar.** Una persona hispanohablante recuerda un título, a veces en japonés, y quiere
saber qué temporada vio, qué otras existen y por qué episodio continuar. Otra entrada al mismo flujo consiste en
explorar los estrenos de un año. La prueba decisiva será volver otro día y recuperar el progreso en la temporada
correcta. La utilidad para espectadores todavía requiere observar a personas reales.

## Alcance de la alfa privada

- Explorar, buscar, distinguir versiones, consultar la procedencia y navegar entre temporadas y obras relacionadas.
- Guardar la intención de ver una obra y actualizar episodios vistos en una lista personal local, con nota y fechas opcionales.
- Traer una lista de MyAnimeList desde su archivo y llevarse la propia en un [formato abierto](docs/phase2/LIBRARY_IMPORT.md). Lo que no se
  identifica con seguridad queda pendiente, sin perder datos.
- Presentar las lagunas sin rellenarlas. Una serie sin desglose se identifica como tal. Las fuentes conservan
  sus propios nombres y fechas con su precisión original.
- Decisión delegada para esta versión: navegador, Python y SQLite en un equipo, un perfil local, interfaz en
  español con navegación por teclado y en pantalla pequeña. Los datos de investigación permanecen separados.
- Sin pósteres ni otras imágenes de terceros: cada obra lleva un [rótulo dibujado por el programa](DESIGN.md). Sin textos copiados, cuentas, funciones sociales, recomendaciones, reproducción,
  API pública, venta de datos ni despliegue. Las [condiciones de avance](docs/poc2/DECISION.md) siguen abiertas.

## Principios

1. La identidad de la obra importa más que el número de entradas. Las dudas se conservan para revisión.
2. Se puede comprobar de dónde sale cada dato del catálogo, también cuando se transforma.
3. Reconstruir el catálogo nunca debe borrar ni reasignar en silencio lo que alguien vio.
4. Se debe poder usar la copia local sin una conexión después de instalarla y prepararla.

El [seguimiento](docs/mvp/STATUS.md) y los [criterios fijados antes del desarrollo](docs/mvp/ACCEPTANCE.md)
separan lo que se ha comprobado de lo que queda por validar.
