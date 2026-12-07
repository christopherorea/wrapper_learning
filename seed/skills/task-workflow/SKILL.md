---
name: task-workflow
description: Metodologia personal de 5 pasos para investigar y aprender antes de decidir un plan de creacion (Task -> Investigacion -> Entendimiento -> Checkpoint -> Plan de creacion), usando Bloom's Taxonomy y ZPD. Usar cuando el usuario plantea una pregunta o problema de investigacion y quiere seguir este ciclo antes de decidir que se construye o se arregla.
allowed-tools: Bash(python "${CLAUDE_PROJECT_DIR}/exec.py" rutas)
---

## Mapa de ubicaciones de este proyecto

!`python "${CLAUDE_PROJECT_DIR}/exec.py" rutas`

Lee ese mapa antes de empezar: dice donde vive cada cosa en este proyecto. Una ubicacion "no declarada" no
existe aca: usa el resumen de este skill, salta el paso que la necesite y dilo en el reporte. Si el mapa dice
ERROR, la configuracion esta rota: avisalo y usa el resumen de este skill hasta que se arregle.

Lee y sigue al pie de la letra la metodologia descrita en el documento `metodologia` del mapa de arriba.

Ese documento es la fuente de verdad (se actualiza ahi, no aqui). Resumen para
no perder el hilo si el archivo no se puede leer:

1. **Task** — el usuario plantea el problema con el contexto que tenga a mano.
2. **Investigacion** — investigo (codigo, git log, archivos) y escribo lo
   encontrado en un markdown nuevo dentro de la coleccion `tasks` del mapa,
   como `NN_<slug>.md` (numero siguiente al ultimo existente en esa
   carpeta).
3. **Entendimiento** — antes de explicar un hallazgo puntual, chequeo si la
   nota base de la coleccion `notas` del mapa para esa parte del sistema sigue vigente contra
   el codigo actual; si no, actualizarla es el paso 3 real, no un desvio.
   Con varios hallazgos, no explico todos igual: marco 2-3 como candidatos a
   profundizar (senalo donde mirar y pregunto que ve el usuario, en vez de
   explicar directo) y el usuario elige cuales trabajar asi. Subo la
   piramide de Bloom (Recordar -> Entender -> Analizar) calibrando a la ZPD:
   si pide "ayuda a entender mejor" es señal de bajar de nivel con una
   prueba concreta y ejecutable (no repetir la misma explicacion en prosa),
   y esta bien que el primer ejemplo sea debil y haya que rehacerlo.
4. **Checkpoint** — antes de proponer accion, confirmo con el usuario que de
   verdad subio la piramide (puede explicar la causa raiz con sus palabras,
   sabe que capas se tocan) y no solo que "recibio una respuesta".
5. **Plan de creacion** — el usuario, y solo el usuario, decide que se hace
   con esto (arreglar, ticket, rama, PR). Yo no salto a este paso solo.
   Si el plan es un cambio de codigo, su ejecucion la gobierna otro skill,
   `solucion-tdd`; este skill termina aca.

Al llegar al paso 2, siempre dejar el hallazgo escrito en la coleccion `tasks`
del mapa, como `NN_<slug>.md`, antes de seguir — es el registro de la
investigacion cruda, independientemente de si despues se decide actuar.

Ese archivo (y toda nota de la coleccion `notas`) arranca con una seccion "Resumen
visual": poca prosa, uno o dos diagramas mermaid clave y una tabla compacta
que resuma el contenido — pensada para escucharse en voz alta de un tiron en
el lector de notas. Dentro de esa seccion puntual no se usan los caracteres
"/" ni "_" (se leen mal en voz alta); el resto del documento si puede
tenerlos con normalidad. Despues del resumen visual va una caratula corta
(bloque con blockquote: tarea, fecha, estado), y recien despues "Todos los
detalles" en siete secciones numeradas: 1. Problema, 2. Lo que se tendria
que hacer, 3. Solucion propuesta, 4. Diagrama de arquitectura, 5. Pruebas, 6.
Notas extra, 7. Fuentes consultadas. Prosa completa esta bien ahi cuando
una causa raiz la necesita, pero sin conclusion evaluativa ya masticada
("esto es grave", "hay que priorizar esto") -- esa evaluacion se construye
en el paso 3, no se precocina en el archivo.

Color de estado (detalle y paleta en la nota de formato de
la metodologia). Cuando el documento compara
un antes y un despues o clasifica puntos por lo que les pasa, se pinta: verde
se anade, amarillo cambia o esta sin decidir, rojo se quita, gris queda
igual. En el mermaid, un subgraph "Leyenda" con un nodo por color y su
significado escrito (si nada se quita, el rojo queda y dice "ninguno"). En
la tabla, una columna de marca primero (⬜ Igual, 🟩 Se anade, 🟨 Cambia,
🟥 Se quita), siempre con la palabra al lado, y debajo una frase que cuenta
las marcas. Un diagrama, un significado de color: los colores de etapa del
ciclo de cinco pasos no se mezclan con los de estado. En el Resumen visual
sin emojis; los colores se explican en una frase con palabras.

Numeros que se citan (decisiones, hallazgos, fuentes, pendientes, comentarios):
se escriben como etiqueta de texto, `- **Decision 22.** ...`, o en una columna
de tabla; nunca como lista numerada de Markdown, que ignora los numeros
escritos y cuenta de 1 en 1 (1, 22, 2 se ve como 1, 2, 3 y las citas apuntan a
otra cosa). Tampoco dejar una linea que empiece con "N. " en medio de un
parrafo. Antes de dar el archivo por escrito, y siempre despues de reordenar o
agrupar, correr el verificador de este skill (no confiar en leerlo a ojo):

    python "${CLAUDE_SKILL_DIR}/check_numeracion.py" <carpeta de tasks del mapa>/NN_<slug>.md

Marca ERROR si un numero escrito no es el que mostraria el visor o si una
familia de etiquetas tiene huecos o repetidas, y AVISO por la linea partida;
sale con codigo 1 si hay error. Detalle y origen en la nota de formato de
la metodologia. Sus pruebas estan junto al script, en `test_check_numeracion.py`.
El skill `notes-workflow` usa el mismo script.

Lo que falta decidir (paso 5) va en la seccion 6 como etiquetas anidadas, no
como tabla: `<tema>` con lo que hay que decidir en su primera linea, las
subdecisiones adentro como mas etiquetas y `<resuelto>` con lo decidido. El
nombre de la etiqueta es el del tema (minusculas y guiones), va sola en su
linea y no se repite en el archivo. El estado vive en el archivo y se maneja
con el script, no con la memoria de la conversacion:

    python app/decisiones.py estado [NN]            avance de la task, o de todas
    python app/decisiones.py siguiente NN           el tema que toca ahora (la pila)
    python app/decisiones.py resolver NN <tema> <texto>
    python app/decisiones.py reabrir NN <tema>
    python app/decisiones.py check NN               estructura; sale 1 si hay error

La pila entrega primero la subdecision mas profunda cuyas hijas ya estan
resueltas. Un tema con subtemas no se pregunta: con todos sus subtemas
resueltos queda resuelto por ellos y su texto es un resumen (la primera frase
de cada `<resuelto>` dice la decision en corto). Se trabaja por subtemas: `siguiente`, se le pregunta al usuario, y
solo con su respuesta `resolver`. Claude no resuelve un tema solo. El boton
Decisiones del lector muestra por task que falta. Formato completo en la nota
de formato de la metodologia; pruebas con
`python -m pytest app -q`.

Antes de escribir, confirmar de quien es la rama/PR en cuestion -- cambia
donde va cada hallazgo. Si es ajena (de otra persona, ya abierta como PR):
modo auditor, la seccion 6 es para *mis* hallazgos propios, distinguidos
de lo que ya vino notificado (comentario de revision, limite que el propio
PR documenta) y marcado como tal, no como si fuera mio. Si no hay rama/PR
ajena (task desde cero, o trabajo propio): no aplica esa distincion, el
hallazgo central (la causa raiz investigada) va arriba en Problema/Solucion
propuesta, y la seccion 6 queda solo para lo secundario y lo que no se
decidio todavia.
