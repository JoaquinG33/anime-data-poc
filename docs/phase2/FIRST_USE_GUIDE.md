# Guía de evaluación con personas

Para quien observe la sesión. Dura unos 20 minutos por persona. **Todavía no se ha hecho con nadie: aquí no hay resultados.**

## Antes de empezar

- Busca a 5 personas que vean anime y no conozcan el proyecto. Al menos 2 que usen MyAnimeList u otra lista, y al menos 2 que lo usen en el móvil o en una ventana estrecha.
- Usa un perfil vacío para no mezclar listas reales:

```powershell
$env:ANIME_POC_DATA_DIR = "$env:TEMP\anime-evaluacion"
.\start.cmd
```

- La primera vez descarga el catálogo y tarda varios minutos. Hazlo antes de que llegue la persona.
- Di solo esto: «Es un catálogo para saber qué temporada viste y por qué episodio vas. No te evalúo a ti. Piensa en voz alta». No expliques la interfaz.
- Si alguien se atasca más de 2 minutos, anótalo como no completado y pasa a la siguiente tarea.

## Tareas

Léelas tal cual. Cambia los títulos por otros que la persona conozca, si puedes.

| | Di esto | Se completa si |
|---|---|---|
| 1 | «Busca *Attack on Titan* y dime cuántas temporadas ves» | Encuentra la serie y da el número que muestra la página |
| 2 | «Viste 5 episodios de la segunda temporada. Que quede guardado» | La temporada 2 queda en «Viendo» con 5 |
| 3 | «Acabas de ver el sexto» | Pasa a 6, sin sumar de más |
| 4 | «Te equivocaste: no lo viste» | Vuelve a 5, con «Deshacer» o corrigiendo |
| 5 | Cierra el navegador y ábrelo de nuevo. «Sigue por donde ibas» | Llega a la temporada 2 sin buscarla |
| 6 | «Busca una película que te guste y déjala para más tarde» | Queda en «Por ver», o dice que no está |
| 7 | «¿De dónde sale la fecha de estreno de esta ficha?» | Encuentra Wikidata |
| 8 | Solo si tiene una lista: «Trae aquí tu lista» | Importa el archivo y sabe decir qué quedó pendiente |

La tarea 8 usa datos personales: hazla solo si la persona quiere, en su presencia, y borra después la carpeta `%TEMP%\anime-evaluacion`.

## Qué anotar

| Persona | Tarea | Completada (sí, con ayuda, no) | Segundos | Primer error | Qué dijo |
|---|---|---|---|---|---|
| P1 | 1 | | | | |

Al terminar, pregunta:

1. ¿Qué esperabas encontrar y no estaba?
2. ¿En algún momento no supiste si algo se había guardado?
3. El dibujo vertical junto a cada título, ¿qué crees que significa?
4. ¿Hubo algún dato que te pareció equivocado? ¿Cuál?

## Cómo decidir

- **Arreglar antes de seguir:** una tarea de la 1 a la 5 que falle en 2 o más personas, o cualquier caso en que alguien guarde la temporada equivocada sin darse cuenta.
- **Anotar:** lo que moleste a una sola persona.
- Separa los fallos de la interfaz de los del catálogo: una obra que falta no es un problema de diseño.
- No uses nombres reales en las notas. Con 5 personas se encuentran problemas; no se calculan porcentajes.
