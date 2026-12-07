import requests

import fetch_ticket_text
from fetch_ticket_text import build_reader_text, find_pat

LONG_DESCRIPTION = "Intent: " + ("palabra " * 80) + "MARCADOR_FINAL"


def make_item(**overrides: object) -> dict:
    fields = {
        "System.Title": "Titulo de prueba",
        "System.WorkItemType": "Feature",
        "System.Tags": "Uno; Dos",
        "System.State": "In Progress",
        "System.AssignedTo": {"displayName": "Persona Inventada"},
        "System.Description": "<div>Intent: hacer algo.<br>Success: <b>algo medible</b> &amp; claro.</div>",
        "Microsoft.VSTS.Common.AcceptanceCriteria": "",
    }
    fields.update(overrides)
    return {"id": 1, "fields": fields, "relations": []}


def test_keeps_the_full_description_without_truncating():
    item = make_item(**{"System.Description": LONG_DESCRIPTION})
    assert "MARCADOR_FINAL" in build_reader_text(item)


def test_converts_html_to_plain_text():
    text = build_reader_text(make_item())
    assert "Success: algo medible & claro." in text
    assert "<b>" not in text
    assert "&amp;" not in text


def test_includes_title_and_tags():
    text = build_reader_text(make_item())
    assert "TITULO: Titulo de prueba" in text
    assert "Uno; Dos" in text


def test_type_is_its_own_field_and_never_glued_to_the_title():
    text = build_reader_text(make_item())
    assert "TIPO: Feature" in text
    assert "TITULO: Titulo de prueba" in text
    assert "[Feature]" not in text


def test_a_missing_type_does_not_print_an_empty_field():
    item = make_item()
    del item["fields"]["System.WorkItemType"]
    assert "TIPO:" not in build_reader_text(item)


def test_leaves_out_state_assignee_comments_and_history():
    text = build_reader_text(make_item())
    assert "In Progress" not in text
    assert "Persona Inventada" not in text
    assert "Comentarios" not in text
    assert "Historial" not in text


def test_leaves_out_acceptance_criteria_when_empty():
    assert "CRITERIOS DE ACEPTACION" not in build_reader_text(make_item())


def test_includes_acceptance_criteria_when_present():
    item = make_item(**{"Microsoft.VSTS.Common.AcceptanceCriteria": "<p>Debe pasar la prueba X.</p>"})
    text = build_reader_text(item)
    assert "CRITERIOS DE ACEPTACION" in text
    assert "Debe pasar la prueba X." in text


def test_marks_an_empty_description_instead_of_hiding_it():
    item = make_item(**{"System.Description": None})
    assert "(vacia)" in build_reader_text(item)


def test_html_with_only_spaces_counts_as_empty():
    item = make_item(**{"Microsoft.VSTS.Common.AcceptanceCriteria": "<p>&nbsp;</p>", "System.Description": "<div> </div>"})
    text = build_reader_text(item)
    assert "CRITERIOS DE ACEPTACION" not in text
    assert "(vacia)" in text


def test_never_prints_the_word_vacio_from_the_ado_helper():
    assert "(vacio)" not in build_reader_text(make_item(**{"System.Description": None}))


def test_parent_is_included_only_when_requested():
    parent = {"fields": {"System.Title": "Epica inventada", "System.Description": "<p>Entrega de la epica.</p>"}}
    without = build_reader_text(make_item(), parent=parent, include_parent=False)
    with_parent = build_reader_text(make_item(), parent=parent, include_parent=True)
    assert "Epica inventada" not in without
    assert "Epica inventada" in with_parent
    assert "Entrega de la epica." in with_parent


def test_asking_for_the_parent_without_one_does_not_break():
    assert "EPICA PADRE" not in build_reader_text(make_item(), parent=None, include_parent=True)


def test_pat_from_the_environment_wins_over_the_file():
    assert find_pat({"ADO_PAT": "desde-entorno"}, "ADO_PAT=desde-archivo") == "desde-entorno"


def test_pat_falls_back_to_ado_key_in_the_environment():
    assert find_pat({"ADO_KEY": "clave-entorno"}, None) == "clave-entorno"


def test_pat_is_read_from_the_env_file_stripping_quotes_and_export():
    text = "OTRA=1\nexport ADO_KEY=\"clave-archivo\"\n"
    assert find_pat({}, text) == "clave-archivo"


def test_pat_is_none_when_nothing_provides_it():
    assert find_pat({}, "OTRA=1") is None
    assert find_pat({}, None) is None


def test_main_without_a_token_returns_2_and_says_what_is_missing(monkeypatch, capsys):
    monkeypatch.delenv("ADO_PAT", raising=False)
    monkeypatch.delenv("ADO_KEY", raising=False)
    monkeypatch.setattr(fetch_ticket_text, "read_env_file", lambda: None)
    assert fetch_ticket_text.main(["123"]) == 2
    assert "ADO_PAT" in capsys.readouterr().err


def test_main_with_a_missing_ticket_returns_1_with_a_clean_message(monkeypatch, capsys):
    def not_found(card_id: str) -> dict:
        raise requests.exceptions.HTTPError("404 Client Error: Not Found")

    monkeypatch.setenv("ADO_PAT", "x")
    monkeypatch.setattr(fetch_ticket_text, "fetch_card", not_found)
    assert fetch_ticket_text.main(["99999999"]) == 1
    err = capsys.readouterr().err
    assert "99999999" in err
    assert "404" in err
    assert "Traceback" not in err


def test_main_prints_the_ticket_text(monkeypatch, capsys):
    monkeypatch.setenv("ADO_PAT", "x")
    monkeypatch.setattr(fetch_ticket_text, "fetch_card", lambda card_id: make_item())
    assert fetch_ticket_text.main(["123"]) == 0
    assert "TITULO: Titulo de prueba" in capsys.readouterr().out
