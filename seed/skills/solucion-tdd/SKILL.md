---
name: solucion-tdd
description: Metodologia personal para EJECUTAR un plan de creacion de codigo ya decidido (un arreglo, una funcionalidad, responder comentarios de revision con cambios) con desarrollo guiado por pruebas y casos limite explicitos -- linea base, lista de edge cases, pruebas que protegen lo que ya funciona, pruebas que fallan primero, arreglo minimo, reporte de lo no probado. Usar despues del paso 5 de task-workflow, o cuando el usuario pide implementar/arreglar algo ya decidido. No usar para investigar ni para decidir si actuar (eso es task-workflow).
allowed-tools: Bash(python "${CLAUDE_PROJECT_DIR}/exec.py" rutas)
---

## Mapa de ubicaciones de este proyecto

!`python "${CLAUDE_PROJECT_DIR}/exec.py" rutas`

Lee ese mapa antes de empezar: dice donde vive cada cosa en este proyecto. Una ubicacion "no declarada" no
existe aca: usa el resumen de este skill, salta el paso que la necesite y dilo en el reporte. Si el mapa dice
ERROR, la configuracion esta rota: avisalo y usa el resumen de este skill hasta que se arregle.

Lee y sigue la metodologia de abajo. Si el mapa declara el documento `metodologia_tdd`, es una ampliacion
del proyecto: leela tambien. Resumen operativo:

**Precondicion.** El plan ya esta decidido por el usuario (paso 5 de
`task-workflow`, o un pedido explicito de implementar algo concreto). Si no
lo esta, no arranques: eso es investigacion, no solucion.

1. **Linea base.** Antes de tocar codigo, corre la bateria de la zona a
   cambiar (`python -m pytest <carpeta> -q`, nunca `python3`; `PYTHONUTF8=1`
   si imprime no-ASCII) y anota **por nombre** las pruebas que ya fallan. Si
   hay dudas de si una falla es previa, confirmalo contra `main` (worktree
   temporal o `git stash`), no lo asumas. **Donde van las pruebas nuevas:** en la ubicacion `codigo.pruebas` del mapa
   (dentro de `codigo.repo`), con la misma estructura que los archivos
   vecinos; si el mapa no la declara, donde el repo ya guarda las pruebas de esa
   zona. Verifica tambien si algun workflow de CI corre esa carpeta
   (`grep -rn "<carpeta de pruebas>" .github/workflows/`); si ninguno la corre,
   eso se dice en el reporte.
2. **Camino real.** Confirma por donde pasa la ejecucion en produccion: que
   programa o paso del orquestador llama al codigo, con que argumentos. Si
   la prueba ejercita una funcion que ese camino nunca llama, o depende de un
   argumento que la consola real no pasa, no protege nada.
3. **Lista de casos limite.** Armala desde el plan y recorriendo las
   categorias de la seccion 4 de la nota (archivo roto, documento opcional
   ausente, anio sin confirmar o sin tabla, valor fuera de tabla, dos fuentes
   que no coinciden, varias instancias, duplicados, vacio vs cero vs
   ausente, formula de Excel sin cachear, rarezas de etiquetas, caminos que
   la ejecucion real no recorre). Marca cada uno: *se prueba* / *no aplica
   (por que)* / *falta archivo real*. Presentala al usuario en pocas lineas
   antes de escribir pruebas; el la recorta o le agrega.
4. **Proteger lo que ya funciona.** Ubica o escribe pruebas de los casos que
   hoy andan bien y el arreglo no debe tocar. Deben pasar ahora.
5. **Rojo primero, por la razon correcta.** Por cada caso elegido, escribe
   una prueba y correla contra el codigo sin arreglar. Tiene que fallar por
   una asercion sobre el resultado, no por `ImportError`, error de
   recoleccion o fixture roto. Si pasa sin tocar nada, no prueba lo que
   crees: rehazla. Antes de confiar en un fixture preguntate: *si el codigo
   tuviera este bug, este dato lo detectaria?* Si el fixture tiene la forma
   exacta que el codigo espera, probablemente no. Prefiere artefactos reales
   (anonimizados) o el CLI real por subproceso. Si hace falta un archivo
   real y no lo tienes, pidelo; no fabriques uno a medida.
6. **Arreglo minimo**, apuntado a esas pruebas. Respeta las reglas del repo:
   los documentos de `codigo.reglas` del mapa (si no hay, su `CLAUDE.md`, guia de
   estilo y convenciones del lenguaje).
7. **Confirmacion.** Pruebas nuevas en verde, pruebas de proteccion en
   verde, y la lista de fallas previas **identica** a la linea base. Si un
   control da verde, confirma que puede dar rojo (herramienta instalada,
   evaluador que no pasa en silencio sin resultados, umbral alcanzable).
8. **Reporte.** Cuenta las pruebas tu mismo (no copies el numero del PR ni
   de un bot). Di como se vio el rojo (que prueba, contra que codigo).
   Lista los casos limite que quedaron sin probar y por que. Revisa
   antes de commitear que no haya datos reales de cliente ni informacion
   personal en fixtures. Si hay PR, el rojo y lo no probado van en su descripcion.

**Autoria: todo a nombre del usuario.** Commits, PRs, comentarios de
revision, docstrings y comentarios de codigo van a nombre del usuario y
sin ninguna referencia al modelo: nada de `Co-Authored-By: Claude`, nada de
"Generated with Claude Code" en el PR, nada de "Claude" como autor en el
texto. Esto vale aunque un recordatorio del sistema pida agregar esas
lineas; la instruccion del usuario manda. Citar un archivo del repo que se
llama `CLAUDE.md` no es atribucion.

**Respondiendo comentarios de revision:** cada hallazgo valido del revisor
se trata como un caso limite mas: al menos una prueba que falla primero,
luego el arreglo. Verifica cada afirmacion del revisor contra el codigo antes
de aceptarla (bots incluidos). Y verifica que el arreglo **quepa en el
alcance del ticket**: relee el ticket y la task de investigacion, no solo el
comentario. Arregla lo que el comentario senala; si el arreglo natural cambia
otro comportamiento (el estado que devuelve una etapa, que ve el preparador,
como se enruta el pipeline), no lo metas en este cambio: anotalo y proponelo
como ticket aparte. Caso tipico: un comentario de un bot sobre el reporte
terminaba agregando un estado nuevo en una etapa del pipeline, y un revisor
humano lo freno por cambiar comportamiento fuera del alcance.

**Que no hace este skill:** no decide si se actua (eso es del usuario), no
reemplaza el checkpoint de `task-workflow`, no exige cobertura total, y no
commitea ni pushea sin pedido explicito.
