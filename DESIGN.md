---
name: "Anime Project"
description: "Catálogo local de anime con búsqueda por título y seguimiento por temporada."
colors:
  sheet: "#fff"
  desk: "#f3f5f6"
  graphite: "#23272e"
  lead: "#59616b"
  rule: "#dfe3e6"
  edge: "#7d8791"
  pencil: "#1a5c99"
  pencil-deep: "#12436f"
  pencil-wash: "#dcebf7"
  pencil-fill: "#bcd8ef"
  correction: "#a8321f"
  correction-wash: "#fbeae6"
typography:
  body:
    fontFamily: "\"Segoe UI Variable Text\", \"Segoe UI\", system-ui, -apple-system, \"Noto Sans\", sans-serif"
    fontSize: "1rem"
    lineHeight: 1.5
  display:
    fontSize: "clamp(1.75rem, 1.35rem + 1.7vw, 2.5rem)"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-.022em"
  heading:
    fontSize: "1.25rem"
    fontWeight: 650
    lineHeight: 1.2
  large:
    fontSize: "1.125rem"
    fontWeight: 650
  small:
    fontSize: ".875rem"
  spine:
    fontFamily: "\"Yu Mincho\", \"Hiragino Mincho ProN\", \"Noto Serif JP\", \"BIZ UDPMincho\", \"Yu Gothic UI\", serif"
    fontSize: ".8125rem"
    letterSpacing: ".04em"
rounded:
  tight: ".25rem"
  round: ".5rem"
spacing:
  s1: ".25rem"
  s2: ".5rem"
  s3: ".75rem"
  s4: "1rem"
  s5: "1.5rem"
  s6: "2.25rem"
  s7: "3.5rem"
  gutter: "clamp(1rem, 4.5vw, 4rem)"
  control: "2.75rem"
  touch: "3rem"
components:
  button-primary:
    backgroundColor: "{colors.pencil}"
    textColor: "{colors.sheet}"
    rounded: "{rounded.tight}"
  button-primary-hover:
    backgroundColor: "{colors.pencil-deep}"
  button-secondary:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.pencil}"
    rounded: "{rounded.tight}"
  button-danger:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.correction}"
    rounded: "{rounded.tight}"
  search-input:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.graphite}"
    height: "3.5rem"
    rounded: "{rounded.round}"
  season-link:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.pencil}"
  season-link-current:
    backgroundColor: "{colors.pencil}"
    textColor: "{colors.sheet}"
  notice:
    backgroundColor: "{colors.pencil-wash}"
    textColor: "{colors.graphite}"
  warning:
    backgroundColor: "{colors.correction-wash}"
    textColor: "{colors.graphite}"
---

# Anime Project

Sistema visual provisional de la alfa. **No es la identidad definitiva:** no hay logotipo ni marca. El porqué de cada decisión está en
[UI_REFINEMENT.md](docs/phase2/UI_REFINEMENT.md). `.impeccable/design.json` describe la versión anterior y se regenera con su herramienta.

## Overview

**La hoja de animación.** Papel blanco, texto de grafito y un solo lápiz azul. El azul dice «aquí se puede actuar» o «aquí ya estuviste». El rojo es de
corrección: avisos y borrados. Nada más lleva color.

**El lomo** es el único elemento con carácter: el título japonés en vertical, como en una estantería, que se llena desde abajo con lo visto.

## Colors

| Uso | Variable de [app.css](src/anime_project/static/app.css) |
| --- | --- |
| Fondo | `sheet` |
| Fondo del lomo | `desk` |
| Texto principal y secundario | `graphite`, `lead` |
| Líneas entre filas; contorno de controles | `rule`, `edge` |
| Enlaces, botones, foco, sección actual, progreso | `pencil`, `pencil-deep` al pasar el puntero |
| Avisos de acción, fila señalada; parte vista del lomo | `pencil-wash`, `pencil-fill` |
| Datos por revisar y borrado | `correction`, `correction-wash` |

## Typography

Fuentes instaladas en el equipo. Cinco tamaños: `small`, 1 rem, `large`, `heading` y `display`. El nombre va en negrita y «Temporada 2» en peso normal,
siempre juntos. El japonés lleva `lang="ja"` y su propia familia; el lomo usa una letra con remates.

## Layout

- Primero el ancho estrecho. Cambia a 40 rem (acciones a la derecha) y a 56 rem (progreso en una segunda columna).
- Ancho máximo de 66 rem. Filas separadas por una línea de 1 px.
- En la ficha, el orden del código es identidad, progreso y datos, también en el móvil.

## Elevation & Depth

No hay sombras ni tarjetas. Solo el menú de orden del móvil queda por encima del contenido, con un contorno.

## Components

- **Lomo.** Borde discontinuo si está por ver, relleno azul según lo visto y gris si se abandonó. Oculto a los lectores de pantalla: el mismo dato está escrito al lado.
- **Tira de temporadas.** Casillas unidas. Marca completa bajo las terminadas y media marca bajo las empezadas. Hasta cuatro en los resultados y un enlace al resto.
- **Marcar episodio.** Un botón con el número del episodio. Principal en la ficha, secundario en las listas. No aparece en lo terminado.
- **Aviso de acción.** Dice qué pasó y ofrece «Deshacer». Con JavaScript se coloca junto a la fila y se puede cerrar.
- **Avisos sobre datos.** Rojo si puede llevar a error, nota gris con icono si solo informa.
- **Desplegables.** `details` nativos para corregir, nota y fechas, otros títulos y procedencia.

## Do's and Don'ts

### Do:

- **Conserva** los huecos de la numeración de temporadas.
- **Usa** las variables de `:root`. Ningún color ni espacio suelto.
- **Mantén** 44 px de alto en lo que se pulsa y el recorrido completo sin JavaScript.

### Don't:

- **No dibujes** avance si se desconoce el total de episodios.
- **No uses** solo el color para indicar un estado.
- **No sustituyas** los nombres por imágenes ni dependas de recursos remotos.
