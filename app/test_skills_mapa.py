"""Pruebas de las cuatro skills de metodologia (task-workflow, notes-workflow, checkpoint-entendimiento,
memoria-a-nota):
cargan el mapa de ubicaciones del proyecto al abrirse y ya no nombran las carpetas de esta carpeta de trabajo.

Que Claude Code ejecute de verdad la linea `!` al abrir la skill (por nombre y cuando la abre solo), y que el permiso
de la orden funcione con los espacios de la ruta, no se puede probar desde pytest: lo valida una persona en una
sesion real. Aca se prueba que el texto este bien armado y que la orden, tal como esta escrita, corra."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS_PATH = Path(os.environ.get("SKILLS_DIR") or ROOT.parent / "skills")
if not SKILLS_PATH.is_dir():
    pytest.skip("no hay carpeta de skills (SKILLS_DIR o ../skills)", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import configuracion as C  # noqa: E402

SKILLS = ("task-workflow", "notes-workflow", "checkpoint-entendimiento", "memoria-a-nota", "solucion-tdd")
COMMAND = 'python "${CLAUDE_PROJECT_DIR}/exec.py" rutas'
ALLOWED = "allowed-tools: Bash(%s)" % COMMAND
FIXED = ("app/tasks", "app/notes", "app\tasks", "app\notes", "00_METODOLOGIA_TASK", "2.1_METODOLOGIA",
         "0.0_INDICE", "0.3_GLOSARIO")
SKILLS_DIR = ".claude/skills/"


def text(skill):
    return (SKILLS_PATH / skill / "SKILL.md").read_text(encoding="utf-8")


def frontmatter(skill):
    parts = text(skill).split("---\n")
    assert parts[0] == "" and len(parts) >= 3, "la skill no empieza con un frontmatter"
    return parts[1]


@pytest.mark.parametrize("skill", SKILLS)
def test_the_skill_may_run_the_map_command_and_nothing_else_is_added(skill):
    front = frontmatter(skill).splitlines()
    assert ALLOWED in front
    assert [l for l in front if l.startswith("allowed-tools")] == [ALLOWED]
    assert any(l.startswith("name: ") for l in front) and any(l.startswith("description: ") for l in front)


@pytest.mark.parametrize("skill", SKILLS)
def test_the_skill_loads_the_map_when_it_opens(skill):
    lines = text(skill).splitlines()
    loads = [l for l in lines if l.startswith("!`")]
    assert loads == ["!`%s`" % COMMAND]


@pytest.mark.parametrize("skill", SKILLS)
def test_the_map_is_loaded_at_the_top_of_the_skill(skill):
    body = text(skill).split("---" + chr(10), 2)[2]
    assert "!`" in body and body.index("!`") < 1500   # antes de que empiece el metodo


@pytest.mark.parametrize("skill", SKILLS)
def test_the_skill_does_not_name_the_folders_of_this_workspace(skill):
    content = text(skill)
    assert [f for f in FIXED if f in content] == []
    assert SKILLS_DIR not in content


@pytest.mark.parametrize("skill", SKILLS)
def test_the_skill_says_what_to_do_when_a_location_is_missing(skill):
    body = text(skill).lower()
    assert "no declarada" in body and "resumen" in body


@pytest.mark.parametrize("skill", SKILLS)
def test_the_loading_command_runs_as_written_from_another_folder(skill, tmp_path):
    work = tmp_path / "otra carpeta con espacios"
    work.mkdir()
    (work / "lector.yaml").write_text("colecciones:\n  - id: inv\n    ruta: docs\nubicaciones:\n  glosario: g.md\n",
                                      encoding="utf-8")
    line = next(l for l in text(skill).splitlines() if l.startswith("!`"))[2:-1]
    command = line.replace("python", '"%s"' % sys.executable, 1).replace("${CLAUDE_PROJECT_DIR}", str(ROOT))
    done = subprocess.run(command, shell=True, cwd=str(work), capture_output=True, timeout=60)
    assert done.returncode == 0
    assert str((work / "lector.yaml").resolve()).encode("utf-8") in done.stdout  # leyo el yaml de donde se la corre


@pytest.mark.parametrize("skill", ("task-workflow", "notes-workflow"))
def test_the_numbering_verifier_is_found_from_the_skill_folder(skill):
    commands = re.findall(r'python "\$\{CLAUDE_SKILL_DIR\}/([^"]*check_numeracion\.py)"', text(skill))
    assert commands, "la skill no corre el verificador desde su propia carpeta"
    for relative in commands:
        assert (SKILLS_PATH / skill / relative).resolve().is_file()


def test_the_example_config_is_valid_and_has_nothing_of_the_workspace():
    example = ROOT / "lector.ejemplo.yaml"
    assert example.is_file()
    cfg = C.cargar(example)
    assert cfg.colecciones and cfg.ubicacion("tasks") in [c.id for c in cfg.colecciones]
