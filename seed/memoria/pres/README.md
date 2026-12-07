# pres

## Resumen visual

Aquí van las presentaciones y los entregables que se ven como página: archivos `.html` (un deck, un reporte visual) y, si hace falta, `.md` de apoyo. El lector los lista bajo "Presentaciones" y abre cada `.html` en su propia vista.

```mermaid
flowchart LR
    A[archivo .html o .md en esta carpeta] --> B[el lector lo lista solo]
    B -->|por defecto| C[queda solo local]
    B -->|si es genérico, se destraba a mano| D[versionado en git]
```

| Qué | Dónde queda |
|---|---|
| Presentaciones y entregables `.html` | Esta carpeta, solo local |
| Este README | En git |

## Todos los detalles

No hay regla de numeración: el lector ordena por nombre, sin distinguir mayúsculas. Como el contenido suele ser de un cliente o de un caso concreto, el `.gitignore` de la raíz deja todo fuera de git salvo este README. Si una presentación es realmente genérica y se quiere versionar, se agrega una línea `!docs/pres/NOMBRE.html` a mano.

La carpeta se declara en `lector.yaml` como una colección más (`id: pres`). Sin esa colección, el lector no la muestra.
