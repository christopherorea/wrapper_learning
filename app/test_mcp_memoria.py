"""Pruebas de las herramientas de escritura y edicion de app/mcp_memoria.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import configuracion as C  # noqa: E402
import mcp_memoria as M  # noqa: E402


@pytest.fixture
def cfg_tmp(tmp_path):
    notas = tmp_path / "notas"
    tasks = tmp_path / "tasks"
    notas.mkdir()
    tasks.mkdir()
    return C.Config(
        colecciones=(
            C.Coleccion("notas", "Notas", notas),
            C.Coleccion("tasks", "Tasks", tasks),
        )
    )


def call(cfg, name, arguments):
    resp = M.manejar(cfg, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments}})
    res = resp["result"]
    return res["content"][0]["text"], bool(res.get("isError"))


def test_escribir_crea_nota_y_se_puede_leer(cfg_tmp):
    texto, err = call(cfg_tmp, "escribir", {
        "coleccion": "notas",
        "ruta": "1.1_PRUEBA.md",
        "contenido": "# Nota de prueba\n\nBorrador inicial.\n",
    })
    assert not err
    assert "Escrito: notas/1.1_PRUEBA.md" in texto

    leido, err_leer = call(cfg_tmp, "leer", {"coleccion": "notas", "ruta": "1.1_PRUEBA.md"})
    assert not err_leer
    assert "Borrador inicial." in leido


def test_escribir_no_sobrescribe_sin_permiso(cfg_tmp):
    call(cfg_tmp, "escribir", {"coleccion": "notas", "ruta": "1.1_A.md", "contenido": "v1"})
    msg, err = call(cfg_tmp, "escribir", {"coleccion": "notas", "ruta": "1.1_A.md", "contenido": "v2"})
    assert err and "ya existe" in msg
    assert (cfg_tmp.coleccion("notas").ruta / "1.1_A.md").read_text(encoding="utf-8") == "v1"

    msg2, err2 = call(cfg_tmp, "escribir", {
        "coleccion": "notas", "ruta": "1.1_A.md", "contenido": "v2", "sobrescribir": True
    })
    assert not err2
    assert (cfg_tmp.coleccion("notas").ruta / "1.1_A.md").read_text(encoding="utf-8") == "v2"


@pytest.mark.parametrize("ruta,contenido,esperado", [
    ("../escape.md", "x", "fuera de la coleccion"),
    ("script.py", "print(1)", "extension no permitida"),
    ("", "x", "ruta es obligatoria"),
])
def test_escribir_valida_ruta_y_extension(cfg_tmp, ruta, contenido, esperado):
    msg, err = call(cfg_tmp, "escribir", {"coleccion": "notas", "ruta": ruta, "contenido": contenido})
    assert err and esperado in msg


def test_editar_reemplaza_y_estiliza_nota(cfg_tmp):
    call(cfg_tmp, "escribir", {
        "coleccion": "notas",
        "ruta": "1.2_ESTILO.md",
        "contenido": "# Titulo\n\nContenido en bruto.\n",
    })
    msg, err = call(cfg_tmp, "editar", {
        "coleccion": "notas",
        "ruta": "1.2_ESTILO.md",
        "buscar": "Contenido en bruto.",
        "reemplazar": "## Resumen visual\n\nContenido estilizado.",
        "agregar": "\n## Fuentes\n\n- Hallazgo 1.\n",
    })
    assert not err
    assert "2 cambio(s)" in msg
    final = (cfg_tmp.coleccion("notas").ruta / "1.2_ESTILO.md").read_text(encoding="utf-8")
    assert "## Resumen visual" in final
    assert "## Fuentes" in final


def test_editar_cambios_multiples_es_atomico(cfg_tmp):
    call(cfg_tmp, "escribir", {"coleccion": "tasks", "ruta": "01_T.md", "contenido": "uno\ndos\n"})
    msg, err = call(cfg_tmp, "editar", {
        "coleccion": "tasks",
        "ruta": "01_T.md",
        "cambios": [
            {"buscar": "uno", "reemplazar": "UNO"},
            {"buscar": "no_existe", "reemplazar": "X"},
        ],
    })
    assert err and "no encontrado" in msg
    assert (cfg_tmp.coleccion("tasks").ruta / "01_T.md").read_text(encoding="utf-8") == "uno\ndos\n"


def test_editar_exige_unicidad_salvo_reemplazar_todo(cfg_tmp):
    call(cfg_tmp, "escribir", {"coleccion": "notas", "ruta": "1.3_DUP.md", "contenido": "foo\nfoo\n"})
    msg, err = call(cfg_tmp, "editar", {
        "coleccion": "notas", "ruta": "1.3_DUP.md", "buscar": "foo", "reemplazar": "bar"
    })
    assert err and "2 veces" in msg

    msg2, err2 = call(cfg_tmp, "editar", {
        "coleccion": "notas", "ruta": "1.3_DUP.md", "buscar": "foo", "reemplazar": "bar", "reemplazar_todo": True
    })
    assert not err2
    assert (cfg_tmp.coleccion("notas").ruta / "1.3_DUP.md").read_text(encoding="utf-8") == "bar\nbar\n"


def test_listar_compacto_y_con_filtro(cfg_tmp):
    call(cfg_tmp, "escribir", {
        "coleccion": "notas",
        "ruta": "1.1_ALETHEIA.md",
        "contenido": "# Motor Aletheia\n\nParrafo largo que no deberia salir en listar.\n",
    })
    call(cfg_tmp, "escribir", {
        "coleccion": "notas",
        "ruta": "1.2_MARKOWITZ.md",
        "contenido": "# Portafolio Markowitz\n\nOtro parrafo largo.\n",
    })

    todo, err = call(cfg_tmp, "listar", {"coleccion": "notas"})
    assert not err
    assert "Parrafo largo" not in todo
    assert "- 1.1_ALETHEIA.md | Motor Aletheia" in todo

    filtrado, err_f = call(cfg_tmp, "listar", {"coleccion": "notas", "filtro": "aletheia"})
    assert not err_f
    assert "1.1_ALETHEIA.md" in filtrado and "1.2_MARKOWITZ.md" not in filtrado


def test_leer_por_rango_de_lineas(cfg_tmp):
    cuerpo = "\n".join("linea %d" % i for i in range(1, 21))
    call(cfg_tmp, "escribir", {"coleccion": "tasks", "ruta": "01_LARGO.md", "contenido": cuerpo})

    tramo, err = call(cfg_tmp, "leer", {"coleccion": "tasks", "ruta": "01_LARGO.md", "inicio": 5, "lineas": 3})
    assert not err
    assert "linea 5\nlinea 6\nlinea 7" in tramo
    assert "linea 4" not in tramo and "linea 8" not in tramo
    assert "usa inicio=8 para continuar" in tramo


def test_rutas_advierte_usar_herramientas_mcp(cfg_tmp):
    texto, err = call(cfg_tmp, "rutas", {})
    assert not err
    assert "NOTA MCP:" in texto
    assert "NO uses el editor local" in texto

