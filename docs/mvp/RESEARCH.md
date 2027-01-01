# Validaciones que siguen abiertas

La [decisión de la PoC 2](../poc2/DECISION.md) sigue siendo **continuar con condiciones**. El encargo
permite probar las piezas independientes de la alfa. No aporta credenciales ni sustituye a la persona
especialista. El 98,8 % de la PoC 2 combina la línea base con mapas de identificadores. No se ha
confirmado con datos de la API. Tampoco corresponde a las 8.871 fichas de esta aplicación.

## Revisión ciega de 120 fichas

**Estado al 01-01-2027.** Hay una hoja privada disponible en
`%LOCALAPPDATA%\anime-data-poc\data\mvp-validation\review_packet.csv` en el equipo de trabajo.
Si se configuró `ANIME_POC_DATA_DIR`, la carpeta `mvp-validation` cuelga de esa ruta.
No se envió a ninguna persona. Veredicto, minutos y notas están en blanco en las 120 filas.

La [guía de revisión](../poc2/REVIEW_GUIDE.md) explica las clases y cómo medir el tiempo real.
La persona experta necesita leer japonés y conocer anime. Debe recibir solo la guía y una copia privada de
la hoja, sin decisiones del sistema ni respuestas anteriores. Conservar el orden mezclado y los identificadores.
Importar como CSV UTF-8 y desactivar la conversión automática de texto en fechas o fórmulas. Guardar las
respuestas en un archivo aparte, por ejemplo `review_completed.csv`. No publicar la hoja.

Desde el entorno de [desarrollo](DEVELOPMENT.md), tras una revisión real, ejecutar

```powershell
$folder = Join-Path $env:LOCALAPPDATA 'anime-data-poc\data\mvp-validation'
.\.venv\Scripts\python.exe scripts\check_research.py review "$folder\review_completed.csv"
```

La orden exige la lista completa, sin identificadores repetidos ni sustituciones, con veredictos A, B, C o ?
y minutos positivos finitos. Solo entonces lee las etiquetas previas. Devuelve datos agregados sin títulos
ni notas. Separa el acuerdo con el agente del acierto del sistema por clase predicha. Las dudas se reportan
y permanecen en el denominador. También indica si faltan notas y resume el tiempo observado. Antes de
interpretarlo hay que revisar las dudas y evidencias.

El [plan](../poc2/PLAN.md) exige al menos **38 aciertos de cada 40** en cada clase. La guía pide además
revisar las reglas si el acuerdo con el agente es menor al 95 %. En ese caso, medir cualquier cambio con una
muestra nueva. Los 120 casos son estratificados. Su media simple de aciertos no estima la cobertura de
toda la población. El tiempo medio por ficha tampoco representa todas las tareas de mantenimiento.
Actualizar los supuestos de [costes](../poc2/OPERATIONS.md) solo donde el trabajo sea comparable.

### Desviaciones del plan

La copia original de las descargas de diciembre no estaba instalada en este equipo. Para conservar la
selección, `scripts/check_research.py packet` aplica `review_sample` a la tabla publicada por la PoC 2.
Verifica la huella de la tabla y la de los identificadores ordenados antes de reconstruir la hoja. Son los
mismos 120 identificadores de la muestra congelada, 40 por clase. El generador no necesita abrir las
respuestas del agente. Utiliza el mismo orden aleatorio con semilla 0 para mezclar la salida.

- Se recuperaron los datos de emisión de しょぼいカレンダー para esos identificadores, en dos lotes
  secuenciales con el intervalo original. Solo sirven para esta comprobación.
- Se conservaron las referencias a las 67 candidatas de Wikidata, las 13 de MADB y las 40 filas sin
  candidata. MADB procede de la versión 1.2.23. Los títulos y fechas de Wikidata proceden de la copia
  procesada el 01-01-2027. Los textos actuales podrían diferir de los del 30-12-2026.
- Hay 120 títulos y meses de emisión, 114 filas con un número de episodios observado, 80 enlaces a
  candidatas, 79 títulos de candidata y 77 fechas. Los campos ausentes quedan vacíos.
- La hoja en blanco tiene SHA-256
  `c69e0d4fc0658b52cad038ad994f13eedcb5d8e1defd639581c71af6fc565923`. La huella de los identificadores
  es `b4128b916833a4552573bd6b0ac7564abc6fa69b9c6263022fd637cced3672d0`.
  Se comprobó que un segundo intento de creación no la modifica.

Para crearla en otro equipo después de `prepare`, con el repositorio y sus resultados de referencia presentes,
usa `.\.venv\Scripts\python.exe scripts\check_research.py packet`. No se sobrescribe una hoja existente.
Esta ayuda es complementaria al procedimiento histórico `python -m anime_poc.cli poc2 packet`. No se cambió
ningún criterio ni se recalcularon las métricas publicadas.

## Datos reales de Annict

**Medido el 01-01-2027** con la copia de la API del 30-12-2026 (18.106 obras), sin nuevas peticiones.

| Sobre las 1.840 emisiones | Recuento | Porcentaje | ¿≥ 95 %? |
|---|---:|---:|---|
| Enlace directo e inequívoco | 1.803 | 97,99 % | Sí |
| Con título, formato y fecha | 1.803 | 97,99 % | Sí |
| Con título, formato y **día exacto** | 1.747 | 94,95 % | No, por una |
| Con los tres campos y formato TV | 1.705 | 92,66 % | No |
| Sin enlace | 25 | 1,36 % | – |
| Enlace ambiguo | 12 | 0,65 % | – |

Los dos mínimos del dictamen se alcanzan si basta el año como fecha. Si se exige el día, falta una emisión.
La [ampliación de la PoC 2](../poc2/EXTENSION.md) da un 98,6 % de presencia y un 96,8 % de fichas completas con
otro método: el segundo porcentaje se calcula sobre las temporadas presentes, no sobre las 1.840.
Siguen sin revisarse la identidad de los enlaces y los casos ambiguos.

### Método

Sin `ANNICT_TOKEN` ni copia autorizada no se puede repetir la medición. El adaptador se usa
solo por API. No se consulta la web ni se exponen datos en la aplicación. No instalar un token en el
código ni escribirlo en una orden que pueda quedar en el historial. Con la variable proporcionada por el
titular en un entorno privado, las órdenes son

```powershell
.\.venv\Scripts\python.exe -m anime_poc.cli ingest annict
if ($LASTEXITCODE -eq 0) {
    .\.venv\Scripts\python.exe scripts\check_research.py annict
}
```

El primer comando actualiza la base privada de investigación por API. El segundo trabaja sin red,
sobre los **1.840** identificadores de emisión de TV de 2020 a 2026 en la tabla congelada.
Mide referencias directas `syobocalTid` de una sola obra por identificador y un solo identificador por
obra. Separa los vínculos ambiguos y las ausencias de vínculo. Un vínculo ausente no prueba que falte
la temporada. Un identificador por sí solo tampoco confirma el alcance.

Se informan título de `title`, formato conocido de `media` y fecha de `programs.startedAt` en Japón
o año de `seasonYear` con su precisión real. Se distingue el conjunto de tres campos, el subconjunto
con día exacto y el de formato TV. Se muestran porcentajes sobre todas las 1.840 emisiones. El umbral
se comprueba con enteros antes de redondear. Los dos mínimos del dictamen son 95 % de presencia
y 95 % con los tres campos, al menos 1.748 de 1.840 en cada caso.

Los recuentos directos son un diagnóstico de la copia, condicionado por la colaboración entre fuentes.
Habrá que comprobar identidades, precisión y casos sin enlace antes de cerrar E3 o recomputar la
cobertura combinada. No usar las respuestas para entrenar modelos ni distribuir la base. No se ha
incorporado Annict a la aplicación.

## Decisiones posteriores

1. Realizar ambas comprobaciones y documentar diferencias respecto de la base histórica. Mantener
   separados los resultados de TV, ONA y especiales.
2. Probar con espectadores si pueden identificar la temporada y retomar el episodio correcto, sin
   ayuda, tras un reinicio. Registrar errores de identificación y dudas con series sin desglose.
3. Revisar el coste de trabajo humano frente a las diez horas semanales del plan y volver al
   [dictamen](../poc2/DECISION.md). Antes de cualquier lanzamiento, resolver los derechos de imágenes,
   las condiciones comerciales y la revisión jurídica. El diseño actual prescinde de pósteres.
