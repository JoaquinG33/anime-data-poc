# Auditoría del catálogo

Estado al 02-01-2027, sobre la copia de Wikidata de este equipo. Solo se publican identificadores y recuentos.

## Resultado

- **0 errores** de estructura: toda ficha tiene título, formato y procedencia, y toda temporada tiene una serie y un número únicos.
- **53 avisos** y **272 candidatos** a revisión humana.
- **450 fichas ocultas** porque no se pueden identificar con seguridad. Eran 530.

«0 errores» significa que los datos son coherentes entre sí, **no que sean ciertos**. Eso solo lo puede decir una persona o una fuente independiente.

## Antes y después

| | Al empezar | Ahora |
|---|---:|---:|
| Fichas visibles | 8.871 | 8.951 |
| Temporadas identificadas | 1.303 | 1.376 |
| De ellas, estrenadas de 2020 a 2026 | 406 | 426 |
| Segundas temporadas o posteriores | 862 | 909 |
| Series con temporadas | 449 | 481 |
| Estreno con día exacto | 6.970 | 7.073 |
| Con número de episodios | 5.140 | 5.192 |
| Fichas ocultas | 530 | 450 |
| Títulos con una nota del artículo, como «(anime)» | 26 | 10 |

Ninguna ficha anterior desapareció ni cambió de serie o número. Se comprobó reconstruyendo desde los mismos datos, y después actualizando la descarga.

## Inventario

Hecho **antes** de corregir nada y repetido después. Lista completa en [results/phase2/inventory](../../results/phase2/inventory/report.md).

### Lo que más afecta a quien usa la aplicación

| Problema | Casos | Impacto | ¿Lo puede resolver una regla? |
|---|---:|---|---|
| Ficha que mezcla el anime con su franquicia u origen, oculta | 209 | Alto: la obra no aparece | No |
| Numeración con huecos | 17 series | Alto: falta una temporada intermedia | No |
| Temporada sin número fiable o repetido, oculta | 40 | Alto | Ya se resolvieron las que tenían prueba suficiente |
| Dos fichas con el mismo título y estreno | 7 pares | Alto: se puede guardar en la equivocada | No. Se avisa y se enlazan |
| El número declarado contradice el título | 2 | Alto | No |
| Sin formato, oculta | 76 | Medio | No |
| La serie declara más temporadas que las identificadas | 11 | Medio | No |
| El título parece una temporada de otra serie | 38 | Medio | No |

Los huecos de numeración subieron de 12 a 17 porque ahora se ven temporadas tardías que antes estaban ocultas: el hueco ya existía.

### Fechas dudosas vistas desde fuera

Al medir la importación con anime-offline-database, 22 fichas difieren en más de un año. Las 9 que se miraron parecen errores de fecha de Wikidata. **No se han corregido**: esa fuente
solo sirve para medir. Se pueden corregir en Wikidata, con una referencia.

## PoC 2.1

**La auditoría ciega no se ha hecho y no se ha simulado.** No era posible en este equipo:

| Comprobación | Resultado |
|---|---|
| Archivos congelados del repositorio | 18 de 18 intactos, también al terminar |
| Entradas congeladas, paquete para auditores y clave | **Faltan:** están en otro equipo |
| Datos de Annict y su clave de acceso | **Faltan** |
| Pruebas de la regla | Correctas |

- Regenerar el paquete aquí daría otra muestra con otros datos. Invalidaría el sorteo ya hecho.
- La regla de la PoC 2.1 **sigue sin aprobarse** y el catálogo no la usa. De ella solo se aprovecha la lectura de números en los títulos, medida aparte en
  [ALGORITHM_EVALUATION.md](ALGORITHM_EVALUATION.md).
- Cómo seguir: abrir el equipo que tiene `data/poc2_1/` y aplicar [AUDIT_HOWTO.md](../poc2_1/AUDIT_HOWTO.md).

## Auditoría recurrente

```powershell
python -m anime_project audit                          # errores y mínimos, en segundos
python -m anime_project audit --details var/inventario # además, cada caso
```

| Nivel | Significado | ¿Detiene la actualización? |
|---|---|---|
| **Error** | Se contradice una regla del catálogo | Sí |
| **Aviso** | Dos datos de la fuente no encajan y no hay explicación | No |
| **Candidato** | Puede ser correcto; conviene mirarlo | No |

- `report.md` es para personas; `summary.json`, `findings.csv` y `hidden.csv` para programas.
- El resultado no depende del orden ni del proceso: se comprobó en otro proceso y con otra semilla de Python.
- `prepare` informa de lo que cambia: fichas nuevas, retiradas, movidas y editadas. Se detiene si se pierde más del 2 %.
- Una regla de colocación que actúe sin decirlo en la ficha es un **error**.
- Las 51 fichas cuyo número o serie se leyó del título están en `findings.csv` como `ordinal_from_title` (42) y `series_from_title` (9). **Conviene que una persona las mire:**
  la medida de la regla se hizo con fichas mejor documentadas que estas.

## Integridad y recuperación

Probado sobre copias, nunca sobre la lista personal:

| Fallo simulado | Resultado |
|---|---|
| Corte durante la actualización | Sigue la copia anterior |
| Restos de una preparación interrumpida | Se limpian en la siguiente |
| Programa más nuevo que la copia | Se reconstruye sin conexión y la lista no cambia |
| Copia activa dañada | `recover` verifica y activa la otra |
| Corte mientras se guarda un registro | Al volver a abrir se recupera la lista anterior al corte |
| Lista dañada o de una versión más nueva | No se toca y se explica qué hacer |
| Otro programa tiene abierta la lista | Se dice así. No se confunde con un daño |
| Una copia de la lista dañada | Se señala, y las demás se pueden recuperar |
| Cuatro arranques a la vez, 24 rondas | Ningún fallo y ningún registro perdido |
| Corte mientras se recupera una copia | Se termina en el siguiente arranque |
| Corte al adaptar la lista antigua | La lista queda como estaba |
| Fallo a mitad de una importación | No se guarda nada y la vista previa sigue disponible |
| Paquete instalado en un entorno limpio, sin red | Misma huella del catálogo y progreso conservado |
