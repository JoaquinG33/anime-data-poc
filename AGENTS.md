# Instrucciones para agentes de desarrollo

## Contexto

Investigación para decidir si es viable un catálogo comercial de anime. La PoC 1 (MADB, TVmaze, Wikidata) está cerrada y es la línea
base. La PoC 2 está en `docs/poc2/` y `src/anime_poc/poc2/`. Lee primero `docs/poc2/DECISION.md` y `docs/ARCHITECTURE.md`.

**Fuera del alcance:** aplicación final, interfaz gráfica, autenticación, funciones sociales y despliegues.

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
python -m pytest                       # sin red, menos de 2 s
python -m anime_poc.cli build --exclude tvmaze
python -m anime_poc.cli evaluate       # regenera results/
python -m anime_poc.cli poc2 evaluate  # regenera results/poc2/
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
- **Annict:** sus datos solo se obtienen por la API, con `ANNICT_TOKEN`. No leas su web, no publiques sus datos ni los uses
  para entrenar modelos sin permiso.
- `docs/poc2/PLAN.md` y `data/validation/poc2/` están congelados: los cambios se anotan en «Desviaciones del plan».
- **しょぼいカレンダー, arm y anime-offline-database** solo sirven para medir. No alimentan el catálogo.
- El servicio nuevo de Wikidata estropea algunos caracteres: usa `wikidata_entities.repair`.
- Si cambias una regla, ejecuta `evaluate` y actualiza las cifras de `docs/VALIDATION.md` y `docs/DECISION.md`.
