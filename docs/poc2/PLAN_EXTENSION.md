# PoC 2: plan de la ampliación

Escrito el 30-12-2026 con la descarga de Annict **en marcha y sin haber medido la calidad de sus datos**. Solo se habían visto seis páginas,
para comprobar la paginación. La huella SHA-256 está en `results/poc2/plan_extension_sha256.txt`. [PLAN.md](PLAN.md) sigue congelado y
**sus criterios no cambian**; estos se añaden. Los cambios posteriores se anotan en [EXTENSION.md](EXTENSION.md#desviaciones).

Marcas: **[V]** recuento, **[M]** medido en una muestra o frente a una lista, **[E]** estimación, **[S]** simulado, **[H]** hipótesis,
**[?]** sin verificar.

## Reglas comunes

- **Etiqueta un agente de IA.** Ninguna de estas etiquetas cuenta como validación humana. La condición de la persona experta sigue pendiente.
- **Desarrollo y validación separados.** Una regla se ajusta con la muestra de desarrollo, se congela (huella del código) y solo entonces se sortea
  la de validación. Si después cambia, hace falta otra muestra.
- **Etiquetado ciego:** la hoja junta en orden aleatorio los candidatos de todas las reglas, sin decir cuál eligió cada una.
- Las fuentes de medición (しょぼいカレンダー, arm, anime-offline-database) no alimentan el catálogo.

## X1. Copia completa de Annict

**Éxito:** todos los rangos de ID leídos una vez; ningún ID repetido; ninguna obra vista con el método antiguo ausente en el nuevo; y una segunda
ejecución que no repite peticiones.
Los ID del mapa público que no aparezcan se cuentan y se explican.

## X2. Calidad de Annict

**Criterio original, sin cambios:** ≥ 95 % de presencia en la TV de 2020–2026 y ≥ 95 % con título, tipo y **día** de estreno. El resultado con
trimestre se da aparte y no sustituye al criterio.
Además, sin umbral: presencia por época, año y formato; completitud por campo; acuerdo de fecha, episodios, título y tipo con しょぼいカレンダー,
Wikidata y MADB; ID externos repetidos o contradictorios; fichas que abarcan varias temporadas; primeras emisiones que son reposiciones.

## X3. Catálogo experimental (MADB + Wikidata + Annict)

| Métrica | Criterio |
|---|---|
| Precisión de las fusiones con Annict, 200 pares al azar | ≥ 98 %, el objetivo de la PoC 1 |
| Título japonés, día de estreno y tipo | ≥ 90 %, el objetivo de la PoC 1; se da también desde 2020 y por formato |
| Procedencia | 100 % de los valores con proveedor, campo y licencia |
| Reconstrucción desde cero | Contenido idéntico |
| ID internos | Ninguno cambia al reconstruir; ante fusiones y bajas en origen, el 100 % de los ID antiguos lleva a una ficha o a una baja explicada |

Los duplicados que queden se estiman en una muestra. No tienen umbral, pero se publican.

## X4. Identificación de la obra cuando falta la temporada

- **Punto de partida:** 33 de 38 obras bien (87 %) y 31 de 38 respuestas del todo correctas (82 %).
- **Desarrollo:** las 120 filas conocidas y casos de 2005–2019. **Validación:** temporadas de 2020–2026 que no estén entre esas 120.
- **Métrica principal:** precisión de lo que el sistema **afirma**. **Éxito:** ≥ 95 %. Se da también cuántos casos deja sin afirmar: abstenerse
  siempre daría un 100 % inútil.
- La regla antigua y la nueva se miden sobre las mismas filas.

## X5. Resistencia

Datos ausentes o contradictorios, respuesta parcial, interrupción, cambio de ID, fusión y baja en origen, texto dañado, duplicación masiva,
proveedor caído y cambio de formato. **Éxito:** en todos se conservan los datos consolidados y hay un camino de vuelta probado. Un fallo
encontrado se publica aunque se corrija.

## X6. Doce meses de mantenimiento

Dos partes que no se mezclan: **historia real** (cambios fechados de Wikidata, altas por fecha) y **escenarios sintéticos**.
**Aceptable:** ≤ 10 h/semana en el caso central, el criterio original. Los minutos por revisión siguen siendo un supuesto.

## X7. Comparación con el sector

Universo: anime-offline-database, separando origen y contenido como en el cierre de E2. Por formato, sobre obras japonesas con historia desde 2020:

| Lectura | Presencia | Título, tipo y fecha, sobre lo presente |
|---|---|---|
| **Compite** | ≥ 95 % | ≥ 90 % |
| **Aceptable, avisando** | 85–95 % | ≥ 75 % |
| **No incluir todavía** | < 85 % | o < 75 % |
