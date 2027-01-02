# Seguimiento de Anime Project

## Fase 2, al 02-01-2027

**Técnicamente completada, pendiente de validación independiente**, en la rama local `feature/phase-2`. Ver el [dictamen](../phase2/PHASE_2_DECISION.md).

| | Antes | Ahora |
|---|---:|---:|
| Fichas / temporadas | 8.871 / 1.303 | 8.951 / 1.376 |
| Fichas ocultas por dudas | 530 | 450 |
| Errores de estructura | 0 | 0 |
| Estados de la lista | 3 | 5, con nota y fechas |
| Importar y exportar | No | MyAnimeList y formato abierto |

- **Interfaz nueva**, comprobada en tres navegadores y siete anchos. Nadie ajeno la ha probado.
- **La lista se adapta sola** la primera vez que se abre esta versión, con copia previa. Para volver a una copia: `python -m anime_project restore-list`.
- **Bloqueado en este equipo:** la auditoría ciega de la PoC 2.1. Falta su material.

**Siguiente, por orden:**

1. Auditoría ciega, en el equipo que tiene `data/poc2_1/`.
2. Importar una exportación real de MyAnimeList, en una copia de prueba.
3. Cinco personas con la [guía de evaluación](../phase2/FIRST_USE_GUIDE.md).
4. Revisión de una muestra por una persona experta.

Lo que sigue es el registro de la primera entrega.

## Estado al 01-01-2027

**Alfa local 0.2.0a1 verificada** en `feature/local-mvp`. Se puede buscar, distinguir temporadas y
registrar lo visto. Las condiciones de viabilidad comercial siguen abiertas. Ver
[informe de aceptación](VALIDATION.md) y [manual de uso](USAGE.md).

El origen solo tiene `research/catalog-poc-2` en `83c1c11`.
Se creó `develop` local en ese punto y se abrió una rama específica. El árbol inicial estaba limpio.
No hay otras ramas remotas ni incidencias con requisitos adicionales. El encargo amplía las PoC a una
alfa privada con interfaz y autoriza commits locales. No hay autorización para publicar ni fusionar.

**Integración posterior.** La alfa se unió el mismo día al trabajo de la PoC 2.1 en `research/catalog-poc-2.1`.
Se volvió a comprobar con datos reales. Ver [Integración con la PoC 2.1](VALIDATION.md#integración-con-la-poc-21).
Lo que sigue es el registro de la entrega original, salvo las secciones finales.

## Ruta crítica

| Hito | Depende de | Salida | Estado |
|---|---|---|---|
| H0. Contexto | Base de la PoC 2 | [Producto](../../PRODUCT.md) y [criterios](ACCEPTANCE.md) | Hecho |
| H1. Catálogo | H0, acceso a Wikidata | Datos privados, orden conservador, auditoría y recuperación | Hecho |
| H2. Consulta y registro | H1 | Búsqueda, detalle, relaciones y progreso persistente | Hecho |
| H3. Interfaz | H2 | Explorar, consultar y retomar desde el navegador | Hecho |
| H4. Verificación | H1–H3 | Pruebas, instalación limpia y revisión de la experiencia | Hecho |
| H5. Entrega | H4 | Manual, resultados contrastables y copia local recuperable | Hecho |

En paralelo se puede preparar la evaluación pendiente. Ningún hito local cambia el dictamen de la PoC 2.

## Evidencia y decisiones

- Lectura de las dos PoC, sus decisiones, metodología, licencias, modelo, resultados, scripts y pruebas.
  El plan y los casos congelados coinciden con las dos huellas publicadas. No se reutilizan etiquetas para ajustar.
- La referencia local original no estaba instalada. Se creó un entorno virtual con Python 3.12.14.
  Antes de los cambios, `python -m pytest` dio **145 pruebas correctas**.
- Wikidata aporta todas las obras recientes de la base y permite trabajar sin uniones nuevas. Para esta
  etapa se evita incorporar la cola histórica de MADB y los problemas de alcance de TVmaze. Las fuentes
  de contraste de la investigación nunca se usan para poblar la aplicación.
- Para esta prueba de un solo usuario se eligieron renderizado en el servidor local, SQLite y una base
  de progreso aparte. Las decisiones de alcance están en [PRODUCT.md](../../PRODUCT.md).
- H1. WDQS v2 produjo 9.401 registros. La relectura de entidades reparó 5. Pedir a la vez etiquetas y
  alias en español agotaba 25 s por lote. Se interrumpió esa prueba. Por separado, el primer lote de
  400 tardó 1,2 y 0,5 s respectivamente. La ingesta posterior reutilizó la caché.
- Se mantuvieron 8.871 fichas, con 1.171 series recientes y 1.303 temporadas explícitas (406 recientes).
  Del total, 6.970 tienen fecha de día y 5.140 un recuento de episodios no disputado. Un primer ensayo
  falló por una columna SQL ambigua en la auditoría. Se corrigió antes de activar la primera copia.
  Al detectar seis recuentos contradictorios se conservaron sus valores por separado. Cinco corresponden
  a fichas visibles. Esta decisión de presentación no altera las reglas ni métricas de la PoC.
- Tras H1, 163 pruebas pasaron sin red. La auditoría completa detectó tres grupos con título, tipo y
  fecha exacta repetidos. Se conservan como candidatos para revisión. No se hizo ninguna fusión.
- La revisión automática bloqueó el primer commit local al considerar que faltaba autorización explícita
  según `AGENTS.md`, pese al encargo adjunto. Quedan el árbol de trabajo y copias locales acumulativas de
  los cambios de cada hito en `var/checkpoints/`, fuera del control de versiones.
- H2. Registro separado en `library.sqlite` con revisión de escritura y control de alcance. Se comprobó
  que una ficha desaparecida sigue en la lista y recupera el progreso cuando reaparece. 189 pruebas
  pasaron sin red. En 30 consultas por operación sobre el catálogo real con lista vacía, el p95 fue
  50,83 ms para búsqueda, 3,19 ms para filtros y 2,88 ms para detalle. No incluye navegador ni red.
- H3. La primera prueba HTTP real detectó que Chrome enviaba un origen nulo al guardar por la política
  de referencia. Se corrigió con `same-origin` sin admitir orígenes nulos o ajenos. Se corrigieron
  la etiqueta accesible del botón de avance y la posición del aviso de guardado en móvil.
- La revisión visual señaló una serie con una temporada posterior al final declarado. Se extendió la
  verificación al conjunto. Hay 21 series con estrenos posteriores y 29 al considerar también los finales
  de las temporadas. Otras comprobaciones detectaron 15 con alguna temporada anterior al inicio y 21
  con suma de episodios superior al total. Los grupos pueden solaparse. Se advierte la diferencia con
  precisión compartida, sin inventar fechas, descartar registros ni cambiar la evaluación de las PoC.
- 223 pruebas sin red pasaron al cerrar H3. Playwright con Chrome recorrió 55 vistas, con 14 envíos
  y 28 comprobaciones axe sin infracciones automáticas, sin solicitudes externas ni errores de JavaScript.
  El veredicto visual posterior fue **ship** para la corrección de fechas a 1280 y 360 px. Es una
  revisión de interfaz, no una evaluación de calidad por una persona experta.
- H4. La prueba de instalación creó dos perfiles independientes de desarrollo y de paquete. Con la
  caché real como única entrada del segundo se regeneró la misma huella sin red y se recuperó el
  avance tras reconstruir y reiniciar. Se añadieron comprobaciones de metadatos dañados y recuperación
  de una copia completa, sin tocar la base personal. Cuatro escrituras simultáneas con una revisión
  común produjeron un solo avance.
- Un pase aislado de red descubrió un fallo intermitente de la prueba original de caché. Si la hora del
  archivo se adelantaba al reloj del proceso, la vigencia cero podía reutilizarlo. Se corrigió el caso
  explícito de caducidad para GET y POST. Se conservaron la caché habitual y los intervalos. La suite
  completa pasó con 258 pruebas y conexiones salientes bloqueadas.
- Se corrigió el tratamiento de títulos largos y de los sufijos que forman parte de un nombre real.
  Las 1.851 consultas de regresión encontraron la ficha en la primera página. El p95 de la mezcla
  ordinaria fue 26,79 ms para búsqueda, 2,85 ms para filtros y 0,99 ms para detalle.
- Se ajustó el foco inicial en WebKit y el cierre de conexiones del servidor temporal en Firefox.
  Chrome, Firefox y WebKit completaron el mismo recorrido con y sin JavaScript. Hubo 55 vistas y
  28 análisis automáticos de accesibilidad en cada motor. Los resultados no sustituyen a usuarios reales.
- En paralelo se reconstruyó la hoja privada de 120 filas y se comprobó que seguía sin respuestas y
  no se podía sobrescribir. Se dejó un medidor para la API de Annict separado de la aplicación.
  Las condiciones y los cambios de procedencia se detallan en [RESEARCH.md](RESEARCH.md).

- H5. Se verificó la distribución en otro entorno limpio con instalación desde ruedas locales,
  `pip check` y dos arranques. Pasaron la comprobación de archivos del paquete, el análisis de los
  cambios y las pruebas sin conexión. Quedan 17 avisos de Ruff en archivos anteriores sin modificar.
- La primera prueba desde el ZIP pasó con `python -m pytest`. El lanzador directo de pytest y el
  intérprete en modo aislado no encontraban `scripts/`. Se hizo explícita la raíz junto a `src` en
  la configuración de pruebas. Los dos modos pasaron las 258 pruebas al repetirlos. El cambio no
  afecta al paquete instalado ni a la aplicación.

## Reanudar o recuperar el trabajo

En la carpeta actual se puede ejecutar `start.cmd` y seguir la [guía de uso](USAGE.md).
El código está en Git: la entrega original es `408f076`, en `feature/local-mvp`, y la versión integrada con la
PoC 2.1 está en `research/catalog-poc-2.1`. Las carpetas de `var/` citadas abajo solo existen en el equipo
donde se preparó la entrega.

- `var/Anime-Project-0.2.0a1.zip` contiene el árbol de entrega sin historial, entornos, descargas,
  perfiles, credenciales ni capturas. Para una instalación limpia, descomprimir en otra carpeta
  y seguir las instrucciones del `README.md` incluido.
- `var/checkpoints/` conserva los cambios acumulados de cada hito respecto de la base.
  El último es `06-delivery.zip`. Para recuperarlo por separado, usar una copia limpia de la base
  en otra carpeta y aplicar allí el contenido del ZIP. No mezclarlo con cambios posteriores.
- `var/wheels/` contiene el paquete y sus dependencias de ejecución para este entorno.
  El [manual de desarrollo](DEVELOPMENT.md) explica la prueba de instalación y los navegadores.
- La lista y la copia del catálogo se respaldan por separado según el [manual de uso](USAGE.md).
  Las copias del proyecto en el mismo equipo no protegen frente a una pérdida de disco.

## Riesgos y siguientes acciones, por orden de prioridad

1. Hacer la [auditoría ciega de la PoC 2.1](../poc2_1/AUDIT_HOWTO.md) y encargar a una persona experta la
   revisión ciega y cronometrada. Las [órdenes de comprobación](RESEARCH.md) están listas. Annict ya se midió. No entrenar ni ajustar con los casos reservados.
2. Observar a espectadores buscando una temporada y retomando el episodio después de un reinicio.
   Incluir series sin desglose y nombres similares. Separar problemas del buscador y del catálogo.
3. Contrastar el trabajo semanal con el presupuesto y volver a la [decisión de investigación](../poc2/DECISION.md)
   con esas evidencias. No convertir las estimaciones basadas en ID en cifras de cobertura demostrada.
4. Mantener el uso privado mientras sigan abiertos los derechos de imágenes y la evaluación jurídica.
   No se ha publicado, enviado correspondencia, fusionado ni subido el trabajo.
