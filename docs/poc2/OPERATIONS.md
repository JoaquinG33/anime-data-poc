# PoC 2: actualización, recuperación y costes

## Ciclo de actualización

| Fuente | Frecuencia | Método | Carga |
|---|---|---|---|
| Wikidata | Semanal | Lectura completa y comparación | 53 consultas, 1–4 minutos [V] |
| Annict | Diaria lo que está en emisión; semanal o mensual el resto | API, con sus frecuencias recomendadas | [?] hasta tener token |
| MADB | Al publicar versión | Comparar versiones | Segundos; sin cambios en tres versiones [V] |

**La lectura completa es más sencilla que seguir los cambios uno a uno**, y tarda minutos. Lo incremental es la escritura: solo se
modifica lo que ha cambiado.

```
descargar → comprobar → comparar con lo guardado → freno → escribir de una vez → registrar
```

Implementado en [sync.py](../../src/anime_poc/poc2/sync.py):
- **Historial:** cada cambio guarda el valor anterior.
- **Bajas:** lo que desaparece se conserva aparte, con el ID al que se fusionó si se conoce.
- **Freno:** si desaparece más del 2 %, no se aplica nada hasta que alguien lo mire.
- **Todo o nada:** un corte deja los datos anteriores intactos.

**Duplicados.** Los ID externos y la fecha enlazan solos los casos claros; el resto va a revisión. Las fusiones dejan una redirección.

## Sustituir el servicio de consultas de Wikidata

El actual se cierra el **30-06-2027** y se degradará desde febrero
([aviso](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/WDQS_backend_update)) [V].

1. **Principal:** el servicio nuevo. Mismas consultas, más la reparación de texto. Ya se puede elegir en el código.
2. **Reserva:** buscador y API de entidades, sin SPARQL. Da los mismos valores.
3. **Último recurso:** copias mensuales.

El valor por defecto sigue siendo el servicio actual, para poder repetir la PoC 1. Conviene cambiarlo **antes de febrero de 2027**.

## Costes [E]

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
