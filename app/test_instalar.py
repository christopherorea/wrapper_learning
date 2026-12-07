"""Pruebas de instalar.py (primera configuracion): no pisa nada, crea lo que falta y no guarda secretos de mas."""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import instalar as I  # noqa: E402


@pytest.fixture
def proyecto(tmp_path):
    for nombre in ("lector.ejemplo.yaml", ".env.example", "requirements.txt", "exec.py"):
        shutil.copyfile(ROOT / nombre, tmp_path / nombre)
    shutil.copytree(ROOT / "app", tmp_path / "app", ignore=shutil.ignore_patterns("__pycache__", "vendor", "knowhow"))
    return tmp_path


def correr(proyecto, *args):
    return I.main(["--sin-venv", "--sin-preguntas", *args], root=proyecto)


def test_first_run_creates_yaml_env_and_the_declared_folders(proyecto):
    assert correr(proyecto) == 0
    assert (proyecto / "lector.yaml").read_text(encoding="utf-8") == (proyecto / "lector.ejemplo.yaml").read_text(encoding="utf-8")
    assert (proyecto / ".env").read_text(encoding="utf-8") == (proyecto / ".env.example").read_text(encoding="utf-8")
    for carpeta in ("seed/memoria/notas", "seed/memoria/tasks", "seed/memoria/pres", "seed/skills", "seed/memoria/knowhow"):
        assert (proyecto / carpeta).is_dir()


def test_second_run_never_overwrites_existing_files(proyecto):
    correr(proyecto)
    (proyecto / "lector.yaml").write_text((proyecto / "lector.yaml").read_text(encoding="utf-8") + "# mio\n", encoding="utf-8")
    (proyecto / ".env").write_text("PROJECT_TRACKER_TOKEN=secreto-existente\n", encoding="utf-8")
    correr(proyecto)
    assert "# mio" in (proyecto / "lector.yaml").read_text(encoding="utf-8")
    assert (proyecto / ".env").read_text(encoding="utf-8") == "PROJECT_TRACKER_TOKEN=secreto-existente\n"


def test_escribir_env_fills_only_given_values_and_keeps_the_rest(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# nota\nPROJECT_TRACKER_URL=https://dev.azure.com/<tu-organizacion>\nPROJECT_TRACKER_BOARD=<tu-proyecto>\nPROJECT_TRACKER_TOKEN=\n", encoding="utf-8")
    I.escribir_env(env, {"PROJECT_TRACKER_URL": "https://dev.azure.com/mi-org", "PROJECT_TRACKER_BOARD": "", "PROJECT_TRACKER_TOKEN": "tok"})
    lines = env.read_text(encoding="utf-8").splitlines()
    assert lines == ["# nota", "PROJECT_TRACKER_URL=https://dev.azure.com/mi-org", "PROJECT_TRACKER_BOARD=<tu-proyecto>", "PROJECT_TRACKER_TOKEN=tok"]


def test_escribir_env_appends_a_missing_key(tmp_path):
    env = tmp_path / ".env"
    env.write_text("OTRA=1\n", encoding="utf-8")
    I.escribir_env(env, {"PROJECT_TRACKER_TOKEN": "tok"})
    assert "PROJECT_TRACKER_TOKEN=tok" in env.read_text(encoding="utf-8")


def test_a_broken_yaml_stops_with_a_clear_message(proyecto):
    (proyecto / "lector.yaml").write_text("colecciones: []\nfoo: 1\n", encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        correr(proyecto)
    assert "lector.yaml" in str(error.value)
