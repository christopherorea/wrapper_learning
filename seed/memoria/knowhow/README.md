# knowhow

## Resumen visual

Esta carpeta guarda el **know-how ideal**: lo que deberías saber de un tema, escrito como datos. El lector lo compara contra tus notas y tus investigaciones y te dice cuánto de eso ya está escrito en tus palabras.

```mermaid
flowchart LR
    K[JSON de know-how en esta carpeta] --> S[puntuador]
    N[tus notas y tus tasks] --> S
    S --> D[tablero del lector]
    S --> C[consola: python app/scorer.py]
```

| Pieza | Qué es |
|---|---|
| Dominio | Un área grande del tema |
| Concepto | Una idea concreta dentro de un dominio, con su nivel de Bloom y su peso |
| Hecho | Una afirmación comprobable que ese concepto debe cubrir, con los patrones que la detectan en tus notas |
| Lectura | Un material de estudio y los conceptos que cubre |
| Nota para trabajar | Algo útil que no puntúa, por ejemplo cómo difiere tu repo de lo que enseña el material |

## Para qué sirve

Mide **cobertura de evidencia**, no comprensión. Un concepto puede estar cubierto en una nota y no entenderse, o entenderse y no estar escrito. La comprensión la confirma el checkpoint de la metodología; el lector junta las dos señales (cobertura automática y tu autoevaluación).

Es opcional. Sin esta carpeta, o sin el módulo `dominio` en `lector.yaml`, el resto del lector funciona igual y el tablero de cobertura queda vacío.

## Qué va en git

Solo este README. Los `*.json` resumen material interno o de un cliente, así que se quedan locales (`.gitignore` ya lo hace). Escribe en ellos solo conceptos generales, nunca nombres ni identificadores de un cliente.

## Cómo se conecta

1. En `lector.yaml`, declara el módulo (ver `lector.ejemplo.yaml`):

   ```yaml
   modulos:
     dominio:
       knowhow: app/knowhow
       corpus: [notas, tasks]   # colecciones contra las que se compara
   ```

2. Pon uno o más `*.json` en esta carpeta. Se leen todos, en orden de nombre, y se juntan.
3. Abre el lector: el tablero muestra la cobertura. Cambia el JSON y se actualiza solo.

Si algún archivo no valida, el know-how no se muestra a medias: el tablero lista qué arreglar.

## Formato

Cada archivo es un objeto JSON con estas claves, todas opcionales salvo que otro dato las necesite.

| Clave | Contenido |
|---|---|
| `meta` | `title`, `source` y lo que quieras documentar del conjunto |
| `domains` | Lista de `{id, title, summary}` |
| `concepts` | Lista de conceptos (abajo) |
| `reading_list` | Lista de `{id, title, covers}`; `covers` son ids de conceptos |
| `work_notes` | Lista de `{id, text, concept?, title?, evidence?}`; no puntúan |

**Concepto.** Obligatorios: `id`, `domain` (un dominio existente), `title`, `summary`, `bloom` (`recordar`, `comprender`, `aplicar`, `analizar`, `evaluar` o `crear`), `weight` (1, 2 o 3) y `facts` (al menos uno). Opcionales: `requires` (ids de otros conceptos, sin ciclos), `anchors` (regex que delatan que el tema se nombra), `questions` (`{q, ...}`), `practice` (`{id, text}`), `sources`, `tags`.

**Hecho.** Obligatorios: `id` (único en todos los archivos), `text` y `match`, una lista de regex. Opcionales: `weight` (1 a 3), `taught_in` (dónde lo enseña el material), `stale` (patrones que, si aparecen, marcan una posible contradicción; admiten `unless`) y `repo_today` (`{status, text}`, con status `same`, `nuance`, `differs`, `missing`, `external` o `unchecked`; `text` es obligatorio en `nuance`, `differs` y `missing`).

## Cómo puntúa

- Cada `.md` se parte en fragmentos (párrafo, ítem de lista, fila de tabla, bloque de código o diagrama), cada uno con su ruta de encabezados.
- Un hecho está cubierto cuando **todos** sus patrones de `match` aparecen en un mismo fragmento. Las regex no distinguen mayúsculas ni acentos, y el encabezado cuenta como contexto.
- Un concepto vale lo que pesan sus hechos cubiertos: 75 o más es `cubierto`, más de 0 es `parcial`; con 0 es `mencionado` si algún fragmento nombra el tema, y `ausente` si no.
- `repo_today` y `work_notes` nunca entran en el puntaje.

## Ejemplo mínimo

```json
{
  "meta": {"title": "Ejemplo", "source": "Curso interno"},
  "domains": [{"id": "fundamentos", "title": "Fundamentos", "summary": "Lo básico."}],
  "concepts": [{
    "id": "cache",
    "domain": "fundamentos",
    "title": "Qué es una cache",
    "summary": "Copia temporal de un dato caro de obtener.",
    "bloom": "comprender",
    "weight": 2,
    "facts": [{
      "id": "cache-invalidacion",
      "text": "Una cache necesita una regla para invalidarse.",
      "match": ["cache", "invalid|expira|ttl"]
    }]
  }]
}
```

## Comandos

```
python app/scorer.py --validate     solo valida los JSON
python app/scorer.py                resumen, dominios y mayores brechas
python app/scorer.py --concept ID   detalle de un concepto con su evidencia
python app/scorer.py --json         lo mismo que /api/knowhow
```

Corre desde la raíz del proyecto, con el Python del `.venv`. Con `--app-dir` apuntas a otra carpeta que tenga `knowhow/`, `notes/` y `tasks/`.
