# PoC 2: actualización, recuperación y costes

## Ciclo de actualización

| Fuente | Frecuencia | Método | Carga |
|---|---|---|---|
| Wikidata | Semanal | Lectura completa y comparación | 35 consultas, algo más de 1 minuto [V] |
| Annict | Diaria lo que está en emisión; semanal o mensual el resto | API, con sus frecuencias recomendadas | Probada la copia completa: 2 h [V] |
| MADB | Al publicar versión | Comparar versiones | Segundos; sin cambios en tres versiones [V] |

**La lectura completa es más sencilla que seguir los cambios uno a uno**, y tarda minutos. Lo incremental es la escritura: solo se
modifica lo que ha cambiado.

```
descargar → comprobar → comparar con lo guardado → freno → escribir de una vez → registrar
```

Implementado en [sync.py](../../src/anime_poc/poc2/sync.py):
- **Historial:** cada cambio guarda el valor anterior.
- **Bajas:** lo que desaparece se conserva aparte, con el ID al que se fusionó si se conoce.
- **Freno** ([guard.py](../../src/anime_poc/guard.py)): no se aplica nada hasta que alguien lo mire si, de una vez,
  desaparece más del 2 % de las fichas, crece más del 10 %, más del 5 % pierde un mismo campo o cambia todos sus títulos, o más del 1 % llega
  con texto dañado o con un ID que ahora nombra otra obra.
- **Cuarentena:** si las fichas sospechosas son pocas, se apartan, se conserva su versión anterior y el resto continúa.
- **Todo o nada:** un corte deja los datos anteriores intactos.

**Desde la ampliación, `ingest` pasa siempre por aquí**; antes sustituía la base entera sin freno.

| Orden | Para qué |
|---|---|
| `ingest <fuente> --accept-changes` | Aplicar una diferencia grande que alguien ya ha revisado |
| `restore <fuente>` | Ver las copias archivadas |
| `restore <fuente> <copia>` | Volver a una. La actual se archiva antes, así que también se puede deshacer |

**Duplicados.** Los ID externos y la fecha enlazan solos los casos claros; el resto va a revisión. Las fusiones dejan una redirección.

## Sustituir el servicio de consultas de Wikidata

El actual se cierra el **30-06-2027** y se degradará desde febrero
([aviso](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/WDQS_backend_update)) [V].

**La transición está hecha** ([mediciones](RESULTS.md#wikidata-transición-completada)):

1. **Principal, por defecto:** el servicio nuevo. Repara solo el texto dañado.
2. **Reserva automática:** si el servicio nuevo falla del todo, se leen el buscador y la API de entidades, sin SPARQL. Tarda unos 5 minutos.
3. **Último recurso:** copias mensuales. Sin probar.

| Orden | Para qué |
|---|---|
| `ingest wikidata` | Servicio nuevo, con reparación y reserva |
| `ingest wikidata --service api` | Forzar la vía sin SPARQL |
| `ingest wikidata --service v1` | Servicio antiguo, para repetir la PoC 1 hasta el 30-06-2027 |

Cada registro guarda por qué vía llegó. **Cada ingesta archiva antes la base anterior** en `sources/archive/`, para no perder los datos que
respaldan las cifras publicadas.

## Costes [E]

> **Actualización con Annict real:** 1,9, **5,6** y 21,0 h/semana. Volúmenes, motivo del cambio y simulación de doce meses en
> [EXTENSION.md](EXTENSION.md#x6-doce-meses-de-mantenimiento). Debajo, la estimación original.

**Medido** [V] o [M]: 255 temporadas de TV y 485 obras de otros tipos al año (2020–2025); 20.245 registros guardados; 12,5 %
con algún valor corregido al año; 13,4 % de temporadas sin colocación clara; 1.601 enlaces en cola.

**Supuesto** [H]:

| | Favorable | Central | Adverso |
|---|---|---|---|
| Minutos por revisión | 2 | 5 | 10 |
| Minutos por obra nueva | 3 | 6 | 15 |
| Parte de películas, OVA, ONA y especiales incluida | 40 % | 60 % | 100 % |
| Correcciones que exigen revisión | 25 % | 50 % | 100 % |
| Minutos por permiso de imagen | 5 | 20 | 60 |
| Obras con imagen gestionada | 50 % | 60 % | 80 % |
| Mantenimiento técnico, h/semana | 1 | 2 | 5 |
| Coste por hora | 15 € | 25 € | 40 € |
| Servidores al mes | 15 € | 40 € | 150 € |

**Resultado**, en horas por semana:

| | Favorable | Central | Adverso |
|---|---|---|---|
| Obras nuevas y estructura | 0,5 | 1,2 | 3,9 |
| Correcciones | 0,4 | 2,0 | 8,1 |
| Permisos de imágenes | 0,4 | 2,1 | 11,4 |
| Técnico | 1 | 2 | 5 |
| **Total** | **2,2** | **7,3** | **28,4** |

- **Lo que más pesa es la gestión de imágenes.** Si cada permiso llevase una hora, el caso central pasaría a 11,5 h/semana.
- El segundo factor es el mantenimiento técnico; el tercero, los minutos por revisión. **Ninguno está medido.**
- La carga no es uniforme: se concentra en los cuatro cambios de temporada del año.
- **No incluye** abogados, licencias de imágenes, sinopsis, atención a usuarios ni desarrollo del producto.
- La cola inicial sale más cara que en la PoC 1 (27–53 h) porque se suponen más minutos por enlace.

El modelo está en [costs.py](../../src/anime_poc/poc2/costs.py) y la sensibilidad en
[cost_sensitivity.csv](../../results/poc2/cost_sensitivity.csv).
