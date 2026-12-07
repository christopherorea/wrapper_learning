"""Trae el texto de un work item de Azure Boards tal como lo debe ver un lector sin contexto.

Solo titulo, etiquetas, descripcion completa y criterios de aceptacion (si los hay); con
--con-epica, tambien titulo y descripcion de la epica padre. Nunca estado, persona asignada,
comentarios ni historial: esos datos le darian al lector contexto que el texto no trae.

Uso:
    python fetch_ticket_text.py <id> [--con-epica]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path

import requests

SKILLS_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = SKILLS_DIR.parent.parent
sys.path.insert(0, str(SKILLS_DIR / "ado-case-lookup"))

from ado_case_lookup import extract_parent_id, fetch_card, strip_html  # noqa: E402

TITLE = "System.Title"
TYPE = "System.WorkItemType"
TAGS = "System.Tags"
DESCRIPTION = "System.Description"
CRITERIA = "Microsoft.VSTS.Common.AcceptanceCriteria"
PAT_KEYS = ("ADO_PAT", "ADO_KEY")
EMPTY_DESCRIPTION = "(vacia)"


def plain_text(value: str | None) -> str:
    """Texto plano de un campo HTML; cadena vacia si no hay contenido.

    strip_html devuelve la palabra "(vacio)" cuando no hay nada, y eso se leeria como contenido.
    """
    return strip_html(value) if value else ""


def build_reader_text(item: dict, parent: dict | None = None, include_parent: bool = False) -> str:
    """Arma el texto del ticket para el lector: titulo, etiquetas, descripcion y criterios."""
    fields = item.get("fields", {})
    lines = [f"TITULO: {(fields.get(TITLE) or '').strip()}"]
    if fields.get(TYPE):
        lines.append(f"TIPO: {fields[TYPE]}")
    if fields.get(TAGS):
        lines.append(f"ETIQUETAS: {fields[TAGS]}")
    lines += ["DESCRIPCION:", plain_text(fields.get(DESCRIPTION)) or EMPTY_DESCRIPTION]
    criteria = plain_text(fields.get(CRITERIA))
    if criteria:
        lines += ["CRITERIOS DE ACEPTACION:", criteria]
    if include_parent and parent:
        parent_fields = parent.get("fields", {})
        lines += [
            f"EPICA PADRE, TITULO: {(parent_fields.get(TITLE) or '').strip()}",
            "EPICA PADRE, DESCRIPCION:",
            plain_text(parent_fields.get(DESCRIPTION)) or EMPTY_DESCRIPTION,
        ]
    return "\n".join(lines) + "\n"


def find_pat(environ: Mapping[str, str], env_file_text: str | None) -> str | None:
    """Busca el token de ADO: primero en el entorno, despues en el texto de un archivo .env."""
    for key in PAT_KEYS:
        if environ.get(key):
            return environ[key]
    for key in PAT_KEYS:
        match = re.search(rf"^\s*(?:export\s+)?{key}\s*=\s*(.*)$", env_file_text or "", re.MULTILINE)
        if match and match.group(1).strip().strip("'\""):
            return match.group(1).strip().strip("'\"")
    return None


def read_env_file() -> str | None:
    """Lee el .env de la raiz del repo si existe."""
    path = ROOT_DIR / ".env"
    return path.read_text(encoding="utf-8") if path.is_file() else None


def main(argv: list[str] | None = None) -> int:
    """Imprime el texto del ticket; devuelve 0 si salio bien."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id", help="numero del work item")
    parser.add_argument("--con-epica", action="store_true", help="incluye titulo y descripcion de la epica padre")
    args = parser.parse_args(argv)

    pat = find_pat(os.environ, read_env_file())
    if not pat:
        print("Falta ADO_PAT (o ADO_KEY) en el entorno o en el .env de la raiz.", file=sys.stderr)
        return 2
    os.environ["ADO_PAT"] = pat

    try:
        item = fetch_card(args.id)
        parent_id = extract_parent_id(item.get("relations", [])) if args.con_epica else None
        parent = fetch_card(parent_id) if parent_id else None
    except requests.exceptions.HTTPError as error:
        print(f"No se pudo traer el work item {args.id} de Azure Boards: {error}", file=sys.stderr)
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(build_reader_text(item, parent=parent, include_parent=args.con_epica), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
