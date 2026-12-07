"""Pruebas de mastery.js: la logica del dashboard de dominio.

Combina lo que el scorer midio en tus notas (cobertura, conflictos con la
fuente) con lo que tu declaras en el navegador (autoevaluacion, lecturas
hechas, practicas hechas) y decide: estado de cada concepto, que no entiendes
aun, que falta revisar, que falta hacer y cual es el siguiente paso.

Corre como breaks.js: JS puro en Chrome headless, todos los casos en una
pagina (ver chrome_harness.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chrome_harness  # noqa: E402

MASTERY_JS = Path(__file__).resolve().parent / "mastery.js"

PRELUDE = """
function C(id, o) {
  return Object.assign({id: id, domain: 'd', title: 'T ' + id, weight: 2, bloom: 'comprender', requires: [],
    score: 0, status: 'ausente', mentions: 0, conflict_hits: 0, facts: [], practice: []}, o || {});
}
function P(concepts, o) {
  return Object.assign({concepts: concepts, domains: [{id: 'd', title: 'Dominio D', score: 0}],
    reading_list: [], overall: {score: 0}}, o || {});
}
function L(o) { return Object.assign(ReaderMastery.emptyLocal(), o || {}); }
function D(concept, local, reading) {
  return ReaderMastery.deriveStatus(concept, {local: L(local), reading: reading || []});
}
function ids(list) { return list.map(function (x) { return typeof x === 'string' ? x : x.id; }); }
"""

CASES = {
    # ---- estado de un concepto ----
    "unrated_no_coverage_is_sin_ver": (
        "var d = D(C('a')); return [d.status, d.next.type];",
        ["sin_ver", "escribir"]),
    "unrated_mentioned_only_is_sin_ver_and_says_so": (
        "var d = D(C('a', {status: 'mencionado', mentions: 2})); "
        "return [d.status, d.reasons.join(' ').indexOf('menciona') >= 0];",
        ["sin_ver", True]),
    "unrated_with_partial_coverage_is_en_progreso_and_needs_writing": (
        "var d = D(C('a', {score: 40, status: 'parcial'})); return [d.status, d.next.type];",
        ["en_progreso", "escribir"]),
    "unrated_with_full_coverage_asks_for_self_rating": (
        "var d = D(C('a', {score: 80, status: 'cubierto'})); return [d.status, d.next.type];",
        ["en_progreso", "autoevaluar"]),
    "self_1_is_no_entiendo": (
        "var d = D(C('a', {score: 10}), {self: {a: 1}}); return [d.status, d.self];",
        ["no_entiendo", 1]),
    "self_1_with_covered_notes_asks_to_explain": (
        "var d = D(C('a', {score: 90}), {self: {a: 1}}); return [d.status, d.next.type];",
        ["no_entiendo", "explicar"]),
    "self_2_is_en_progreso_and_needs_writing_when_coverage_is_low": (
        "var d = D(C('a', {score: 50}), {self: {a: 2}}); return [d.status, d.next.type];",
        ["en_progreso", "escribir"]),
    "self_3_with_59_percent_is_an_overclaim": (
        "var d = D(C('a', {score: 59}), {self: {a: 3}}); "
        "return [d.status, d.next.type, d.reasons.join(' ').indexOf('respaldo') >= 0];",
        ["en_progreso", "explicar", True]),
    "self_3_with_60_percent_is_dominado": (
        "var d = D(C('a', {score: 60}), {self: {a: 3}}); return [d.status, d.next.type];",
        ["dominado", "repasar"]),
    "self_3_with_74_percent_is_still_dominado": (
        "var d = D(C('a', {score: 74}), {self: {a: 3}}); return [d.status, d.next.type];",
        ["dominado", "repasar"]),
    "conflict_with_the_source_beats_a_self_rating_of_3": (
        "var d = D(C('a', {score: 100, conflict_hits: 2}), {self: {a: 3}}); return [d.status, d.next.type];",
        ["no_entiendo", "corregir"]),
    "invalid_self_values_count_as_unrated": (
        "return [5, -1, 'x', null, 2.5, undefined].map(function (v) { "
        "var s = {}; s.a = v; return D(C('a'), {self: s}).self; });",
        [0, 0, 0, 0, 0, 0]),
    "missing_local_is_treated_as_empty": (
        "return ReaderMastery.deriveStatus(C('a'), {}).status;",
        "sin_ver"),
    # ---- lecturas y practicas ----
    "unread_reading_comes_before_writing": (
        "var d = D(C('a', {score: 10}), {}, [{id: 'r1', title: 'Leer X', covers: ['a']}]); "
        "return [d.next.type, d.unreadReading];",
        ["leer", ["r1"]]),
    "a_read_item_no_longer_blocks": (
        "var d = D(C('a', {score: 10}), {reading: {r1: true}}, [{id: 'r1', title: 'Leer X', covers: ['a']}]); "
        "return [d.next.type, d.unreadReading];",
        ["escribir", []]),
    "reading_that_covers_other_concepts_is_ignored": (
        "var d = D(C('a'), {}, [{id: 'r1', title: 'Leer X', covers: ['zzz']}]); return d.unreadReading;",
        []),
    "dominado_with_pending_practice_suggests_practice": (
        "var c = C('a', {score: 90, practice: [{id: 'p1', text: 'Haz X'}]}); "
        "var pending = D(c, {self: {a: 3}}); var done = D(c, {self: {a: 3}, practice: {p1: true}}); "
        "return [pending.status, pending.next.type, done.next.type];",
        ["dominado", "practicar", "repasar"]),
    # ---- listas del dashboard ----
    "no_entiendo_list_has_self_1_and_conflicts_only": (
        "var a = ReaderMastery.analyze(P([C('x'), C('y', {score: 90}), C('z', {conflict_hits: 1}), "
        "C('w', {score: 90})]), L({self: {y: 1, w: 3}})); return ids(a.noEntiendo);",
        ["y", "z"]),
    "por_revisar_has_unrated_overclaims_and_unread_reading": (
        "var a = ReaderMastery.analyze(P([C('unrated'), C('rated', {score: 70}), C('over', {score: 10}), "
        "C('read', {score: 70})], {reading_list: [{id: 'r1', title: 't', covers: ['read']}]}), "
        "L({self: {rated: 2, over: 3, read: 2}})); return ids(a.porRevisar);",
        ["unrated", "over", "read"]),
    "acciones_are_ordered_by_priority_then_weight_and_split_practice": (
        "var a = ReaderMastery.analyze(P([C('w', {weight: 1, score: 10}), C('s', {weight: 3, score: 10}), "
        "C('k', {conflict_hits: 1}), C('d', {score: 90, practice: [{id: 'p1', text: 'Haz X'}]})]), "
        "L({self: {d: 3}})); "
        "return a.acciones.map(function (x) { return x.type + ':' + x.conceptId; });",
        ["corregir:k", "escribir:s", "escribir:w", "practicar:d"]),
    "acciones_skip_dominated_concepts_without_pending_practice": (
        "var a = ReaderMastery.analyze(P([C('a', {score: 90})]), L({self: {a: 3}})); return a.acciones;",
        []),
    # ---- siguiente paso (ZPD: prerrequisitos primero) ----
    "siguiente_puts_ready_concepts_before_blocked_ones": (
        "var a = ReaderMastery.analyze(P([C('base'), C('adv', {requires: ['base'], weight: 3}), "
        "C('other', {weight: 1})])); "
        "return a.siguiente.map(function (s) { return [s.id, s.blockedBy]; });",
        [["base", []], ["other", []], ["adv", ["base"]]]),
    "a_prerequisite_in_progress_does_not_block": (
        "var a = ReaderMastery.analyze(P([C('base', {score: 40}), C('adv', {requires: ['base']})]), "
        "L({self: {base: 2}})); "
        "return a.siguiente.map(function (s) { return [s.id, s.blockedBy]; });",
        [["adv", []], ["base", []]]),
    "siguiente_orders_by_weight_then_lower_bloom_then_lower_score_then_id": (
        "var a = ReaderMastery.analyze(P([C('b', {weight: 2, bloom: 'analizar'}), "
        "C('a', {weight: 2, bloom: 'recordar', score: 30}), C('c', {weight: 3, bloom: 'crear'}), "
        "C('d', {weight: 2, bloom: 'recordar', score: 10})])); return ids(a.siguiente);",
        ["c", "d", "a", "b"]),
    "siguiente_excludes_dominated": (
        "var a = ReaderMastery.analyze(P([C('a', {score: 90}), C('b')]), L({self: {a: 3}})); "
        "return ids(a.siguiente);",
        ["b"]),
    # ---- resumen ----
    "summary_counts_progress_and_domains": (
        "var a = ReaderMastery.analyze(P([C('a', {score: 90}), C('b', {score: 50}), C('c'), "
        "C('e', {domain: 'e', weight: 1})], {domains: [{id: 'd', title: 'D', score: 47}, "
        "{id: 'e', title: 'E', score: 0}, {id: 'vacio', title: 'V', score: 0}], overall: {score: 31}}), "
        "L({self: {a: 3, b: 2}})); var s = a.summary; "
        "return [s.total, s.byStatus, s.progress, s.coverage, "
        "s.byDomain.map(function (d) { return [d.id, d.total, d.progress, d.coverage]; })];",
        [4, {"sin_ver": 2, "no_entiendo": 0, "en_progreso": 1, "dominado": 1}, 43, 31,
         [["d", 3, 50, 47], ["e", 1, 0, 0], ["vacio", 0, 0, 0]]]),
    "summary_with_no_concepts_has_no_nans": (
        "var s = ReaderMastery.analyze(P([])).summary; return [s.total, s.progress, s.coverage];",
        [0, 0, 0]),
    # ---- el repo no entra al analisis ----
    "analysis_has_no_repo_fields_even_when_the_payload_carries_them": (
        "var f = {id: 'x', text: 't', repo_today: {status: 'differs', text: 'r'}}; "
        "var a = ReaderMastery.analyze(P([C('a', {facts: [f]})], {work_notes: [{id: 'w', text: 't'}]})); "
        "return [Object.keys(a).filter(function (k) { return ['repo', 'discrepancies', 'workNotes'].indexOf(k) >= 0; }), "
        "a.items.length];",
        [[], 1]),
    "repo_today_and_work_notes_do_not_move_the_progress": (
        "var bare = ReaderMastery.analyze(P([C('a', {score: 50, facts: [{id: 'x', text: 't'}]})])); "
        "var f = {id: 'x', text: 't', repo_today: {status: 'differs', text: 'r'}}; "
        "var full = ReaderMastery.analyze(P([C('a', {score: 50, facts: [f]})], {work_notes: [{id: 'w', text: 't'}]})); "
        "return [bare.summary.total === full.summary.total, bare.summary.progress === full.summary.progress, "
        "bare.summary.coverage === full.summary.coverage, full.items.length];",
        [True, True, True, 1]),
    "contradiction_reasons_name_what_the_pdfs_teach": (
        "var d = D(C('a', {conflict_hits: 2, score: 80})); "
        "return [d.status, d.reasons.join(' ').indexOf('ense\u00F1an los PDF') >= 0, d.next.type, "
        "d.next.text.indexOf('ense\u00F1an los PDF') >= 0];",
        ["no_entiendo", True, "corregir", True]),
    # ---- estado local (import/export) ----
    "sanitize_local_keeps_known_ids_and_clamps_values": (
        "var p = P([C('a', {practice: [{id: 'p1', text: 'x'}]})], {reading_list: [{id: 'r1', title: 't', covers: ['a']}]}); "
        "var s = ReaderMastery.sanitizeLocal({self: {a: 3, zzz: 2, b: 1}, practice: {p1: true, p9: true}, "
        "reading: {r1: 1, r9: true}, answers: {a: {text: 'hola', score: 80, at: 'hoy'}, zzz: {text: 'x'}}}, p); "
        "return [s.self, s.practice, s.reading, Object.keys(s.answers), s.answers.a.text, s.answers.a.score];",
        [{"a": 3}, {"p1": True}, {"r1": True}, ["a"], "hola", 80]),
    "sanitize_local_drops_out_of_range_and_wrong_types": (
        "var p = P([C('a'), C('b'), C('c')]); "
        "var s = ReaderMastery.sanitizeLocal({self: {a: 9, b: 'x', c: 0}}, p); return s.self;",
        {}),
    "sanitize_local_survives_garbage_input": (
        "var p = P([C('a')]); "
        "return [null, undefined, 5, 'x', [], {self: 5, practice: 'x', reading: null, answers: []}].map(function (g) { "
        "var s = ReaderMastery.sanitizeLocal(g, p); "
        "return [Object.keys(s.self).length, Object.keys(s.practice).length, Object.keys(s.reading).length, "
        "Object.keys(s.answers).length]; });",
        [[0, 0, 0, 0]] * 6),
    "sanitize_local_truncates_huge_answers": (
        "var p = P([C('a')]); var long = new Array(30001).join('x'); "
        "var s = ReaderMastery.sanitizeLocal({answers: {a: {text: long, score: 10}}}, p); "
        "return s.answers.a.text.length;",
        20000),
    "sanitize_local_does_not_pollute_prototypes": (
        "var p = P([C('a')]); "
        "var evil = JSON.parse('{\"self\": {\"__proto__\": 3, \"a\": 2}, \"practice\": {\"__proto__\": true}}'); "
        "var s = ReaderMastery.sanitizeLocal(evil, p); "
        "return [Object.keys(s.self), ({}).polluted, s.self.a, Object.getPrototypeOf(s.self) === Object.prototype];",
        [["a"], None, 2, True]),
    # ---- ruta de aprendizaje (mermaid) ----
    "route_has_subgraphs_nodes_edges_and_status_classes": (
        "var p = P([C('base'), C('adv', {requires: ['base', 'nope']})]); "
        "var a = ReaderMastery.analyze(p, L({self: {base: 3}})); var src = ReaderMastery.buildRoute(p, a); "
        "return [src.indexOf('flowchart LR') === 0, src.indexOf('subgraph') >= 0, "
        "(src.match(/-->/g) || []).length, src.indexOf('classDef') >= 0, "
        "src.indexOf('sin_ver') >= 0, src.indexOf('(en progreso)') >= 0 && src.indexOf('(sin ver)') >= 0];",
        [True, True, 1, True, True, True]),
    "route_labels_never_contain_a_raw_double_quote_or_break_the_syntax": (
        "var p = P([C('a', {title: 'Dijo \"hola\" [x] (y) | z'})], {domains: [{id: 'd', title: 'Dom \"q\"', score: 0}]}); "
        "var src = ReaderMastery.buildRoute(p, ReaderMastery.analyze(p)); "
        "var labels = src.match(/\\[\"([^\\n]*?)\"\\]/g) || []; "
        "return [labels.length >= 2, labels.every(function (l) { return l.slice(2, -2).indexOf('\"') < 0; })];",
        [True, True]),
    "route_without_concepts_is_still_valid_text": (
        "var p = P([]); return ReaderMastery.buildRoute(p, ReaderMastery.analyze(p)).indexOf('flowchart LR') === 0;",
        True),
}


@pytest.fixture(scope="module")
def results():
    return chrome_harness.run_cases([MASTERY_JS], PRELUDE, {name: js for name, (js, _) in CASES.items()})


@pytest.mark.parametrize("name", list(CASES))
def test_mastery_case(results, name):
    got = results[name]
    assert got["ok"], "el JS lanzo: %s" % got.get("error")
    assert got["value"] == CASES[name][1]
