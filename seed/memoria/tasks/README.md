# tasks

## Resumen visual

Todo el contenido convive en esta misma carpeta. Git solo versiona la
metodología (genérica, sin nada específico de un cliente) más este README; el
histórico de investigaciones queda solo local.

```mermaid
flowchart LR
    M[00 metodologia, generica] -->|se destraba a mano en gitignore| G[versionada en git]
    M -->|se aplica en cada task nueva| N[investigacion numerada]
    N -->|se agrega como siempre| T[carpeta tasks]
    T -->|por defecto| H[queda solo local]
```

| Archivo | En git | Qué es |
|---|---|---|
| `00_METODOLOGIA_TASK.md` | Sí | Los cinco pasos (Bloom + ZPD) que se siguen en cada task nueva |
| `01` en adelante | No | Una investigación cerrada por archivo (revisión de PR, bug puntual, validación) |

## Todos los detalles

`00_METODOLOGIA_TASK.md` documenta el proceso personal de cinco pasos
(Task → Investigación → Entendimiento → Checkpoint → Plan de creación) que
se usa para decidir qué crear antes de tocar código. No depende de un
proyecto puntual, así que va en git.

El resto de los archivos numerados son el resultado de aplicar ese método:
cada uno es una investigación ya cerrada sobre un problema concreto.
Documentan trabajo específico del proyecto, no material genérico para
reusar en otro contexto — por eso no van en git, aunque se queden en esta
misma carpeta.

**Para agregar una task nueva:** se crea el archivo acá como siempre
(`NN_TITULO.md`, siguiendo la numeración de la metodología). Por defecto el
`.gitignore` de la raíz la deja fuera de git (`docs/tasks/*`); si alguna vez
hace falta versionar una, se agrega una línea `!docs/tasks/NN_TITULO.md` a
mano, como se hizo con `00`.
