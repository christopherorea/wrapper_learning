---
name: read-project-reference
description: Lee tarjetas, issues o work items desde un gestor de proyectos opcional (Trello, Azure DevOps o GitHub Projects, el que el usuario elija) para consultar estado, descripción, comentarios, enlaces y contexto. Usar cuando el usuario pega un ID o enlace de tarjeta/issue o pide leer una referencia de proyecto. Es opcional; si no hay credenciales configuradas, el resto del sistema funciona igual.
---

# read-project-reference

Herramienta opcional de solo lectura para consultar referencias de proyecto en **Trello**, **Azure DevOps (ADO)** o **GitHub Projects** (el proveedor que el usuario configure).

## Configuración (opcional)

En `.env` (fuera de git) o como variables de entorno:

```env
# Proveedor opcional: trello | ado | github
PROJECT_TRACKER=
PROJECT_TRACKER_URL=
PROJECT_TRACKER_BOARD=
PROJECT_TRACKER_TOKEN=
```

- **Trello:** `PROJECT_TRACKER=trello`, `PROJECT_TRACKER_BOARD=<board-id>`, `PROJECT_TRACKER_TOKEN=<api-key:token>` (o `TRELLO_KEY` + `TRELLO_TOKEN`).
- **Azure DevOps (ADO):** `PROJECT_TRACKER=ado`, `PROJECT_TRACKER_URL=https://dev.azure.com/<org>`, `PROJECT_TRACKER_BOARD=<proyecto>`, `PROJECT_TRACKER_TOKEN=<PAT>` (permiso *Work Items: Read*).
- **GitHub Projects:** `PROJECT_TRACKER=github`, `PROJECT_TRACKER_URL=https://github.com/<owner>/<repo>`, `PROJECT_TRACKER_BOARD=<project-number>`, `PROJECT_TRACKER_TOKEN=<PAT>` (o CLI `gh` autenticada).

Si `PROJECT_TRACKER` está vacío, esta skill se omite sin afectar al lector ni a la memoria.

## Qué extraer al leer una referencia

1. **Identificador y título** de la tarjeta, issue o work item.
2. **Estado y etiquetas** actuales (columna en Trello, estado en ADO, status en GitHub Projects).
3. **Descripción y criterios de aceptación** tal como están escritos.
4. **Comentarios relevantes y enlaces** (PRs, documentos o tarjetas padre/relacionadas).
