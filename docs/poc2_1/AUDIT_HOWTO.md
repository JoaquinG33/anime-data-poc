# Auditoría ciega: pasos para el propietario

670 fichas (464 directas y 206 inversas, con 20 controles ocultos) en **35 lotes** de 20 como máximo. Claude y GPT reciben **el mismo paquete**. Gemini solo interviene después.

Carpeta de trabajo: `%LOCALAPPDATA%\anime-data-poc\data\poc2_1\audit\`

| Carpeta | Uso |
|---|---|
| `deliver\` | Lo único que se entrega a un auditor |
| `returned\claude\`, `returned\gpt\`, `returned\gemini\` | Donde guardas sus respuestas |
| `private\` | **No la abras ni la compartas:** contiene la clave |

## Antes de empezar

- Usa el **chat web** de cada servicio, no una herramienta con acceso a este ordenador: vería el repositorio, la clave o lo del otro.
- Conversación **nueva, fuera de cualquier proyecto y sin memoria** (chat temporal o de incógnito, o la memoria desactivada). Tus conversaciones previas hablan de esta PoC.
- Activa la **búsqueda web** y elige el modelo más capaz que tengas. Anota su nombre exacto y no lo cambies a mitad.
- **No le digas** qué esperas, qué respondió otro ni que hay controles. No comentes si una respuesta te parece bien o mal.
- No hagas de auditor en la sesión de Claude Code que preparó esto.

## Pasos 1 y 2: Claude y GPT

En cualquier orden, o a la vez en ventanas separadas.

1. Adjunta `INSTRUCTIONS.md` y `cases\forward_01.csv`, de `deliver\season-identity-audit\`. Pega:

   > Eres un auditor independiente. Lee INSTRUCTIONS.md completo y aplícalo. Busca en la web cada caso; no respondas de memoria. Resuelve solo el lote adjunto y devuélveme el CSV
   > de respuestas completo, con la cabecera que indican las instrucciones y una fila por caso, como archivo descargable o en un bloque de código. Si no tienes acceso a la web, detente y dímelo.

2. Adjunta también `answers\forward_01.csv`: es la plantilla con las columnas exactas.
3. Guarda la respuesta como `returned\claude\forward_01.csv` (o `returned\gpt\…`), en UTF-8.
4. Para cada lote siguiente, adjunta el caso y su plantilla, y pega:

   > Siguiente lote. Mismas instrucciones: busca cada caso en la web y devuelve el CSV completo.

5. Sigue con `forward_02` a `forward_24` y `reverse_01` a `reverse_11`. **Cada cinco lotes, abre otra conversación** igual que la primera y vuelve a adjuntar `INSTRUCTIONS.md`: en las largas se
   pierden las normas.
6. Al terminar, pide `declaration.json` con la plantilla del paquete y guárdalo en la misma carpeta:

   > Has terminado. Rellena declaration.json con sinceridad, aunque invalide la auditoría.

   Si usaste varias conversaciones, pregunta en todas y guarda la peor respuesta.

7. Comprueba, desde la carpeta del repositorio:

   ```powershell
   & "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe" -m anime_poc.cli poc21 check claude
   ```

   ```powershell
   & "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe" -m anime_poc.cli poc21 check gpt
   ```

| `state` | Qué hacer |
|---|---|
| `valid` | Nada más con ese modelo |
| `to_correct` | Copia al **mismo** modelo los avisos de `faults` de sus filas, con el lote y su plantilla, y pide que las revise. Los avisos no revelan la respuesta. Reemplaza el archivo y repite |
| `repeat_in_a_new_session` | No es válida. Mueve sus archivos a otra carpeta y empieza de nuevo. **No le digas en qué falló** |

No corrijas tú ninguna respuesta. Puedes ejecutar `check` con la auditoría a medias: los casos que falten saldrán como `no answer`.

## Paso 3: Gemini

Solo cuando las dos estén en `valid`:

```powershell
& "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe" -m anime_poc.cli poc21 arbiter
```

Crea `deliver\season-identity-audit-gemini\` con las discrepancias y un 10 % de casos acordados, sin distinguirlos. Procede igual que antes con esa carpeta, guarda en `returned\gemini\` y comprueba:

```powershell
& "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe" -m anime_poc.cli poc21 check gemini
```

**No le digas que arbitra** ni que otros respondieron antes. El paquete repite los números de caso originales y no lo menciona.

## Paso 4: resultado

```powershell
& "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe" -m anime_poc.cli poc21 score
```

Se niega a calcular si falta una auditoría válida o si cambió algo congelado. El veredicto será `approved`, `not_approved` o `inconclusive`. **Una auditoría válida no se repite porque no guste el resultado.**

Hasta entonces, no cambies los archivos de `results/poc2_1/frozen_sha256.txt`. Las fuentes sí pueden actualizarse: la muestra usa su propia copia.

Esta auditoría es de IA. **La revisión humana especializada sigue pendiente.**
