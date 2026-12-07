"""Pruebas de configuracion.py: como se lee lector.yaml, que valores quedan sin el, y que rechaza
(con que linea). Usa carpetas temporales, nunca las notas reales."""
import os
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import configuracion as C  # noqa: E402

MINIMO = """
colecciones:
  - id: inv
    titulo: Investigaciones
    ruta: docs/inv
"""


def write(folder, text, name="lector.yaml", bom=False):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    data = textwrap.dedent(text).lstrip("\n").encode("utf-8")
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + data)
    return path


def error_of(folder, text):
    with pytest.raises(C.ConfigError) as exc:
        C.cargar(write(folder, text))
    return str(exc.value)


# ---------------------------------------------------------------- sin yaml: lo de siempre
def test_without_yaml_it_is_what_the_reader_always_showed(tmp_path):
    cfg = C.resolver(tmp_path)
    assert [c.id for c in cfg.colecciones] == ["notes", "tasks", "pres"]
    assert [c.titulo for c in cfg.colecciones] == ["Notes", "Tasks", "Presentaciones"]
    assert [c.ruta for c in cfg.colecciones] == [C.APP_DIR / "notes", C.APP_DIR / "tasks", C.APP_DIR / "pres"]
    assert [c.color for c in cfg.colecciones] == [None, None, None]
    assert cfg.decisiones == "tasks"
    assert cfg.knowhow == C.APP_DIR / "knowhow"
    assert cfg.corpus == ("notes", "tasks")
    assert (cfg.host, cfg.puerto, cfg.archivo) == ("0.0.0.0", 8765, None)


def test_defaults_follow_the_app_folder_they_are_given(tmp_path):
    cfg = C.por_defecto(tmp_path)
    assert cfg.coleccion("tasks").ruta == tmp_path / "tasks" and cfg.knowhow == tmp_path / "knowhow"
    assert C.por_defecto(tmp_path) == cfg  # mismos valores, misma configuracion (el cache del servidor depende de esto)


def test_resolver_uses_lector_yaml_in_the_root_when_present(tmp_path):
    path = write(tmp_path, MINIMO)
    cfg = C.resolver(tmp_path)
    assert cfg.archivo == path.resolve()
    assert [c.id for c in cfg.colecciones] == ["inv"]


def test_resolver_with_an_explicit_file_ignores_the_one_in_the_root(tmp_path):
    write(tmp_path, MINIMO)
    other = write(tmp_path / "otro", MINIMO.replace("inv", "apuntes"), name="config.yaml")
    assert [c.id for c in C.resolver(tmp_path, other).colecciones] == ["apuntes"]


def test_resolver_with_an_explicit_file_that_does_not_exist_fails(tmp_path):
    with pytest.raises(C.ConfigError) as exc:
        C.resolver(tmp_path, tmp_path / "no_esta.yaml")
    assert "no existe" in str(exc.value)


# ---------------------------------------------------------------- un yaml que se lee bien
def test_a_full_yaml(tmp_path):
    cfg = C.cargar(write(tmp_path, """
        servidor:
          host: 127.0.0.1
          puerto: 9001
        colecciones:
          - id: inv
            titulo: Investigaciones
            ruta: docs/inv
            color: "#d97706"
          - id: apuntes
            ruta: docs/apuntes
        excluir:
          - privado
        modulos:
          decisiones:
            coleccion: inv
          dominio:
            knowhow: saber
            corpus: [apuntes]
        """))
    base = tmp_path.resolve()
    assert [(c.id, c.titulo, c.ruta, c.color) for c in cfg.colecciones] == [
        ("inv", "Investigaciones", base / "docs" / "inv", "#d97706"),
        ("apuntes", "apuntes", base / "docs" / "apuntes", None)]
    assert (cfg.host, cfg.puerto) == ("127.0.0.1", 9001)
    assert (cfg.decisiones, cfg.knowhow, cfg.corpus) == ("inv", base / "saber", ("apuntes",))
    assert cfg.coleccion("apuntes").ruta == base / "docs" / "apuntes" and cfg.coleccion("otra") is None


def test_without_servidor_it_listens_like_always(tmp_path):
    cfg = C.cargar(write(tmp_path, MINIMO))
    assert (cfg.host, cfg.puerto) == ("0.0.0.0", 8765)


def test_without_modulos_there_are_no_decisiones_nor_dominio(tmp_path):
    cfg = C.cargar(write(tmp_path, MINIMO))
    assert (cfg.decisiones, cfg.knowhow, cfg.corpus) == (None, None, ())


def test_dominio_without_corpus_reads_every_collection(tmp_path):
    cfg = C.cargar(write(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  dominio:\n    knowhow: saber\n"))
    assert cfg.corpus == ("inv",)


def test_relative_paths_resolve_from_the_yaml_folder_not_from_the_console(tmp_path, monkeypatch):
    base = tmp_path / "OneDrive - Org" / "Documentación"
    path = write(base, MINIMO.replace("docs/inv", "notas de trabajo/investigación"))
    monkeypatch.chdir(tmp_path)
    cfg = C.cargar(path)
    assert cfg.colecciones[0].ruta == base.resolve() / "notas de trabajo" / "investigación"


def test_an_absolute_path_is_kept(tmp_path):
    outside = (tmp_path / "fuera" / "inv").resolve()
    cfg = C.cargar(write(tmp_path / "proyecto", MINIMO.replace("docs/inv", "'%s'" % outside)))
    assert cfg.colecciones[0].ruta == outside


def test_a_folder_that_does_not_exist_yet_is_not_an_error(tmp_path):
    cfg = C.cargar(write(tmp_path, MINIMO))
    assert not cfg.colecciones[0].ruta.exists()


def test_a_yaml_saved_with_bom_is_read(tmp_path):
    assert [c.id for c in C.cargar(write(tmp_path, MINIMO, bom=True)).colecciones] == ["inv"]


@pytest.mark.parametrize("color", ["#abc", "#AABBCC", "#aabbccdd", "#abcd"])
def test_good_colors(tmp_path, color):
    cfg = C.cargar(write(tmp_path, MINIMO + "    color: \"%s\"\n" % color))
    assert cfg.colecciones[0].color == color


# ---------------------------------------------------------------- mal escrito: no arranca y dice donde
def test_broken_yaml_says_the_file_and_the_line(tmp_path):
    msg = error_of(tmp_path, """
        colecciones:
          - id: inv
            titulo: a: b
            ruta: docs
        """)
    assert "lector.yaml" in msg and "linea 3" in msg


def test_unknown_top_key_is_an_error_with_its_line(tmp_path):
    msg = error_of(tmp_path, "servidor:\n  puerto: 9001\ncoleciones:\n  - id: inv\n    ruta: docs\n")
    assert "coleciones" in msg and "linea 3" in msg and "desconocida" in msg


def test_unknown_key_inside_a_collection_is_an_error_with_its_line(tmp_path):
    msg = error_of(tmp_path, "colecciones:\n  - id: inv\n    rutas: docs\n")
    assert "colecciones[0]" in msg and "rutas" in msg and "linea 3" in msg


def test_unknown_key_inside_a_module_is_an_error(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  dominio:\n    knowhw: saber\n")
    assert "modulos.dominio" in msg and "knowhw" in msg and "linea 7" in msg


def test_unknown_module_is_an_error(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  descanso: {}\n")
    assert "modulos" in msg and "descanso" in msg


def test_a_repeated_key_is_an_error_instead_of_the_last_one_winning(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "colecciones:\n  - id: otra\n    ruta: otra\n")
    assert "colecciones" in msg and "repetida" in msg and "linea 5" in msg


def test_an_empty_value_points_to_the_comment_trap(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "    color: #2563eb\n")
    assert "color" in msg and "comillas" in msg and "linea 5" in msg


@pytest.mark.parametrize("text, needle", [
    ("", "vacio"),
    ("# solo un comentario\n", "vacio"),
    ("- a\n- b\n", "raiz"),
    ("texto suelto\n", "raiz"),
])
def test_an_empty_file_or_a_root_that_is_not_a_mapping(tmp_path, text, needle):
    assert needle in error_of(tmp_path, text)


def test_collections_are_required(tmp_path):
    assert "falta colecciones" in error_of(tmp_path, "servidor:\n  puerto: 9001\n")


@pytest.mark.parametrize("text", ["colecciones: []\n", "colecciones: inv\n", "colecciones:\n  - inv\n"])
def test_collections_must_be_a_list_of_mappings(tmp_path, text):
    assert "colecciones" in error_of(tmp_path, text)


def test_a_collection_needs_an_id_and_a_path(tmp_path):
    assert "ruta" in error_of(tmp_path, "colecciones:\n  - id: inv\n")
    assert "id" in error_of(tmp_path, "colecciones:\n  - ruta: docs\n")


@pytest.mark.parametrize("bad_id", ["Mis Notas", "a/b", "notás", "notes_html", "-x", "2024", "api", "vendor", "''"])
def test_bad_collection_ids(tmp_path, bad_id):
    msg = error_of(tmp_path, "colecciones:\n  - id: %s\n    ruta: docs\n" % bad_id)
    assert "colecciones[0].id" in msg and "linea 2" in msg


def test_a_repeated_collection_id(tmp_path):
    msg = error_of(tmp_path, "colecciones:\n  - id: inv\n    ruta: a\n  - id: inv\n    ruta: b\n")
    assert "colecciones[1].id" in msg and "inv" in msg and "repetido" in msg


@pytest.mark.parametrize("color", ["red", "'#12'", "'#1234567'", "'#123456; background:url(x)'", "123456"])
def test_bad_colors(tmp_path, color):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "    color: %s\n" % color)
    assert "colecciones[0].color" in msg


@pytest.mark.parametrize("value", ["", "5"])
def test_a_title_must_be_text(tmp_path, value):
    text = "colecciones:\n  - id: inv\n    ruta: docs\n    titulo: %s\n" % (value or "''")
    assert "colecciones[0].titulo" in error_of(tmp_path, text)


@pytest.mark.parametrize("port", ["0", "70000", "abc", "true", "80.5"])
def test_bad_ports(tmp_path, port):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "servidor:\n  puerto: %s\n" % port)
    assert "servidor.puerto" in msg


def test_a_bad_host(tmp_path):
    assert "servidor.host" in error_of(tmp_path, MINIMO.lstrip("\n") + "servidor:\n  host: ''\n")


# ---------------------------------------------------------------- lo que nunca se sirve
@pytest.mark.parametrize("ruta", ["private_data", "private_data/caso/wiki", "./private_data/../private_data/x"])
def test_a_collection_inside_private_data_is_rejected_by_default(tmp_path, ruta):
    msg = error_of(tmp_path, MINIMO.replace("docs/inv", ruta))
    assert "private_data" in msg and "excluir" in msg


@pytest.mark.skipif(os.name != "nt", reason="solo Windows no distingue mayusculas en las rutas")
def test_the_exclusion_does_not_care_about_case_on_windows(tmp_path):
    assert "excluir" in error_of(tmp_path, MINIMO.replace("docs/inv", "private_data/x"))


def test_a_collection_through_a_link_into_private_data_is_rejected(tmp_path):
    (tmp_path / "private_data" / "caso").mkdir(parents=True)
    try:
        os.symlink(tmp_path / "private_data" / "caso", tmp_path / "atajo", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("este Windows no deja crear enlaces simbolicos sin permisos")
    assert "excluir" in error_of(tmp_path, MINIMO.replace("docs/inv", "atajo"))


def test_a_custom_excluir_replaces_the_default(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n").replace("docs/inv", "secretos/a") + "excluir:\n  - secretos\n")
    assert "secretos" in msg and "excluir" in msg
    cfg = C.cargar(write(tmp_path, MINIMO.lstrip("\n").replace("docs/inv", "private_data") + "excluir: []\n"))
    assert cfg.colecciones[0].ruta == tmp_path.resolve() / "private_data"


@pytest.mark.parametrize("ruta", [".", "..", "docs/.."])
def test_a_collection_at_the_yaml_folder_or_above_is_rejected(tmp_path, ruta):
    msg = error_of(tmp_path / "proyecto", MINIMO.replace("docs/inv", ruta))
    assert "colecciones[0].ruta" in msg and "carpeta propia" in msg


def test_excluir_must_be_a_list_of_paths(tmp_path):
    assert "excluir" in error_of(tmp_path, MINIMO.lstrip("\n") + "excluir: private_data\n")


# ---------------------------------------------------------------- modulos que nombran colecciones
def test_decisiones_must_name_an_existing_collection(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  decisiones:\n    coleccion: tasks\n")
    assert "modulos.decisiones.coleccion" in msg and "tasks" in msg and "linea 7" in msg


def test_decisiones_needs_its_collection(tmp_path):
    assert "coleccion" in error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  decisiones: {}\n")


def test_dominio_needs_its_knowhow_folder(tmp_path):
    assert "knowhow" in error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  dominio:\n    corpus: [inv]\n")


def test_dominio_corpus_must_name_existing_collections(tmp_path):
    msg = error_of(tmp_path, MINIMO.lstrip("\n") + "modulos:\n  dominio:\n    knowhow: saber\n    corpus: [inv, notes]\n")
    assert "modulos.dominio.corpus" in msg and "notes" in msg


# ---------------------------------------------------------------- ubicaciones: el mapa de donde vive cada cosa
BASE = MINIMO.lstrip("\n")  # colecciones: ocupa las lineas 1 a 4, asi que lo que sigue empieza en la 5
UBIC = BASE + """ubicaciones:
  tasks: inv
  notas: inv
  metodologia: docs/metodo.md
  metodologia_tdd: docs/tdd.md
  indice_notas: docs/indice.md
  glosario: docs/glosario.md
  tabla_de_skills: docs/skills.md
  codigo:
    repo: proyecto_codigo
    pruebas: tests/<modulo>/
    reglas: [proyecto_codigo/CLAUDE.md, proyecto_codigo/CONTRIBUTING.md]
"""


def test_ubicaciones_are_read(tmp_path):
    cfg = C.cargar(write(tmp_path, UBIC))
    base = tmp_path.resolve()
    assert (cfg.ubicacion("tasks"), cfg.ubicacion("notas")) == ("inv", "inv")  # nombran colecciones, no rutas
    assert cfg.ubicacion("metodologia") == base / "docs" / "metodo.md"
    assert cfg.ubicacion("metodologia_tdd") == base / "docs" / "tdd.md"
    assert cfg.ubicacion("indice_notas") == base / "docs" / "indice.md"
    assert cfg.ubicacion("glosario") == base / "docs" / "glosario.md"
    assert cfg.ubicacion("tabla_de_skills") == base / "docs" / "skills.md"
    assert cfg.ubicacion("codigo.repo") == base / "proyecto_codigo"
    assert cfg.ubicacion("codigo.pruebas") == "tests/<modulo>/"  # un texto: una ruta dentro del repositorio
    assert cfg.ubicacion("codigo.reglas") == (base / "proyecto_codigo" / "CLAUDE.md",
                                              base / "proyecto_codigo" / "CONTRIBUTING.md")


def test_a_yaml_without_ubicaciones_declares_none_of_them(tmp_path):
    cfg = C.cargar(write(tmp_path, MINIMO))
    assert cfg.ubicaciones == ()
    assert [n for n in C.UBICACIONES if cfg.ubicacion(n) is not None] == []


def test_a_partial_ubicaciones_declares_only_those(tmp_path):
    cfg = C.cargar(write(tmp_path, BASE + "ubicaciones:\n  glosario: docs/glosario.md\n"))
    assert [n for n in C.UBICACIONES if cfg.ubicacion(n) is not None] == ["glosario"]


def test_without_yaml_the_usual_locations(tmp_path):
    cfg = C.por_defecto(tmp_path)
    assert (cfg.ubicacion("tasks"), cfg.ubicacion("notas")) == ("tasks", "notes")
    assert cfg.ubicacion("metodologia") == tmp_path / "tasks" / "00_METODOLOGIA_TASK.md"
    assert [n for n in C.UBICACIONES if cfg.ubicacion(n) is None] == [
        "metodologia_tdd", "indice_notas", "glosario", "tabla_de_skills",
        "codigo.repo", "codigo.pruebas", "codigo.reglas"]


def test_the_config_with_ubicaciones_stays_hashable(tmp_path):
    cfg = C.cargar(write(tmp_path, UBIC))  # el servidor la usa como llave de su cache
    assert hash(cfg) == hash(C.cargar(write(tmp_path, UBIC)))


def test_tasks_and_notas_must_name_a_collection(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  tasks: tasks\n")
    assert "ubicaciones.tasks" in msg and "'tasks'" in msg and "linea 6" in msg
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  notas: notes\n")
    assert "ubicaciones.notas" in msg and "linea 6" in msg


def test_unknown_key_in_ubicaciones_is_an_error_with_its_line(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  metodologa: docs/m.md\n")
    assert "metodologa" in msg and "ubicaciones" in msg and "linea 6" in msg


def test_repeated_key_in_ubicaciones_is_an_error(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  glosario: a.md\n  glosario: b.md\n")
    assert "glosario" in msg and "repetida" in msg and "linea 7" in msg


def test_empty_value_in_ubicaciones_is_an_error(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  glosario:\n")
    assert "ubicaciones.glosario" in msg and "vacio" in msg and "linea 6" in msg


@pytest.mark.parametrize("value", ["[]", "texto", "5"])
def test_ubicaciones_must_be_a_mapping(tmp_path, value):
    assert "ubicaciones debe ser un mapeo" in error_of(tmp_path, BASE + "ubicaciones: %s\n" % value)


def test_unknown_key_in_codigo_is_an_error(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  codigo:\n    repos: x\n")
    assert "repos" in msg and "ubicaciones.codigo" in msg and "linea 7" in msg


def test_codigo_reglas_must_be_a_list_of_paths(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  codigo:\n    reglas: CLAUDE.md\n")
    assert "ubicaciones.codigo.reglas" in msg and "lista" in msg and "linea 7" in msg


@pytest.mark.parametrize("campo", ["metodologia", "glosario"])
def test_a_location_inside_private_data_is_rejected(tmp_path, campo):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  %s: private_data/caso/nota.md\n" % campo)
    assert "ubicaciones.%s" % campo in msg and "excluir" in msg and "linea 6" in msg


def test_a_reglas_entry_inside_private_data_is_rejected(tmp_path):
    msg = error_of(tmp_path, BASE + "ubicaciones:\n  codigo:\n    reglas: [private_data/x.md]\n")
    assert "excluir" in msg


def test_an_absolute_location_outside_the_project_is_kept(tmp_path):
    outside = (tmp_path / "fuera" / "metodo.md").resolve()
    cfg = C.cargar(write(tmp_path / "proyecto", BASE + "ubicaciones:\n  metodologia: '%s'\n" % outside))
    assert cfg.ubicacion("metodologia") == outside


# ---------------------------------------------------------------- donde se busca el yaml
def test_resolver_search_order(tmp_path):
    raiz, cwd, otro = tmp_path / "raiz", tmp_path / "cwd", tmp_path / "otro"
    write(raiz, MINIMO.replace("inv", "de-raiz"))
    write(cwd, MINIMO.replace("inv", "de-cwd"))
    explicito = write(otro, MINIMO.replace("inv", "explicito"))
    ids = lambda cfg: [c.id for c in cfg.colecciones]  # noqa: E731
    assert ids(C.resolver(raiz, explicito, cwd)) == ["explicito"]        # --config manda sobre todo
    assert ids(C.resolver(raiz, None, cwd)) == ["de-cwd"]                # luego, la carpeta desde donde se corre
    assert ids(C.resolver(raiz, None, tmp_path / "vacia")) == ["de-raiz"]  # luego, la carpeta del lector
    assert ids(C.resolver(tmp_path / "nada", None, tmp_path / "vacia")) == ["notes", "tasks", "pres"]


def test_resolver_without_cwd_does_not_look_in_the_current_folder(tmp_path, monkeypatch):
    write(tmp_path / "aqui", MINIMO.replace("inv", "de-aqui"))
    monkeypatch.chdir(tmp_path / "aqui")
    assert [c.id for c in C.resolver(tmp_path / "raiz").colecciones] == ["notes", "tasks", "pres"]


def test_resolver_when_cwd_and_root_are_the_same_folder_reads_it_once(tmp_path):
    write(tmp_path, MINIMO)
    assert [c.id for c in C.resolver(tmp_path, None, tmp_path).colecciones] == ["inv"]
