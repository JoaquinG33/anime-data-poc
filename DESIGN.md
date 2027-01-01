---
name: "Anime Project"
description: "Catálogo local de anime con búsqueda por título y seguimiento por temporada."
colors:
  paper: "#f4f7f5"
  surface: "#fff"
  ink: "#132d2c"
  muted: "#506665"
  line: "#d8e2de"
  edge: "#718b85"
  petrol: "#103633"
  accent: "#006856"
  active: "#054c42"
  soft: "#e2f4ed"
  bright: "#ffda60"
  warning: "#874700"
  danger: "#a4302b"
typography:
  body:
    fontFamily: "\"Segoe UI Variable Text\", \"Segoe UI\", system-ui, sans-serif"
    fontSize: "100%"
    lineHeight: 1.5
  page:
    fontSize: "clamp(1.75rem, 1.2rem + 1.5vw, 2.45rem)"
    fontWeight: 710
    lineHeight: 1.2
    letterSpacing: "-.035em"
  section:
    fontSize: "1.3rem"
    fontWeight: 710
    lineHeight: 1.2
    letterSpacing: "-.02em"
  result:
    fontSize: "clamp(1.14rem, 1rem + .4vw, 1.35rem)"
    fontWeight: 710
    lineHeight: 1.26
    letterSpacing: "-.02em"
  original:
    fontFamily: "\"Yu Gothic UI\", \"Hiragino Kaku Gothic ProN\", Meiryo, \"Noto Sans JP\", sans-serif"
    fontSize: ".98rem"
    lineHeight: 1.45
  metadata:
    fontSize: ".925rem"
    lineHeight: 1.55
  label:
    fontSize: ".94rem"
    fontWeight: 640
  button:
    fontWeight: 660
    lineHeight: 1.3
  season:
    fontSize: ".94rem"
    fontWeight: 660
    lineHeight: 1.3
  disclosure:
    fontSize: "1.15rem"
    fontWeight: 640
rounded:
  radius: ".8rem"
  control: ".5rem"
  stamp: ".62rem"
  progress: ".22rem"
spacing:
  gutter: "clamp(1rem, 4.5vw, 4rem)"
  fields: "1rem"
  seasons: ".42rem"
  section: "1.75rem"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: ".56rem 1.1rem"
  button-primary-hover:
    backgroundColor: "{colors.active}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: ".56rem 1.1rem"
  button-secondary-hover:
    backgroundColor: "{colors.soft}"
    textColor: "{colors.active}"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.surface}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: ".56rem 1.1rem"
  search-input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    height: "3rem"
    rounded: "{rounded.control}"
  main-nav:
    backgroundColor: "{colors.petrol}"
  results:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.radius}"
  season-link:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent}"
    typography: "{typography.season}"
    rounded: "{rounded.control}"
    padding: ".38rem .48rem"
  season-link-watching:
    backgroundColor: "{colors.soft}"
    textColor: "{colors.active}"
  season-link-completed:
    backgroundColor: "{colors.active}"
    textColor: "{colors.surface}"
  step:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent}"
    rounded: "{rounded.control}"
    padding: "0"
  disclosure:
    textColor: "{colors.accent}"
    typography: "{typography.disclosure}"
  notice:
    textColor: "{colors.surface}"
    backgroundColor: "{colors.petrol}"
    rounded: "{rounded.control}"
    padding: ".55rem .7rem .55rem 1rem"
---

# Anime Project

## Overview

**El índice de temporadas**

El título identifica la serie. A su lado, los números permiten abrir una temporada concreta. La inicial ayuda a reconocer
la fila al volver a la lista, incluso si el nombre ocupa varias líneas.

La cabecera verde petróleo reúne la navegación y deja el fondo claro para la lectura. En cada fila se puede comparar
el formato y el estreno antes de elegir qué ver. En la ficha, el progreso y los datos de origen tienen espacios propios.

**Rasgos principales**

- Una superficie blanca compartida por todas las filas.
- Nombres en su escritura original cuando están disponibles.
- Temporadas numeradas y recuentos con cifras de ancho uniforme.

## Colors

El verde petróleo enmarca la página. Los verdes de acción y el amarillo señalan dónde se puede actuar y qué está seleccionado.

| Uso | Variables de [app.css](src/anime_project/static/app.css) |
| --- | --- |
| Cabecera, filtro de estado seleccionado y confirmación | `petrol` |
| Enlace, acción principal y foco sobre fondo claro | `accent` |
| Botón principal al pasar el puntero y temporada completada | `active` |
| Temporada en curso y acción secundaria al pasar el puntero | `soft` |
| Marca, sección actual, contador de la cabecera y selección de texto | `bright` |
| Fondo de página y superficies de lectura | `paper`, `surface` |
| Títulos y texto auxiliar | `ink`, `muted` |
| Divisiones entre filas y contorno de los campos | `line`, `edge` |
| Dato por revisar y acción de eliminación | `warning`, `danger` |

Los siete pares de color de la inicial dependen del identificador de la serie o, si no la hay, del de la obra.
El estado de visionado se distingue por separado.

## Typography

La interfaz usa las fuentes de texto instaladas. El atributo `lang` activa la familia japonesa en títulos, alias e iniciales.
Los títulos permiten saltos de línea. Los contadores, los números de temporada y el campo de episodios usan `tabular-nums`.

| Función | Aplicación |
| --- | --- |
| `page`, `section` | Encabezados de página y de sección con líneas equilibradas. |
| `result` | Enlace a la ficha. Baja a 1,12 rem en filas de hasta 32 rem. |
| `original`, `metadata` | Segunda línea en japonés y datos breves. En una ficha amplia suben a 1,12 rem y 1 rem. |
| `body` | Lectura de la ficha. El ancho del texto explicativo se limita a 72 ch. |
| `label`, `button`, `season`, `disclosure` | Etiquetas de campo, acciones, accesos a temporadas y resúmenes desplegables. |

## Layout

El contenido se centra en un máximo de 71 rem. La cabecera mide al menos 4,5 rem. El título ocupa su propia línea antes
del formulario. En una pantalla amplia, el buscador, los tres filtros y el botón comparten una fila con huecos de 1 rem.

| Ancho disponible | Cambio |
| --- | --- |
| Ventana de hasta 63 rem | La búsqueda por título ocupa la primera fila del formulario. |
| Ventana de hasta 54 rem | La ficha pasa a una columna. El enlace informativo conserva su icono y su nombre accesible. |
| Ventana de hasta 43 rem | La navegación baja a la segunda fila. Filtros y estados usan dos columnas. El orden se despliega. |
| Ventana de hasta 23 rem | El margen lateral pasa de 1 rem a 0,8 rem. |
| Contenedor de hasta 49 rem | Las acciones bajan debajo del título, alineadas con el texto. |
| Contenedor de hasta 32 rem | Las acciones ocupan todo el ancho. Los datos técnicos se apilan y el progreso baja de línea. |

En una ventana de al menos 54 rem de ancho y 44 rem de alto, el panel de progreso se mantiene a 1,2 rem del borde
superior al desplazarse. Recupera su posición normal al desplegar la confirmación de borrado.

## Elevation & Depth

La página es plana. Un borde de 1 px separa la lista blanca del fondo y las filas entre sí. Al volver a una fila
por su ancla, cambia el fondo. La confirmación de guardado aparece dentro del flujo y se puede cerrar.

El aviso es el único elemento con animación de entrada. Dura 220 ms y parte de una posición 0,4 rem más alta
con opacidad de 0,6. Solo se activa si la persona no ha pedido reducir el movimiento.

## Shapes

La lista, el panel y el estado vacío comparten el radio `radius`. Los campos, botones y avisos usan el radio
menor `control`. La inicial conserva un rectángulo vertical con esquinas propias. Los iconos de acción son trazados
SVG en línea con extremos redondos, grosor de 1,8 y el color del texto.

## Components

- **Navegación.** Una línea amarilla y el icono destacan la sección actual. El foco de teclado queda dentro del enlace.
  En colores forzados, un subrayado identifica la selección.
- **Búsqueda.** La etiqueta se mantiene sobre el campo de 3 rem. El borde cambia a verde con el puntero y a rojo
  cuando el navegador informa de un valor inválido tras la interacción.
- **Botones.** Buscar y guardar usan fondo verde. Añadir desde una fila usa un borde y fondo blanco.
  El botón rojo de confirmación se muestra después de desplegar «Quitar de mi lista». Al enviar un cambio,
  el formulario indica que está ocupado y evita un segundo envío con JavaScript.
- **Fila de resultados.** El enlace del título extiende su área a la fila y muestra el foco en todo su perímetro.
  Los accesos a temporadas y las acciones de progreso reciben el foco por separado. La inicial decorativa se oculta
  a los lectores de pantalla.
- **Temporadas.** Se muestran hasta cuatro accesos directos y un enlace al resto. «Por ver» usa borde discontinuo,
  «Viendo» añade subrayado y «Completado» usa fondo verde oscuro. El nombre accesible incluye el estado cuando existe.
- **Progreso.** El campo numérico funciona por sí solo. Con JavaScript aparecen dos botones para restar y sumar.
  Cada uno se desactiva al alcanzar su límite. La barra requiere un total conocido y un estado distinto de «Por ver».
- **Procedencia.** Un elemento `details` reúne los datos de origen. Al abrirlo, gira la flecha del resumen.
  El enlace a `#source` también lo despliega cuando está activo el script.

## Do's and Don'ts

### Do:

- **Conserva** los huecos de la numeración al mostrar las temporadas identificadas.
- **Mantén** el título completo y los controles de la fila accesibles por teclado.
- **Distingue** una fecha prevista de un estreno y avisa cuando haya datos por revisar.

### Don't:

- **No uses** el color de la inicial para indicar progreso.
- **No dibujes** una barra de avance si se desconoce el total de episodios.
- **No sustituyas** los nombres por pósteres ni dependas de fuentes remotas.
