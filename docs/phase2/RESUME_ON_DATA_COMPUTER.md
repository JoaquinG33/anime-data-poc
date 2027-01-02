# Retomar el trabajo en el equipo de los datos

Escrito el 02-01-2027. Para el propietario, en el ordenador que tiene los datos de Annict y los archivos congelados de la PoC 2.1.

**Objetivo:** comprobar que todo sigue intacto y hacer la auditoría ciega pendiente. Los criterios, la regla y la muestra no cambian.

Los bloques son de PowerShell y se ejecutan en la misma ventana, en orden. **Si un paso no da lo esperado, detente ahí:** no lo arregles regenerando archivos.

## Qué no hacer

| No hagas esto | Por qué |
|---|---|
| `poc21 freeze`, `poc21 packet` o `poc21 enrich` | Son de la preparación, ya terminada. `packet` y `enrich` reescriben archivos de la muestra |
| `poc21 evaluate` | No hace falta para auditar y reescribe `results/poc2_1/` |
| Abrir, copiar a la nube o compartir `data\poc2_1\audit\private\` | Contiene la clave |
| Cambiar un archivo de `results/poc2_1/frozen_sha256.txt` | Invalida la muestra |
| Copiar `data\` al repositorio | Es público. Las condiciones de Annict prohíben volver a ofrecer sus datos en bloque |

Annict **no hace falta descargarlo otra vez**, ni usar su token: la auditoría lee su propia copia, en `data\poc2_1\inputs\`.

## 1. Mirar antes de tocar

Abre PowerShell en la carpeta del repositorio de ese equipo.

```powershell
git status
git stash list
git branch -vv
```

Si hay cambios sin guardar o commits sin subir, **detente** y decide qué hacer con ellos. No uses `reset`, `clean` ni `checkout --`.

## 2. Traer la rama

```powershell
git fetch origin
git switch feature/phase-2
git pull --ff-only
git merge-base --is-ancestor e294eae104b6cc3353896ad0be5ffb86c8c4026c HEAD; $LASTEXITCODE
```

Debe terminar en `0`: la rama contiene el cierre técnico de la fase 2. No fusiones nada.

## 3. Comprobar el entorno

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:ANIME_POC_DATA_DIR
$python = "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\python.exe"
& $python -c 'import anime_poc; print(anime_poc.__file__)'
& $python -c 'from anime_poc.config import data_dir; print(data_dir())'
```

| Línea | Debe mostrar |
|---|---|
| `ANIME_POC_DATA_DIR` | Nada |
| Primera ruta | `src\anime_poc\__init__.py` **de este repositorio** |
| Segunda ruta | `%LOCALAPPDATA%\anime-data-poc\data`, con la ruta completa |

Si la primera ruta es otra, o el módulo no aparece, ejecuta `& $python -m pip install -c requirements-tested.txt -e ".[dev]"` y repite.

## 4. Comprobar los archivos congelados

```powershell
& $python -c 'from anime_poc.poc21.packet import changed; print(changed())'
```

Debe mostrar `[]`: 18 archivos del repositorio y 9 de datos, idénticos a los congelados. Cualquier nombre que aparezca falta o ha cambiado.

Ahora el paquete, la clave y las respuestas del sistema. Esto calcula la huella **sin mostrar el contenido**:

```powershell
$audit = "$env:LOCALAPPDATA\anime-data-poc\data\poc2_1\audit"
(Get-FileHash "$audit\deliver\season-identity-audit.zip").Hash -eq '4db488a42d2b5f369a58359c180631f979beb9dd9497f0b701c9fbf4eceea2c1'
(Get-FileHash "$audit\private\key.csv").Hash -eq '54340cea299fd35645d94c42fd12608338436ccef9bb867f02bc42cd2a4b215e'
(Get-FileHash "$audit\private\system_answers.csv").Hash -eq '3fa12ba65a66f3aafd18c5a3bbf24356f754e3b74806bcc26dc1b298aa87a1ff'
```

Deben salir tres `True`. Las huellas son las publicadas en [RESULTS.md](../poc2_1/RESULTS.md#la-muestra).

## 5. Ver por dónde iba

```powershell
Get-ChildItem "$audit\returned" -Recurse -File | Select-Object FullName, Length, LastWriteTime
```

- **Sin archivos:** la auditoría no ha empezado. Ve al paso 6.
- **Con archivos:** está a medias. No borres ninguno; `check` dirá qué falta.

Antes de seguir, guarda una copia de `data\poc2_1\` en un disco tuyo, fuera de la nube y sin abrir `private\`. Es la única copia conocida.

## 6. Hacer la auditoría

Sigue [AUDIT_HOWTO.md](../poc2_1/AUDIT_HOWTO.md) al pie de la letra. En resumen:

1. Claude y GPT, cada uno por su cuenta, en su chat web, sin memoria y fuera de cualquier proyecto. Solo reciben archivos de `deliver\`.
2. Cuando termine cada uno:

   ```powershell
   & $python -m anime_poc.cli poc21 check claude
   & $python -m anime_poc.cli poc21 check gpt
   ```

3. Con las dos en `valid`, el arbitraje de Gemini:

   ```powershell
   & $python -m anime_poc.cli poc21 arbiter
   ```

   Gemini resuelve los casos de `deliver\season-identity-audit-gemini\`. Después:

   ```powershell
   & $python -m anime_poc.cli poc21 check gemini
   ```

4. Con las tres en `valid`, el resultado:

   ```powershell
   & $python -m anime_poc.cli poc21 score
   ```

Ninguna sesión que haya trabajado en este repositorio puede hacer de auditora.

## 7. Después del resultado

`score` escribe tres tablas en `results/poc2_1/`: `audit_gates.csv`, `audit_outcomes.csv` y `audit_summary.csv`.

| Veredicto | Qué significa |
|---|---|
| `approved` | La regla supera los criterios. Reconstruir el catálogo es otra tarea, que debes autorizar aparte |
| `not_approved` | La regla no se usa. No se retoca con esta muestra: haría falta otra nueva |
| `inconclusive` | No hay prueba suficiente. Tampoco se usa |

Una auditoría válida no se repite porque no guste el resultado. Es de IA: **la revisión por una persona experta sigue pendiente**.

Antes de publicar el resultado, comprueba que `git status` solo muestra esas tres tablas y los documentos que hayas actualizado. Lo demás que falta está en
[PHASE_2_DECISION.md](PHASE_2_DECISION.md#qué-hace-falta-para-declararla-completada).

## Si algo no coincide

| Problema | Qué hacer |
|---|---|
| `changed()` nombra un archivo del repositorio | Mira `git status`. Si no hay cambios locales, comprueba que estás en `feature/phase-2` |
| `changed()` nombra un archivo de `inputs/` | Busca una copia de seguridad. **No lo sustituyas por el de `sources\`:** puede ser posterior |
| Una huella del paso 4 da `False` o falta el archivo | No audites. Sin el paquete original, la muestra deja de ser válida |
| `check` responde `repeat_in_a_new_session` | Aplica la tabla de [AUDIT_HOWTO.md](../poc2_1/AUDIT_HOWTO.md), sin decir al auditor en qué falló |
