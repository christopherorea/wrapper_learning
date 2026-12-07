# notes

## Para qué sirve esta carpeta

Documentación de referencia — lo que ayuda a entender cómo funciona
tu sistema de memoria personal (Wrapper, colecciones, skills y proyectos). Es el nivel
"Recordar/Entender" de `../tasks/00_METODOLOGIA_TASK.md`: conceptos
estables, no la investigación de un problema puntual (eso va en
`../tasks/`).

**Qué se agrega acá:** una nota nueva cuando hay un concepto que explicar o
un mapa que actualizar porque quedó desactualizado — no cuando se está
resolviendo un bug o revisando un PR concreto. Se crea como
`B.N_TITULO.md`: `B` es el bloque según el tipo de nota y `N` el siguiente
número libre dentro de ese bloque (ver `0.0_INDICE_MAESTRO.md`). Empieza con
su propia sección "Resumen visual" (diagrama + tabla corta), igual que las
que ya están acá.

## Resumen visual

Todo el contenido convive en esta misma carpeta. Git solo versiona lo
realmente genérico (sin nada específico de un cliente) más este README; el
resto queda solo local.

```mermaid
flowchart LR
    A[archivo nuevo en notes] -->|se agrega como siempre| B[carpeta notes]
    B -->|generico, se destraba a mano en gitignore| C[versionado en git]
    B -->|el resto, por defecto| D[queda solo local]
```

| Archivo | En git | Contenido |
|---|---|---|
| `0.0_INDICE_MAESTRO.md` | Sí | Mapa de la carpeta y arquitectura del Wrapper Personal |
| `0.1_WRAPPER_PERSONAL.md` | Sí | Guía de uso del Wrapper Personal y tabla de skills |
| Bloque `1.x` | No | Referencia técnica de una pieza puntual |
| Bloque `2.x` | No | Cómo trabajo |
| Bloque `3.x` | No | Episodios con fecha |

## Todos los detalles

`0.0` y `0.1` describen conceptos generales de tu sistema (cómo usar el
Wrapper Personal, dónde guardar notas/tasks y qué skills tienes) sin
depender de un episodio, una fecha, un nombre propio ni nada específico de
un cliente — por eso son las únicas que van en git, pensadas para que otra
persona las adapte a su propio onboarding.

Estos archivos se mantienen podados: cuando algo queda confirmado como
superado por un cambio real (un refactor, un mecanismo que se cae), se
corrige o se saca en el momento, no se guarda "por las dudas" junto a la
versión vigente — la carpeta describe el estado actual, no el historial de
cómo se llegó a él (ese historial, cuando vale la pena guardarlo, va en el
bloque `3` como episodio con fecha, no mezclado en el bloque `0`).

El bloque `3` es distinto: registra una experiencia personal, con fecha y
contexto de una conversación, reunión, o episodio concreto. Tiene valor como
memoria propia, no como material para versionar ni como arquitectura vigente.

**Para agregar una nota nueva:** se crea el archivo acá (`B.N_TITULO.md`).
Por defecto el `.gitignore` de la raíz la deja fuera de git
(`docs/notas/*`); si es realmente genérica y se quiere versionar, se agrega
una línea `!docs/notas/B.N_TITULO.md` a mano, como se hizo con `0.0` y
`0.1`.
