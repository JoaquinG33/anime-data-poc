# PoC 2: Annict y otras fuentes

Condiciones leídas el 30-12-2026. **[V]** leído o contado; **[M]** medido; **[I]** interpretación; **[?]** sin verificar.

## Annict

Base japonesa, gratuita y de código abierto, para llevar la cuenta de lo que se ve.

### Condiciones ([API](https://annict.com/terms/api), en vigor desde el 25-11-2026) [V]

| | |
|---|---|
| **Uso comercial** | Sí, sin permiso, también con anuncios, afiliación o funciones de pago (art. 3) |
| **Guardar datos** | Sí, incluso una copia completa y tras dejar el servicio (art. 7) |
| **Obligación** | Retirar a las personas que Annict retire (art. 7). Actualizar los datos se pide como favor |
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
emisiones** [V]. La API REST documenta un campo `released_on`, pero viene vacío: 0 de 200 obras consultadas [M].

### Dependencia
- Una persona hizo 8.564 cambios en el código; la segunda, 673 [V].
- Sus API actuales solo reciben correcciones; anuncia otra versión [V].
- Sin token, la API responde 401 [V]. Con él, 600 peticiones por minuto [V].
- Los ID pueden cambiar (art. 14) [V]: el catálogo debe usar ID propios.

### Probarlo

1. Con una cuenta de Annict, abre https://annict.com/settings/apps. En «個人用アクセストークン», pulsa «新規作成».
2. Escribe una descripción, elige «読み込み専用» (solo lectura) y pulsa «登録». El token se muestra **una sola vez**.
3. Guárdalo cifrado para tu usuario de Windows, fuera del repositorio y de OneDrive:

```powershell
Read-Host "Token de Annict" -AsSecureString | ConvertFrom-SecureString |
  Set-Content "$env:LOCALAPPDATA\anime-data-poc\annict.token"
```

   Ejecuta la orden, espera a que lo pida y pega **solo el token** (43 caracteres). Si pegas también la orden, se guarda la orden.

4. Descarga y mide. El token solo existe en esa ventana:

```powershell
$secret = Get-Content "$env:LOCALAPPDATA\anime-data-poc\annict.token" | ConvertTo-SecureString
$env:ANNICT_TOKEN = [pscredential]::new("x", $secret).GetNetworkCredential().Password.Trim()
python -m anime_poc.cli ingest annict --pages 5    # prueba; repetir sin --pages continúa donde se quedó
python -m anime_poc.cli ingest annict
python -m anime_poc.cli poc2 annict                # mide y escribe solo estadísticas
Remove-Item Env:ANNICT_TOKEN
```

- **La copia completa tarda unas dos horas a propósito:** una petición cada 20 segundos, unas 370 en total. El límite es de 600 por minuto,
  pero Annict [pide](https://wikino.app/s/annict/pages/419) repartir las descargas completas a lo largo de horas o días.
- **Se lee por rangos de ID, no por páginas.** El cursor de Annict es solo una posición y el orden por fecha tiene empates: en las primeras 300
  obras repetía 32 y se saltaba otras tantas. Con rangos de 50 ID se obtienen todas. Un rango incompleto detiene la copia [V].
- La orden necesita el entorno del proyecto: `& "$env:LOCALAPPDATA\anime-data-poc\venv\Scripts\Activate.ps1"`.
- El adaptador está probado con respuestas sintéticas y con la copia completa ([resultados](EXTENSION.md)). No pide imágenes ni datos de usuarios, ni conserva el token en la caché.
- Si el token se filtra, bórralo en la misma página con «削除».

## Otras

| Fuente | Estado | Uso propuesto |
|---|---|---|
| [しょぼいカレンダー](https://docs.cal.syoboi.jp/) | Permite programas a una petición por segundo; no dice nada del uso comercial [V] | **Reserva de Annict.** Carta |
| [アニメ大全](https://animedb.jp/terms) | Uso comercial solo con consentimiento [V] | Carta |
| [arm](https://github.com/kawaiioverflow/arm) | Licencia MIT; unas 18.100 obras de Annict [V] | Enlazar ID entre bases |
| [Wikimedia Enterprise](https://enterprise.wikimedia.com/pricing/) | Copias mensuales gratis [V] | Reserva de Wikidata |
| [TVmaze](https://www.tvmaze.com/api/plans) | Gratis con compartir igual; desde 250 USD al mes, sin esa obligación [V] | Experimental. Carta |

Correcciones sobre la primera etapa: Annict no admite consultas de datos sin cuenta, como decía la propuesta de investigación.
