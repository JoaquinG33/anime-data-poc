---
name: "Anime Project"
description: "Catálogo local de anime en el que cada obra se colorea a medida que se ve."
colors:
  deep: "#17153f"
  deep-2: "#2a2766"
  mark: "#ffd52e"
  mark-hot: "#ffe678"
  coral: "#ff5a4f"
  ground: "#eef0fb"
  panel: "#fff"
  sunk: "#dfe3f7"
  ink: "#17153f"
  soft: "#504e7b"
  line: "#cbd0ec"
  edge: "#75739d"
  link: "#3a2fc0"
  bad: "#a3123a"
  bad-wash: "#ffe1e6"
  ground-night: "#121036"
  panel-night: "#201d57"
  sunk-night: "#0c0a29"
  ink-night: "#f3f2ff"
  soft-night: "#bbb8e6"
  line-night: "#3b3780"
  edge-night: "#918dd2"
  link-night: "#cdc8ff"
  bad-night: "#ffabb8"
typography:
  display:
    fontFamily: "\"Dela Gothic One\", \"Arial Black\", \"Hiragino Kaku Gothic StdN\", sans-serif"
    fontSize: "clamp(2.75rem, 1.4rem + 5.6vw, 6rem)"
    lineHeight: 1.06
  heading:
    fontFamily: "\"Dela Gothic One\", sans-serif"
    fontSize: "clamp(1.375rem, 1.2rem + .8vw, 1.875rem)"
    lineHeight: 1.2
  body:
    fontFamily: "Murecho, \"Segoe UI\", system-ui, \"Yu Gothic UI\", sans-serif"
    fontSize: "1rem"
    fontWeight: 450
    lineHeight: 1.5
  large:
    fontSize: "1.1875rem"
  small:
    fontSize: ".9375rem"
  tiny:
    fontSize: ".8125rem"
rounded:
  r: ".625rem"
spacing:
  s1: ".25rem"
  s2: ".5rem"
  s3: ".75rem"
  s4: "1rem"
  s5: "1.5rem"
  s6: "2.5rem"
  s7: "4rem"
  s8: "6rem"
  gutter: "clamp(1rem, 4vw, 3.5rem)"
  control: "2.75rem"
  touch: "3.25rem"
components:
  button-primary:
    backgroundColor: "{colors.mark}"
    textColor: "{colors.deep}"
    rounded: "{rounded.r}"
  button-primary-hover:
    backgroundColor: "{colors.mark-hot}"
  button-secondary:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r}"
  button-danger:
    backgroundColor: "{colors.bad-wash}"
    textColor: "{colors.bad}"
    rounded: "{rounded.r}"
  pill:
    backgroundColor: "{colors.deep}"
    textColor: "{colors.panel}"
    rounded: "{rounded.r}"
  notice:
    backgroundColor: "{colors.deep}"
    textColor: "{colors.panel}"
    rounded: "{rounded.r}"
---

# Anime Project

Sistema visual desde el 02-01-2027. Sustituye por completo al anterior. Cómo se llegó a él y qué se descartó: [REDESIGN.md](docs/redesign/REDESIGN.md).
`.impeccable/design.json` describe todavía una versión antigua.

## Overview

**Fondo y celuloide.** En la animación tradicional, el fondo se pinta aparte y el personaje se dibuja a línea en un celuloide que luego se colorea. Aquí
pasa lo mismo:

- **El fondo es el tiempo.** Un paisaje por estación. Cada cima es un año y su altura son los estrenos del catálogo en esa estación. De día en el tema
  claro y de noche en el oscuro.
- **El celuloide es la obra.** Cada una tiene un rótulo propio, como los que salen en pantalla. En tu lista empieza a línea y toma color de izquierda a
  derecha con cada episodio.

Dos reglas sostienen el resto:

1. **En lo que es tuyo, el color significa visto.** Línea para lo pendiente, pintura para lo visto y obra entera a color solo al terminar. Vale igual para
   una temporada, una película y una serie completa, que toma color de sus temporadas. En el catálogo, las obras que no están en tu lista van a todo color.
2. **El amarillo es lo siguiente que puedes pulsar.** También es el filo de la pintura que avanza. Nada más es amarillo.

## Colors

Los valores están en `:root` de [app.css](src/anime_project/static/app.css), con `light-dark()`. Ningún color suelto fuera de ahí.

| Uso | Variable |
| --- | --- |
| Carril, avisos, etiquetas sobre escenas. Iguales de día y de noche | `deep`, `deep-2` |
| Acción principal, próximo episodio, «Deshacer», filo de la pintura | `mark`, `mark-hot` |
| Terminado, parte vista de una temporada, orden elegido, años de aniversario | `coral` |
| Página, paneles y huecos | `ground`, `panel`, `sunk` |
| Texto principal y secundario | `ink`, `soft` |
| Líneas; contorno de controles | `line`, `edge` |
| Enlaces y foco | `link` |
| Datos por revisar y borrado | `bad`, `bad-wash` |
| Papel y lápiz del dibujo a línea | `paper`, `pencil` |

**Obras:** 14 paletas de cinco pinturas (`pal-1` a `pal-14`) y 4 repartos (`turn-0` a `turn-3`). Las temporadas de una serie comparten dibujo y paleta y
cambian el reparto. **Estaciones:** `sky-1` a `sky-4`.

## Typography

Dos familias locales con licencia OFL, con japonés incluido:

- **Dela Gothic One** para rótulos, títulos de bloque y cifras grandes. Nunca para párrafos.
- **Murecho** (400 a 800) para todo lo demás.

Sobre una escena, el título va en blanco con contorno de tinta (`.logotype`): un trazo real de 0,056 em. Con más grosor, Chrome saca púas en las esquinas
de la «v»; con sombras, el borde sale escalonado. El tamaño baja con la longitud (`xl`, `l`, `m` y `s`) y, en móvil, con la palabra más larga (`word-9` a
`word-22`), para no partir ninguna. El japonés lleva siempre `lang="ja"`. Un kanji de menos de 20 px va en Murecho: en Dela Gothic One se empasta.

## Layout

- Primero el ancho estrecho. Cambia a 40 rem (rejillas) y a 64 rem (carril lateral y segunda columna). Ancho máximo de 84 rem.
- **Móvil:** barra inferior, resultados en fila con miniatura y dos bloques que se deslizan en la portada. No es el escritorio apretado.
- Cada bloque de la portada tiene una composición distinta. No repitas la misma rejilla en dos seguidos.
- En la ficha, el orden del código es identidad, progreso y datos.

## Geometry & Depth

- Un radio (`r`) y una inclinación (`lean`). El corte inclinado aparece en la pintura, los botones, el cambio de página y la cabecera de la lista.
- Una sola sombra (`lift`), para lo que flota sobre una escena: el panel de progreso y el menú de orden.

## Components

- **Tarjeta (`cel`).** La dibuja [art.py](src/anime_project/art.py) con SVG. El motivo sale del género que declara la fuente; sin género es abstracto. Está oculta a los
  lectores de pantalla porque el texto de al lado dice lo mismo. Si un día hay imágenes autorizadas, `presentation.cover` las pone encima.
- **Sello.** 続 viendo, 予 por ver, 休 en pausa, 完 completado, 止 abandonado. Siempre con la palabra escrita al lado. Sobre una tarjeta, solo si no hay
  texto que ya lo diga: taparía el rótulo.
- **Hojas.** Los bordes que asoman tras una tarjeta son sus temporadas.
- **Panel de progreso.** Un botón para el episodio siguiente y una casilla por episodio hasta 52. Pulsar una casilla marca hasta ahí.
  Al terminar, ese botón pasa a ser la temporada siguiente.
- **Lo que se ve de una vez** (películas y obras de un episodio). «Marcar como vista» o «Ya la vi». Nunca se cuenta en episodios.
- **Lo que no se ha estrenado.** Se puede añadir, pero no ofrece marcarlo.
- **Temporadas.** Tarjetas altas con el número. Con más de ocho, tarjetas bajas; con más de doce, rejilla de números a todo el ancho. Los huecos de la numeración se dibujan con línea discontinua.
- **Aviso de acción.** Junto a la obra que cambió, con «Deshacer». El botón pulsado no cambia de sitio en la pantalla, para poder marcar otro episodio.

## Motion

Solo con `prefers-reduced-motion: no-preference`. Nada espera a que acabe una animación.

| Momento | Movimiento | Duración |
| --- | --- | --- |
| Cambiar de página | Corte inclinado | 0,38 s |
| Abrir una ficha o volver | La tarjeta pulsada se convierte en la escena | 0,42 s |
| Marcar un episodio | La pintura avanza y cae el sello. La página no se mueve | 1 s |
| Terminar | El color llega al final y se estampa 完 | 0,6 s |
| Primera visita a la portada | Los montes se colocan por capas y cae nieve, pétalos, destellos u hojas | 0,9 s; menos de 5 s en total |
| Abrir un desplegable | Crece hasta su tamaño | 0,32 s |
| Pasar el puntero | Barrido del botón, hojas que se abren | 0,16 a 0,42 s |

## Do's and Don'ts

### Do:

- **Conserva** los huecos de la numeración y di cuándo falta un dato.
- **Comprueba** cada cambio de día, de noche, a 390 px y sin JavaScript.
- **Mantén** 44 px en lo que se pulsa.

### Don't:

- **No pintes** una parte si se desconoce el total: se queda a línea.
- **No imites** carátulas, personajes ni logotipos reales. Los rótulos son tipografía propia.
- **No uses** el amarillo para decorar ni solo el color o solo un kanji para decir algo.
- **No animes** lo que no responde a una acción, salvo la entrada de la portada.
- **No cargues** nada de fuera. La política de seguridad lo bloquea.
