"""Pruebas del arranque real: exec.py como proceso aparte, igual que `python exec.py [puerto]`.

Lo que se prueba aca no lo ve create_app suelto: que exec.py lea el lector.yaml que se le pasa, que el puerto de
la consola mande sobre el del yaml, y que un yaml roto no deje el servidor levantado. Escucha solo en 127.0.0.1
(el yaml de prueba lo pide), asi el firewall no pregunta nada.
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

EXEC = Path(__file__).resolve().parents[1] / "exec.py"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def write_yaml(base, port, ruta="docs/inv"):
    (base / "docs" / "inv").mkdir(parents=True, exist_ok=True)
    (base / "docs" / "inv" / "52_caso.md").write_text("# Caso\n", encoding="utf-8")
    path = base / "lector.yaml"
    path.write_text("servidor:\n  host: 127.0.0.1\n  puerto: %d\ncolecciones:\n  - id: inv\n    ruta: %s\n" % (
        port, ruta), encoding="utf-8")
    return path


def start(*args, cwd):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.Popen([sys.executable, str(EXEC), *map(str, args)], cwd=str(cwd), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def get_json(port, path, proc, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            out, err = proc.communicate()
            pytest.fail("exec.py termino (codigo %s): %s %s" % (proc.returncode, out[-400:], err[-400:]))
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=2) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, ConnectionError, socket.timeout):
            time.sleep(0.3)
    pytest.fail("exec.py no respondio en el puerto %d" % port)


def stop(proc):
    proc.terminate()
    try:
        proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()


def must_not_start(proc):
    """(codigo, stderr) de un exec.py que tiene que negarse a arrancar; si se queda escuchando, se corta y falla."""
    try:
        out, err = proc.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        stop(proc)
        pytest.fail("exec.py arranco el servidor cuando no debia")
    return proc.returncode, err


def test_exec_serves_what_the_yaml_declares(tmp_path):
    port = free_port()
    path = write_yaml(tmp_path / "proyecto", port)
    proc = start("--config", path, cwd=tmp_path)  # la consola esta en otra carpeta: las rutas son del yaml
    try:
        config = get_json(port, "/api/config", proc)
        data = get_json(port, "/api/data", proc)
    finally:
        stop(proc)
    assert [c["id"] for c in config["colecciones"]] == ["inv"]
    assert data["inv"] == [{"name": "52_caso.md", "content": "# Caso\n"}]


def test_the_console_port_beats_the_yaml_port(tmp_path):
    yaml_port, console_port = free_port(), free_port()
    path = write_yaml(tmp_path / "proyecto", yaml_port)
    proc = start(console_port, "--config", path, cwd=tmp_path)
    try:
        config = get_json(console_port, "/api/config", proc)
    finally:
        stop(proc)
    assert [c["id"] for c in config["colecciones"]] == ["inv"]


@pytest.mark.parametrize("ruta, needle", [("docs/inv\n    color: #12", "linea 7"), ("private_data/caso", "excluir")])
def test_a_bad_yaml_does_not_start_and_says_why(tmp_path, ruta, needle):
    path = write_yaml(tmp_path / "proyecto", free_port(), ruta=ruta)
    code, err = must_not_start(start("--config", path, cwd=tmp_path))
    assert code == 1
    assert "lector.yaml" in err and needle in err


def test_a_config_file_that_does_not_exist_does_not_start(tmp_path):
    code, err = must_not_start(start("--config", tmp_path / "no_esta.yaml", cwd=tmp_path))
    assert code == 1 and "no existe" in err
