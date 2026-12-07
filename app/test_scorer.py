"""Pruebas del scorer: compara las notas y tasks (app/notes, app/tasks) contra
el know-how ideal (app/knowhow/*.json). Todo con carpetas temporales y
know-how sintetico: ninguna prueba depende de las notas reales.

La unica excepcion son las dos pruebas del final (`real_knowhow`): validan el
know-how local de verdad y se saltan solas si esa carpeta no existe (clon
nuevo, o el know-how es solo local)."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scorer  # noqa: E402

APP = Path(__file__).resolve().parent


# ---------------------------------------------------------------- helpers
def write(path, text, encoding="utf-8"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding=encoding)


def fact(fid, match, weight=1, **kw):
    d = {"id": fid, "text": "hecho " + fid, "weight": weight, "match": match}
    d.update(kw)
    return d


def concept(cid, facts, domain="d", weight=2, **kw):
    d = {"id": cid, "domain": domain, "title": "Concepto " + cid, "summary": "resumen",
         "bloom": "comprender", "weight": weight, "facts": facts}
    d.update(kw)
    return d


def kh_of(*concepts, domains=None, reading_list=None, meta=None, work_notes=None):
    return {"available": True, "errors": [], "files": ["x.json"], "meta": meta or {},
            "domains": domains or [{"id": "d", "title": "Dominio D"}],
            "concepts": list(concepts), "reading_list": reading_list or [],
            "work_notes": work_notes or []}


def corpus_of(files):
    chunks = []
    for rel, text in files.items():
        chunks += scorer.chunk_markdown(text, rel)
    return scorer.Corpus(chunks=chunks, files=list(files))


PIPELINE_MD = (
    "# Pipeline\n\n"
    "## Etapa 1\n\n"
    "El orquestador despacha un esclavo por archivo, hasta 20 en paralelo.\n\n"
    "## Etapa 2\n\n"
    "La wiki cita cada hecho a su fuente.\n"
)


# ---------------------------------------------------------------- normalizacion
def test_normalize_strips_accents_and_unifies_punctuation():
    assert scorer.normalize("Revisión – “ok” Año") == 'Revision - "ok" Ano'


def test_strip_markdown_removes_emphasis_code_links_and_html():
    src = "**Hola** `code` [link](http://x.y/z) <br> <b>fin</b>"
    assert scorer.strip_markdown(src) == "Hola code link fin"


# ---------------------------------------------------------------- troceo en chunks
def test_chunk_paragraphs_join_wrapped_lines_and_keep_heading_path():
    ch = scorer.chunk_markdown("# Titulo\n\n## Etapa 1\n\nPrimer parrafo\ncontinua aqui.\n\nSegundo parrafo.\n",
                               "notes/a.md")
    assert [(c.line, c.heading, c.kind, c.text) for c in ch] == [
        (5, "Titulo > Etapa 1", "para", "Primer parrafo continua aqui."),
        (8, "Titulo > Etapa 1", "para", "Segundo parrafo."),
    ]
    assert ch[0].file == "notes/a.md"


def test_heading_path_pops_to_the_right_level():
    ch = scorer.chunk_markdown("# A\n## B\ntexto b\n### C\ntexto c\n## D\ntexto d\n", "notes/a.md")
    assert [c.heading for c in ch] == ["A > B", "A > B > C", "A > D"]


def test_chunk_list_items_one_chunk_each_with_continuation_lines():
    ch = scorer.chunk_markdown("- uno\n  sigue\n- dos\n\n1. tres\n2) cuatro\n", "notes/a.md")
    assert [(c.line, c.kind, c.text) for c in ch] == [
        (1, "item", "uno sigue"), (3, "item", "dos"), (5, "item", "tres"), (6, "item", "cuatro")]


def test_chunk_table_rows_skip_the_separator():
    ch = scorer.chunk_markdown("| A | B |\n|---|:--:|\n| x | y |\n| z | w |\n", "notes/a.md")
    assert [(c.line, c.kind, c.text) for c in ch] == [
        (1, "row", "A | B"), (3, "row", "x | y"), (4, "row", "z | w")]


def test_chunk_code_fence_is_one_chunk_and_headings_inside_are_not_headings():
    ch = scorer.chunk_markdown("# T\n\n```mermaid\nflowchart LR\n# no soy titulo\n A-->B\n```\n\ntexto\n",
                               "notes/a.md")
    assert [(c.line, c.kind, c.text) for c in ch] == [
        (3, "code", "flowchart LR # no soy titulo A-->B"), (9, "para", "texto")]
    assert ch[1].heading == "T"


def test_chunk_unclosed_code_fence_does_not_swallow_the_crash():
    ch = scorer.chunk_markdown("```\nabc\ndef", "notes/a.md")
    assert [(c.kind, c.text) for c in ch] == [("code", "abc def")]


def test_chunk_blockquote_is_a_paragraph_without_markers():
    ch = scorer.chunk_markdown("> uno\n> dos\n", "notes/a.md")
    assert [(c.kind, c.text) for c in ch] == [("para", "uno dos")]


def test_chunk_skips_front_matter():
    ch = scorer.chunk_markdown("---\ntitle: x\n---\n\ncuerpo\n", "notes/a.md")
    assert [(c.line, c.text) for c in ch] == [(5, "cuerpo")]


def test_chunk_handles_bom_and_crlf():
    ch = scorer.chunk_markdown("﻿# T\r\n\r\ntexto\r\nmas\r\n", "notes/a.md")
    assert [(c.heading, c.text) for c in ch] == [("T", "texto mas")]


def test_chunk_empty_and_headings_only_give_no_chunks():
    assert scorer.chunk_markdown("", "notes/a.md") == []
    assert scorer.chunk_markdown("# solo\n## titulos\n", "notes/a.md") == []


def test_chunk_norm_includes_heading_and_is_accent_and_markup_free():
    c = scorer.chunk_markdown("# Revisión\n\nEl **preparador** abre.\n", "notes/a.md")[0]
    assert "Revision" in c.norm and "preparador" in c.norm and "**" not in c.norm
    assert c.text == "El **preparador** abre."


# ---------------------------------------------------------------- corpus
def test_build_corpus_reads_only_md_directly_inside_notes_and_tasks(tmp_path):
    write(tmp_path / "notes" / "1.0_A.md", "# A\n\ntexto a\n")
    write(tmp_path / "notes" / "x.html", "<p>no</p>")
    write(tmp_path / "tasks" / "01_T.md", "texto t\n")
    write(tmp_path / "tasks" / "assets" / "deep.md", "no debe leerse\n")
    write(tmp_path / "pres" / "deck.md", "no debe leerse\n")
    write(tmp_path / "knowhow" / "k.md", "no debe leerse\n")
    c = scorer.build_corpus(tmp_path)
    assert c.files == ["notes/1.0_A.md", "tasks/01_T.md"]
    assert {ch.file for ch in c.chunks} == {"notes/1.0_A.md", "tasks/01_T.md"}


def test_build_corpus_exclude_globs_are_case_insensitive(tmp_path):
    write(tmp_path / "notes" / "a.md", "texto\n")
    write(tmp_path / "tasks" / "52_REF.md", "texto\n")
    c = scorer.build_corpus(tmp_path, exclude=("TASKS/52_*.md",))
    assert c.files == ["notes/a.md"]


def test_build_corpus_without_folders_is_empty(tmp_path):
    c = scorer.build_corpus(tmp_path)
    assert c.files == [] and c.chunks == []


def test_build_corpus_tolerates_bom_and_invalid_bytes(tmp_path):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "bom.md").write_bytes(b"\xef\xbb\xbf# Con BOM\n\ntexto bom\n")
    (tmp_path / "notes" / "raro.md").write_bytes(b"texto \xe9 raro\n")
    c = scorer.build_corpus(tmp_path)
    assert c.files == ["notes/bom.md", "notes/raro.md"]
    by_file = {ch.file: ch for ch in c.chunks}
    assert by_file["notes/bom.md"].heading == "Con BOM"
    assert "raro" in by_file["notes/raro.md"].text


# ---------------------------------------------------------------- carga del know-how
def test_load_knowhow_missing_dir_is_not_available_and_not_an_error(tmp_path):
    kh = scorer.load_knowhow(tmp_path / "knowhow")
    assert kh["available"] is False and kh["errors"] == [] and kh["concepts"] == []


def test_load_knowhow_folder_with_only_a_readme_is_not_available(tmp_path):
    write(tmp_path / "knowhow" / "README.md", "# nada\n")
    kh = scorer.load_knowhow(tmp_path / "knowhow")
    assert kh["available"] is False and kh["errors"] == []


def test_load_knowhow_merges_all_json_files_in_name_order(tmp_path):
    d = tmp_path / "knowhow"
    write(d / "00_meta.json", json.dumps({
        "meta": {"title": "Pack", "corpus_exclude": ["tasks/52_*"],
                 "sources": [{"id": "s1", "title": "S1", "kind": "pdf"}]},
        "domains": [{"id": "d", "title": "D"}]}))
    write(d / "20_b.json", json.dumps({
        "concepts": [concept("b.one", [fact("b.one.f1", ["y"])])],
        "reading_list": [{"id": "r1", "title": "Leer", "path": "README.md", "covers": ["a.one"]}],
        "work_notes": [{"id": "w2", "text": "segunda nota"}]}))
    write(d / "10_a.json", json.dumps({"concepts": [concept("a.one", [fact("a.one.f1", ["x"])])],
                                       "work_notes": [{"id": "w1", "text": "primera nota"}]}))
    kh = scorer.load_knowhow(d)
    assert kh["errors"] == [] and kh["available"] is True
    assert [c["id"] for c in kh["concepts"]] == ["a.one", "b.one"]
    assert kh["files"] == ["00_meta.json", "10_a.json", "20_b.json"]
    assert kh["meta"]["title"] == "Pack" and kh["meta"]["corpus_exclude"] == ["tasks/52_*"]
    assert [r["id"] for r in kh["reading_list"]] == ["r1"]
    assert [w["id"] for w in kh.get("work_notes", [])] == ["w1", "w2"]


def test_load_knowhow_reports_invalid_json_by_file_and_is_not_available(tmp_path):
    d = tmp_path / "knowhow"
    write(d / "00.json", json.dumps({"domains": [{"id": "d", "title": "D"}],
                                     "concepts": [concept("a.one", [fact("a.one.f1", ["x"])])]}))
    write(d / "bad.json", "{no es json")
    kh = scorer.load_knowhow(d)
    assert kh["available"] is False and kh["concepts"] == []
    assert any("bad.json" in e for e in kh["errors"])


def test_load_knowhow_accepts_utf8_bom_and_rejects_non_object_root(tmp_path):
    d = tmp_path / "knowhow"
    write(d / "00.json", json.dumps({"domains": [{"id": "d", "title": "D"}],
                                     "concepts": [concept("a.one", [fact("a.one.f1", ["x"])])]}),
          encoding="utf-8-sig")
    assert scorer.load_knowhow(d)["errors"] == []
    write(d / "list.json", "[1, 2]")
    errs = scorer.load_knowhow(d)["errors"]
    assert any("list.json" in e and "objeto" in e for e in errs)


# ---------------------------------------------------------------- validacion
def errors_for(kh):
    return scorer.validate_knowhow(kh)


def test_validate_accepts_a_minimal_valid_knowhow():
    assert errors_for(kh_of(concept("c.one", [fact("c.one.f1", ["x"])]))) == []


def test_validate_flags_duplicate_concept_and_fact_ids():
    kh = kh_of(concept("c.one", [fact("f", ["x"])]), concept("c.one", [fact("g", ["y"])]),
               concept("c.two", [fact("f", ["z"])]))
    errs = errors_for(kh)
    assert any("concepto duplicado" in e and "c.one" in e for e in errs)
    assert any("hecho duplicado" in e and "f" in e for e in errs)


def test_validate_flags_unknown_domain_and_bad_enums():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"])], domain="zzz", bloom="volar", weight=9))
    errs = " | ".join(errors_for(kh))
    assert "c.one" in errs and "dominio desconocido" in errs
    assert "bloom invalido" in errs and "weight invalido" in errs


def test_validate_flags_invalid_regex_with_the_fact_id():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["ok", "(sin cerrar"])]))
    errs = errors_for(kh)
    assert any("c.one.f1" in e and "regex invalida" in e for e in errs)


def test_validate_flags_fact_without_match_and_concept_without_facts():
    kh = kh_of(concept("c.one", [fact("c.one.f1", [])]), concept("c.two", []))
    errs = " | ".join(errors_for(kh))
    assert "c.one.f1" in errs and "sin match" in errs
    assert "c.two" in errs and "sin hechos" in errs


def test_validate_flags_stale_spec_without_match():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], stale=[{"note": "n"}])]))
    assert any("c.one.f1" in e and "stale" in e for e in errors_for(kh))


def test_validate_flags_unknown_self_and_cyclic_requires():
    kh = kh_of(concept("a", [fact("a.f", ["x"])], requires=["nada"]),
               concept("b", [fact("b.f", ["x"])], requires=["b"]),
               concept("c", [fact("c.f", ["x"])], requires=["d"]),
               concept("d", [fact("d.f", ["x"])], requires=["c"]))
    errs = " | ".join(errors_for(kh))
    assert "a: requires desconocido" in errs
    assert "b: requires a si mismo" in errs
    assert "ciclo en requires" in errs


@pytest.mark.parametrize("status", ["same", "nuance", "differs", "missing", "external", "unchecked"])
def test_validate_accepts_every_repo_today_status_and_taught_in(status):
    rt = {"status": status}
    if status in ("nuance", "differs", "missing"):
        rt["text"] = "el repo hace otra cosa"
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], taught_in="PDF Pipeline p3", repo_today=rt)]))
    assert errors_for(kh) == []


def test_validate_flags_an_unknown_repo_today_status_and_a_non_object():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], repo_today={"status": "confirmed"}),
                                 fact("c.one.f2", ["y"], repo_today="coincide")]))
    errs = errors_for(kh)
    assert any("c.one.f1" in e and "repo_today.status invalido" in e for e in errs)
    assert any("c.one.f2" in e and "repo_today" in e for e in errs)


@pytest.mark.parametrize("status", ["nuance", "differs", "missing"])
def test_validate_requires_the_repo_text_when_the_repo_differs(status):
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], repo_today={"status": status})]))
    assert any("c.one.f1" in e and "repo_today.text" in e for e in errors_for(kh))


@pytest.mark.parametrize("legacy", [{"verification": {"status": "confirmed"}}, {"pdf_claim": "dice 20"},
                                    {"repo_says": "dice 12"}])
def test_validate_rejects_the_retired_fields_and_points_to_repo_today(legacy):
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], **legacy)]))
    key = next(iter(legacy))
    assert any("c.one.f1" in e and key in e and "repo_today" in e for e in errors_for(kh))


def test_validate_flags_a_taught_in_that_is_not_text():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"], taught_in=5), fact("c.one.f2", ["y"], taught_in="  ")]))
    errs = errors_for(kh)
    assert any("c.one.f1" in e and "taught_in" in e for e in errs)
    assert any("c.one.f2" in e and "taught_in" in e for e in errs)


def test_validate_accepts_work_notes_with_or_without_a_concept():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"])]),
               work_notes=[{"id": "w1", "text": "Solo en el repo"},
                           {"id": "w2", "concept": "c.one", "title": "T", "text": "Otro", "evidence": "a.py:1"}])
    assert errors_for(kh) == []


def test_validate_flags_bad_work_notes():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"])]),
               work_notes=[{"id": "w1", "text": "a"}, {"id": "w1", "text": "b"}, {"id": "w2", "text": " "},
                           {"id": "w3", "text": "c", "concept": "nope"}, {"text": "sin id"}, "texto suelto"])
    errs = " | ".join(errors_for(kh))
    assert "nota para trabajar duplicada: w1" in errs
    assert "w2: nota para trabajar sin text" in errs
    assert "w3: concept desconocido 'nope'" in errs
    assert errs.count("nota para trabajar invalida") == 2


def test_validate_flags_reading_list_covering_unknown_concepts():
    kh = kh_of(concept("c.one", [fact("c.one.f1", ["x"])]),
               reading_list=[{"id": "r1", "title": "t", "covers": ["nope"]}])
    assert any("r1" in e and "covers desconocido" in e for e in errors_for(kh))


# ---------------------------------------------------------------- puntaje
def score(concepts, files, **kw):
    return scorer.score_knowhow(kh_of(*concepts, **kw), corpus_of(files))


def test_fact_needs_every_pattern_in_the_same_chunk_and_heading_counts_as_context():
    c = concept("c1", [fact("f1", ["esclavo", "20"]),
                       fact("f2", ["esclavo", "wiki"]),           # en parrafos distintos
                       fact("f3", ["etapa 1", "20"]),             # "Etapa 1" viene del encabezado
                       fact("f4", ["cita", "fuente"], weight=2)])
    r = score([c], {"notes/a.md": PIPELINE_MD})["concepts"]["c1"]
    covered = {f["id"]: f["covered"] for f in r["facts"]}
    assert covered == {"f1": True, "f2": False, "f3": True, "f4": True}
    assert r["score"] == 80 and r["status"] == "cubierto"


def test_matching_ignores_case_and_accents_in_both_text_and_pattern():
    c = concept("c1", [fact("f1", ["revisión", "PREPARADOR"])])
    r = score([c], {"notes/a.md": "La Revision del preparador es manual.\n"})["concepts"]["c1"]
    assert r["facts"][0]["covered"] is True


def test_evidence_points_to_file_line_and_is_capped_at_three():
    md = "".join("El esclavo numero %d.\n\n" % i for i in range(6))
    c = concept("c1", [fact("f1", ["esclavo"])])
    ev = score([c], {"notes/a.md": md})["concepts"]["c1"]["facts"][0]["evidence"]
    assert len(ev) == 3
    assert ev[0]["file"] == "notes/a.md" and ev[0]["line"] == 1
    assert ev[1]["line"] == 3 and "esclavo numero 1" in ev[1]["snippet"]
    assert set(ev[0]) == {"file", "line", "heading", "snippet"}


def test_snippets_are_truncated():
    md = "esclavo " + "palabra " * 100 + "\n"
    ev = score([concept("c1", [fact("f1", ["esclavo"])])], {"notes/a.md": md})["concepts"]["c1"]["facts"][0]["evidence"]
    assert len(ev[0]["snippet"]) <= scorer.SNIPPET_CHARS + 3


@pytest.mark.parametrize("covered_ids, expected_score, expected_status", [
    ([], 0, "ausente"),
    (["f1"], 33, "parcial"),
    (["f1", "f2"], 67, "parcial"),
    (["f1", "f2", "f3"], 100, "cubierto"),
])
def test_status_thresholds_by_covered_weight(covered_ids, expected_score, expected_status):
    c = concept("c1", [fact("f1", ["alfa"]), fact("f2", ["beta"]), fact("f3", ["gamma"])])
    text = "\n\n".join({"f1": "alfa", "f2": "beta", "f3": "gamma"}[i] for i in covered_ids) or "nada que ver"
    r = score([c], {"notes/a.md": text + "\n"})["concepts"]["c1"]
    assert (r["score"], r["status"]) == (expected_score, expected_status)


def test_exactly_75_percent_is_cubierto_and_25_is_parcial():
    c = concept("c1", [fact("heavy", ["alfa"], weight=3), fact("light", ["beta"], weight=1)])
    heavy = score([c], {"notes/a.md": "alfa\n"})["concepts"]["c1"]
    light = score([c], {"notes/a.md": "beta\n"})["concepts"]["c1"]
    assert (heavy["score"], heavy["status"]) == (75, "cubierto")
    assert (light["score"], light["status"]) == (25, "parcial")


def test_mentioned_but_no_fact_covered_uses_anchors():
    c = concept("c1", [fact("f1", ["alfa", "beta"])], anchors=["wiki"])
    hit = score([c], {"notes/a.md": "Hablo de la wiki sin detalle.\n"})["concepts"]["c1"]
    miss = score([c], {"notes/a.md": "Nada relacionado.\n"})["concepts"]["c1"]
    assert (hit["status"], hit["mentions"]) == ("mencionado", 1)
    assert (miss["status"], miss["mentions"]) == ("ausente", 0)


def test_mentions_are_counted_up_to_a_cap():
    many = "\n\n".join("Hablo de la wiki, parrafo %d." % i for i in range(scorer.MAX_MENTIONS + 15)) + "\n"
    c = concept("c1", [fact("f1", ["wiki", "beta"])], anchors=["wiki"])
    r = score([c], {"notes/a.md": many})["concepts"]["c1"]
    assert (r["status"], r["mentions"]) == ("mencionado", scorer.MAX_MENTIONS)


def test_without_anchors_a_mention_is_the_first_pattern_of_any_fact():
    c = concept("c1", [fact("f1", ["wiki", "beta"])])
    r = score([c], {"notes/a.md": "Solo la wiki.\n"})["concepts"]["c1"]
    assert r["status"] == "mencionado"


def test_stale_pattern_flags_a_conflicting_note_unless_it_is_negated():
    stale = [{"match": ["merge", "main", "publica"], "unless": ["no publica", "nada"],
              "note": "Mergear a main no publica nada"}]
    c = concept("c1", [fact("f1", ["merge", "main", "nada|no publica"], stale=stale)])
    bad = score([c], {"notes/a.md": "Al hacer merge a main se publica el paquete.\n"})["concepts"]["c1"]
    ok = score([c], {"notes/a.md": "Un merge a main no publica nada.\n"})["concepts"]["c1"]
    assert bad["conflict_hits"] == 1 and bad["facts"][0]["conflicts"][0]["note"] == "Mergear a main no publica nada"
    assert bad["facts"][0]["conflicts"][0]["file"] == "notes/a.md"
    assert ok["conflict_hits"] == 0 and ok["facts"][0]["covered"] is True


def test_domain_and_overall_scores_are_weighted_by_concept_weight():
    big = concept("big", [fact("big.f", ["alfa"])], weight=3)
    small = concept("small", [fact("small.f", ["zzz"])], weight=1)
    other = concept("other", [fact("other.f", ["alfa"])], weight=2, domain="e")
    r = score([big, small, other], {"notes/a.md": "alfa\n"},
              domains=[{"id": "d", "title": "D"}, {"id": "e", "title": "E"}])
    doms = {d["id"]: d for d in r["domains"]}
    assert doms["d"]["score"] == 75 and doms["e"]["score"] == 100
    assert doms["d"]["counts"] == {"cubierto": 1, "parcial": 0, "mencionado": 0, "ausente": 1}
    assert r["overall"]["score"] == 83  # (3*100 + 1*0 + 2*100) / 6
    assert r["overall"]["counts"]["cubierto"] == 2 and r["overall"]["counts"]["ausente"] == 1


def test_empty_corpus_and_empty_knowhow_do_not_crash():
    c = concept("c1", [fact("f1", ["alfa"])])
    r = scorer.score_knowhow(kh_of(c), scorer.Corpus())
    assert r["concepts"]["c1"]["score"] == 0 and r["concepts"]["c1"]["status"] == "ausente"
    empty = scorer.score_knowhow(kh_of(), corpus_of({"notes/a.md": "alfa\n"}))
    assert empty["overall"]["score"] == 0 and empty["concepts"] == {}


def test_mermaid_blocks_count_as_evidence():
    md = "```mermaid\nflowchart LR\n  A[Wiki del caso] --> B[Libro armado]\n```\n"
    c = concept("c1", [fact("f1", ["wiki", "libro"])])
    r = score([c], {"notes/a.md": md})["concepts"]["c1"]
    assert r["facts"][0]["covered"] and r["facts"][0]["evidence"][0]["line"] == 1


# ---------------------------------------------------------------- respuesta libre
def test_score_text_treats_the_whole_answer_as_one_chunk():
    c = concept("c1", [fact("f1", ["esclavo", "20"]), fact("f2", ["wiki", "fuente"]), fact("f3", ["zzz"])])
    kh = kh_of(c)
    r = scorer.score_text(kh, "c1", "El orquestador manda un esclavo por archivo, 20 a la vez.\n\n"
                                     "La wiki cita la fuente.")
    assert r["concept_id"] == "c1"
    assert r["facts"] == [{"id": "f1", "covered": True}, {"id": "f2", "covered": True},
                          {"id": "f3", "covered": False}]
    assert r["score"] == 67 and r["status"] == "parcial"


def test_score_text_unknown_concept_and_empty_text():
    kh = kh_of(concept("c1", [fact("f1", ["x"])]))
    assert scorer.score_text(kh, "nope", "texto") is None
    assert scorer.score_text(kh, "c1", "")["score"] == 0


# ---------------------------------------------------------------- payload para el lector
def build_world(tmp_path, notes="# P\n\nEl esclavo hace 20.\n"):
    write(tmp_path / "notes" / "1.0_A.md", notes)
    write(tmp_path / "knowhow" / "00_pack.json", json.dumps({
        "meta": {"title": "Pack"},
        "domains": [{"id": "d", "title": "Dominio D"}],
        "concepts": [concept("c1", [fact("f1", ["esclavo", "20"], taught_in="PDF X p1",
                                         repo_today={"status": "same"}),
                                    fact("f2", ["nunca aparece"])],
                             questions=[{"bloom": "comprender", "q": "Por que?"}],
                             practice=[{"id": "c1.p1", "text": "Haz algo"}])],
        "work_notes": [{"id": "w1", "concept": "c1", "title": "Algo solo del repo", "text": "El repo hace otra cosa",
                        "evidence": "x.py:1", "interno": "no viaja"}],
        "reading_list": [{"id": "r1", "title": "Leer README", "path": "README.md", "covers": ["c1"]}]}))
    return tmp_path


def test_payload_without_knowhow_is_unavailable_but_valid(tmp_path):
    p = scorer.build_payload(tmp_path)
    assert p["available"] is False and p["errors"] == [] and p["concepts"] == []
    assert p.get("work_notes") == []
    assert "generated_at" in p


def test_payload_merges_static_fields_with_scores_and_hides_patterns(tmp_path):
    p = scorer.build_payload(build_world(tmp_path))
    assert p["available"] is True and p["errors"] == []
    c = p["concepts"][0]
    assert c["id"] == "c1" and c["title"] == "Concepto c1" and c["score"] == 50 and c["status"] == "parcial"
    assert c["questions"][0]["q"] == "Por que?" and c["practice"][0]["id"] == "c1.p1"
    f1, f2 = c["facts"]
    assert f1["covered"] is True and f1["evidence"][0]["file"] == "notes/1.0_A.md"
    assert f1.get("repo_today") == {"status": "same"} and f1.get("taught_in") == "PDF X p1"
    assert f2["covered"] is False and "repo_today" not in f2
    assert not {"verification", "pdf_claim", "repo_says"} & set(f1)
    assert "match" not in f1 and "stale" not in f1
    assert p.get("work_notes") == [{"id": "w1", "concept": "c1", "title": "Algo solo del repo",
                                    "text": "El repo hace otra cosa", "evidence": "x.py:1"}]
    assert p["domains"][0]["title"] == "Dominio D" and p["domains"][0]["score"] == 50
    assert p["overall"]["score"] == 50
    assert p["reading_list"][0]["id"] == "r1"
    assert p["corpus"] == {"files": 1, "chunks": 1}


def test_work_notes_never_change_the_scores(tmp_path):
    root = build_world(tmp_path)
    with_notes = scorer.build_payload(root)
    pack = root / "knowhow" / "00_pack.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data.pop("work_notes")
    pack.write_text(json.dumps(data), encoding="utf-8")
    without = scorer.build_payload(root)
    assert with_notes.get("work_notes") and without.get("work_notes") == []
    assert with_notes["overall"] == without["overall"] and with_notes["domains"] == without["domains"]
    assert [(c["id"], c["score"], c["status"]) for c in with_notes["concepts"]] == \
           [(c["id"], c["score"], c["status"]) for c in without["concepts"]]


def test_payload_honours_corpus_exclude_from_meta(tmp_path):
    root = build_world(tmp_path)
    write(root / "tasks" / "52_REF.md", "El esclavo hace 20 tambien.\n")
    pack = root / "knowhow" / "00_pack.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data["meta"]["corpus_exclude"] = ["tasks/52_*.md"]
    pack.write_text(json.dumps(data), encoding="utf-8")
    assert scorer.build_payload(root)["corpus"]["files"] == 1
    data["meta"]["corpus_exclude"] = []
    pack.write_text(json.dumps(data), encoding="utf-8")
    assert scorer.build_payload(root)["corpus"]["files"] == 2


def test_payload_with_validation_errors_is_unavailable_and_lists_them(tmp_path):
    write(tmp_path / "knowhow" / "00.json", json.dumps({
        "domains": [{"id": "d", "title": "D"}],
        "concepts": [concept("c1", [fact("f1", ["(roto"])])]}))
    p = scorer.build_payload(tmp_path)
    assert p["available"] is False and p["concepts"] == []
    assert p.get("work_notes") == []
    assert any("f1" in e and "regex invalida" in e for e in p["errors"])


# ---------------------------------------------------------------- CLI
def test_cli_validate_exit_codes(tmp_path, capsys):
    build_world(tmp_path)
    assert scorer.main(["--app-dir", str(tmp_path), "--validate"]) == 0
    out = capsys.readouterr().out
    assert "ok" in out.lower() and "1 notas para trabajar" in out
    write(tmp_path / "knowhow" / "bad.json", "{roto")
    assert scorer.main(["--app-dir", str(tmp_path), "--validate"]) == 1
    assert "bad.json" in capsys.readouterr().out


def test_cli_report_lists_domains_gaps_and_overall(tmp_path, capsys):
    build_world(tmp_path)
    assert scorer.main(["--app-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Dominio D" in out and "50%" in out and "c1" in out


def test_cli_report_names_the_pdfs_when_a_note_contradicts_them(tmp_path, capsys):
    write(tmp_path / "notes" / "1.0_A.md", "# P\n\nEl pipeline corre seis estaciones.\n")
    write(tmp_path / "knowhow" / "00_pack.json", json.dumps({
        "domains": [{"id": "d", "title": "Dominio D"}],
        "concepts": [concept("c1", [fact("f1", ["etapas"], taught_in="PDF X p1", stale=[
            {"match": ["seis estaciones"], "note": "El PDF dibuja cinco etapas."}])])]}))
    assert scorer.main(["--app-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Posibles contradicciones con lo que ensenan los PDF" in out
    assert "notes/1.0_A.md:3" in out and "El PDF dibuja cinco etapas." in out


def test_cli_json_output_is_the_payload(tmp_path, capsys):
    build_world(tmp_path)
    assert scorer.main(["--app-dir", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["available"] is True and data["concepts"][0]["id"] == "c1"


def test_cli_without_knowhow_says_so_and_exits_cleanly(tmp_path, capsys):
    assert scorer.main(["--app-dir", str(tmp_path)]) == 0
    assert "know-how" in capsys.readouterr().out.lower()


# ---------------------------------------------------------------- know-how real (se salta si no existe)
REAL = APP / "knowhow"
HAS_REAL = REAL.is_dir() and any(REAL.glob("*.json"))


@pytest.mark.skipif(not HAS_REAL, reason="no hay know-how local en app/knowhow")
def test_real_knowhow_is_valid_and_every_fact_can_be_scored():
    kh = scorer.load_knowhow(REAL)
    assert kh["errors"] == [], kh["errors"]
    assert kh["available"] and len(kh["concepts"]) > 0
    report = scorer.score_knowhow(kh, scorer.Corpus())
    assert set(report["concepts"]) == {c["id"] for c in kh["concepts"]}


@pytest.mark.skipif(not HAS_REAL, reason="no hay know-how local en app/knowhow")
def test_real_knowhow_says_where_each_fact_is_taught_and_work_notes_cite_the_repo():
    kh = scorer.load_knowhow(REAL)
    assert kh["errors"] == [], kh["errors"]
    untaught = [f["id"] for c in kh["concepts"] for f in c["facts"] if not str(f.get("taught_in", "")).strip()]
    assert untaught == [], "hechos sin taught_in: %s" % untaught[:5]
    notes = kh.get("work_notes", [])
    assert notes, "el pack real deberia traer notas para trabajar (lo que solo esta en el repo)"
    assert [w["id"] for w in notes if not str(w.get("evidence", "")).strip()] == []


@pytest.mark.skipif(not HAS_REAL, reason="no hay know-how local en app/knowhow")
def test_real_knowhow_has_no_real_client_names():
    text = " ".join(p.read_text(encoding="utf-8") for p in REAL.glob("*.json")).lower()
    banned = ["google", "canon", "mitsubishi", "nyk", "weatherford", "mizkan", "epic systems"]
    found = [w for w in banned if re.search(r"\b" + re.escape(w) + r"\b", text)]
    assert found == [], "nombres de clientes en el know-how: %s" % found


def facts_not_covered_by_their_own_text(kh):
    """Hechos cuyo propio texto, escrito como nota, no cumple sus patrones: el patron no los representa."""
    out = []
    for c in kh["concepts"]:
        for f in c["facts"]:
            res = scorer.score_text(kh, c["id"], f["text"])
            if not {x["id"]: x["covered"] for x in res["facts"]}.get(f["id"]):
                out.append(f["id"])
    return out


def test_self_cover_check_flags_a_pattern_that_does_not_represent_its_fact():
    good = fact("f1", ["esclavo", "20"], text="El esclavo hace 20.")
    bad = fact("f2", ["nunca aparece"], text="El orquestador reparte el trabajo.")
    assert facts_not_covered_by_their_own_text(kh_of(concept("c1", [good, bad]))) == ["f2"]


@pytest.mark.skipif(not HAS_REAL, reason="no hay know-how local en app/knowhow")
def test_real_knowhow_every_fact_is_covered_by_its_own_text():
    kh = scorer.load_knowhow(REAL)
    assert kh["errors"] == [], kh["errors"]
    assert facts_not_covered_by_their_own_text(kh) == []


# ---------------------------------------------------------------- precision: ventanas y encabezados
SENT = "Esta oracion de relleno ocupa bastante espacio para forzar la ventana nueva %d."


def sentences_of(text):
    return re.findall(r"Esta oracion[^.]*\.|El orquestador[^.]*\.|Cada uno[^.]*\.", text)


def long_paragraph(extra=None, n=12):
    sentences = [SENT % i for i in range(n)]
    for idx, text in (extra or {}).items():
        sentences[idx] = text
    return " ".join(sentences)


def test_short_chunks_are_never_split():
    ch = scorer.chunk_markdown("Una oracion. Otra oracion. Una tercera.\n", "notes/a.md")
    assert len(ch) == 1 and ch[0].text == "Una oracion. Otra oracion. Una tercera."


def test_long_paragraph_is_split_into_windows_of_whole_sentences():
    ch = scorer.chunk_markdown(long_paragraph() + "\n", "notes/a.md")
    assert len(ch) > 2
    assert all(len(c.text) <= scorer.MAX_WINDOW for c in ch)
    assert all(c.text.startswith("Esta oracion") and c.text.endswith(".") for c in ch)
    covered = {s for c in ch for s in sentences_of(c.text)}
    assert covered == {SENT % i for i in range(12)}


def test_two_far_apart_sentences_do_not_match_together_but_adjacent_ones_do():
    far = long_paragraph({0: "El orquestador manda esclavos.", 11: "Cada uno usa un limite de 20."})
    near = long_paragraph({5: "El orquestador manda esclavos.", 6: "Cada uno usa un limite de 20."})
    c = concept("c1", [fact("f1", ["orquestador", "esclavos", r"\b20\b"])])
    assert score([c], {"notes/a.md": far + "\n"})["concepts"]["c1"]["facts"][0]["covered"] is False
    assert score([c], {"notes/a.md": near + "\n"})["concepts"]["c1"]["facts"][0]["covered"] is True


def test_consecutive_windows_share_their_boundary_sentence():
    ch = scorer.chunk_markdown(long_paragraph() + "\n", "notes/a.md")
    assert len(ch) > 2
    for a, b in zip(ch, ch[1:]):
        assert sentences_of(a.text)[-1] == sentences_of(b.text)[0]


def test_windows_report_the_line_of_their_first_sentence():
    source = "\n".join(SENT % i for i in range(12)) + "\n"        # la oracion i esta en la linea i + 1
    ch = scorer.chunk_markdown(source, "notes/a.md")
    assert ch[0].line == 1 and ch[-1].line > 1
    for c in ch:
        assert sentences_of(c.text)[0] == SENT % (c.line - 1)


def test_long_code_block_is_split_per_line_and_short_one_stays_whole():
    body = "\n".join("  N%d[%s] --> M%d" % (i, "x" * 40, i) for i in range(12))
    ch = scorer.chunk_markdown("```mermaid\nflowchart LR\n" + body + "\n```\n", "notes/a.md")
    assert len(ch) > 5 and all(c.kind == "code" for c in ch)
    assert ch[1].line == 3 and ch[1].text.startswith("N0[")
    short = scorer.chunk_markdown("```mermaid\nflowchart LR\n  A --> B\n```\n", "notes/a.md")
    assert [(c.line, c.text) for c in short] == [(1, "flowchart LR A --> B")]


def test_evidence_does_not_repeat_the_sentence_shared_by_two_windows():
    para = long_paragraph({5: "El orquestador manda esclavos con un limite de 20."})
    ev = score([concept("c1", [fact("f1", ["orquestador", "esclavos"])])],
               {"notes/a.md": para + "\n"})["concepts"]["c1"]["facts"][0]["evidence"]
    assert len(ev) == 1


def test_a_heading_alone_cannot_cover_a_fact():
    md = "# Orquestador y esclavo\n\nHola mundo sin relacion.\n"
    c = concept("c1", [fact("f1", ["orquestador", "esclavo"])])
    assert score([c], {"notes/a.md": md})["concepts"]["c1"]["facts"][0]["covered"] is False


def test_at_least_half_of_the_patterns_must_match_in_the_chunk_text_itself():
    c3 = concept("c3", [fact("f3", ["alfa", "beta", "gamma"])])
    one_in_text = "# alfa beta\n\ngamma suelto.\n"       # 2 en el encabezado y 1 en el texto: no alcanza (hacen falta 2)
    two_in_text = "# alfa\n\nbeta y gamma juntos.\n"     # 1 en el encabezado y 2 en el texto: alcanza
    assert score([c3], {"notes/a.md": one_in_text})["concepts"]["c3"]["facts"][0]["covered"] is False
    assert score([c3], {"notes/a.md": two_in_text})["concepts"]["c3"]["facts"][0]["covered"] is True


def test_stale_patterns_follow_the_same_heading_rule():
    stale = [{"match": ["merge", "main", "publica"], "unless": [], "note": "n"}]
    c = concept("c1", [fact("f1", ["zzz"], stale=stale)])
    heading_only = "# merge main publica\n\nTexto sin relacion.\n"
    assert score([c], {"notes/a.md": heading_only})["concepts"]["c1"]["conflict_hits"] == 0


# ---------------------------------------------------------------- matchers
@pytest.mark.parametrize("pattern, expected", [
    ("a|b", ["a", "b"]),
    (r"(ab|cd)e|zz", ["(ab|cd)e", "zz"]),
    (r"x[a|b]y|q", ["x[a|b]y", "q"]),
    (r"a.{0,3}|b", ["a.{0,3}", "b"]),
    (r"a\|b|c", [r"a\|b", "c"]),
    ("a||b", ["a", "", "b"]),
    ("solo", ["solo"]),
])
def test_split_top_only_splits_alternation_outside_groups(pattern, expected):
    assert scorer._split_top(pattern) == expected


@pytest.mark.parametrize("alternative, expected", [
    (r"no hay.{0,50}qa", "no hay"),
    (r"\bl0\d\b", "l0"),
    (r"s?abc", "abc"),
    (r"(ab|cd)cdef", "cdef"),
    (r"ab*", None),
    (r"[oo]x", None),
    (r"a{0,3}bc", "bc"),
    (r"x.{0,5}yy", "yy"),
    (r"\bls\b", "ls"),
    (r"foo(bar)?baz", "foo"),
])
def test_required_literal_is_a_substring_every_match_must_contain(alternative, expected):
    assert scorer._required_literal(alternative) == expected


def test_matcher_agrees_with_plain_regex_on_random_texts():
    import random
    import re as _re
    patterns = ["a|b", r"\bls\b|intent", r"no hay.{0,5}qa|x", r"(ab|cd)e|zz", r"s?abc|q", "a||b", r"[oo]x",
                r"foo.{0,3}bar", r"\d{2}|ee", r"ab+c|xy", r"l0\d|zz", r"\bqa\b", "intent|a.{0,2}z", r"(a|b)c|dd"]
    rnd = random.Random(11)
    alphabet = "abcdesqlz o1x-."
    texts = ["".join(rnd.choices(alphabet, k=rnd.randint(0, 40))) for _ in range(400)]
    texts += ["no hay xx qa", "se usa intent aqui", "ls y mas", "foo--bar", "l05 y zz", "ab c", "12 ee", "qa", "xqa"]
    for pat in patterns:
        reference = _re.compile(pat)
        m = scorer._matcher(pat)
        for text in texts:
            assert bool(m(text)) == bool(reference.search(text)), (pat, text)


# ---------------------------------------------------------------- rendimiento
def synthetic_world(n_paragraphs=3000, n_facts=110, seed=7):
    """Corpus y know-how sinteticos del tamano del real (miles de fragmentos, cientos de hechos), con
    palabras de letras variadas (Zipf) y patrones como los reales: alternancias largas que casi nunca
    aparecen (recorren todo el texto), clases con acento y .{0,N}."""
    import random
    import string
    rnd = random.Random(seed)
    vocab = ["".join(rnd.choices(string.ascii_lowercase, k=rnd.randint(5, 10))) for _ in range(500)]
    weights = [1.0 / (i + 1) for i in range(len(vocab))]
    md = "\n\n".join(" ".join(rnd.choices(vocab, weights, k=55)) + "." for _ in range(n_paragraphs)) + "\n"
    facts = []
    for i in range(n_facts):
        def words(k, lo, hi):
            return "|".join(vocab[rnd.randrange(lo, hi)] for _ in range(k))
        first = words(10, 300, 500) if i % 4 else words(10, 0, 60)
        second = words(8, 0, 60) if i % 3 else r"%s.{0,40}%s" % (vocab[rnd.randrange(60)], vocab[rnd.randrange(60)])
        facts.append(fact("s.f%d" % i, [first, second, vocab[rnd.randrange(60)][:3]]))
    return md, kh_of(*[concept("s.c%d" % j, facts[j * 5:(j + 1) * 5]) for j in range(n_facts // 5)])


def test_scoring_a_realistic_corpus_stays_fast():
    import time
    md, kh = synthetic_world()
    corpus = corpus_of({"notes/big.md": md})
    assert len(corpus.chunks) >= 2500
    t0 = time.time()
    report = scorer.score_knowhow(kh, corpus)
    elapsed = time.time() - t0
    assert len(report["concepts"]) == 22
    assert elapsed < 6.0, "puntuar tardo %.1f s: el dashboard no puede esperar tanto" % elapsed
