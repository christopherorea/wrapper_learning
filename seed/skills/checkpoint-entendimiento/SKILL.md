---
name: checkpoint-entendimiento
description: Revision de entendimiento estilo Bloom+ZPD antes de seguir con el resto del trabajo. Hace 2-3 preguntas puntuales sobre el material que se este discutiendo (una nota, una investigacion, o lo que se venga hablando en la sesion) y NO las responde -- espera que el usuario las conteste con sus palabras. Usar cuando el usuario pide "revisemos entendimiento", "checkpoint", "antes de pasar al resto", o como paso 4 aislado del skill task-workflow.
allowed-tools: Bash(python "${CLAUDE_PROJECT_DIR}/exec.py" rutas)
---

## Mapa de ubicaciones de este proyecto

!`python "${CLAUDE_PROJECT_DIR}/exec.py" rutas`

Lee ese mapa antes de empezar: dice donde vive cada cosa en este proyecto. Una ubicacion "no declarada" no
existe aca: usa el resumen de este skill, salta el paso que la necesite y dilo en el reporte. Si el mapa dice
ERROR, la configuracion esta rota: avisalo y usa el resumen de este skill hasta que se arregle.

Sigue el protocolo concreto descrito en el Paso 4 del documento `metodologia` del mapa de arriba.

Ese documento es la fuente de verdad. Resumen para no perder el hilo si no se
puede leer:

1. Identifica qué material está en discusión (una nota, una investigación de
   la coleccion `tasks` del mapa, o el tema que se viene hablando en la sesión).
2. Formula 2-3 preguntas puntuales que cubran: causa raíz / relación entre
   piezas, qué capas o archivos se tocan, y qué pasaría con un cambio parcial
   o mal hecho. Calibra la dificultad a lo que el usuario ya demostró
   entender (ZPD) — ni preguntas triviales de "recordar", ni preguntas que
   requieran información que nunca se dio.
3. **No respondas tus propias preguntas.** Espera las respuestas del usuario
   con sus palabras antes de seguir.
4. Si una respuesta muestra un hueco, no repitas la misma pregunta: baja de
   nivel (ejemplo concreto, comparación con un caso ya resuelto en
   la coleccion `tasks`) y vuelve a preguntar sobre ese punto específico.
5. Solo cuando las respuestas cierran, confírmalo explícitamente ("sí, hubo
   subida en la pirámide") — no sigas a ninguna acción/creación por tu cuenta
   aunque las respuestas parezcan correctas; el usuario decide cuándo se
   pasa al resto.

Este skill es el Paso 4 del skill `task-workflow`, aislado para poder
invocarse solo, sin correr el ciclo completo de 5 pasos.
