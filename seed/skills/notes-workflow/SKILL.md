---
name: notes-workflow
description: Convenciones y procedimiento para crear, editar, renombrar u organizar las notas del proyecto (referencia estable, no la investigacion de un problema puntual) -- numeracion por bloque B.N, Resumen visual apto para escuchar, estado vigente sin bitacora de fechas, indice 0.0 completo, README neutro, sin nombres de clientes, y como actualizar referencias al renombrar sin romper nada. Usar cuando el usuario pide "crea una nota", "anade esto a mis notas", "organiza mis notas", o cuando un hallazgo merece quedar como concepto estable. Para investigar un problema usar task-workflow; para ejecutar codigo, solucion-tdd.
allowed-tools: Bash(python "${CLAUDE_PROJECT_DIR}/exec.py" rutas)
---

## Mapa de ubicaciones de este proyecto

!`python "${CLAUDE_PROJECT_DIR}/exec.py" rutas`

Lee ese mapa antes de empezar: dice donde vive cada cosa en este proyecto. Una ubicacion "no declarada" no
existe aca: usa el resumen de este skill, salta el paso que la necesite y dilo en el reporte. Si el mapa dice
ERROR, la configuracion esta rota: avisalo y usa el resumen de este skill hasta que se arregle.

Fuentes de verdad (se actualizan ahi, no aca), segun el mapa de arriba:
- el README de la coleccion `notas` -- para que es la carpeta, regla de numeracion, que va a git.
- el documento `indice_notas` -- el unico indice completo, por bloque.
- "Nota de formato para toda la carpeta" en el documento `metodologia` -- formato.

Procedimiento, por si esas fuentes no se pueden leer:

1. **Nota o task.** Una nota es un concepto estable o un mapa que quedo
   desactualizado. Investigar un bug o revisar un PR es una task
   (coleccion `tasks`, `NN_...`, skill `task-workflow`). Ejecutar un plan de codigo es
   `solucion-tdd`. Investigar y resolver van en documentos separados; entre
   ellos, solo un puntero de una linea.
2. **Editar antes que crear.** Busca si ya hay una nota del tema y si sigue
   vigente contra el codigo actual. Si existe, se reescribe en el lugar. Lo
   superado se corrige o se saca, no se guarda "por las dudas".
3. **Numeracion `B.N_TITULO.md`.** El numero antes del punto es el tipo:
   `0` indice y referencia general, `1` referencia tecnica de una pieza
   puntual, `2` como trabaja el usuario (convenciones, metodologias), `3`
   episodios con fecha. `N` es el siguiente libre dentro del bloque (mira
   la carpeta de la coleccion `notas`). Sin subcarpetas: el lector (`app/server.py`) solo lista
   el primer nivel. La coleccion `tasks` no usa esta regla, sigue con `NN_`.
4. **Estructura.**
   - *Resumen visual* arriba: poca prosa, uno o dos diagramas mermaid
     (horizontales por defecto) y una tabla compacta. Sin "/" ni "_" en esta
     seccion: el usuario la escucha con texto a voz.
   - *Color de estado.* Si la nota compara un antes y un despues o clasifica
     puntos por lo que les pasa, se pinta: verde se anade, amarillo cambia o
     esta sin decidir, rojo se quita, gris queda igual (paleta exacta en la
     nota de formato de la metodologia).
     Leyenda dentro del mermaid, un solo significado de color por diagrama,
     y en tablas una columna de marca primero (⬜ Igual, 🟩 Se anade, 🟨
     Cambia, 🟥 Se quita) siempre con la palabra al lado y una frase debajo
     que cuenta las marcas. En el Resumen visual sin emojis: los colores se
     explican en una frase. Sin estado que comparar, no se pinta.
   - *Caratula* en blockquote: Tarea, Fecha, Estado.
   - *Todos los detalles*: en una nota de referencia, secciones adaptadas al
     tema (no se fuerzan las siete de una task). Sin identificadores con
     forma de codigo en el cuerpo (rutas, funciones, hashes): se numeran
     "Hallazgo 1, 2..." en prosa y la seccion Fuentes mapea cada numero a su
     ruta o enlace real. Fuentes es la unica seccion exenta.
   - *Numeros que se citan* (hallazgos, decisiones, fuentes): van como
     etiqueta de texto, `- **Hallazgo 3.** ...`, o en una columna de tabla,
     nunca como lista numerada de Markdown, que ignora los numeros escritos y
     cuenta de 1 en 1 (1, 22, 2 se ve como 1, 2, 3 y las citas apuntan a otra
     cosa). Tampoco una linea que empiece con "N. " en medio de un parrafo.
     Se verifica con el script del skill `task-workflow`, no a ojo:
     `python "${CLAUDE_SKILL_DIR}/../task-workflow/check_numeracion.py" <carpeta de notas del mapa>`
     (acepta un archivo o la carpeta; sale con 1 si hay error). Detalle en la
     nota de formato de la metodologia.
5. **Estado vigente, resumido.** Nada de "Ultima actualizacion", bitacoras
   al final, ni marcas como "(desde el 1 de septiembre)" o "Nota del 4 de
   septiembre". Si un dato cambio, se reescribe en presente. Las fechas solo
   quedan cuando son contenido: episodios y cronologias del bloque 3, la
   Fecha de la caratula, y fechas dentro de una cita en Fuentes.
   **Generales, no atadas a lo que manana no se puede rastrear.** Una nota
   de los bloques 0 a 2 explica la regla o el mecanismo en general. No la
   ancles a hashes de commit (desaparecen con el squash), numeros de PR o
   rama, nombres de campo puntuales, ni a estados del momento ("hoy ningun
   control corre..."). El caso concreto con todos sus identificadores vive
   en la task correspondiente; la nota, en Fuentes, apunta a esa task.
6. **Lenguaje.** Concreto y con el modelo propio del usuario (campeon y
   retador, orquestador y esclavo), no eufemismos que esconden el mecanismo.
   Sin conclusiones evaluativas ya masticadas ("esto es grave"). Sin
   referencias al modelo como autor.
7. **Privacidad.** Ningun nombre ni numero de caso de cliente, ni siquiera en
   archivos locales: "Caso A", "Caso B". En las notas que van a git (`0.0`,
   `0.1`) tampoco nombres de companeros, solo roles.
8. **Despues de crear o renombrar:**
   - agrega la nota al documento `indice_notas` (tabla del Resumen visual por
     bloque y lista de archivos);
   - el README solo cambia si cambia la regla, y queda neutro: no resume
     notas;
   - si un skill apunta a la nota, actualiza el puntero; si la nota es la
     fuente de un skill nuevo, agrega el skill al documento `tabla_de_skills` y a la
     lista del documento `glosario`;
   - si es generica y se quiere en git, agrega `!<carpeta de notas>/B.N_TITULO.md`
     al `.gitignore` de la raiz.
9. **Renombrar sin romper referencias.**
   - Arma el mapa viejo -> nuevo explicito. Para buscar, usa `grep` de
     Bash: la herramienta Grep respeta `.gitignore` y, si las colecciones `notas` y
     `tasks` estan ignoradas, no encuentra nada ahi.
   - Busca solo en texto (`--include=*.md --include=*.html --include=*.py
     --include=*.json`) en las carpetas de las colecciones del mapa, `app`, `.claude` y la carpeta de memoria.
     Nunca armes una alternancia que empiece con `\|` vacio: coincide con
     todos los archivos, binarios incluidos.
   - Reemplaza solo los nombres completos y vuelve a buscar los viejos.
   - Despues busca las referencias cortas, que sed no ve: "`05`", "nota
     14", "notas/32", rangos como "(00-05)". Ojo con "nota 05 de esta
     carpeta" dentro de una task: puede ser una task, no una nota.
   - Archivos rastreados por git (`0.0`, `0.1`): `git mv` y actualiza el
     `.gitignore`.
   - Verifica el orden del lector (ordena por nombre, sin distinguir mayusculas), desde la carpeta del
     lector: `python -c "import server; print([f['name'] for f in server._collect('<carpeta de notas del mapa>')[0]])"`
10. **Checklist final.** Resumen visual sin "/" ni "_" ni emojis; colores de
    estado con leyenda y con la palabra junto a cada marca; sin bitacora de
    fechas; `check_numeracion.py` sin errores sobre las notas tocadas; sin
    nombres de clientes; indice `0.0` al dia; ninguna referencia
    rota (busqueda de nombres viejos vacia); sin commit ni push salvo pedido
    explicito.
