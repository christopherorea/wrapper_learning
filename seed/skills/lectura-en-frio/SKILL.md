---
name: lectura-en-frio
description: Prueba de comprension de un ticket de Azure Boards (o de cualquier texto de tarea) por lectores sin contexto. Despacha 2 o 3 esclavos que reciben SOLO el texto del ticket, les hace las mismas preguntas abiertas (entregable, objeto del trabajo, forma del resultado, alcance y contradicciones, construir o reutilizar, criterio de hecho, primeros pasos, ambiguedades) y compara sus respuestas (en que coinciden, que lecturas alternativas aparecen y cuantas veces, y que dudas se repiten). Sirve para saber si la confusion es del texto del ticket o de quien lo lee, y para saber que aclarar antes de empezar. Usar cuando el usuario pide "lectura en frio", "prueba de comprension del ticket", "que entiende alguien sin contexto", "el ticket es ambiguo?", o pega respuestas de lectores para compararlas.
---

# Lectura en frio de un ticket

Un ticket ambiguo se nota cuando varios lectores sin contexto lo leen y llegan a
lugares distintos, o cuando todos piden las mismas aclaraciones. Este skill arma
esa prueba y compara las respuestas. Mide cuanto deja abierto el **texto**; no
mide que quiso decir quien lo escribio.

Nacio de una prueba sobre un ticket real: tres lectores, mismo modelo, mismas
preguntas, coincidieron en casi todo y en las mismas cinco dudas.

## Cuando usarlo y cuando no

- Si el usuario duda de si entendio bien un ticket, o si el ticket esta mal
  redactado: si.
- Si el usuario quiere saber **que quiso decir** el autor: no. Eso solo lo
  aclara el autor. Termina el reporte con las preguntas que hay que hacerle.
- Si el ticket menciona datos de clientes (nombres, identificadores): avisa al
  usuario y **no despaches**. Los textos de esta prueba salen de la sesion.

## Entradas

| Entrada | Por defecto | Notas |
|---|---|---|
| Ticket | obligatoria | Un numero de ADO, o el texto pegado por el usuario |
| Lectores | 3 | Con menos de 2 el resultado es anecdotico; dilo |
| Modelo | sonnet | El mismo para todos, para medir variacion y no diferencia entre modelos |
| Modo | ciega | `ciega`: solo preguntas abiertas. `dirigida`: ademas, una pregunta por cada frase que el usuario quiera probar |
| Frases a probar | ninguna | Solo en modo dirigida: frases textuales del ticket |
| Con epica | no | Anade titulo y descripcion de la epica padre; sube el contexto del lector |
| Respuestas pegadas | ninguna | Si el usuario ya trae respuestas de lectores, salta los pasos 1 a 3 |

## Paso 1: obtener el texto

Desde la raíz del proyecto:

```
python "$(git rev-parse --show-toplevel)/.claude/skills/lectura-en-frio/fetch_ticket_text.py" <ID> [--con-epica]
```

Imprime titulo, tipo, etiquetas, descripcion completa y criterios de aceptacion
si los hay. **Nunca** estado, persona asignada, comentarios ni historial: esos
datos le darian al lector contexto que el texto no trae. Usa `ADO_PAT`, o
`ADO_KEY` del entorno o del `.env` de la raiz; si falta, el script lo dice y
termina con codigo 2. Si no encuentra el ticket, termina con codigo 1.

Reglas del texto:
- Copialo **tal cual**, con sus errores de tecleo. No lo arregles ni lo resumas.
- El tipo del work item (Feature, Bug, etc.) va como campo propio. No lo pegues
  dentro del titulo: en la prueba original eso invento una duda que el ticket no
  tenia.
- Si el usuario pego el texto, no le agregues comentarios, estado ni conversaciones.

## Paso 2: la orden de cada lector

La misma orden para todos, entre comillas el texto del ticket. Plantilla:

```
Esta es una prueba de comprension de lectura. No uses ninguna herramienta: no
leas archivos, no busques en la web, no consultes memoria ni documentos del
proyecto. Responde solo con el texto de abajo y con lo que se pueda deducir de
el. Si algo no se puede deducir, dilo.

Eres alguien que recibe esta tarea en un tablero de trabajo y tiene que empezar
manana. Esta es toda la tarea, copiada tal cual (incluidos los errores de
tecleo):

<<<
{TEXTO DEL TICKET}
>>>

Responde en espanol, con numeracion, en 450 palabras como maximo en total. Para
cada respuesta da tu confianza de 0 a 100.

0. Contexto previo: ¿tenias algun conocimiento sobre este ticket, este proyecto
   o estas personas ademas del texto de arriba? Responde si o no, y cual.
1. En una frase, ¿cual es el entregable?
2. ¿Sobre que cosa recae el trabajo? Cita las palabras del texto que lo deciden.
3. ¿En que forma esperas el resultado (documento, codigo, datos, una decision,
   otra)? Cita las palabras.
4. ¿Que entra y que queda fuera del alcance? Si hay frases que parecen
   contradecirse, dilo y di como lo resolverias.
5. ¿Que construirias nuevo y que esperarias reutilizar o que ya exista? Cita las
   palabras.
6. ¿Como sabrias que terminaste? Cita el criterio de hecho; si no hay, dilo.
7. Dime tus tres primeros pasos concretos para empezar manana.
8. Lista hasta cinco ambiguedades o contradicciones del texto que te harian
   pedir una aclaracion.
```

**Modo dirigida.** Despues de la 8, anade una pregunta por cada frase que pase el
usuario: «Sobre la frase "…": da tu lectura, otra lectura posible si la hay, y tu
confianza». Las frases se copian textuales. Advertencia: en la prueba original,
las preguntas que senalaban frases concretas hicieron que los lectores
encontraran esas dudas con mas facilidad. Por eso la `ciega` es la lectura
principal; la `dirigida` se corre aparte y se compara.

## Paso 3: despachar

El orquestador (tu) lanza N esclavos en **un solo mensaje**, para que corran en
paralelo: herramienta Agent, tipo `general-purpose`, el modelo elegido, la misma
orden. Al explicar lo que haces, di orquestador y esclavos, no "agentes".

- Costo: cerca de 45 mil tokens por lector en la prueba original; con 3 lectores,
  unos 140 mil.
- Los esclavos **heredan** parte del contexto de la sesion (el indice de memoria
  y el nombre de la rama). Por eso la pregunta 0. Para que la prueba sea mas
  fria, corre el skill en un chat nuevo, desde una carpeta y una rama sin
  relacion con el ticket.
- No esperes en bucle: las respuestas llegan solas. No adelantes resultados.

## Paso 4: analizar

Con las respuestas de los esclavos o las que pego el usuario (en ese caso,
numeralas como lector 1, 2, 3 en el orden en que llegaron):

1. **Contexto previo.** Resume lo que declaro cada lector en la pregunta 0. Si
   alguno uso contexto ajeno al texto, dilo y marca que respuestas pudo afectar.
2. **Tabla por pregunta**, con una columna por lector y otra «¿coinciden?» (Si,
   Parcial, No). En cada celda va una frase corta, no la respuesta entera.
3. **Lecturas alternativas.** Donde un lector da mas de una lectura o los lectores
   se separan, lista cada lectura con su conteo («k de N»).
4. **Dudas repetidas.** Una ambiguedad nombrada por 2 o mas lectores es una duda
   del texto. Las nombradas por uno solo van aparte.
5. **Confianza.** Da el rango por pregunta. Con 60 o menos, el texto no cierra el
   punto.
6. **Lecturas de personas.** Si el usuario trae su lectura o la de otra persona,
   clasifica cada una: aparece como primera lectura, aparece como alternativa, o
   no aparece, con el conteo.
7. **Contradicciones de alcance** que todos los lectores detectaron y como la
   resolvieron.

No concluyas sobre la intencion de quien escribio el ticket ni sobre su
competencia: solo sobre lo que el texto permite leer.

## Paso 5: reporte

En este orden:
1. Una linea con el resultado.
2. La tabla del paso 4.
3. Lecturas alternativas, con conteo.
4. Dudas repetidas, escritas como preguntas cerradas con una respuesta por
   defecto, listas para llevar al autor del ticket. Solo si el usuario las pide.
5. **Limites**, siempre, los cuatro:
   - No fue fria del todo si los lectores heredaron contexto de la sesion.
   - Las preguntas pueden dirigir la lectura, sobre todo en modo dirigida.
   - Son pocas corridas del mismo modelo: muestran cuanto se repite una
     ambiguedad, no cuanto varia entre personas.
   - Son lectores automaticos: prueban que el texto admite varias lecturas, no
     que quiso decir el autor.

## Paso 6: bloque para pegar

Cierra con un bloque de 15 lineas como maximo (resultado, dudas repetidas con su
conteo y limites) que el usuario pueda pegar en otro chat o en una nota.

## Reglas

- No publiques nada en ADO, no envies nada a nadie, no uses la herramienta
  Artifact: todo queda en la sesion y en archivos locales.
- No incluyas en la orden comentarios del ticket, conversaciones ni la
  interpretacion del usuario: eso rompe la prueba.
- Sin nombres de clientes en ninguna parte del reporte.
- Si el usuario pide guardar el reporte, que sea como nota o task suya, no dentro
  de este skill.

## Verificacion del script

`python -m pytest .claude/skills/lectura-en-frio -q` (desde la raíz del
proyecto). Ningun control automatico corre estas pruebas; solo corren a mano.
