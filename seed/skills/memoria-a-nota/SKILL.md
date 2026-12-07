---
name: memoria-a-nota
description: Consolida la memoria de trabajo (lo que se aprendio, definio o decidio durante la sesion, o lo que el usuario senale) en una nota de referencia estable. Separa lo que es concepto estable (va a la nota) de lo que es investigacion de un caso (va a una task), preferencia del usuario (va a la memoria de Claude) o ruido (se descarta), verifica cada afirmacion contra evidencia antes de escribirla, y entrega la nota con el formato de notes-workflow. Usar cuando el usuario pide "consolida esto en una nota", "pasa lo que hablamos a una nota", "guarda lo aprendido", "memoria de trabajo a nota", o al cerrar una sesion que dejo conceptos que no deben perderse. No es un resumen de la sesion ni una bitacora; para investigar un problema usar task-workflow.
allowed-tools: Bash(python "${CLAUDE_PROJECT_DIR}/exec.py" rutas)
---

## Mapa de ubicaciones de este proyecto

!`python "${CLAUDE_PROJECT_DIR}/exec.py" rutas`

Lee ese mapa antes de empezar: dice donde vive cada cosa en este proyecto. Una ubicacion "no declarada" no
existe aca: usa el resumen de este skill, salta el paso que la necesite y dilo en el reporte. Si el mapa dice
ERROR, la configuracion esta rota: avisalo y usa el resumen de este skill hasta que se arregle.

Este skill decide **que** entra a la nota. **Como** se escribe, numera, indexa y verifica lo dicta el skill
`notes-workflow`: cargalo antes de escribir y sigue sus pasos de numeracion, estructura, estado vigente,
privacidad y despues de crear. Aca no se repiten esas reglas.

## Que es la memoria de trabajo

Lo que esta en juego en la sesion y se perderia al cerrarla: definiciones que se fijaron, mecanismos que se
entendieron, decisiones tomadas y su razon, cifras con su fuente, preguntas que quedaron abiertas. La fuente por
defecto es la conversacion de la sesion mas los archivos que el usuario senale (una task en curso, una nota
a actualizar). La memoria de Claude sobre el usuario (preferencias, forma de trabajar) no es fuente de la nota:
eso se guarda alla, no aca.

## Procedimiento

1. **Inventario.** Recorre la sesion y lista cada item de memoria de trabajo en una linea: que es y de donde
   sale (mensaje del usuario, archivo leido, resultado de una corrida). No agregues nada que no se haya dicho,
   leido o corrido en la sesion.
2. **Clasifica cada item.** Un solo destino por item:
   - *Nota*: concepto estable o mecanismo que seguira siendo cierto manana. Es lo unico que entra.
   - *Task*: el caso concreto con sus identificadores (PR, rama, hash, numeros de una corrida). Si ya hay una
     task del tema, el item va ahi y la nota solo la apunta en Fuentes; si no hay y hace falta, sugiere abrirla
     con `task-workflow` y no la abras aca.
   - *Memoria de Claude*: una preferencia o regla de como trabaja el usuario.
   - *Descartar*: estado del momento, intentos fallidos sin leccion, charla.
3. **Decide el destino de la nota.** Editar antes que crear: busca en la coleccion `notas` del mapa una nota
   del tema que siga vigente y reescribela en el lugar. Si hay mas de un tema, una nota por tema. Si el destino
   es ambiguo (dos notas candidatas, o duda entre editar y crear), pregunta en una linea antes de escribir; si
   no, sigue.
4. **Verifica antes de escribir.** Cada afirmacion que pasa a la nota se contrasta con evidencia: el codigo o
   el archivo actual, o la salida de una corrida de esta sesion. Lo que el usuario o Claude dijeron de memoria,
   sin respaldo, no entra como hecho: se verifica ahora o se deja fuera y se reporta. Una cifra va con su
   fuente en la seccion Fuentes. Si una afirmacion de la sesion resulta falsa o cambio, la nota recoge lo
   verificado, no lo que se dijo.
5. **Escribe en presente y en general.** Estado vigente, sin "hoy hablamos de", sin fechas de sesion, sin
   hashes ni numeros de PR en el cuerpo. Las preguntas abiertas que dependen de una decision van a la task
   que las gobierna, no a una nota de referencia; si no hay task, una seccion corta de preguntas abiertas
   con quien decide.
6. **Sigue `notes-workflow` hasta el final.** Numeracion por bloque, Resumen visual apto para escuchar,
   caratula, indice actualizado, verificador de numeracion sin errores, sin nombres de clientes.
7. **Reporte corto al usuario**, en este orden: la nota creada o editada, que items entraron, que items se
   fueron a otro destino (y cual), que se descarto y que no se pudo verificar. Una tabla de dos columnas
   alcanza. No resumas la nota: el usuario la lee en el lector.

## Limites

- No crea ni edita tasks, ni la memoria de Claude, desde este skill: solo los nombra como destino.
- No hace commit ni push salvo pedido explicito.
- Nada sale de la maquina: ni a servicios externos ni a documentos compartidos.
- Sin nombres ni numeros de caso de clientes, ni siquiera en la lista de inventario del reporte: "Caso A",
  "Caso B".
- No es un resumen de la sesion. Si al terminar la nota se lee como "lo que paso", hay que reescribirla como
  "como funciona".

## Checklist final

Cada item clasificado; solo conceptos estables en la nota; cada afirmacion verificada o reportada como no
verificada; Fuentes con la ruta de cada cifra; sin bitacora ni fechas de sesion; formato y verificador de
`notes-workflow` cumplidos; indice al dia; reporte con lo que salio a otros destinos; sin commit ni push.
