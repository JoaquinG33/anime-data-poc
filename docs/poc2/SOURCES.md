# PoC 2: Annict y otras fuentes

Condiciones leídas el 30-12-2026. **[V]** leído o contado; **[M]** medido; **[I]** interpretación; **[?]** sin verificar.

## Annict

Base japonesa, gratuita y de código abierto, para llevar la cuenta de lo que se ve.

### Condiciones ([API](https://annict.com/terms/api), en vigor desde el 25-11-2026) [V]

| | |
|---|---|
| **Uso comercial** | Sí, sin permiso, también con anuncios, afiliación o funciones de pago (art. 3) |
| **Guardar datos** | Sí, incluso una copia completa y tras dejar el servicio (art. 7) |
| **Obligaciones** | Actualizar los datos y retirar a las personas que Annict retire (art. 7) |
| **Prohibido** | Volver a ofrecer los datos en bloque por API, archivos o repositorio público (art. 6) |
| **Prohibido** | Obtener de su web lo que ofrece la API (art. 8) |
| **Con permiso** | Uso comercial en IA o aprendizaje automático (art. 9) |
| **Imágenes** | Sin licencia; no se pueden redistribuir ni alterar (art. 10) |
| **Garantías** | Ninguna. El fin de la API se avisa con un año (art. 14) |

**Encaja con las decisiones de producto:** mostrar las fichas en la aplicación está permitido; una API pública, no.

**Ojo:** «IA o aprendizaje automático» puede afectar a un recomendador entrenado con sus datos. Va en la carta [?].

### Qué ofrece
Título, lectura, título romanizado y en inglés, tipo, temporada del año, episodios, series relacionadas, ID de MyAnimeList y
しょぼいカレンダー, equipo y emisiones [V]. **No tiene sinopsis ni estudio como campo propio, y la fecha exacta de estreno sale de las
emisiones** [V].

### Dependencia
- Una persona hizo 8.564 cambios en el código; la segunda, 673 [V].
- Sus API actuales solo reciben correcciones; anuncia otra versión [V].
- Sin token, la API responde 401 [V]. Con él, 600 peticiones por minuto [V].
- Los ID pueden cambiar (art. 14) [V]: el catálogo debe usar ID propios.

### Probarlo

```powershell
$env:ANNICT_TOKEN = "…"      # nunca en un archivo del repositorio
python -m anime_poc.cli ingest annict
```

El adaptador está probado con respuestas sintéticas. No pide imágenes ni datos de usuarios. No conserva el token en la caché.

## Otras

| Fuente | Estado | Uso propuesto |
|---|---|---|
| [しょぼいカレンダー](https://docs.cal.syoboi.jp/) | Permite programas a una petición por segundo; no dice nada del uso comercial [V] | **Reserva de Annict.** Carta |
| [アニメ大全](https://animedb.jp/terms) | Uso comercial solo con consentimiento [V] | Carta |
| [arm](https://github.com/kawaiioverflow/arm) | Licencia MIT; unas 18.100 obras de Annict [V] | Enlazar ID entre bases |
| [Wikimedia Enterprise](https://enterprise.wikimedia.com/pricing/) | Copias mensuales gratis [V] | Reserva de Wikidata |
| TVmaze | Compartir igual | Experimental |

Correcciones sobre la primera etapa: Annict no admite consultas de datos sin cuenta, como decía la propuesta de investigación.
