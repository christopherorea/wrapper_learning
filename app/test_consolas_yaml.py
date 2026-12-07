"""Pruebas de las dos consolas (decisiones.py y scorer.py) cuando se corren sin decirles una carpeta: leen el
lector.yaml de la carpeta desde donde se las corre. Si se les dice una carpeta, manda esa.

Van por subproceso con la carpeta de trabajo en un proyecto de prueba (su lector.yaml gana sobre el de la
carpeta del lector, asi que no dependen del que haya en esta maquina)."""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP))
import decisiones as D  # noqa: E402

TASK = "# Caso\n\n<union>\nLlevar la rama al dia.\n   <orden>\n   Unir primero o arreglar primero.\n   </orden>\n</union>\n"
PACK = {"meta": {"title": "Pack"}, "domains": [{"id": "d", "title": "Dominio D"}],
        "concepts": [{"id": "c1", "domain": "d", "title": "Uno", "summary": "s", "bloom": "comprender", "weight": 2,
                      "facts": [{"id": "c1.f1", "text": "El esclavo hace 20", "weight": 1, "taught_in": "PDF X p1",
                                 "match": ["esclavo", "20"]}]}]}


def project(base, modulos=""):
    (base / "docs" / "inv").mkdir(parents=True)
    (base / "docs" / "apuntes").mkdir(parents=True)
    (base / "saber").mkdir()
    (base / "docs" / "inv" / "52_caso.md").write_text(TASK, encoding="utf-8")
    (base / "docs" / "apuntes" / "1.0_A.md").write_text("# A\n\nEl esclavo hace 20 cosas.\n", encoding="utf-8")
    (base / "saber" / "00_pack.json").write_text(json.dumps(PACK), encoding="utf-8")
    (base / "lector.yaml").write_text(textwrap.dedent("""
        colecciones:
          - id: inv
            ruta: docs/inv
          - id: apuntes
            ruta: docs/apuntes
        """).lstrip("\n") + modulos, encoding="utf-8")
    return base


def cli(script, *args, cwd):
    return subprocess.run([sys.executable, str(APP / script), *map(str, args)], cwd=str(cwd),
                          capture_output=True, text=True, encoding="utf-8", timeout=90)


DECISIONES = "modulos:\n  decisiones:\n    coleccion: inv\n"
DOMINIO = "modulos:\n  dominio:\n    knowhow: saber\n    corpus: [apuntes]\n"


# ---------------------------------------------------------------- decisiones.py
def test_decisiones_reads_the_collection_the_yaml_names(tmp_path):
    project(tmp_path, DECISIONES)
    done = cli("decisiones.py", "estado", cwd=tmp_path)
    assert done.returncode == 0 and "52_caso.md" in done.stdout and "0 de 2" in done.stdout


def test_decisiones_finds_a_task_by_number_in_that_collection(tmp_path):
    project(tmp_path, DECISIONES)
    done = cli("decisiones.py", "siguiente", "52", cwd=tmp_path)
    assert done.returncode == 0 and "orden" in done.stdout


def test_decisiones_writes_the_resolution_in_the_yaml_collection(tmp_path):
    project(tmp_path, DECISIONES)
    done = cli("decisiones.py", "resolver", "52", "orden", "Se une primero.", cwd=tmp_path)
    assert done.returncode == 0
    assert "Se une primero." in (tmp_path / "docs" / "inv" / "52_caso.md").read_text(encoding="utf-8")


def test_decisiones_with_tareas_ignores_the_yaml(tmp_path):
    project(tmp_path, DECISIONES)
    other = tmp_path / "otras"
    other.mkdir()
    (other / "07_otra.md").write_text(TASK, encoding="utf-8")
    done = cli("decisiones.py", "--tareas", other, "estado", cwd=tmp_path)
    assert "07_otra.md" in done.stdout and "52_caso.md" not in done.stdout


def test_decisiones_with_a_yaml_without_the_module_says_so(tmp_path):
    project(tmp_path)
    done = cli("decisiones.py", "estado", cwd=tmp_path)
    assert done.returncode == 1 and "decisiones" in done.stderr and "lector.yaml" in done.stderr


def test_decisiones_with_a_broken_yaml_says_so(tmp_path):
    project(tmp_path, DECISIONES)
    (tmp_path / "lector.yaml").write_text("colecciones: nada\n", encoding="utf-8")
    done = cli("decisiones.py", "estado", cwd=tmp_path)
    assert done.returncode == 1 and "lector.yaml" in done.stderr


def test_decisiones_without_yaml_uses_the_usual_tasks_folder(tmp_path):
    cfg = D.configuracion_tareas(tmp_path / "raiz", tmp_path / "cwd")
    assert Path(cfg) == D.APP_DIR / "tasks"


# ---------------------------------------------------------------- scorer.py
def test_scorer_reads_knowhow_and_corpus_from_the_yaml(tmp_path):
    project(tmp_path, DOMINIO)
    done = cli("scorer.py", "--json", cwd=tmp_path)
    assert done.returncode == 0
    payload = json.loads(done.stdout)
    assert payload["available"] is True and payload["corpus"]["files"] == 1  # solo apuntes, no inv
    assert payload["concepts"][0]["score"] == 100
    assert payload["concepts"][0]["facts"][0]["evidence"][0]["file"] == "apuntes/1.0_A.md"


def test_scorer_validate_reads_the_yaml_too(tmp_path):
    project(tmp_path, DOMINIO)
    done = cli("scorer.py", "--validate", cwd=tmp_path)
    assert done.returncode == 0 and "know-how OK" in done.stdout and "00_pack.json" in done.stdout


def test_scorer_with_app_dir_ignores_the_yaml(tmp_path):
    project(tmp_path, DOMINIO)
    empty = tmp_path / "vacia"
    empty.mkdir()
    done = cli("scorer.py", "--app-dir", empty, "--json", cwd=tmp_path)
    assert json.loads(done.stdout)["available"] is False


def test_scorer_with_a_yaml_without_the_module_has_no_knowhow(tmp_path):
    project(tmp_path)
    done = cli("scorer.py", cwd=tmp_path)
    assert done.returncode == 0 and "No hay know-how" in done.stdout and "lector.yaml" in done.stdout


def test_scorer_with_a_broken_yaml_says_so(tmp_path):
    project(tmp_path, DOMINIO)
    (tmp_path / "lector.yaml").write_text("colecciones: nada\n", encoding="utf-8")
    done = cli("scorer.py", cwd=tmp_path)
    assert done.returncode == 1 and "lector.yaml" in (done.stderr + done.stdout)
