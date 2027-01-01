# PoC 2.1: protocolo de evaluación

Escrito el 31-12-2026, **antes de programar la regla nueva**. Huella en `results/poc2_1/frozen_sha256.txt`. Definiciones en [CRITERIA.md](CRITERIA.md).

**Pregunta.** ¿Puede el sistema reconocer una temporada que ya existe en las fuentes, sin unir lo que no debe ni callar cuando duda?

## Separación de datos

- **Por familias enteras, no por fichas.** Todas las temporadas de una obra quedan en el mismo lado, repartidas por la huella de su título ([split.py](../../src/anime_poc/poc21/split.py)).
- **Desarrollo:** la mitad de las familias, más toda familia ya etiquetada, auditada o vista al preparar esta PoC (1.115).
- **Reserva:** el resto. No se imprime ningún título suyo hasta congelar la regla. Solo se permiten recuentos.
- Las 120 fichas auditadas son **regresión**. No miden el acierto.

## Marcos

| Marco | Población | Para qué |
|---|---|---|
| **Directo** | TV, ONA y OVA de Annict desde 2005, en la reserva y con descriptor público | Lo que el sistema responde: une, declara ausente o duda |
| **Inverso** | Temporadas de Wikidata con fecha desde 2005, en la reserva | Lo que existe: ¿lo encontró el sistema? |

**Descriptor público:** el ID de MyAnimeList de la obra, si es único y su año coincide, con los datos de anime-offline-database (ODbL). Los auditores no reciben datos de
Annict, cuyas condiciones piden permiso para el uso comercial en IA y prohíben ofrecer sus datos en bloque. **Límite:** el marco solo representa las obras con ese ID.

## Muestra: 650 fichas

Se sortea **después** de congelar el código, con semilla fija. Si un estrato tiene menos fichas, se toman todas.

| Estrato | Fichas | Qué contiene |
|---|---|---|
| `links_evident` | 125 | Tres grupos de evidencia de acuerdo y ninguna contradicción |
| `links_hard` | 125 | El resto de las uniones |
| `absences_known_work` | 70 | «Conozco la obra, falta esta temporada» |
| `absences_unknown_work` | 70 | «No conozco la obra» |
| `doubts` | 60 | Casos que van a revisión |
| Inverso | 200 | Al azar simple |

## Cómo se evita que la muestra distorsione las cifras

El plan aprobado fijaba 60 dudas entre 630 fichas y pedía a la vez «dudas ≤ 15 %». **Era un error:** esa proporción la decide el sorteo, no el sistema.

1. **M5 se cuenta sobre todo el marco,** no sobre la muestra. No necesita etiquetas.
2. **M1 y M2 se ponderan** por el tamaño real de cada estrato.
3. **El intervalo también es estratificado** (método MOVER sobre los límites de Wilson). Simulado 4.000 veces por escenario: cubre el valor real entre el 92 y el 97 %.
4. **El estrato difícil tiene su propio límite.** Una media ponderada puede esconder un fallo concentrado en él.
5. Se publica también el valor sin ponderar, para que se vea la diferencia.
6. Los marcos directo e inverso no se mezclan.

## Métricas y umbrales

| | Métrica | Umbral |
|---|---|---|
| **M1** | Uniones correctas, ponderado | ≥ 98 %, con límite inferior ≥ 95 % |
| **M1h** | Errores en las uniones difíciles | ≤ 3,2 % (4 de 125) |
| **M2** | «No existe» es cierto, ponderado | ≥ 95 %, con límite inferior ≥ 90 % |
| **M2k** | Errores al decir «falta esta temporada» de una obra conocida | ≤ 4,3 % (3 de 70) |
| **M3** | Existe, y el sistema ni lo une ni avisa (inverso) | ≤ 1,5 %, con límite superior ≤ 5 % |
| **M4** | Existe y se une solo (inverso) | ≥ 90 % |
| **M5a** | Dudas, sobre **todo** el marco directo | ≤ 15 % |
| **M5b** | El registro correcto está entre los candidatos de la duda, cuando existe | ≥ 95 % |
| **M6** | Regresión: ningún acierto anterior pasa a ser un error | 0 |
| **M7** | Errores introducidos a propósito que las métricas detectan | Todos |

**Un acierto anterior que pasa a duda** no es un error, pero se cuenta y se publica.

### Los cuatro resultados que se distinguen

| Resultado | La temporada | El sistema |
|---|---|---|
| **Realmente ausente** | No tiene registro en nuestros datos | Lo dice |
| **Existente no identificada** | Tiene registro en nuestros datos | Dice que no |
| **Identificación incorrecta** | Es otra, o no existe | Une |
| **Ambigua** | Cualquiera | Duda y enseña candidatos |

Si el registro existe en Wikidata fuera de las clases que leemos, se cuenta aparte: es un límite de alcance, no un fallo de identificación.

## Verdad de referencia

1. **Claude y GPT** auditan las 650 fichas por separado, sin saber qué respondió el sistema.
2. Si coinciden en respuesta y registro, esa es la referencia.
3. Si no, **Gemini** arbitra. Recibe las discrepancias mezcladas con un 10 % de las fichas acordadas, sin saber cuáles son ni qué se respondió.
4. Si Gemini coincide con uno, decide. Si no, la ficha es **indecidible**.

### Lo que ve un auditor

- Todas las fichas directas tienen la misma forma: la temporada y varios registros candidatos en orden aleatorio, **sean uniones, ausencias o dudas**. No se marca cuál propone el sistema, ni si propone alguno.
- Las inversas muestran un registro de Wikidata y piden identificar la temporada.
- **20 fichas de control** con respuesta conocida, sin señalar. Proceden del lado de desarrollo y no cuentan en las métricas.

### Validez

| Comprobación | Consecuencia |
|---|---|
| Faltan respuestas o hay contradicciones de formato | El mismo auditor corrige esas filas, sin que se le diga la respuesta |
| Un registro citado no existe, o sus datos no son los alegados | Igual. Lo comprueba un programa |
| Acierta menos de 18 de los 20 controles | La auditoría no es válida y se repite en una sesión nueva |
| Sin acceso a la web, o vio respuestas previas | Igual |
| Gemini contradice más del 5 % de las fichas acordadas | Hay errores compartidos: el veredicto no puede ser «aprobada» |

**Una auditoría válida no se repite por su resultado. No se calcula ninguna métrica hasta tener las dos.**

## Veredicto

Las indecidibles se cuentan dos veces: todas como fallo y todas como acierto.

| Veredicto | Cuándo |
|---|---|
| **Aprobada** | Todos los umbrales se cumplen también en la peor lectura |
| **No aprobada** | Alguno falla incluso en la mejor |
| **No concluyente** | El resultado depende de las indecidibles, de errores compartidos o de una métrica sin casos |

Aprobar no inicia la PoC 3 ni equivale a una validación humana, que **sigue pendiente**.

## Potencia [S]

| Error real en evidentes / difíciles | Probabilidad de cumplir M1 y M1h |
|---|---|
| 0,1 % / 1 % | 95–100 % |
| 0,5 % / 2 % | 61–84 % |
| 1 % / 5 % | 10–13 % |
| 2 % / 10 % | 0,1 % |

Simulado con 100 y 150 uniones; el reparto definitivo, 125 y 125, es algo más favorable cuando las difíciles son pocas. **Un sistema solo aceptable puede no aprobar:** es el
precio de no aprobar uno malo.

## Cambios respecto al plan aprobado

| Plan | Ahora | Motivo |
|---|---|---|
| M5 medida en la muestra | Recuento sobre todo el marco | La muestra fija la proporción de dudas |
| Precisión sin ponderar | Ponderada, con límite propio para lo difícil | Los estratos no pesan lo mismo |
| 250 uniones sin distinguir | 125 evidentes y 125 difíciles | Al azar, casi todas serían evidentes y M1 no probaría nada |
| 120 ausencias | 140, en dos estratos | Con 120, un solo error en el estrato grande podía hacer fallar M2 |
| 630 fichas | 650 | Por lo anterior |
| Serie nueva con otro título: serie distinta | Decide la clasificación oficial | Ajuste del propietario |
| Remontaje: siempre exhibición del original | Se separa la reemisión simple del remontaje sustancial | Ajuste del propietario |
| «Dos apoyos independientes» | Además, se comprueba el origen declarado | Ajuste del propietario |
| Ficha con un candidato a la vista | Varios en orden aleatorio, también en las ausencias | Un candidato único delata la respuesta |
| Separación por fichas | Por familias enteras | Una temporada enseña cómo se escriben sus hermanas |
| Datos de Annict en las fichas | Descriptores de anime-offline-database | Condiciones de Annict |
| Estrenos de enero de 2027 | Prueba adicional pendiente | Aún no existen en las fuentes. No decide el veredicto |

## Regla de congelación

Orden obligatorio: criterios y protocolo → regla → pruebas y regresión → huella del código → sorteo → auditoría. **Si el código de la regla cambia después del sorteo, la muestra deja de valer.**
