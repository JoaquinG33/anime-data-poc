# Doble auditoría con IA: criterios y procedimiento

Escrito el 30-12-2026, **antes de iniciar la auditoría**. Su huella está en `results/poc2/ai_audit_sha256.txt`; si algo cambia, se anota
fuera de este archivo.

**Decisión del propietario.** La revisión por una persona experta se sustituye **provisionalmente** por dos auditorías de IA
independientes: una sesión nueva de Claude y ChatGPT, con el mismo paquete. Sigue sin ser una validación humana y no debe presentarse como tal.

## Qué se compara

Las mismas 120 fichas y las mismas definiciones de [REVIEW_GUIDE.md](REVIEW_GUIDE.md), contra las respuestas originales del agente
(`data/validation/poc2/season_labels_v2.csv`). La comparación usa el código de la revisión humana, `poc2/review.py`, sin cambios.

## Criterios de aprobación

El umbral original es un acuerdo **de al menos el 95 %** con el agente. Se aplica al valor medido, sin redondear.

| | Criterio | Mínimo |
|---|---|---|
| **C1** | Acuerdo en `proposal`, en las 120 fichas | 114 de 120 |
| **C2** | Acuerdo en `proposal`, solo en las 80 fichas con propuesta | 76 de 80 |
| **C3** | Acuerdo en `coverage`, en las 120 fichas | 114 de 120 |

**Se aprueba solo si Claude y ChatGPT cumplen, cada uno por separado, los tres.** No se hace la media ni se elige al mejor.

- C2 no estaba escrito. Se añade porque 40 fichas no tienen propuesta y en ellas `none` es la única respuesta posible: contarlas infla el acuerdo.
- `?` es una respuesta más: frente a cualquier otra, cuenta como desacuerdo.
- Una diferencia cuenta aunque el auditor se equivoque, la ficha sea discutible o Wikidata haya cambiado desde entonces.

## Validez

Antes de comparar, cada auditoría debe tener las 120 respuestas, sin contradicciones, con al menos un enlace por ficha, acceso a la web y sin
haber visto valoraciones previas. **Si una no es válida, no se calcula nada de ninguna.**

- **Error de formato o contradicción:** se pide al mismo auditor que corrija esas filas, citando la regla incumplida y nunca la respuesta esperada.
- **Sin acceso a la web o con respuestas previas a la vista:** se descarta y se repite entera en una sesión nueva.
- Una auditoría válida **no se repite** por su resultado.

## Consecuencias

| Resultado | Qué significa |
|---|---|
| **Aprobada** | La condición de la revisión queda cumplida **de forma provisional**. Empezar la PoC 3 sigue siendo decisión del propietario |
| **No aprobada** | Se mantiene la regla original: corregir la regla de identificación y medir con una muestra nueva. La PoC 3 no empieza |

Las diferencias se pueden estudiar después para entender los fallos, pero resolverlas **no cambia el veredicto**.

## Se publica, pero no decide

- Precisión del sistema, fallos y cobertura según cada auditor.
- Acuerdo entre los dos auditores. Si coinciden entre sí contra la respuesta original, es probable que el error sea de esta.

**Aprobar no significa que el sistema acierte.** El acuerdo mide si las etiquetas son fiables. Según ellas, el sistema ya **no cumple** el 95 %
en la clase B (31 de 38), y esta auditoría no cambia ese veredicto.

## Límites

- Dos IA pueden compartir errores, y una es de la misma familia que el agente que etiquetó. El acuerdo entre ellas vale menos que el de una persona experta.
- Las clases y las etiquetas de la primera ronda **son públicas en GitHub**. El paquete prohíbe consultarlo y no nombra el proyecto, pero no lo impide.
- Los datos del registro propuesto forman parte de la ficha original y dejan ver en qué casos no hay propuesta.
- El tiempo por ficha sigue sin medir: el de una IA no sirve. Se quitan las columnas de minutos.
- 120 fichas dan un margen amplio: 114 aciertos son compatibles con un acuerdo real de entre el 90 y el 98 %.

## Diferencias con la guía humana

Se quitan los minutos y lo que podía condicionar: el umbral, las categorías de error y las menciones al agente. Se añaden `evidence`,
`confidence`, las reglas de independencia y la forma de buscar antes de responder `none`. `other_record` se pide también cuando el registro hallado abarca o solo cubre la obra,
como hizo el agente. Las definiciones son idénticas; una prueba lo comprueba.

## Procedimiento

1. `python -m anime_poc.cli poc2 audit-packet` crea, fuera del repositorio, `deliver/` (lo que se entrega) y `private/` (respuestas y original).
2. Entregar **solo** `season-review.zip` y el texto de `PROMPT.txt`, iguales para ambos, en un chat nuevo sin memoria ni instrucciones personalizadas.
   No abrir a Claude en este repositorio ni en la carpeta de datos: vería las respuestas.
3. Guardar los seis CSV y `declaration.json` de cada uno en `returned/claude/` y `returned/chatgpt/`. No enseñar a uno lo del otro.
4. `python -m anime_poc.cli poc2 audit` comprueba la validez, aplica los criterios y escribe estadísticas en `results/poc2/ai_audit/`.
   Las diferencias ficha a ficha quedan en `private/`.
