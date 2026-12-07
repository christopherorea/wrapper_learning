"""Pruebas de decisiones.py: las decisiones de una task como etiquetas anidadas.

Formato que se protege:

    <tema>
    Esto es lo que hay que decidir
       <subtema>
       subdecision
       </subtema>
       <resuelto>
       texto de lo decidido
       </resuelto>
    </tema>

El nombre de la etiqueta es el nombre del tema. Un tema sin <resuelto> esta
abierto. La pila entrega primero la subdecision mas profunda cuyas hijas ya
estan resueltas. El script es quien revisa la estructura (cierres, repetidos,
vacios), por eso la mayoria de los casos son errores de estructura.

El camino real es el CLI por subproceso (lo que corre Claude) y el servidor,
que llama a build_payload. Para comprobar que las pruebas pueden dar rojo,
DECISIONES_PATH apunta a una copia con un defecto metido a proposito.
"""
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("DECISIONES_PATH", HERE / "decisiones.py"))


def _load():
    spec = importlib.util.spec_from_file_location("decisiones_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = _load()

DOC = """# Titulo de la task

Texto libre antes de las decisiones.

<union-con-main>
Como llevar la rama al dia con main.
   <orden>
   Unir primero o arreglar primero.
   </orden>
   <ubicacion>
   Donde caen las etapas nuevas.
      <tax-position>
      Residencia dentro de tax-position.
      </tax-position>
   </ubicacion>
</union-con-main>

<ticket>
Reescribir la descripcion del ticket.
   <resuelto>
   Se reescribe el viernes.
   </resuelto>
</ticket>
"""


def names(nodes):
    return [n.name for n in nodes]


def tree(roots):
    return [(n.name, tree(n.children)) for n in roots]


def write(tmp_path, text, name="52_caso.md", bom=False, crlf=False):
    path = tmp_path / name
    body = text.replace("\n", "\r\n") if crlf else text
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + body.encode("utf-8"))
    return path


def run_cli(*args, tasks_dir=None):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    extra = ["--tareas", str(tasks_dir)] if tasks_dir else []
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), *extra, *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)
    return done.returncode, done.stdout + done.stderr


# ================================================================ parser: lo que debe entender
def test_nested_tags_become_a_tree():
    roots, errors = D.parse(DOC)
    assert errors == []
    assert tree(roots) == [
        ("union-con-main", [("orden", []), ("ubicacion", [("tax-position", [])])]),
        ("ticket", []),
    ]


def test_a_topic_keeps_its_own_text_and_the_first_line_is_the_question():
    roots, _ = D.parse(DOC)
    assert roots[0].text == ["Como llevar la rama al dia con main."]
    assert roots[0].children[1].children[0].text == ["Residencia dentro de tax-position."]


def test_text_between_children_belongs_to_the_topic():
    roots, errors = D.parse("<a>\nPrimero.\n<b>\nHija.\n</b>\nDespues.\n</a>\n")
    assert errors == [] and roots[0].text == ["Primero.", "Despues."]


def test_resuelto_is_the_decision_and_not_a_child():
    roots, _ = D.parse(DOC)
    ticket = roots[1]
    assert ticket.resolved and ticket.resolution == "Se reescribe el viernes."
    assert ticket.children == []
    assert not roots[0].resolved


def test_a_multiline_decision_is_kept_whole():
    roots, errors = D.parse("<a>\nPregunta.\n<resuelto>\nUna linea.\nOtra linea.\n</resuelto>\n</a>\n")
    assert errors == [] and roots[0].resolution == "Una linea.\nOtra linea."


def test_line_numbers_are_one_based_for_open_and_close():
    roots, _ = D.parse(DOC)
    assert (roots[0].line, roots[0].end) == (5, 16)
    assert (roots[1].line, roots[1].end) == (18, 23)


def test_indentation_does_not_matter():
    roots, errors = D.parse("<a>\n\tPregunta.\n\t<b>\n  \tHija.\n\t</b>\n</a>\n")
    assert errors == [] and tree(roots) == [("a", [("b", [])])]


def test_tags_inside_a_code_fence_are_ignored():
    roots, errors = D.parse("```\n<a>\nejemplo\n```\n\n<b>\nReal.\n</b>\n")
    assert errors == [] and names(roots) == ["b"]


def test_an_indented_fence_also_hides_its_tags():
    roots, errors = D.parse("- paso\n\n  ```text\n  <a>\n  ```\n")
    assert errors == [] and roots == []


def test_angle_text_in_the_middle_of_a_line_is_not_a_tag():
    roots, errors = D.parse("<a>\nUsa <orden> y </orden> en medio de la frase.\n</a>\n")
    assert errors == [] and roots[0].text == ["Usa <orden> y </orden> en medio de la frase."]


def test_uppercase_or_spaced_tags_are_plain_text():
    roots, errors = D.parse("<a>\n<Orden>\n< b >\nTexto.\n</a>\n")
    assert errors == [] and roots[0].text == ["<Orden>", "< b >", "Texto."]


def test_bom_and_crlf_are_understood(tmp_path):
    path = write(tmp_path, DOC, bom=True, crlf=True)
    roots, errors = D.parse(path.read_bytes().decode("utf-8-sig"))
    assert errors == [] and names(roots) == ["union-con-main", "ticket"]


def test_a_document_without_tags_has_no_topics_and_no_errors():
    assert D.parse("# Solo texto\n\nUna lista:\n\n- a\n- b\n") == ([], [])


# ================================================================ parser: errores de estructura
def test_an_unclosed_tag_is_reported_with_its_opening_line():
    _, errors = D.parse("<a>\nPregunta.\n")
    assert errors == ["linea 1: <a> sin cerrar"]


def test_a_stray_closing_tag_is_reported():
    _, errors = D.parse("Texto.\n</a>\n")
    assert errors == ["linea 2: </a> cierra algo que no esta abierto"]


def test_a_closing_tag_that_does_not_match_the_open_one_is_reported():
    _, errors = D.parse("<a>\nPregunta.\n<b>\nHija.\n</a>\n</b>\n")
    assert any("linea 5: </a> no corresponde a <b> abierto en la linea 3" in e for e in errors)


def test_two_topics_with_the_same_name_are_reported():
    _, errors = D.parse("<a>\nUno.\n</a>\n<a>\nDos.\n</a>\n")
    assert errors == ["linea 4: tema 'a' repetido (ya existe en la linea 1)"]


def test_the_same_name_at_different_depths_is_still_a_repeat():
    _, errors = D.parse("<a>\nUno.\n<b>\nHija.\n</b>\n</a>\n<b>\nOtra.\n</b>\n")
    assert errors == ["linea 7: tema 'b' repetido (ya existe en la linea 3)"]


def test_resuelto_outside_a_topic_is_reported():
    _, errors = D.parse("<resuelto>\nAlgo.\n</resuelto>\n")
    assert errors == ["linea 1: <resuelto> fuera de un tema"]


def test_resuelto_twice_in_one_topic_is_reported():
    _, errors = D.parse("<a>\nQ.\n<resuelto>\nUno.\n</resuelto>\n<resuelto>\nDos.\n</resuelto>\n</a>\n")
    assert errors == ["linea 6: <resuelto> repetido en 'a'"]


def test_an_empty_resuelto_is_reported():
    _, errors = D.parse("<a>\nQ.\n<resuelto>\n\n</resuelto>\n</a>\n")
    assert errors == ["linea 3: <resuelto> sin texto"]


def test_a_topic_without_text_is_reported():
    _, errors = D.parse("<a>\n<b>\nHija.\n</b>\n</a>\n")
    assert errors == ["linea 1: tema 'a' sin texto"]


def test_a_tag_inside_resuelto_is_reported():
    _, errors = D.parse("<a>\nQ.\n<resuelto>\n<b>\n</resuelto>\n</a>\n")
    assert any("linea 4: etiqueta dentro de <resuelto>" in e for e in errors)


def test_a_broken_document_still_returns_the_topics_it_could_read():
    roots, errors = D.parse("<a>\nUno.\n</a>\n<b>\nDos.\n")
    assert names(roots) == ["a", "b"] and errors == ["linea 4: <b> sin cerrar"]


def test_a_resolved_parent_with_an_open_child_is_a_warning_not_an_error():
    text = "<a>\nQ.\n<b>\nHija.\n</b>\n<resuelto>\nListo.\n</resuelto>\n</a>\n"
    roots, errors = D.parse(text)
    assert errors == []
    assert D.warnings(roots) == ["linea 1: 'a' esta resuelto pero 'b' sigue abierto"]


# ================================================================ la pila
def test_the_deepest_open_topic_comes_first():
    roots, _ = D.parse(DOC)
    assert D.next_open(roots).name == "orden"


def test_open_topics_come_out_children_before_parents_in_document_order():
    roots, _ = D.parse(DOC)
    assert names(D.open_in_order(roots)) == ["orden", "tax-position", "ubicacion", "union-con-main"]


def test_next_open_is_the_first_of_open_in_order():
    roots, _ = D.parse(DOC)
    assert D.next_open(roots) is D.open_in_order(roots)[0]


ALL_CHILDREN_DONE = ("<a>\nQ.\n<b>\nHija.\n<resuelto>\nSe hace asi. Con detalle.\n</resuelto>\n</b>\n"
                     "<c>\nOtra.\n<resuelto>\nSe hace asa.\n</resuelto>\n</c>\n</a>\n")
ONE_CHILD_OPEN = ALL_CHILDREN_DONE.replace("<resuelto>\nSe hace asa.\n</resuelto>\n", "")


def test_a_parent_whose_children_are_all_resolved_is_settled_by_them_and_never_asked():
    roots, errors = D.parse(ALL_CHILDREN_DONE)
    parent = roots[0]
    assert errors == [] and parent.settled and parent.derived and not parent.resolved
    assert D.next_open(roots) is None and D.open_in_order(roots) == []


def test_a_parent_with_one_open_child_stays_open_and_comes_after_it():
    roots, _ = D.parse(ONE_CHILD_OPEN)
    assert not roots[0].settled and not roots[0].derived
    assert names(D.open_in_order(roots)) == ["c", "a"]


def test_a_leaf_without_a_decision_is_never_settled():
    roots, _ = D.parse("<a>\nQ.\n</a>\n")
    assert not roots[0].settled and not roots[0].derived


def test_settling_goes_up_through_several_levels():
    text = "<a>\nQ.\n<b>\nQ.\n<c>\nQ.\n<resuelto>\nSi.\n</resuelto>\n</c>\n</b>\n</a>\n"
    roots, _ = D.parse(text)
    a, b, c = roots[0], roots[0].children[0], roots[0].children[0].children[0]
    assert [a.settled, b.settled, c.settled] == [True, True, True]
    assert [a.derived, b.derived, c.derived] == [True, True, False]


def test_an_explicit_resuelto_on_a_parent_is_kept_and_is_not_derived():
    text = ALL_CHILDREN_DONE.replace("</c>\n</a>", "</c>\n<resuelto>\nResumen propio.\n</resuelto>\n</a>")
    roots, _ = D.parse(text)
    assert roots[0].resolved and not roots[0].derived and roots[0].resolution == "Resumen propio."


def test_the_summary_lists_each_child_with_the_first_sentence_of_its_decision():
    roots, _ = D.parse(ALL_CHILDREN_DONE)
    assert D.summary(roots[0]) == "b: Se hace asi.\nc: Se hace asa."


def test_the_summary_of_a_nested_parent_goes_through_its_derived_children():
    text = "<a>\nQ.\n<b>\nQ.\n<c>\nQ.\n<resuelto>\nSi. Y mas.\n</resuelto>\n</c>\n</b>\n</a>\n"
    roots, _ = D.parse(text)
    assert D.summary(roots[0]) == "b: Si."


def test_a_long_decision_is_cut_in_the_summary():
    text = "<a>\nQ.\n<b>\nQ.\n<resuelto>\n" + ("palabra " * 80).strip() + ".\n</resuelto>\n</b>\n</a>\n"
    roots, _ = D.parse(text)
    line = D.summary(roots[0]).split("\n")[0]
    assert line.startswith("b: palabra") and line.endswith("...") and len(line) <= 3 + 240


def test_resolving_the_last_child_settles_the_parent_without_asking():
    out = D.resolve_text(ONE_CHILD_OPEN, "c", "Se hace asa.")
    roots, errors = D.parse(out)
    assert errors == [] and roots[0].settled and D.next_open(roots) is None


def test_reopening_a_child_reopens_the_parent():
    roots, _ = D.parse(D.reopen_text(ALL_CHILDREN_DONE, "c"))
    assert not roots[0].settled and D.next_open(roots).name == "c"


def test_resolve_on_a_parent_settled_by_its_children_is_an_error():
    with pytest.raises(D.DecisionError, match="sus subtemas"):
        D.resolve_text(ALL_CHILDREN_DONE, "a", "Algo.")


def test_reopen_on_a_parent_settled_by_its_children_points_to_the_children():
    with pytest.raises(D.DecisionError, match="subtema"):
        D.reopen_text(ALL_CHILDREN_DONE, "a")


def test_a_derived_parent_is_not_a_warning():
    roots, _ = D.parse(ALL_CHILDREN_DONE)
    assert D.warnings(roots) == []


def test_resolved_topics_are_skipped():
    roots, _ = D.parse("<a>\nQ.\n<resuelto>\nSi.\n</resuelto>\n</a>\n<b>\nR.\n</b>\n")
    assert names(D.open_in_order(roots)) == ["b"]


def test_nothing_open_returns_none_and_an_empty_list():
    roots, _ = D.parse("<a>\nQ.\n<resuelto>\nSi.\n</resuelto>\n</a>\n")
    assert D.next_open(roots) is None and D.open_in_order(roots) == []
    assert D.next_open([]) is None


def test_a_very_deep_tree_does_not_hit_the_recursion_limit():
    depth = 2500
    text = "".join(f"<t{i}>\nP{i}.\n" for i in range(depth)) + "".join(f"</t{i}>\n" for i in reversed(range(depth)))
    roots, errors = D.parse(text)
    assert errors == []
    assert D.next_open(roots).name == f"t{depth - 1}"
    assert len(D.open_in_order(roots)) == depth


# ================================================================ resolver y reabrir
def test_resolve_inserts_resuelto_before_the_closing_tag_with_the_topic_indent():
    out = D.resolve_text(DOC, "orden", "Se une primero.")
    assert "   <orden>\n   Unir primero o arreglar primero.\n      <resuelto>\n      Se une primero.\n" \
           "      </resuelto>\n   </orden>\n" in out


def test_resolve_round_trips_through_the_parser():
    out = D.resolve_text(DOC, "orden", "Se une primero.")
    roots, errors = D.parse(out)
    assert errors == []
    assert roots[0].children[0].resolution == "Se une primero."
    assert D.next_open(roots).name == "tax-position"


def test_resolve_leaves_every_other_line_untouched():
    out_lines = D.resolve_text(DOC, "orden", "Se une primero.").split("\n")
    at = out_lines.index("      Se une primero.")
    assert out_lines[at - 1] == "      <resuelto>" and out_lines[at + 1] == "      </resuelto>"
    assert out_lines[:at - 1] + out_lines[at + 2:] == DOC.split("\n")


def test_resolve_puts_the_block_after_the_children_of_the_topic():
    out = D.resolve_text(DOC, "ubicacion", "Todo a working-documents.", force=True)
    roots, errors = D.parse(out)
    assert errors == [] and roots[0].children[1].resolution == "Todo a working-documents."
    assert out.index("</tax-position>") < out.index("Todo a working-documents.") < out.index("</ubicacion>")


def test_resolve_refuses_while_children_are_open_unless_forced():
    with pytest.raises(D.DecisionError, match="tax-position"):
        D.resolve_text(DOC, "ubicacion", "Algo.")
    assert "Algo." in D.resolve_text(DOC, "ubicacion", "Algo.", force=True)


def test_resolve_a_multiline_decision_indents_every_line():
    out = D.resolve_text(DOC, "orden", "Primera.\nSegunda.")
    assert "      Primera.\n      Segunda.\n" in out


def test_resolve_unknown_topic_is_an_error_naming_the_known_ones():
    with pytest.raises(D.DecisionError, match="no existe.*orden"):
        D.resolve_text(DOC, "no-existe", "Algo.")


def test_resolve_an_already_resolved_topic_is_an_error():
    with pytest.raises(D.DecisionError, match="ya esta resuelto"):
        D.resolve_text(DOC, "ticket", "Otra vez.")


def test_resolve_with_empty_text_is_an_error():
    with pytest.raises(D.DecisionError, match="texto"):
        D.resolve_text(DOC, "orden", "   ")


def test_resolve_refuses_text_that_looks_like_a_tag():
    with pytest.raises(D.DecisionError, match="etiqueta"):
        D.resolve_text(DOC, "orden", "Va asi:\n</orden>")


def test_resolve_refuses_a_file_with_structural_errors():
    with pytest.raises(D.DecisionError, match="sin cerrar"):
        D.resolve_text(DOC + "<huerfano>\nQ.\n", "orden", "Algo.")


def test_resolve_keeps_the_line_endings_of_a_crlf_file():
    out = D.resolve_text(DOC.replace("\n", "\r\n"), "orden", "Se une primero.")
    assert "\n" not in out.replace("\r\n", "")
    assert "Se une primero." in out


def test_reopen_removes_the_resuelto_block():
    out = D.reopen_text(DOC, "ticket")
    roots, errors = D.parse(out)
    assert errors == [] and not roots[1].resolved
    assert out == DOC.replace("   <resuelto>\n   Se reescribe el viernes.\n   </resuelto>\n", "")


def test_reopen_an_open_topic_is_an_error():
    with pytest.raises(D.DecisionError, match="no esta resuelto"):
        D.reopen_text(DOC, "orden")


def test_resolve_then_reopen_gives_back_the_original():
    assert D.reopen_text(D.resolve_text(DOC, "orden", "Se une primero."), "orden") == DOC


# ================================================================ payload para el servidor
def make_app(tmp_path, files):
    (tmp_path / "tasks").mkdir()
    for name, text in files.items():
        (tmp_path / "tasks" / name).write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    return tmp_path


def test_payload_counts_and_next_per_task(tmp_path):
    app = make_app(tmp_path, {"52_caso.md": DOC})
    payload = D.build_payload(app)
    task = payload["tasks"][0]
    assert task["file"] == "52_caso.md" and task["title"] == "Titulo de la task"
    assert (task["total"], task["resolved"], task["open"]) == (5, 1, 4)
    assert task["next"]["name"] == "orden" and task["next"]["path"] == ["union-con-main", "orden"]
    assert task["next"]["title"] == "Unir primero o arreglar primero."
    assert task["errors"] == []
    assert payload["totals"] == {"tasks": 1, "open": 4}


def test_payload_tree_carries_status_text_and_children(tmp_path):
    task = D.build_payload(make_app(tmp_path, {"52_caso.md": DOC}))["tasks"][0]
    root = task["tree"][0]
    assert root["name"] == "union-con-main" and root["status"] == "espera"
    ubicacion = root["children"][1]
    assert ubicacion["status"] == "espera"
    assert ubicacion["children"][0] == {
        "name": "tax-position", "title": "Residencia dentro de tax-position.",
        "text": ["Residencia dentro de tax-position."], "status": "listo", "resolved": False,
        "resolution": None, "line": 12, "inconsistent": False, "derived": False, "children": []}
    assert task["tree"][1]["status"] == "resuelto" and task["tree"][1]["resolution"] == "Se reescribe el viernes."


def test_payload_skips_tasks_without_tags(tmp_path):
    app = make_app(tmp_path, {"01_a.md": "# Solo texto\n", "52_caso.md": DOC})
    assert [t["file"] for t in D.build_payload(app)["tasks"]] == ["52_caso.md"]


def test_payload_reports_a_broken_task_instead_of_failing(tmp_path):
    app = make_app(tmp_path, {"52_caso.md": DOC, "53_roto.md": "<a>\nSin cerrar.\n"})
    tasks = {t["file"]: t for t in D.build_payload(app)["tasks"]}
    assert tasks["53_roto.md"]["errors"] == ["linea 1: <a> sin cerrar"]
    assert tasks["52_caso.md"]["errors"] == []


def test_payload_reports_a_task_that_is_not_valid_utf8(tmp_path):
    app = make_app(tmp_path, {"52_caso.md": DOC, "53_mala.md": b"<a>\n\xff\xfe\n</a>\n"})
    tasks = {t["file"]: t for t in D.build_payload(app)["tasks"]}
    assert tasks["53_mala.md"]["errors"] and "utf-8" in tasks["53_mala.md"]["errors"][0].lower()


def test_payload_without_a_tasks_folder_is_empty(tmp_path):
    assert D.build_payload(tmp_path) == {"tasks": [], "totals": {"tasks": 0, "open": 0}}


def test_payload_marks_an_inconsistent_resolved_parent(tmp_path):
    text = "<a>\nQ.\n<b>\nHija.\n</b>\n<resuelto>\nListo.\n</resuelto>\n</a>\n"
    root = D.build_payload(make_app(tmp_path, {"52_c.md": text}))["tasks"][0]["tree"][0]
    assert root["status"] == "resuelto" and root["inconsistent"] is True


def test_payload_title_falls_back_to_the_file_name(tmp_path):
    app = make_app(tmp_path, {"52_caso.md": "<a>\nQ.\n</a>\n"})
    assert D.build_payload(app)["tasks"][0]["title"] == "52_caso"


# ================================================================ CLI (camino real)
def test_cli_estado_lists_progress_and_the_next_topic(tmp_path):
    path = write(tmp_path, DOC)
    code, out = run_cli("estado", path)
    assert code == 0
    assert re.search(r"52_caso\.md: 1 de 5 decididos; siguiente: orden", out)


def test_cli_estado_without_a_file_reads_the_tasks_folder(tmp_path):
    write(tmp_path, DOC)
    write(tmp_path, "# Sin etiquetas\n", "01_otra.md")
    code, out = run_cli("estado", tasks_dir=tmp_path)
    assert code == 0 and "52_caso.md" in out and "01_otra.md" not in out


def test_cli_siguiente_prints_the_path_and_the_question(tmp_path):
    path = write(tmp_path, DOC)
    code, out = run_cli("siguiente", path)
    assert code == 0
    assert "union-con-main > orden" in out and "Unir primero o arreglar primero." in out


def test_payload_counts_a_derived_parent_as_decided_and_carries_the_summary(tmp_path):
    task = D.build_payload(make_app(tmp_path, {"52_c.md": ALL_CHILDREN_DONE}))["tasks"][0]
    assert (task["total"], task["resolved"], task["open"]) == (3, 3, 0) and task["next"] is None
    root = task["tree"][0]
    assert root["status"] == "resuelto" and root["derived"] is True and root["resolved"] is True
    assert root["resolution"] == "b: Se hace asi.\nc: Se hace asa."
    assert root["inconsistent"] is False


def test_payload_marks_the_explicit_resolution_as_not_derived(tmp_path):
    task = D.build_payload(make_app(tmp_path, {"52_caso.md": DOC}))["tasks"][0]
    assert task["tree"][1]["derived"] is False and task["tree"][1]["status"] == "resuelto"


def test_cli_estado_counts_a_parent_settled_by_its_children(tmp_path):
    code, out = run_cli("estado", write(tmp_path, ALL_CHILDREN_DONE))
    assert code == 0 and "3 de 3 decididos; siguiente: nada" in out


def test_cli_siguiente_with_nothing_open_says_so(tmp_path):
    path = write(tmp_path, "<a>\nQ.\n<resuelto>\nSi.\n</resuelto>\n</a>\n")
    code, out = run_cli("siguiente", path)
    assert code == 0 and "Nada abierto" in out


def test_cli_resolver_edits_the_file_and_the_next_topic_moves_on(tmp_path):
    path = write(tmp_path, DOC)
    code, out = run_cli("resolver", path, "orden", "Se une primero.")
    assert code == 0 and "orden" in out
    code, out = run_cli("siguiente", path)
    assert "tax-position" in out


def test_cli_resolver_failure_exits_one_and_leaves_the_file_alone(tmp_path):
    path = write(tmp_path, DOC)
    code, out = run_cli("resolver", path, "ubicacion", "Algo.")
    assert code == 1 and "tax-position" in out
    assert path.read_text(encoding="utf-8") == DOC


def test_cli_resolver_force_closes_a_parent_with_open_children(tmp_path):
    path = write(tmp_path, DOC)
    code, _ = run_cli("resolver", path, "ubicacion", "Todo igual.", "--forzar")
    assert code == 0 and "Todo igual." in path.read_text(encoding="utf-8")


def test_cli_reabrir_gives_back_the_original_file(tmp_path):
    path = write(tmp_path, DOC)
    run_cli("resolver", path, "orden", "Se une primero.")
    code, _ = run_cli("reabrir", path, "orden")
    assert code == 0 and path.read_text(encoding="utf-8") == DOC


def test_cli_resolver_keeps_bom_and_crlf_on_disk(tmp_path):
    path = write(tmp_path, DOC, bom=True, crlf=True)
    run_cli("resolver", path, "orden", "Se une primero.")
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")


def test_a_bom_file_that_starts_with_a_tag_is_read(tmp_path):
    path = write(tmp_path, "<a>\nPregunta.\n</a>\n", bom=True)
    code, out = run_cli("estado", path)
    assert code == 0 and "0 de 1 decididos; siguiente: a" in out
    (tmp_path / "app").mkdir()
    app = make_app(tmp_path / "app", {"52_c.md": b"\xef\xbb\xbf<a>\nPregunta.\n</a>\n"})
    task = D.build_payload(app)["tasks"][0]
    assert task["total"] == 1 and task["errors"] == []


def test_cli_resolver_does_not_double_the_bom(tmp_path):
    path = write(tmp_path, DOC, bom=True)
    run_cli("resolver", path, "orden", "Se une primero.")
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and not raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf")


@pytest.mark.parametrize("arg", ["1", "01"])
def test_cli_task_number_ignores_leading_zeros(tmp_path, arg):
    write(tmp_path, DOC, "01_corta.md")
    code, out = run_cli("siguiente", arg, tasks_dir=tmp_path)
    assert code == 0 and "orden" in out


def test_cli_accepts_the_task_number(tmp_path):
    write(tmp_path, DOC)
    code, out = run_cli("siguiente", "52", tasks_dir=tmp_path)
    assert code == 0 and "orden" in out


def test_cli_an_unknown_task_number_is_an_error(tmp_path):
    code, out = run_cli("siguiente", "99", tasks_dir=tmp_path)
    assert code == 1 and "99" in out


def test_cli_check_is_clean_on_a_good_file(tmp_path):
    code, out = run_cli("check", write(tmp_path, DOC))
    assert code == 0 and "OK" in out


def test_cli_check_fails_on_structural_errors_and_names_the_line(tmp_path):
    code, out = run_cli("check", write(tmp_path, "<a>\nSin cerrar.\n"))
    assert code == 1 and "linea 1: <a> sin cerrar" in out


def test_cli_check_prints_warnings_without_failing(tmp_path):
    text = "<a>\nQ.\n<b>\nHija.\n</b>\n<resuelto>\nListo.\n</resuelto>\n</a>\n"
    code, out = run_cli("check", write(tmp_path, text))
    assert code == 0 and "AVISO" in out and "'b' sigue abierto" in out


def test_cli_check_over_a_folder_checks_every_task(tmp_path):
    write(tmp_path, DOC)
    write(tmp_path, "<a>\nSin cerrar.\n", "53_roto.md")
    code, out = run_cli("check", tmp_path)
    assert code == 1 and "53_roto.md" in out and "52_caso.md: OK" in out


def test_cli_without_arguments_exits_two_with_usage():
    code, out = run_cli()
    assert code == 2 and "usage" in out.lower()
