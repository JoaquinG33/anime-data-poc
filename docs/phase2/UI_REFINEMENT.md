# Refinamiento de la interfaz

> **Sustituido** por el [rediseño integral](../redesign/REDESIGN.md). Se conserva como registro de la fase 2.

Estado al 02-01-2027. Es una interfaz presentable a terceros, **no la identidad definitiva**: no hay logotipo ni marca. Nadie ajeno al proyecto la ha
probado todavía; la [guía de evaluación](FIRST_USE_GUIDE.md) sirve para hacerlo.

Capturas en este equipo, fuera del repositorio porque contienen datos del catálogo: `var/phase2/shots-before/` (28) y `var/phase2/shots-after/` (30).

## Diagnóstico inicial

| Problema | Dónde | Efecto |
|---|---|---|
| Cabecera verde oscura, filas dentro de un marco, iniciales de colores sin significado | Todas | Aspecto de panel de administración |
| Cinco campos del mismo peso en una fila | Inicio | La búsqueda no destaca |
| Registrar un episodio pedía dos pasos: cambiar el número y guardar | Ficha | Lento para la acción más repetida |
| Sin acceso a lo que se está viendo | Inicio | Hay que ir a «Mi lista» para retomar |
| Aviso ámbar grande por un final de serie atrasado en la fuente | Ficha de *Frieren* | Alarma falsa: parece que el dato de la temporada está mal |
| Sin forma de corregir una pulsación equivocada | Lista y ficha | Miedo a tocar |
| Tres estados | Lista | Nada entre «Viendo» y «Completado» |

## Decisiones

**Idea:** una hoja de animación. Papel blanco, grafito y un solo lápiz azul, el que usan los animadores para el trazo previo. El azul significa «aquí se puede
actuar» o «aquí ya estuviste». El rojo queda para corregir: avisos y borrados.

**Un solo elemento con carácter:** el **lomo** de cada obra. Es su título japonés en vertical, como en una estantería, y se llena desde abajo según los episodios
vistos. Da identidad sin usar imágenes protegidas. Lo mismo está siempre escrito al lado, así que no depende del color ni de saber japonés.

- **Sin** tarjetas, sombras, degradados, texto en mayúsculas ni animaciones de entrada. Las filas se separan con una línea fina.
- **Temporadas** como una tira de casillas unidas, T1, T2, T3, con una marca bajo las vistas. Es igual en la búsqueda y en la ficha.
- **Sistema central** en `:root` de [`app.css`](../../src/anime_project/static/app.css): 12 colores, 7 espacios, 5 tamaños de texto, 2 radios y 2 alturas de control.
  Descrito en [DESIGN.md](../../DESIGN.md).
- **Fuentes del sistema.** Ningún recurso externo.

## Antes y después

| Pantalla | Antes | Ahora |
|---|---|---|
| Inicio | Filtros y búsqueda al mismo nivel | Pregunta directa, campo grande, tres filtros en una línea en todos los anchos y «Seguir viendo» |
| Búsqueda | Serie y temporada con el mismo aspecto | «Temporada 2» siempre junto al nombre, tira de temporadas en la serie y explicación si no hay coincidencia exacta |
| Ficha | Datos y progreso mezclados | Identidad, progreso y datos, en ese orden. Procedencia plegada |
| Registro | Dos pasos | Un botón, «Marcar ep. 8 como visto», con **Deshacer** |
| Correcciones | Formulario siempre visible | Plegado en «Corregir el registro», con nota y fechas |
| Avisos | Un solo nivel | Aviso rojo si puede llevar a error; nota gris si solo informa |
| Estados | 3 | 5: viendo, por ver, en pausa, completado y abandonado |

**Protección contra errores:** dos pulsaciones rápidas cuentan un episodio, todo cambio se puede deshacer, quitar pide confirmación y dos pestañas no se pisan.

## Comprobaciones

`tests/mvp/browser_check.py`, sobre el catálogo real y una lista temporal:

| | Chrome 159 | Firefox 162 | WebKit 27.2 |
|---|---|---|---|
| Vistas revisadas | 190 | 190 | 190 |
| Análisis axe (WCAG 2.2 A y AA) | 82, sin infracciones | 82, sin infracciones | 82, sin infracciones |
| Solicitudes externas / errores de JavaScript | 0 / 0 | 0 / 0 | 0 / 0 |

- **Anchos:** 320, 360, 390, 768, 1024, 1440 y 1920 px, con 14 páginas cada uno. Ni desplazamiento horizontal ni texto fuera de su bloque.
- **Texto al 200 %** a 768 y 1440 px.
- **Áreas táctiles** de 44 px como mínimo en botones, campos, temporadas y navegación.
- **Teclado**, foco visible, enlace para saltar al contenido y todo el recorrido **sin JavaScript**.
- **Movimiento reducido:** las dos únicas transiciones se desactivan.

**¿Detecta fallos de verdad?** Se redujeron a propósito los controles y la comprobación falló, como debía. Aun así, una captura a 320 px mostró un texto bajo un botón
que no había visto: se corrigió y se añadió esa detección. También se recuperó el salto al contenido en WebKit, perdido al rehacer la plantilla.

## Pendiente

1. **Probarlo con personas.** Ninguna comprobación automática dice si se entiende.
2. Lectores de pantalla reales: solo se ha comprobado la estructura.
3. El orden inicial pone primero las series con más temporadas. Ayuda a ver para qué sirve, pero quizá no sea lo que alguien espera.
4. Un título muy largo en japonés se corta en el lomo. El título completo está al lado.
5. Los géneros salen como los escribe la fuente: «anime y manga de aventuras».

## Para la etapa de identidad

- Decidir el nombre antes que el logotipo: «Anime Project» es provisional.
- Conservar el lomo y el lápiz azul solo si las personas los reconocen y les ayudan.
- Valorar un tema oscuro. No se hizo ahora porque duplica el trabajo de contraste sin una petición clara.
- Las imágenes exigen licencia: ver [IMAGES.md](../poc2/IMAGES.md). El diseño actual no las necesita.
