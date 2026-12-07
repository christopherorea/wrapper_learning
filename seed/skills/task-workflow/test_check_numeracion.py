"""Pruebas de check_numeracion.py, el verificador de numeros de tasks y notas.

Protege lo que motivo el script: una lista numerada de Markdown muestra los
numeros contando desde el primero, asi que una lista escrita 1, 22, 2 se ve
como 1, 2, 3. Cada caso escribe un .md chico y corre el script real por
subproceso (el camino que usa el skill), y compara lo que imprime y el codigo
de salida. Las pruebas de funciones sueltas cubren los bordes del analisis.

Para comprobar que las pruebas pueden dar rojo, CHECK_NUMERACION_SCRIPT
apunta a una copia con un defecto metido a proposito.
"""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("CHECK_NUMERACION_SCRIPT", HERE / "check_numeracion.py"))


def _load():
    spec = importlib.util.spec_from_file_location("check_numeracion_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MOD = _load()


def run_cli(*args):
    """Corre el script como lo corre el skill; devuelve (codigo, salida)."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)
    return done.returncode, done.stdout


def md(tmp_path, text, name="caso.md", bom=False):
    path = tmp_path / name
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))
    return path


# ---------------------------------------------------------------- lo que ya funciona (proteccion)
def test_a_sequential_list_is_ok(tmp_path):
    code, out = run_cli(md(tmp_path, "1. uno\n2. dos\n3. tres\n"))
    assert code == 0 and "OK" in out


def test_a_list_that_starts_above_one_and_counts_up_is_ok(tmp_path):
    code, _ = run_cli(md(tmp_path, "4. cuatro\n5. cinco\n6. seis\n"))
    assert code == 0


def test_a_regrouped_list_is_an_error_naming_written_and_shown_numbers(tmp_path):
    code, out = run_cli(md(tmp_path, "1. uno\n22. veintidos\n2. dos\n"))
    assert code == 1
    assert "linea 2: escrito 22, el visor muestra 2" in out
    assert "linea 3: escrito 2, el visor muestra 3" in out


def test_two_lists_split_by_a_paragraph_count_apart(tmp_path):
    code, _ = run_cli(md(tmp_path, "1. a\n2. b\n\nUn parrafo.\n\n1. c\n2. d\n"))
    assert code == 0


def test_blank_lines_between_items_keep_one_list(tmp_path):
    code, out = run_cli(md(tmp_path, "1. a\n\n3. b\n"))
    assert code == 1 and "escrito 3, el visor muestra 2" in out


def test_an_indented_continuation_does_not_cut_the_list(tmp_path):
    code, out = run_cli(md(tmp_path, "1. a\n   sigue la frase\n3. b\n"))
    assert code == 1 and "escrito 3, el visor muestra 2" in out


def test_numbers_inside_a_code_fence_are_ignored(tmp_path):
    code, _ = run_cli(md(tmp_path, "```\n1. x\n9. y\n```\n"))
    assert code == 0


def test_parenthesis_numbering_is_checked_too(tmp_path):
    code, out = run_cli(md(tmp_path, "1) a\n5) b\n"))
    assert code == 1 and "escrito 5, el visor muestra 2" in out


def test_an_empty_file_is_ok(tmp_path):
    code, out = run_cli(md(tmp_path, ""))
    assert code == 0 and "OK" in out


def test_labels_one_to_n_are_ok(tmp_path):
    code, _ = run_cli(md(tmp_path, "- **Decision 1.** a\n- **Decision 2.** b\n- **Decision 3.** c\n"))
    assert code == 0


def test_a_missing_label_is_an_error(tmp_path):
    code, out = run_cli(md(tmp_path, "- **Decision 1.** a\n- **Decision 3.** c\n"))
    assert code == 1 and "faltan [2]" in out


def test_a_repeated_label_is_an_error(tmp_path):
    code, out = run_cli(md(tmp_path, "- **Decision 1.** a\n- **Decision 2.** b\n- **Decision 2.** c\n"))
    assert code == 1 and "repetidas [2]" in out


def test_label_families_are_counted_apart(tmp_path):
    text = "- **Decision 1.** a\n- **Decision 2.** b\n- **Fuente 1.** x\n- **Fuente 2.** y\n"
    code, _ = run_cli(md(tmp_path, text))
    assert code == 0


def test_a_label_that_is_not_at_the_start_of_a_line_is_ignored(tmp_path):
    code, _ = run_cli(md(tmp_path, "Ejemplo: `- **Decision 7.** texto` va asi.\n"))
    assert code == 0


# ---------------------------------------------------------------- avisos y salida
def test_a_number_that_wraps_into_a_paragraph_warns_without_failing(tmp_path):
    code, out = run_cli(md(tmp_path, "Una frase que se parte hasta la\n16. linea siguiente.\n"))
    assert code == 0
    assert "AVISO linea 2" in out


def test_a_wrapped_number_does_not_join_the_next_real_list(tmp_path):
    text = "Texto que se parte\n16. aqui sigue\n\n1. uno\n2. dos\n"
    code, out = run_cli(md(tmp_path, text))
    assert code == 0 and "ERROR" not in out


@pytest.mark.parametrize("before", ["# Titulo", "| a | b |\n|---|---|\n| 1 | 2 |", "- una vineta", "> una cita"])
def test_a_list_right_after_another_block_is_still_a_list(tmp_path, before):
    code, out = run_cli(md(tmp_path, before + "\n1. a\n5. b\n"))
    assert code == 1 and "escrito 5, el visor muestra 2" in out
    assert "AVISO" not in out


def test_a_folder_is_searched_for_markdown_files(tmp_path):
    md(tmp_path, "1. a\n2. b\n", "bien.md")
    md(tmp_path, "1. a\n7. b\n", "mal.md")
    (tmp_path / "nota.txt").write_text("1. a\n7. b\n", encoding="utf-8")
    code, out = run_cli(tmp_path)
    assert code == 1
    assert "mal.md" in out and "bien.md: OK" in out and "nota.txt" not in out


def test_no_arguments_exits_two_with_usage():
    code, out = run_cli()
    assert code == 2 and "Usage" in out


# ---------------------------------------------------------------- bordes que salieron al revisar
def test_a_file_saved_with_a_bom_is_still_checked(tmp_path):
    code, out = run_cli(md(tmp_path, "1. uno\n3. tres\n", bom=True))
    assert code == 1 and "escrito 3, el visor muestra 2" in out


def test_numbers_inside_an_indented_fence_are_ignored(tmp_path):
    text = "- paso\n\n  ```text\n  1. x\n  9. y\n  ```\n"
    code, _ = run_cli(md(tmp_path, text))
    assert code == 0


def test_functions_report_line_numbers_one_based():
    lines = MOD.outside_fences(["```", "1. x", "```", "1. a", "3. b"])
    assert MOD.list_errors(lines) == ["linea 5: escrito 3, el visor muestra 2"]
