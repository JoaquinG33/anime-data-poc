# Dictamen de la fase 2

Fecha: 02-01-2027.

## Fase 2 técnicamente completada, pendiente de validación independiente

El trabajo técnico está hecho y probado. **No se declara completada** porque faltan condiciones obligatorias que ningún programa puede cumplir: la auditoría ciega de la
PoC 2.1, la revisión por una persona experta y la prueba con usuarios.

## Condición por condición

| Condición | Estado | Evidencia |
|---|---|---|
| Inventario de problemas antes de corregir | Cumplida | [CATALOG_AUDIT.md](CATALOG_AUDIT.md) |
| Mejoras medidas con casos no usados para ajustarlas | Cumplida | [ALGORITHM_EVALUATION.md](ALGORITHM_EVALUATION.md): 613 de 613 y 538 de 539 |
| Auditoría recurrente para personas y programas | Cumplida | `python -m anime_project audit --details` |
| Cobertura real con sus límites | Cumplida | [CATALOG_COVERAGE.md](CATALOG_COVERAGE.md) |
| Integridad, recuperación y reproducibilidad | Cumplida | [PHASE_2_VALIDATION.md](PHASE_2_VALIDATION.md) |
| Sin pérdida de datos ni de funciones | Cumplida | 0 fichas perdidas; 300 registros de prueba idénticos tras actualizar |
| Interfaz renovada y comprobada | Cumplida, salvo la prueba con personas | [UI_REFINEMENT.md](UI_REFINEMENT.md) |
| Importar y exportar listas | Cumplida, salvo la prueba con un archivo real | [LIBRARY_IMPORT.md](LIBRARY_IMPORT.md) |
| Segunda revisión crítica | Cumplida, hecha por una IA | [PHASE_2_VALIDATION.md](PHASE_2_VALIDATION.md#segunda-revisión) |
| **Auditoría ciega de la PoC 2.1** | **No cumplida** | El paquete, la clave y los datos de Annict están en otro equipo |
| **Revisión por una persona experta** | **No cumplida** | Una revisión con IA no la sustituye |
| **Prueba con usuarios** | **No cumplida** | [Guía](FIRST_USE_GUIDE.md) preparada, sin resultados |

## Qué se decide

1. **La aplicación adopta las mejoras aceptadas.** Cada una se midió, y la ficha avisa cuando un número se leyó del título.
2. **La regla de la PoC 2.1 sigue sin aprobarse** y el catálogo no la usa. Solo Wikidata alimenta la aplicación.
3. **No se pasa a producto comercial.** De las temporadas posteriores emitidas desde 2020, el 53 % se puede abrir por separado. El [plan](../poc2/PLAN.md) pide el 95 %.
4. **Mejorar las reglas ya no aporta mucho.** Lo que falta no está en Wikidata: hay que completar sus fichas o aprobar otra fuente.

## Qué hace falta para declararla completada

| Por orden | Quién |
|---|---|
| 1. Hacer la auditoría ciega en el equipo que tiene `data/poc2_1/`, según [AUDIT_HOWTO.md](../poc2_1/AUDIT_HOWTO.md) | Propietario y dos auditores |
| 2. Revisar una muestra del catálogo, a ciegas y con tiempo medido. Incluir las 51 temporadas cuyo número o serie se leyó del título | Persona experta en anime |
| 3. Importar una exportación real de MyAnimeList en una copia de prueba | Alguien con cuenta |
| 4. Hacer la prueba de uso con cinco personas | Propietario |
| 5. Autorizar la fusión de la rama y su envío al repositorio | Propietario |

Un resultado malo en 1 no afecta a la aplicación actual. Uno malo en 2, 3 o 4 sí obligaría a corregir antes de seguir.
