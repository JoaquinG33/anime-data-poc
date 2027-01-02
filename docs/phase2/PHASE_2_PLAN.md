# Fase 2: plan y seguimiento

**Terminado el 02-01-2027**, salvo T2, que está bloqueada. Dictamen en [PHASE_2_DECISION.md](PHASE_2_DECISION.md).

Abierto el 01-01-2027. Rama `feature/phase-2`, creada desde `research/catalog-poc-2.1` (`9d1c354`).
Este documento es el punto de reanudación: dice qué se hizo, qué falta y por qué.

## Punto de partida comprobado

| Comprobación | Resultado |
|---|---|
| Pruebas | 464 correctas: 352 de las PoC y 112 de la alfa |
| Auditoría de la copia activa | 8.871 fichas, sin incumplimientos |
| Regresión de búsqueda | 1.851 de 1.851 en la primera página, p95 de 20,8 ms |
| Archivos congelados de la PoC 2.1 | 18 de 18 intactos en el repositorio |
| Entradas congeladas y paquete de auditoría | **No están en este equipo** (9 entradas, paquete y clave) |
| `ANNICT_TOKEN` | No definido. No hay datos de Annict en este equipo |

**Protección.** Copia completa del perfil personal y de los dos catálogos en
`%LOCALAPPDATA%\anime-data-poc\backup-phase2-20270101`, comprobada por huella. El trabajo usa un perfil aparte
en `var/phase2/data`, sin la lista personal (`ANIME_POC_DATA_DIR`).

**Aviso sobre las pruebas.** `%TEMP%\pytest-of-ASUS` pertenece a otro usuario y no se puede leer: hay que pasar
`--basetemp` con una carpeta propia. No es un fallo del código.

## Tareas

Estados: pendiente, en curso, hecho, bloqueado.

| | Tarea | Depende de | Se acepta cuando | Estado |
|---|---|---|---|---|
| T1 | Integridad del experimento de la PoC 2.1 | – | Huellas, separación y material disponible comprobados por programa | Hecho |
| T2 | Auditoría ciega de la PoC 2.1 | T1, paquete | Dos auditorías válidas y arbitraje, según el protocolo | **Bloqueado:** el paquete está en otro equipo |
| T3 | Inventario cuantitativo del catálogo | – | Cada problema con recuento, gravedad e impacto, antes de corregir | Hecho |
| T4 | Auditoría estructural recurrente | T3 | Orden que distingue error, aviso y candidato, reproducible en otro proceso | Hecho |
| T5 | Mejoras del algoritmo | T3 | Hipótesis, medida en desarrollo, comprobación en la mitad apartada y decisión escrita | Hecho |
| T6 | Cobertura | T3 | Cifras con denominador y límites, sin datos de contraste en el catálogo | Hecho: [cobertura](CATALOG_COVERAGE.md) |
| T7 | Arquitectura y fallos simulados | – | Escenarios probados en copias; lista personal intacta | Hecho: [validación](PHASE_2_VALIDATION.md) |
| T8 | Interfaz | – | Flujo de seis pasos sin instrucciones, siete anchos, sin infracciones automáticas | Hecho, sin probar con personas: [interfaz](UI_REFINEMENT.md) |
| T9 | Segunda auditoría | T3–T8 | Revisión crítica propia e independiente, hallazgos resueltos o anotados | Hecho: [segunda revisión](PHASE_2_VALIDATION.md#segunda-revisión) |
| T11 | Importar bibliotecas externas y exportar la propia (pedido durante la sesión) | T5, T8 | Archivo de MyAnimeList importado con vista previa, sin duplicados ni pérdidas; formato abierto de exportación | Hecho, sin probar con un archivo real: [importación](LIBRARY_IMPORT.md) |
| T10 | Documentos y dictamen | Todo | Los entregables describen el estado real | Hecho |

## Reglas de trabajo para T5

- Se ajusta solo con la mitad de **desarrollo** que define [`split.py`](../../src/anime_poc/poc21/split.py). De la otra
  mitad solo se leen recuentos, y solo después de fijar la regla.
- No se toca ningún archivo de `results/poc2_1/frozen_sha256.txt`.
- Una mejora que no supere su umbral queda como candidata, fuera de la aplicación.
