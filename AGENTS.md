# Instrucciones para agentes de desarrollo

## Contexto

Investigación para decidir si es viable un catálogo comercial de anime. La PoC 1 (MADB, TVmaze, Wikidata) está cerrada y es la línea
base. La PoC 2 está en `docs/poc2/` y `src/anime_poc/poc2/`. Lee primero `docs/poc2/DECISION.md` y `docs/ARCHITECTURE.md`.

`src/anime_project/` es una alfa local y privada con interfaz, autorizada por el propietario el 01-01-2027. Solo usa Wikidata. Lee `PRODUCT.md` y
`docs/mvp/STATUS.md` antes de tocarla. La fase 2 (auditoría, colocación de temporadas, interfaz e importación) está en `docs/phase2/`; su dictamen es
`PHASE_2_DECISION.md`.

**Fuera del alcance:** producto comercial, autenticación, funciones sociales y despliegues.

## Reglas

1. **No inventes datos.** Si falta un valor, no se crea la fila. Lo calculado lleva `derived=True`.
2. **Todo valor lleva proveedor, campo de origen y licencia.**
3. **Independencia de las fuentes.** Un adaptador no lee ni menciona a otro. TVmaze debe poder excluirse sin
   cambiar código; `test_excluding_tvmaze_leaves_no_trace_and_keeps_entity_ids` lo protege.
4. **Precisión antes que volumen.** En la duda, `review`. No relajes una regla sin validarla con una muestra
   nueva: la usada para ajustarla no sirve para medirla.
5. **Desconfía de los resultados perfectos.** Un 100 % de precisión inicial resultó ser un fallo de la métrica. La
   muestra de `labels.csv` ya se usó para corregir reglas: su precisión (81/81) no vale como medida.
6. **Respeta los límites** de cada servicio (`min_interval`) y no quites la caché. Sin imágenes.
7. **No subas datos de terceros ni secretos.** El repositorio es público. Se admiten ID, etiquetas propias y
   estadísticas.
8. **Contacto:** solo la URL del repositorio en el User-Agent. Nunca un correo sin permiso del propietario.
9. Documentación en español; código, identificadores y nombres de archivo en inglés.
10. No añadas una licencia pública.

## Git

- `main` es estable; se trabaja desde `develop` y ramas específicas.
- **No hagas commits, merges ni push sin autorización expresa.**

## Comandos

```powershell
python -m pytest                       # sin red, menos de un minuto
python -m anime_project serve --open   # alfa local en 127.0.0.1:8765
python -m anime_project audit --details var/inventario  # cada error, aviso y candidato
python -m anime_poc.cli build --exclude tvmaze
python -m anime_poc.cli evaluate       # regenera results/
python -m anime_poc.cli poc2 evaluate  # regenera results/poc2/
python -m anime_poc.cli poc2 review    # mide la hoja de la persona revisora
python -m anime_poc.cli poc2 audit      # compara la doble auditoría de IA; audit-packet crea el paquete
python -m anime_poc.cli poc2 audit-closing  # cierre con una sola auditoría; no aprueba nada
python -m anime_poc.cli poc2 annict    # mide Annict; publica solo estadísticas
python -m anime_poc.cli poc2 extension # ampliación: 12 min; admite un solo paso (unified, replay…)
python -m anime_poc.cli poc21 evaluate  # regresión de la PoC 2.1; check, arbiter y score son de la auditoría
python -m anime_poc.cli restore annict # vuelve a una copia archivada
```

En Windows, define `PYTHONIOENCODING=utf-8` si vas a imprimir japonés.

## Cuidado con

- **Wikidata:** rellena con `01` los meses y días desconocidos; usa siempre `timePrecision`. No lances consultas
  pesadas sobre todo el conjunto: usa los lotes existentes.
- **MADB:** cada serie es una emisión, normalmente una temporada, aunque se llame igual que la obra completa.
- **ID de Wikidata:** pueden apuntar a otra obra o a una ficha que agrupa varias series. No bastan para fusionar.
- **TVmaze:** una ficha agrupa todas las temporadas. Sin `--details` no hay alias, temporadas ni episodios.
- `data/validation/*.csv` son etiquetas manuales: no las regeneres. Si cambias `sample.csv`, dejan de valer.
- `scope_risk_links.csv`: 137 enlaces TVmaze–Wikidata con el alcance sin confirmar. No los des por correctos.
- Si `matches_reviewed_pairs` es `false` en `summary.json`, la precisión publicada ya no describe el sistema.
- **Annict:** sus datos solo se obtienen por la API, con `ANNICT_TOKEN`. No reduzcas su `min_interval` de 20 s: lo piden ellos. No leas su web, no publiques sus datos ni los uses
  para entrenar modelos sin permiso.
- `docs/poc2/PLAN.md`, `PLAN_EXTENSION.md` y `data/validation/poc2/` están congelados: los cambios se anotan en «Desviaciones».
- **Reglas congeladas:** `poc2/identify.py` y `poc2/unify.py`. Una prueba compara su huella. Si las cambias, hace falta una muestra nueva sin ver.
- **Las etiquetas de `identify_labels.csv` y `merge_labels.csv` son de una IA.** No las presentes como validación humana.
- **Doble auditoría de IA:** criterios congelados en `docs/poc2/AUDIT_CRITERIA.md`. Nunca enseñes a un auditor este repositorio, `private/` ni lo del otro. No es validación humana.
- **Cierre de la PoC 2:** se hizo una sola auditoría y **no se aprobó** (`docs/poc2/AUDIT_CLOSING.md`). La PoC 3 no empieza. El detalle por ficha y `resolutions.csv` son privados:
  publicarlos estropearía otra revisión ciega. Las 228 temporadas de la clase B desde 2020 ya están vistas: no sirven para validar una regla nueva.
- **PoC 2.1 (`docs/poc2_1/`):** la muestra ya está sorteada. No cambies ningún archivo de `results/poc2_1/frozen_sha256.txt`: la invalidaría. Si hace falta, anótalo en «Desviaciones»
  y sortea otra. No abras `data/poc2_1/audit/private/` ni hagas de auditor si has trabajado en la regla. El catálogo no usa la regla nueva hasta que se apruebe.
- **Alfa, regla de temporadas:** `anime_project/placement.py` está congelado (huella en `results/phase2/`). Su mitad apartada ya se usó: si la cambias, hace
  falta una muestra nueva.
- **Diseño:** lee `DESIGN.md` antes de tocar la interfaz. Los dibujos salen de `art.py` y dependen del identificador: un cambio ahí cambia todas las
  obras. Sin estilos en línea, sin imágenes de terceros y sin nada de fuera.
- **Lista personal:** solo `library.write` guarda un registro. Prueba siempre con `ANIME_POC_DATA_DIR` en otra carpeta, nunca con el perfil real.
- **Importación:** dos señales y ninguna contradicción, o queda pendiente. Lo que trae el archivo de otra web nunca pasa al catálogo.
- **Freno de carga (`guard.py`):** rechaza cargas incompletas o dañadas. Usa `--accept-changes` solo tras mirar por qué saltó.
- El catálogo unificado (`data/poc2/extension/`) contiene datos de las fuentes: nunca al repositorio.
- **Annict solo da el trimestre** en casi todo el cine, OVA y ONA. No inventes el día.
- Comprueba la reproducibilidad en **otro proceso**: dentro de uno solo, el orden de los conjuntos oculta diferencias.
- **しょぼいカレンダー, arm y anime-offline-database** solo sirven para medir. No alimentan el catálogo.
- **Servicio nuevo de Wikidata (`v2`, por defecto):** estropea algunos caracteres y `fetch` los repara solo. Con `raw=True` no hay reparación
  ni reserva: úsalo solo para medir. `v1` queda para repetir la PoC 1.
- Los datos de `sources/` respaldan las cifras publicadas. `ingest` archiva la copia anterior en `sources/archive/`: no la borres.
- **Revisión de temporadas:** `proposal` juzga al sistema y `coverage` a la fuente. No los vuelvas a unir en un solo veredicto.
- El origen de una obra (japonesa o no) se decide sin mirar Wikidata ni Annict: si no, su cobertura saldría inflada.
- Si cambias una regla, ejecuta `evaluate` y actualiza las cifras de `docs/VALIDATION.md` y `docs/DECISION.md`.
