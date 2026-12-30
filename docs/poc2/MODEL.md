# PoC 2: modelo de datos

Código en [model.py](../../src/anime_poc/poc2/model.py); casos en
[model_cases.json](../../data/validation/poc2/model_cases.json). Es una propuesta validada, no la base del producto.

## Estructura

```
franquicia
├── serie
│   ├── temporada  ← unidad principal
│   │   └── parte (cour)
│   └── película, OVA, ONA, especial o corto
└── película, OVA, ONA, especial o corto
```

| Tabla | Qué guarda |
|---|---|
| `node` | Los elementos del árbol, con su número de orden |
| `episode` | Posición, número impreso («0», «6.5») y si cuenta en el total |
| `release` | Cada exhibición: cine, TV, web, vídeo, reemisión o remontaje, con fecha y precisión |
| `release_episode` | El orden de los episodios en esa exhibición |
| `relation` | Continúa, precuela, historia paralela, recopila, vuelve a contar, remake, alternativa, *spin-off*, cruce |
| `story_order` | Orden cronológico de la historia |
| `title` | Títulos por idioma y función: original, oficial, lectura, alias, anterior |
| `external_id` | ID de otras bases y si abarcan lo mismo, más o menos que el elemento |
| `extra_franchise` | Franquicias adicionales de un cruce |
| `claim` | Origen de cada valor: proveedor, campo, licencia, fecha y quién lo revisó |
| `redirect` | ID propios retirados tras una fusión |

## Decisiones

1. **La obra y su exhibición son cosas distintas.** Una película troceada para TV o una reemisión en otro orden no crean
   otra obra ni cambian su fecha.
2. **Toda serie tiene al menos una temporada o una obra suelta.** Una serie de 12 episodios es una serie con una temporada; la
   interfaz puede ocultar ese nivel. Una emisión continua de años también es una sola temporada.
3. **La parte solo existe si la temporada se emitió partida.** Los episodios cuelgan de las partes o de la temporada, no de ambas.
4. **Un ID externo exacto pertenece a un solo elemento.** Si otra base agrupa más, se marca `covers_more`. Es la causa de
   los 137 enlaces dudosos de la PoC 1.
5. **Relaciones escritas en un sentido.** «Es precuela de» no se guarda dos veces.

## Casos probados

Temporada partida, final en tres partes, película contada de nuevo en TV, emisión desordenada, dos adaptaciones, remake con el mismo
título, final alternativo, lotes web, temporada dentro de otra, remontaje, cine antes que TV, estreno completo en un día,
cruce de franquicias, franquicia de 50 años sin numerar, películas recopilatorias, película imprescindible entre temporadas, episodio 0,
dieciséis arcos, *spin-off* entre dos mitades, primera emisión incompleta, OVA remontadas, secuela en capítulos de cine,
orden de la historia distinto del de estreno, episodios solo web y títulos por idioma.

Cada caso indica en `unverified` lo que procede del conocimiento del agente y no de una fuente.

## Lo que no resuelve

- **«Esta OVA ocurre entre los episodios 5 y 6».** El orden cronológico es por elemento, no por episodio.
- **Qué cuenta como franquicia** es una decisión editorial. Hace falta una norma escrita.
- **Fronteras discutibles.** Si las fuentes dividen distinto una serie larga, hay que elegir una y marcar las demás.
- Personas, estudios, géneros y puntuaciones quedan fuera de esta prueba.
