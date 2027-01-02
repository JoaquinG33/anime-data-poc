# Usar Anime Project en tu equipo

## Primer arranque

La aplicación es para una persona en un equipo de confianza. No pide cuenta. Quien tenga acceso al servicio
local o a los archivos de ese perfil de Windows podrá ver y cambiar la misma lista. No expongas el puerto a
la red ni uses un túnel. Las fichas se sirven desde disco, sin solicitudes a proveedores mientras navegas.
Los enlaces que tú abras a Wikidata o a la licencia sí salen a internet.

En este equipo puedes abrir `start.cmd` con doble clic. Deja la consola abierta mientras usas la aplicación.
Si prefieres abrir el navegador por tu cuenta, desde la carpeta del proyecto ejecuta

```powershell
.\.venv\Scripts\python.exe -m anime_project
```

Abre [127.0.0.1:8765](http://127.0.0.1:8765/). **Ctrl+C** cierra el servidor.
Puedes volver a iniciarlo con el mismo comando. No necesitas mantener el navegador abierto para guardar la lista.

### Instalación nueva en Windows

En PowerShell, dentro de la carpeta que contiene `pyproject.toml`, usa Python 3.12 o posterior.
Si tienes otra versión compatible, sustituye `py -3.12` por su intérprete. No hace falta activar el entorno.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-tested.txt .
.\.venv\Scripts\python.exe -m anime_project prepare
.\.venv\Scripts\python.exe -m anime_project serve --open
```

`prepare` prepara en local la primera copia de Wikidata. También se ejecuta automáticamente si
inicias el servidor sin catálogo. La descarga se hace por lotes y puede llevar varios minutos.
Hace falta internet la primera vez. Si se corta, repite `prepare` para aprovechar la caché.
Las versiones de `requirements-tested.txt` se probaron con Python 3.12.14 en Windows.

### Otros sistemas

Se incluye esta ruta estándar para entornos POSIX con Python ≥3.12. La comprobación de la entrega se hizo en Windows.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements-tested.txt .
.venv/bin/python -m anime_project serve --open
```

## Un recorrido de prueba

1. En **Explorar**, busca un título en español, inglés o japonés. Se aceptan alias documentados,
   caracteres de ancho completo y diferencias de acentuación latina. También se puede introducir un ID
   de Wikidata. Si escribes mal el título, se ofrecen los más parecidos y se avisa. Si no conoces el nombre, elige
   **Serie de TV** y un año, y pulsa **Aplicar filtros**.
2. Abre una serie con accesos de temporada. **T1** abre la primera, **T2** la segunda y el botón con el
   signo más abre el desglose. Un salto en la numeración indica un hueco en los datos. Puedes escribir el
   nombre seguido de `T2` o `temporada 2`. Una coincidencia exacta con el título completo tiene prioridad.
3. Comprueba el título original, la fecha y el número de temporada antes de guardar. Si la ficha muestra
   una diferencia entre la serie y sus temporadas, consulta **Procedencia de los datos**. También puedes
   abrir **Otros títulos**, la obra anterior, la siguiente o la franquicia si hay relaciones explícitas.
4. **Añadir a mi lista** la guarda en «Por ver». Si ya la empezaste, abre **Ya vi algunos episodios** y escribe cuántos.
   Al alcanzar el total conocido se guarda **Completado**. Si el total es desconocido, decide tú cuándo marcarlo.
5. **Marcar ep. 8 como visto** suma un episodio. También está en **Mi lista** y en **Seguir viendo**, en la portada.
   ¿Te equivocaste? Pulsa **Deshacer** en el aviso.
6. **Corregir el registro** permite cambiar el estado, los episodios, la nota y las fechas. Dentro está **Quitar de mi lista**,
   que pide confirmación. Las demás temporadas conservan su progreso.

### Traer y llevarte tu lista

En **Mi lista**, **Importar** acepta el archivo `.xml` o `.xml.gz` que MyAnimeList entrega con la opción «Export», y el archivo de esta
aplicación. Verás una vista previa antes de guardar nada. Lo que no se identifique con seguridad queda en **Obras por identificar**, con sus datos,
para que elijas tú la ficha. **Exportar** descarga tu lista en un formato abierto. Detalles y límites en
[LIBRARY_IMPORT.md](../phase2/LIBRARY_IMPORT.md).

Con JavaScript desactivado, cambia el estado y el número en los campos nativos antes de enviar el formulario.
Con teclado, usa Tab, el enlace inicial **Saltar al contenido** y Enter para buscar. Al escribir en japonés
puedes terminar la composición con los controles habituales del sistema.

## Cómo leer las lagunas

- Una serie con desglose se sigue por temporada. Donde solo hay una serie se ofrece un único registro para
  el conjunto. No se divide un total entre temporadas. Si aparecen después, el registro de la serie queda aparte.
- Una ficha conservada cuyo identificador desapareció o cambió de alcance sigue en **Mi lista**, sin reasignarse.
  Puedes conservarla, esperar a que vuelva o quitarla tras comprobarlo. Los filtros por año o estación pueden
  ocultarla. Vuelve a la lista sin filtros para revisarla.
- El año y la estación son los del estreno de cada ficha. Invierno agrupa enero a marzo, primavera abril
  a junio, verano julio a septiembre y otoño octubre a diciembre. Una fecha solo con año no tiene estación.
  Las futuras son provisionales. La continuidad declarada no establece por sí sola el orden de visionado.
- El botón de añadir en una ficha sin desglose se refiere al título completo. En películas y otras obras
  sin total, se puede marcar **Completado** sin asignar un número de episodios.

## Datos, copia y recuperación

La carpeta base es `%LOCALAPPDATA%\anime-data-poc\data` en Windows o `~/.local/share/anime-data-poc/data`
si no hay `LOCALAPPDATA`. Para elegir otra, define `ANIME_POC_DATA_DIR` antes del primer arranque.
Usa la misma ruta las siguientes veces. Cambiarla muestra un perfil distinto.

| Dentro de la carpeta base | Función |
|---|---|
| `mvp/library.sqlite` | Lista y progreso. Contiene también los datos mínimos de la ficha al guardarla |
| `mvp/backups/` | Copias de la lista: una por día de uso y una antes de cada importación. Quedan las diez últimas de cada tipo |
| `mvp/current` | Letra de la copia activa, `a` o `b` |
| `mvp/a/` y `mvp/b/` | Índice y datos de origen de cada copia |
| `mvp/cache/wikidata/` | Respuestas para reanudar lecturas. Vigencia normal de siete días |
| `mvp-validation/` | Hoja privada de investigación si se generó. Nunca la lee la aplicación |

**Copia de seguridad.** Detén el servidor y cualquier preparación. Copia `mvp/` completa a una carpeta
privada con fecha. Para conservar solo tu actividad basta con `library.sqlite` tras cerrar la aplicación.
No incluyas bases, cachés, capturas ni hojas de revisión en Git. Para probar una restauración sin sobrescribir
el perfil actual, coloca la copia bajo otra carpeta base y usa `ANIME_POC_DATA_DIR` en una consola nueva.

```powershell
.\.venv\Scripts\python.exe -m anime_project audit
.\.venv\Scripts\python.exe -m anime_project prepare
.\.venv\Scripts\python.exe -m anime_project prepare --offline
```

Son órdenes independientes. `audit` informa de los mínimos y anomalías; con `--details carpeta` escribe además cada error, aviso y candidato. `prepare` actualiza reutilizando la
caché válida. `prepare --offline` reconstruye desde los datos de origen de la copia activa. Ambas preparaciones
escriben primero una copia de trabajo y cambian la referencia al final. No modifican la lista.
Solo se conservan dos ubicaciones de catálogo, así que guarda una copia externa antes de otras actualizaciones.

Si `current` se daña o necesitas volver a una copia anterior, cierra la aplicación y haz primero la copia de
seguridad. Elige la letra de la carpeta que quieras volver a activar. Para la carpeta `a` usa

```powershell
.\.venv\Scripts\python.exe -m anime_project recover a
```

La orden verifica el índice, los mínimos y la huella de los datos de origen antes de cambiar `current`.
No recupera registros de tu lista que hayas eliminado. Para eso están las copias de la lista.

**Recuperar la lista.** Cierra la aplicación. La primera orden enumera las copias y la segunda recupera una. La lista que estaba en uso se aparta
con otro nombre, no se borra.

```powershell
.\.venv\Scripts\python.exe -m anime_project restore-list
.\.venv\Scripts\python.exe -m anime_project restore-list library-20270102-101500-000000.sqlite
```

**Al actualizar el programa**, la copia del catálogo se reconstruye sola y sin conexión en el siguiente arranque. La lista antigua se adapta después de guardar una copia.

## Problemas habituales

| Síntoma | Qué hacer |
|---|---|
| Puerto ocupado | Ejecuta `.\.venv\Scripts\python.exe -m anime_project serve --port 8766 --open` |
| La descarga se interrumpe | Conserva la caché, respeta la espera comunicada y repite `prepare`. Si había una copia activa puedes seguir usándola |
| La actualización avisa de pérdidas | No fuerces el cambio. Ejecuta `audit` sobre la copia vigente y revisa la descarga antes de reintentar |
| El formulario caducó o cambió en otra pestaña | Recarga y comprueba el número actual antes de volver a guardar |
| «Tu lista está dañada» | No se ha tocado el archivo. Recupera una copia con `restore-list` |
| No se ve una ficha de la lista | Quita los filtros y verifica la carpeta de datos. Los navegadores comparten el perfil del servidor local |
| No hay caracteres japoneses legibles | Revisa la disponibilidad de fuentes japonesas del sistema. No se descargan fuentes al navegar |
| La instalación no encuentra `anime_project` | Usa el intérprete del entorno e instala de nuevo desde la carpeta del proyecto. Para cambiar el código consulta [Desarrollo](DEVELOPMENT.md) |
