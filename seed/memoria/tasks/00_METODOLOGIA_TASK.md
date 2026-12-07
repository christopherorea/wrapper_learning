# 🧭 Metodología de Task: de la pregunta a la decisión de crear

**Contexto:** este archivo documenta la metodología personal de cinco pasos para
investigar antes de decidir un plan de creación (Task → Investigación →
Entendimiento → Checkpoint → Plan de creación), basada en la Taxonomía de Bloom
y la Zona de Desarrollo Próximo de Vygotsky. Está vigente y se aplica en cada
task nueva de esta carpeta.

---

## Resumen visual

Antes de decidir crear algo, sigo siempre el mismo camino: planteo el
problema, Claude investiga y lo deja escrito, subimos entendimiento juntos con
la ayuda justa, confirmamos que de verdad entendí, y recién ahí decido yo qué
se construye. El paso de crear nunca lo da Claude solo.

```mermaid
flowchart LR
    T[Planteo el problema] --> I[Claude investiga y lo deja escrito]
    I --> E[Subimos entendimiento juntos, con la ayuda justa]
    E --> C{Confirmamos: subio de verdad el entendimiento}
    C -->|No, falta algo| E
    C -->|Si, subio de verdad| P[Yo decido el plan de creacion]

    style T fill:#E3F2FD,stroke:#1565C0,color:#1B1B1B
    style I fill:#FFF9C4,stroke:#F9A825,color:#1B1B1B
    style E fill:#E8EAF6,stroke:#4527A0,color:#1B1B1B
    style C fill:#FFE0B2,stroke:#E65100,color:#1B1B1B
    style P fill:#C8E6C9,stroke:#2E7D32,color:#1B1B1B
```

| # | Paso | Quién decide | Dónde queda |
|---|---|---|---|
| 1 | Task: planteo la pregunta o el problema, con el contexto que ya tengo | Yo | En la conversación |
| 2 | Investigación: Claude investiga y traduce lo encontrado a un archivo nuevo | Claude | Un archivo nuevo en la carpeta de tareas |
| 3 | Entendimiento: subimos la pirámide de Bloom apoyándonos en las notas base, con Claude calibrando la ayuda a mi zona de desarrollo próximo | Claude y yo | Diagramas, tablas y aclaraciones dentro del mismo archivo |
| 4 | Checkpoint: confirmamos juntos que sí hubo una subida real en la pirámide, no solo que Claude respondió | Claude y yo | En la conversación, puede resumirse en el archivo |
| 5 | Plan de creación: decido yo qué se hace con esto, arreglar, crear rama, abrir ticket | Yo | Una rama, un ticket o un pull request, fuera de la carpeta de notas |

---

> **Tarea:** Metodología personal de cinco pasos para investigar antes de decidir un plan de creación
> **Marco teórico:** Taxonomía de Bloom + Zona de Desarrollo Próximo (ZPD) de Vygotsky
> **Fecha:** 12 de agosto, 2026
> **Estado:** vigente y en uso activo — se aplica en cada task nueva de `docs/tasks/`

---

## Todos los detalles

**Marco teórico:** [Bloom's Taxonomy](https://es.wikipedia.org/wiki/Taxonom%C3%ADa_de_Bloom)
(la pirámide Recordar → Entender → Analizar → Evaluar → Crear, ya usada en
`0.0_INDICE_MAESTRO.md` → sección "Cómo Usar Esta Documentación") + **ZPD**
(Zona de Desarrollo Próximo, Vygotsky): aprendo mejor con la cantidad justa de
guía — ni que me resuelvan todo, ni que me dejen sin apoyo.

**Regla clave:** el paso 5 nunca lo decide Claude solo. Investigar y explicar
es trabajo de Claude; decidir crear/actuar es siempre mío.

**Nota de formato para toda la carpeta:** cada nota de `docs/notas/` y cada
investigación de `docs/tasks/` debe empezar con una sección **Resumen visual**
como la de este mismo archivo: poca prosa, uno o dos diagramas mermaid clave
y una tabla compacta que resuma el contenido, pensada para escucharse en voz
alta de un tirón. Dentro de esa sección puntual no se usan los caracteres "/"
ni "_" — se leen mal en voz alta —; el resto del documento sí puede usarlos
con normalidad. El detalle denso (tablas extendidas, diagramas adicionales,
checklists) va siempre después de esa sección, nunca antes.

**Color para leer una tabla o un diagrama al vuelo.** Cuando un documento
compara un antes y un después, o clasifica puntos por lo que les pasa
(se mantiene, se añade, cambia, se quita), el estado se pinta, no se
explica en prosa. La paleta exacta está en la leyenda de esa nota de formato.

| Significado | Mermaid | Marca en tabla |
|---|---|---|
| Se añade | `fill:#C8E6C9,stroke:#2E7D32` | 🟩 Se añade |
| Cambia, o podría cambiar y no se decidió | `fill:#FFF9C4,stroke:#F9A825` | 🟨 Cambia |
| Se quita | `fill:#FFCDD2,stroke:#C62828` | 🟥 Se quita |
| Queda igual | `fill:#ECEFF1,stroke:#455A64` | ⬜ Igual |

- **Un diagrama, un solo significado de color.** Los colores de arriba son
  de estado. Los del ciclo de cinco pasos (azul, amarillo, índigo, naranja)
  identifican etapas y no llevan leyenda. No mezclar los dos usos en el
  mismo diagrama; si es de estado, el verde es "se añade" y nada más.
- **Leyenda dentro del diagrama,** como un subgraph "Leyenda" con un nodo
  por color y el significado escrito en el nodo ("verde: se añade"). Que
  nadie tenga que buscar qué quería decir el amarillo. Si un color no
  aparece (nada se quita), el nodo queda igual y dice "ninguno": que el
  rojo esté vacío también es información.
- **El color nunca va solo.** La marca de la tabla lleva siempre la
  palabra al lado (🟨 Cambia, no solo 🟨) y el nodo lleva su texto: se
  tiene que poder leer en blanco y negro, con daltonismo y escuchado.
- **Tabla de estado: la marca va primera,** en su propia columna, con una
  línea antes que dice qué significa cada marca y de dónde sale cada
  columna. Se ordena por lo que importa (primero lo que cambia) o por el
  orden natural del proceso, pero una sola de las dos en toda la tabla.
- **Cierre con la cuenta.** Debajo de la tabla, una frase que cuente las
  marcas ("de nueve puntos, cinco quedan igual, dos se añaden, dos
  cambian, ninguno se quita"). Es lo que se lee primero y confirma que el
  color dice lo mismo que el texto.
- **En el Resumen visual no van emojis** (el lector de voz los dice mal).
  Ahí el color vive solo en el diagrama, y una frase en prosa explica los
  colores con palabras: "verde es lo que se añade, amarillo lo que podría
  cambiar, gris lo que queda igual". Las marcas con emoji van en la tabla
  de la sección 6 o en las secciones de detalle.
- **Solo cuando hay estado que comparar.** Una tabla de datos sin antes y
  después (un inventario, una lista de fuentes) no se pinta: el color
  que no distingue nada es ruido.

**Los números que se citan van como texto, no como lista numerada.** Una lista
numerada de Markdown ignora los números escritos: arranca en el primero y cuenta
de 1 en 1. Si se reordena o se agrupa (1, 22, 2), el visor muestra otros números
y cada cita ("decisión 22") apunta a otra cosa sin avisar. Lo que otras
secciones citan (decisiones, hallazgos, fuentes, pendientes, comentarios) se
escribe como etiqueta de texto, `- **Decisión 22.** ...`, o en una columna de
tabla; la lista numerada solo sirve para pasos que nadie cita. Tampoco se deja
una línea que empiece con "N. " en medio de un párrafo (al partir una frase en
líneas): algunos visores la vuelven lista. Esto se verifica con script, no a
ojo: antes de dar un archivo por escrito, y siempre después de reordenar o
agrupar, correr `python .claude/skills/task-workflow/check_numeracion.py docs/tasks/NN_....md`
(acepta también una carpeta). Marca ERROR si un número escrito no es el que
mostraría el visor o si una familia de etiquetas tiene huecos o repetidas, y
AVISO por la línea partida; sale con código 1 si hay error. Origen: task 52,
donde 20 de 26 decisiones se mostraban con otro número.

**Lo que falta decidir va como etiquetas anidadas, no como tabla ni lista.**
En la sección 6 de una task, cada cosa que el usuario tiene que decidir (o
verificar) es una etiqueta con el nombre del tema (minúsculas y guiones),
sola en su línea, con lo que hay que decidir en su primera línea de texto; las
subdecisiones van adentro como más etiquetas; y cuando el usuario decide, el
tema lleva un bloque `<resuelto>` con lo decidido. El nombre no se repite en el
archivo. Ejemplo:

```
<orden-de-union>
Unir main primero o arreglar los comentarios primero.
   <ubicacion-etapas>
   Dónde caen las etapas nuevas.
   </ubicacion-etapas>
</orden-de-union>
```

El estado vive en el propio archivo y se maneja con `python app/decisiones.py`
(no se lleva en la memoria de la conversación): `estado` cuenta lo decidido,
`siguiente` entrega el tema que toca (una pila: primero la subdecisión más
profunda cuyas hijas ya están resueltas; al resolverla, su tema pasa a ser el
siguiente), `resolver <task> <tema> <texto>` escribe el `<resuelto>`,
`reabrir` lo quita y `check` revisa la estructura (cierres, nombres repetidos,
vacíos) y sale con código 1 si hay error. `<task>` es una ruta o el número
(`52`). Un tema con subtemas no se pregunta: cuando todos sus subtemas están
resueltos y no tiene `<resuelto>` propio, queda resuelto por ellos y su texto
pasa a ser un resumen (una línea por subtema con la primera frase de lo
decidido; por eso la primera frase de un `<resuelto>` dice la decisión en
corto); reabrir un subtema reabre al tema. Claude no resuelve un tema por su
cuenta: lo decide el usuario (paso 5)
y Claude lo registra con `resolver`. El botón Decisiones del lector muestra,
por task, cuántas faltan y cuál sigue, y dentro de la nota las etiquetas se
dibujan como cajas anidadas. Correr `check` antes de dar el archivo por escrito.

Cada archivo describe el estado vigente, resumido. Cuando algo cambia se
reescribe en el lugar: no se agrega una bitácora de actualizaciones con
fecha al final, ni marcas del tipo "desde el 1 de septiembre" o "nota del 4
de septiembre" en el texto. Las fechas solo aparecen cuando son contenido:
un episodio o una cronología, la fecha de la carátula, o una fuente citada.

### 1. El ciclo completo

```mermaid
flowchart TD
    T["1. TASK<br/>Yo planteo el problema<br/>+ contexto que ya tengo"]
    I["2. INVESTIGACION<br/>Claude busca (grep, git log, código)<br/>y lo escribe en docs/tasks/NN_....md"]
    E["3. ENTENDIMIENTO<br/>Apoyo en docs/notas/ (bloques 0 y 1)<br/>Bloom + ZPD: la ayuda<br/>justa, no de mas no de menos"]
    C["4. CHECKPOINT<br/>Confirmamos juntos:<br/>subio de verdad la piramide?"]
    D{"Subio de verdad?"}
    P["5. PLAN DE CREACION<br/>YO decido que se hace<br/>(arreglar, rama, ticket, etc.)"]

    T --> I --> E --> C --> D
    D -->|"no, falta algo"| E
    D -->|"si"| P

    style T fill:#E3F2FD,stroke:#1565C0,color:#1B1B1B
    style I fill:#FFF9C4,stroke:#F9A825,color:#1B1B1B
    style E fill:#E8EAF6,stroke:#4527A0,color:#1B1B1B
    style C fill:#FFE0B2,stroke:#E65100,color:#1B1B1B
    style D fill:#ECEFF1,stroke:#455A64,color:#1B1B1B
    style P fill:#C8E6C9,stroke:#2E7D32,color:#1B1B1B
```

El loop entre **Entendimiento ↔ Checkpoint** puede repetirse varias veces
(pedir otro diagrama, otra pregunta, otro ángulo) antes de llegar al paso 5 —
eso es normal y es justo lo que pasó en el caso de referencia (abajo).

### 2. Paso a paso

#### Paso 1 — Task (yo)

Planteo el problema tal como lo tengo, aunque sea informal ("me comentaron de
esto...", "no lo veo en mis notes"). Si tengo contexto adicional (un ticket,
un comentario de alguien, un archivo), lo doy en este paso — no hace falta
que esté ordenado.

#### Paso 2 — Investigación (Claude)

Claude investiga con las herramientas que tenga a mano (buscar código, leer
git log/blame, leer archivos relevantes) y **traduce el hallazgo a un
markdown dentro de `docs/tasks/`**. Este documento es la
investigación cruda: qué se buscó, qué se encontró, causa raíz si aplica.
Ejemplo: `docs/tasks/03_REFERENCIA_ROTA_EN_ARCHIVO_DE_CONFIGURACION.md`.

El archivo arranca con una sección **Resumen visual** (poca prosa, uno o dos
diagramas mermaid clave y una tabla compacta) antes de cualquier otra cosa —
pensada para escucharse en voz alta desde el lector de notas. Dentro de esa
sección puntual no se usan los caracteres "/" ni "_" (se leen mal en voz
alta). El detalle técnico completo (tablas extendidas, diagramas
adicionales, checklists) va siempre después de esa sección, nunca antes.

**Plantilla de "Todos los detalles":**
después del resumen visual y la carátula, el detalle técnico se organiza en
siete secciones numeradas, en este orden:

1. Problema
2. Lo que se tendría que hacer
3. Solución propuesta (lo que el PR o el cambio efectivamente hace/propone)
4. Diagrama de arquitectura (de flujo, de proceso, o el que aplique al caso)
5. Pruebas (las que ya existen + validación propia si se hizo)
6. Notas extra (límites conocidos, hallazgos sin resolver, lo que no se
   evaluó todavía)
7. Fuentes consultadas

**El primer acercamiento del usuario a estos documentos es en formato
podcast, escuchado de un tirón:** por eso
las secciones 1 a 6 tampoco llevan identificadores con forma de código —
rutas de archivo, nombres de función o variable, hash de commit, código de
regla de lint — ni siquiera como cita entre paréntesis al final de una
oración. Un identificador así, leído en voz alta, se escucha como "diagonal
barra diagonal barra" más números sueltos, y eso solo alcanza para perder el
hilo de lo que se está explicando. La explicación va siempre en palabras
llanas ("se arregló al día siguiente", "un módulo distinto de otra nómina");
cuando hace falta que un hallazgo puntual se pueda rastrear a su fuente
exacta, se numera en prosa ("Hallazgo 1", "Hallazgo 2") y la sección 7 trae
la lista numerada correspondiente con la ruta, el hash o el enlace real —
así el rastro técnico sigue existiendo para quien abre el archivo a mirarlo,
sin interrumpir a quien lo está escuchando. Un número que se lee con
sentido propio (un número de PR, un monto en dólares, una fecha) no es un
problema y no hace falta sacarlo — el disparador es específicamente el token
con forma de código. La única sección exenta de esta regla es la 7 (Fuentes
consultadas): es un rastro para consultar mirando, no está pensada para
escucharse.

**Dos modos de task, y hay que confirmar cuál aplica antes de escribir:**
la primera pregunta al arrancar el paso 2 es de quién es la
rama o el PR que se investiga.

- **Modo auditor** — la rama/PR es ajena (de otra persona, ya abierta como
  PR). Claude audita un trabajo que no es propio. Acá sí hay algo externo
  con que contrastar: comentarios de revisión, límites que el propio PR ya
  documenta. La sección 6 (Notas extra) es donde van *mis* hallazgos
  propios — lo que encontré leyendo el código o probando con datos reales,
  que nadie más señaló todavía. Si algo ya estaba notificado en el PR (un
  comentario de revisión, un límite que el propio PR documenta) y ya se
  resolvió, eso no es un hallazgo mío: se anota igual en la sección 6, pero
  como resuelto, no como candidato a revisar, y se dice de dónde salió (ej.
  "comentario de Copilot, resuelto en el commit X"). No mezclar los dos sin
  aclarar la fuente.
- **Modo task desde cero** — no hay una rama/PR ajena bajo revisión (es una
  pregunta o problema que arranca de cero, o es trabajo propio). No hay
  nada "ya notificado" con qué contrastar, así que la distinción de arriba
  no aplica. El hallazgo central (la causa raíz que Claude investigó) va
  arriba, en Problema / Solución propuesta (secciones 1-3), como resultado
  principal de la investigación — no se guarda en Notas extra. La sección 6
  queda para lo secundario: hallazgos de paso que no son el problema
  central, curiosidades encontradas mientras se investigaba, y lo que no se
  decidió todavía (una task de este modo incluye secciones
  "Lo que NO es un bug" y "Qué no decidí todavía"). La investigación corre siempre contra `main`, no
  contra la rama que esté casualmente checked out.

Prosa completa está bien en cualquiera de estas secciones cuando una causa
raíz genuinamente la necesita (por ejemplo, la causa raíz de un bug con varias
capas) — lo que no va es la conclusión evaluativa ya masticada
("esto es grave", "hay que priorizarlo"): esa evaluación se construye en
conversación (paso 3), no se precocina en el archivo. Cuando un paso es
mecánico o secuencial, un diagrama corto reemplaza mejor un párrafo que
una lista numerada de texto.

En este paso Claude **no decide** todavía si hay que arreglar algo — solo
reporta qué encontró y, si aplica, propone opciones. Una "solución
propuesta" documentada en la sección 3 es la propuesta ya hecha por el PR o
el cambio bajo revisión (o una opción a explorar, sin comprometerse) — no
reemplaza la decisión de actuar, que sigue siendo el paso 5.

#### Paso 3 — Entendimiento (Claude + yo, usando `docs/notas/`)

**Antes que nada: ¿el mapa sigue vigente?** Antes de explicar cualquier
hallazgo técnico puntual, Claude revisa si existe una nota base en `docs/notas/`
para esa parte del sistema y si sigue vigente (vocabulario, arquitectura,
nombres) contra el estado actual del código — no basta con que la nota
exista. Si está desactualizada o no existe, eso es el trabajo real de este
paso: actualizarla o crearla (Recordar → Entender general) es prerequisito
antes de entrar a analizar el hallazgo puntual. Señalar una línea de código
específica asumiendo un mapa que ya cambió no es ZPD, es aire: no hay
andamiaje real debajo. (El caso de referencia 2, abajo, es el ejemplo de cuando
esto se saltó.)

A partir de la investigación cruda, construimos entendimiento real:

- Claude usa el material de `docs/notas/` (glosario, arquitectura, diagramas ya
  existentes) como andamiaje — no repite teoría que ya está documentada, la
  referencia.
- Aplico **Bloom**: no me quedo en "recordar el dato" (el archivo no existe),
  subo a "entender" (por qué no existe, cómo se relacionan las piezas) y
  "analizar" (qué patrón se repite, qué otras capas se tocan).
- Claude aplica **ZPD**: calibra cuánto explicar según lo que ya demuestro
  entender. Si pido "ayúdame a entender mejor" (como con el diagrama mermaid),
  es señal de que el nivel de ayuda no era suficiente todavía — Claude debe
  bajar un escalón y dar más andamiaje (visual, ejemplos, precedentes en
  `docs/notas/`), no simplemente repetir la misma explicación.

**Mecanismo por defecto para entregar hallazgos:** cuando
una investigación arroja varios hallazgos (ej. una auditoría con N bugs),
Claude no los explica todos de una con el mismo nivel de detalle. Entrega la
lista completa rápido, como en el paso 2, pero marca 2-3 como candidatos a
profundizar — señalando dónde mirar (archivo:línea) y preguntando qué veo yo
ahí, en vez de explicar directo. Yo elijo cuáles trabajar así y cuáles tomar
ya explicados; no todo hallazgo necesita el mismo nivel de involucramiento.
Cuando pida ayuda sobre uno elegido, Claude no repite la misma explicación
con otras palabras: baja a una prueba concreta y ejecutable (un repro corto,
un ejemplo con datos reales que yo pueda evaluar), y da por normal que el
primer ejemplo sea débil y haya que rehacerlo — eso también es parte del
proceso, no una falla del intento anterior.

#### Paso 4 — Checkpoint (confirmación conjunta)

Antes de pasar a crear algo, confirmamos explícitamente que hubo una subida
real en la pirámide — no basta con que Claude haya "respondido". Señales de
que sí subió:
- Puedo explicar la causa raíz con mis propias palabras.
- Sé qué archivos/capas se tocan y por qué, no solo cuál es "el fix".
- Puedo anticipar qué se rompe o no se rompe si se cambia.

Si no se cumple, se vuelve al paso 3 (más entendimiento), no al paso 5.

Este paso también existe como skill aislado (`checkpoint-entendimiento`),
para invocarlo solo sin correr el ciclo completo de 5 pasos. El protocolo
exacto y la lista completa de skills personales viven en
`docs/notas/0.1_COWORK_PROFUNDO.md` → "Skills personales (nivel usuario) vs. nivel
proyecto" — no se repite aquí para no tener el mismo texto en dos lugares.

#### Paso 5 — Plan de creación (yo decido)

Solo cuando el checkpoint está confirmado, decido el plan: arreglar, abrir
ticket, crear rama, escribir el PR. Esto es intencional — es el punto más
alto de Bloom (**Crear**), y la taxonomía original lo reserva para quien tiene
el criterio completo del problema, no para quien solo lo investigó.

Cuando el plan decidido es un cambio de código, cómo se ejecuta (casos
límite, pruebas antes del arreglo) es una metodología aparte, no un paso más
de esta: el skill `solucion-tdd` (`.claude/skills/solucion-tdd/`).

### 3. Bloom aplicado a esta carpeta de notas

| Nivel Bloom | Dónde vivo en este sistema | Quién lo hace |
|---|---|---|
| 🟢 **Recordar** | el glosario de la carpeta de notas (si existe), hechos sueltos de la investigación cruda | Cualquiera, lectura directa |
| 🟡 **Entender** | los diagramas de la carpeta de notas, diagramas mermaid ad hoc dentro de `docs/tasks/NN_....md` | Claude propone, yo pregunto hasta que cierra |
| 🟠 **Analizar** | El cuerpo de `docs/tasks/NN_....md` (causa raíz, capas tocadas, detalle por archivo) | Claude investiga, yo reviso |
| 🔴 **Evaluar** | El checkpoint del paso 4 (¿de verdad subió?) | Conjunto — ninguno lo hace solo |
| 🟣 **Crear** | Rama/ticket/PR (paso 5) | **Yo, siempre** |

(Extiende la tabla ya existente en `docs/notas/0.0_INDICE_MAESTRO.md` →
"Cómo Usar Esta Documentación", aplicándola específicamente al ciclo de una
task en `docs/tasks/`.)

### 4. ZPD — el rol de Claude en el paso 3

La Zona de Desarrollo Próximo es la franja entre "lo que ya puedo entender
solo" y "lo que no puedo entender aunque me lo expliquen ahora". El trabajo
de Claude en el paso 3 es quedarse ahí, ni más acá ni más allá:

- **Demasiado poco andamiaje** (síntoma: pido "ayúdame a entender mejor",
  "no lo veo claro") → Claude debe bajar de nivel: diagrama, ejemplo concreto,
  comparar con un precedente ya resuelto en `docs/notas/`.
- **Demasiado andamiaje** (síntoma: explicaciones largas de teoría que ya
  demostré conocer) → Claude debe subir de nivel: ir directo a la causa raíz
  y las consecuencias, sin repetir lo básico.
- **Señal de que el nivel es correcto:** empiezo a hacer preguntas de
  "analizar/evaluar" (¿qué más se rompe?, ¿esto es igual al caso de
  `02_RUN_STATE_MOVE_IMPACTO.md`?) en vez de preguntas de "recordar"
  (¿qué es este archivo?).
- **El mapa puede estar desactualizado** (síntoma: la nota de referencia en
  `docs/notas/` describe una arquitectura, vocabulario o nombres que ya no
  coinciden con el código actual) → esto invalida cualquier calibración de
  ZPD que se apoye en ella. Antes de asumir que tengo el andamiaje de una
  nota existente, Claude confirma que sigue describiendo el sistema real. Si
  no, actualizarla es el verdadero paso 3, no un desvío del paso 3.

### 5. Caso de referencia: referencia rota en un archivo de configuración

| Paso | Qué pasó en la sesión |
|---|---|
| 1. Task | *"me comentaron de esto: References to config-template.v3.json, but the real file does not exist"* |
| 2. Investigación | Claude corrió `grep` sobre el repo, `git log -S` para rastrear el commit que renombró el archivo, y escribió `docs/tasks/03_REFERENCIA_ROTA_EN_ARCHIVO_DE_CONFIGURACION.md` con la causa raíz (el "v3" era la versión del motor de conversión, no del archivo) |
| 3. Entendimiento | Pedí *"hazme un diagrama en markdown mermaid para entender mejor"* → señal de ZPD: la explicación en prosa no fue suficiente, hacía falta visual. Claude bajó de nivel con dos diagramas (historial + estado actual) |
| 4. Checkpoint | Al confirmar dónde guardar el diagrama quedó claro que ya entendía la diferencia entre "archivo real" y "referencia rota" — no hubo que re-explicar la causa raíz |
| 5. Plan de creación | Decidí yo: *"el ticket es NNNNNN, ayúdame a crear la rama"* — recién ahí se creó la rama |

### 6. Caso de referencia 2: revisión de un PR ajeno

| Paso | Qué pasó en la sesión |
|---|---|
| 1. Task | *"me pidieron revisar este PR... ayudame a entender qué se intenta arreglar, qué se hizo y qué encontrar que esté mal"* |
| 2. Investigación | Claude corrió 3 agentes en paralelo (lógica del script nuevo, cobertura de tests, wiring entre etapas) y dejó una task de revisión con ~7 bugs propios encontrados, más los ya reportados por el PR |
| 3. Entendimiento | Funcionó bien en 2 puntos puntuales, cuando pedí "no le entiendo": Claude no repitió la explicación, armó un repro ejecutable en Python — y el primer ejemplo resultó débil, tuvo que rehacerlo. Ahí sí hubo entendimiento real (evalué la prueba, no solo la leí). **Pero** falló como default: Claude señaló líneas de código específicas asumiendo que yo tenía un mapa vigente del pipeline actual (etapas, agentes, skills) |
| 4. Checkpoint | Al preguntarme cómo ajustar el proceso, salió el problema real: mi nota base de arquitectura describía un pipeline conceptual de hace tiempo que ya no era el repo actual — no tenía la ZPD que Claude asumía |
| 5. Plan de creación | Decidí yo: ajustar esta metodología primero (este mismo archivo), y dejar la reconstrucción de la nota de arquitectura como una task futura, antes de retomar bug-hunting técnico |

**Lección que quedó codificada arriba (Paso 3 y sección 4):** el checkpoint no
solo evalúa si subí la pirámide sobre el hallazgo puntual — también puede
revelar que el andamiaje de base (`docs/notas/`) ya no es válido. Cuando eso pasa,
el ajuste correcto no es "explicar mejor el bug", es actualizar el mapa
primero.

### ✅ Checklist para la próxima task

- [ ] Planteé el problema con el contexto que tengo (no hace falta pulirlo)
- [ ] Claude investigó y dejó un `.md` nuevo en `docs/tasks/NN_....md`
- [ ] Corrió `check_numeracion.py` sobre el archivo y salió sin errores (los números que se citan van como etiqueta de texto, no como lista numerada)
- [ ] Lo que falta decidir está como etiquetas y `python app/decisiones.py check NN` sale sin errores
- [ ] Antes de explicar un hallazgo puntual, Claude chequeó si la nota base de `docs/notas/` para esa parte del sistema sigue vigente (si no, eso se actualiza primero)
- [ ] De los hallazgos, elegí cuáles profundizar socráticamente y cuáles tomar ya explicados
- [ ] Pedí lo que me faltó para entender (diagrama, ejemplo, comparación con otra task) — y si pedí de nuevo, Claude bajó a una prueba concreta, no repitió la misma explicación
- [ ] Confirmé el checkpoint: puedo explicar la causa raíz y qué se toca, con mis palabras
- [ ] Decidí yo el plan de creación (y recién ahí se crean ramas/tickets/PRs)

---

## Fuentes

- `docs/notas/0.0_INDICE_MAESTRO.md` — marco Bloom original
- Caso de referencia 1 (sección 5) y caso de referencia 2 (sección 6): sesiones reales, anonimizadas; el 2 dio origen al ajuste de Paso 3 y sección 4
