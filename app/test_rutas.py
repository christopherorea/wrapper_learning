"""Pruebas de `python exec.py rutas`: lo que las skills reciben al abrirse.

La orden escribe en texto el mapa de donde vive cada cosa en el proyecto. Tiene que terminar siempre bien: si
fallara, Claude Code no abriria la skill, y es mejor que abra y diga que la configuracion esta rota. Tampoco
lee credenciales, ni sale a la red, ni escribe nada. Se prueba pasando por el main de exec.py (con su carpeta y
la carpeta actual elegidas por la prueba, para no depender del lector.yaml local) y, para lo que solo se ve con
un proceso de verdad (codigo de salida, codificacion de la consola, argumentos), por subproceso.
"""
import importlib.util
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

EXEC = Path(__file__).resolve().parents[1] / "exec.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import configuracion as C  # noqa: E402

_spec = importlib.util.spec_from_file_location("lector_exec", EXEC)
lector_exec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lector_exec)

BASE = "colecciones:\n  - id: inv\n    ruta: docs/inv\n"


def write(folder, text, name="lector.yaml"):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def rutas(capsys, root, cwd, *extra):
    code = lector_exec.main(["rutas", *map(str, extra)], root=Path(root), cwd=Path(cwd))
    return code, capsys.readouterr().out


def line(out, prefix):
    found = [l for l in out.splitlines() if l.strip().startswith(prefix)]
    assert found, "no hay una linea que empiece con %r en: %s" % (prefix, out)
    return found[0]


def snapshot(folder):
    return sorted((str(p.relative_to(folder)), p.stat().st_size, p.stat().st_mtime_ns) for p in folder.rglob("*"))


# ---------------------------------------------------------------- sin yaml, con yaml, con yaml roto
def test_without_yaml_it_says_so_and_gives_the_usual_locations(tmp_path, capsys):
    code, out = rutas(capsys, tmp_path, tmp_path)
    assert code == 0
    assert "Configuracion: la de siempre (no hay lector.yaml)" in out
    assert "tasks: coleccion tasks ->" in out and "notas: coleccion notes ->" in out
    assert "metodologia: " in out and "00_METODOLOGIA_TASK.md" in out
    assert "metodologia_tdd: no declarada" in out


def test_a_yaml_without_ubicaciones_declares_none(tmp_path, capsys):
    path = write(tmp_path, BASE)
    code, out = rutas(capsys, tmp_path, tmp_path)
    assert code == 0 and str(path.resolve()) in out
    for nombre in C.UBICACIONES:
        assert "%s: no declarada" % nombre in out


def test_a_broken_yaml_ends_well_and_says_where(tmp_path, capsys):
    write(tmp_path, "colecciones:\n  - id: inv\n    rutas: docs\n")
    code, out = rutas(capsys, tmp_path, tmp_path)
    assert code == 0                                  # si fallara, la skill no abriria
    assert "ERROR" in out and "lector.yaml" in out and "linea 3" in out and "rutas" in out
    assert "resumen interno" in out                   # y las skills saben que hacer


@pytest.mark.parametrize("ubicaciones, needle", [
    ("tasks: tasks", "ubicaciones.tasks"),
    ("metodologia: private_data/caso/m.md", "excluir"),
    ("glosaro: x.md", "glosaro"),
])
def test_a_yaml_with_a_bad_ubicacion_is_reported_as_broken(tmp_path, capsys, ubicaciones, needle):
    write(tmp_path, BASE + "ubicaciones:\n  %s\n" % ubicaciones)
    code, out = rutas(capsys, tmp_path, tmp_path)
    assert code == 0 and "ERROR" in out and needle in out


# ---------------------------------------------------------------- lo que dice de cada ubicacion
def test_it_says_whether_each_file_exists(tmp_path, capsys):
    write(tmp_path, BASE + "ubicaciones:\n  metodologia: docs/metodo.md\n  glosario: docs/falta.md\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "metodo.md").write_text("# metodo", encoding="utf-8")
    code, out = rutas(capsys, tmp_path, tmp_path)
    metodo = line(out, "metodologia:")
    glosario = line(out, "glosario:")
    assert metodo.endswith("(existe)") and glosario.endswith("(no existe)")


def test_collections_are_shown_with_their_folder(tmp_path, capsys):
    write(tmp_path, BASE + "ubicaciones:\n  tasks: inv\n")
    (tmp_path / "docs" / "inv").mkdir(parents=True)
    code, out = rutas(capsys, tmp_path, tmp_path)
    tasks = line(out, "tasks:")
    assert tasks.endswith("%s (existe)" % (tmp_path.resolve() / "docs" / "inv")) and "coleccion inv" in tasks


def test_codigo_is_shown_with_repo_tests_and_rules(tmp_path, capsys):
    write(tmp_path, BASE + ("ubicaciones:\n  codigo:\n    repo: repo\n    pruebas: tests/<modulo>/\n"
                            "    reglas: [repo/CLAUDE.md, repo/CONTRIBUTING.md]\n"))
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo" / "CLAUDE.md").write_text("x", encoding="utf-8")
    code, out = rutas(capsys, tmp_path, tmp_path)
    base = tmp_path.resolve()
    assert "codigo.repo: %s (existe)" % (base / "repo") in out
    assert "codigo.pruebas: tests/<modulo>/" in out
    assert "%s (existe); %s (no existe)" % (base / "repo" / "CLAUDE.md", base / "repo" / "CONTRIBUTING.md") in out


def test_paths_with_spaces_and_accents(tmp_path, capsys):
    base = tmp_path / "OneDrive - Org" / "Documentación"
    write(base, BASE + "ubicaciones:\n  metodologia: notas de trabajo/método.md\n")
    (base / "notas de trabajo").mkdir()
    (base / "notas de trabajo" / "método.md").write_text("x", encoding="utf-8")
    code, out = rutas(capsys, base, base)
    assert "%s (existe)" % (base.resolve() / "notas de trabajo" / "método.md") in out


def test_relative_paths_come_from_the_yaml_folder_not_from_the_console(tmp_path, capsys):
    path = write(tmp_path / "proyecto", BASE + "ubicaciones:\n  glosario: docs/glosario.md\n")
    code, out = rutas(capsys, tmp_path / "otro", tmp_path / "otra-consola", "--config", path)
    assert str((tmp_path / "proyecto").resolve() / "docs" / "glosario.md") in out


# ---------------------------------------------------------------- donde busca el yaml
def test_rutas_looks_for_the_yaml_like_the_reader_does(tmp_path, capsys):
    raiz = write(tmp_path / "raiz", BASE + "ubicaciones:\n  glosario: de-raiz.md\n")
    cwd = write(tmp_path / "cwd", BASE + "ubicaciones:\n  glosario: de-cwd.md\n")
    otro = write(tmp_path / "otro", BASE + "ubicaciones:\n  glosario: de-config.md\n")
    assert "de-config.md" in rutas(capsys, tmp_path / "raiz", tmp_path / "cwd", "--config", otro)[1]
    out = rutas(capsys, tmp_path / "raiz", tmp_path / "cwd")[1]
    assert "de-cwd.md" in out and "de-raiz.md" not in out
    out = rutas(capsys, tmp_path / "raiz", tmp_path / "vacia")[1]
    assert "de-raiz.md" in out and "de-cwd.md" not in out
    assert str(raiz.resolve()) in out and str(cwd.resolve()) not in out


def test_it_says_which_folder_is_the_project(tmp_path, capsys):
    write(tmp_path, BASE)
    assert "Carpeta del proyecto: %s" % tmp_path.resolve() in rutas(capsys, tmp_path, tmp_path)[1]


# ---------------------------------------------------------------- lo que nunca hace
def test_it_never_prints_anything_from_the_env_file(tmp_path, capsys):
    write(tmp_path, BASE)
    for folder in (tmp_path, tmp_path / "otra"):
        folder.mkdir(exist_ok=True)
        (folder / ".env").write_text("API_KEY=SECRETO_XYZ_123\nGRAFANA_PASS=OTRO_SECRETO\n", encoding="utf-8")
    out = rutas(capsys, tmp_path, tmp_path / "otra")[1] + rutas(capsys, tmp_path, tmp_path)[1]
    assert "SECRETO_XYZ_123" not in out and "OTRO_SECRETO" not in out and "API_KEY" not in out


def test_it_writes_nothing(tmp_path, capsys):
    write(tmp_path, BASE + "ubicaciones:\n  glosario: docs/g.md\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "g.md").write_text("x", encoding="utf-8")
    before = snapshot(tmp_path)
    rutas(capsys, tmp_path, tmp_path)
    rutas(capsys, tmp_path, tmp_path, "--config", tmp_path / "no-existe.yaml")
    assert snapshot(tmp_path) == before


def test_an_explicit_config_that_does_not_exist_is_reported_too(tmp_path, capsys):
    code, out = rutas(capsys, tmp_path, tmp_path, "--config", tmp_path / "no-existe.yaml")
    assert code == 0 and "ERROR" in out and "no existe" in out and "resumen interno" in out


# ---------------------------------------------------------------- por subproceso: la orden de verdad
def run_exec(*args, cwd, utf8=False):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    if utf8:
        env["PYTHONUTF8"] = "1"
    return subprocess.run([sys.executable, str(EXEC), *map(str, args)], cwd=str(cwd), env=env,
                          capture_output=True, timeout=60)


def test_the_real_command_prints_accents_even_when_the_console_is_not_utf8(tmp_path):
    base = tmp_path / "Documentación"
    write(base, BASE + "ubicaciones:\n  metodologia: método.md\n")
    done = run_exec("rutas", cwd=base)            # sin PYTHONUTF8: la consola de Windows seria cp1252
    assert done.returncode == 0
    assert "método.md".encode("utf-8") in done.stdout


def test_the_real_command_ends_well_with_a_broken_yaml(tmp_path):
    write(tmp_path, "colecciones: nada\n")
    done = run_exec("rutas", cwd=tmp_path)
    assert done.returncode == 0 and b"ERROR" in done.stdout


def test_rutas_is_not_taken_for_a_port_and_a_bad_word_is_not_taken_for_rutas(tmp_path):
    write(tmp_path, BASE)
    assert run_exec("rutas", cwd=tmp_path).returncode == 0
    bad = run_exec("rutaz", cwd=tmp_path)
    assert bad.returncode == 2 and b"rutaz" in bad.stderr
