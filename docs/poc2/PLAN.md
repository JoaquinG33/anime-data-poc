# PoC 2: plan experimental

Escrito el 30-12-2026, **antes de ejecutar los experimentos**. La huella SHA-256 de este archivo está en
`results/poc2/plan_sha256.txt`. Los cambios posteriores se anotan solo en [RESULTS.md](RESULTS.md#desviaciones-del-plan).

**Pregunta.** ¿Es viable construir y mantener un catálogo competitivo de anime para un producto comercial?

**Marcas.** **[V]** recuento o lectura directa; **[M]** medido en una muestra o frente a una lista; **[E]** estimación;
**[H]** hipótesis; **[?]** sin verificar.

## Decisiones de producto que condicionan el diseño

- Sin API pública ni venta de datos.
- La unidad principal es la **temporada**, agrupada en series y franquicias.
- La alfa privada puede no tener pósteres; el lanzamiento comercial sí los necesita.
- La validación combina automatismos y revisión humana especializada.

## Lo que ya sabíamos al escribir el plan

- La línea base es la PoC 1, sin cambios: `results/` y los datos con las huellas de `results/inputs.json`.
- La API de Annict responde 401 sin token. Sus condiciones obligan a usar la API para todo lo que esta ofrece (art. 8),
  así que **no se obtendrán datos de su web**.
- Habíamos visto el recuento publicado por dos mapas de identificadores y dos fichas de しょぼいカレンダー.

## Fuentes de medición

| Fuente | Papel | Límite |
|---|---|---|
| しょぼいカレンダー | Lista de contraste de TV japonesa, con una ficha por temporada. Independiente de Wikipedia | Solo TV. No indica condiciones comerciales: se usa para medir, no para el catálogo |
| `arm` (MIT) y AnimeAPI (ODbL) | Saber qué obras tiene Annict sin acceder a Annict | Dan un **mínimo**: que falte un ID no prueba que falte la obra |
| anime-offline-database (ODbL) | Tamaño de los catálogos rivales por año y tipo | Archivada en julio de 2026. Incluye obras no japonesas |
| MADB y Wikidata | Catálogo base | Ver PoC 1 |
| TVmaze | Secundaria y experimental: fuera de todas las métricas principales | – |

## Experimentos, métricas y criterios

### E1. Cobertura de la línea base por temporadas
Cada ficha de TV de しょぼいカレンダー se clasifica frente a MADB + Wikidata:
- **A, temporada:** hay un registro propio que empieza el mismo mes (±1).
- **B, solo la serie:** se conoce la obra, pero no esa temporada.
- **C, desconocida.**

Métrica principal: % de A en 2020–2026. Secundarias: A+B, y lo mismo por época desde los años sesenta.
Control: revisión manual de 40 fichas al azar de cada clase desde 2020. **Válido si** acierta ≥ 95 % en cada clase.

### E2. Aportación potencial de Annict
- **Presencia:** % de fichas de しょぼいカレンダー con ID de Annict en los mapas.
- **Mejora:** % de A + (B o C con ID de Annict), frente al % de A.
- **Otros tipos:** % de películas, OVA, ONA y especiales del universo rival que tienen Wikidata y Annict.

**Éxito:** al menos 10 puntos de mejora en TV desde 2020 y ≥ 95 % combinado.

### E3. Adaptador de Annict
Adaptador real, probado con respuestas sintéticas y excluible como los demás. La calidad de sus campos solo puede medirse
con un token: queda preparada y **pendiente**.

### E4. Modelo de datos
- **Expresividad:** al menos 20 casos reales difíciles, con las respuestas esperadas escritas antes de cargarlos.
  **Éxito:** el 100 % se representa sin violar reglas y responde bien a sus preguntas.
- **Extracción automática:** % de temporadas de Wikidata con serie, con orden y con franquicia.
  **Éxito:** ≥ 90 % con serie y ≥ 80 % con orden. Si no, ese trabajo es manual y entra en los costes.

### E5. Nuevo servicio SPARQL de Wikidata
Ingesta completa con el servicio antiguo y con el nuevo, seguidas. **Éxito:** ≥ 99,5 % de elementos y de valores iguales, y un tiempo no
superior al doble. Además, comprobar una vía de reserva que no use SPARQL.

### E6. Cambios y actualización incremental
- Qué cambia en 30 y 365 días en 200 elementos de Wikidata al azar, por atributo.
- Diferencias reales entre versiones de MADB.
- Actualizador incremental con registro de cambios, bajas y freno de seguridad.
  **Éxito:** el resultado incremental es idéntico a una carga completa.

### E7. Recuperación ante fallos
Fallos provocados: error del servidor, respuesta cortada, proceso interrumpido y borrado masivo en origen.
**Éxito:** en todos se conservan los últimos datos buenos y se reanuda sin repetir lo ya descargado.

### E8. Costes e intervención humana
Modelo con entradas medidas (volúmenes, tiempos, cambios) y supuestos separados (minutos por revisión, tarifas), en tres
escenarios. **Aceptable:** ≤ 10 horas humanas a la semana en régimen normal.

### E9. Imágenes y derechos
Para cada vía, cuatro preguntas separadas: acceso técnico, almacenamiento, exhibición comercial y redistribución.
**Éxito:** al menos una vía con las tres primeras permitidas por escrito. Se preparan cartas; **no se envían**.

## Criterios de la recomendación final

| | Continuar | Continuar con condiciones | Replantear |
|---|---|---|---|
| Temporadas de TV 2020–2026 en fuentes con uso comercial claro | ≥ 95 % | 85–95 %, o ≥ 95 % sin confirmar con datos reales | < 85 % |
| Modelo | Resuelve todos los casos | Fallos corregibles | No puede representarlos |
| Mantenimiento | ≤ 10 h/semana | 10–40 h/semana | > 40 h/semana |
| Imágenes | Vía autorizada por escrito | Vía identificada, sin confirmar | Ninguna vía |

El resultado global es el de la **peor** fila.

## Límites conocidos de antemano

- Etiqueta y revisa un agente de IA. Se entrega material para que lo contraste una persona experta.
- Sin token de Annict no se puede medir la calidad de sus datos.
- No hay lista independiente para películas, OVA y ONA.
- Nada de esto es asesoramiento jurídico.
