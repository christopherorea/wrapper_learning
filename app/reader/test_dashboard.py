"""Pruebas de dashboard.js (el DOM del dashboard de dominio).

Chrome headless da un DOM real, asi que se instancia el dashboard con un
"host" falso (fetch, storage, openNote... en memoria) y se hacen clicks de
verdad. No hay servidor ni notas reales: el payload es sintetico y tiene la
misma forma que devuelve /api/knowhow.

Lo que protege: el contrato con el host (storage.set recibe clave y valor, no
solo el valor), que todo texto del know-how o de tus notas se escape, y que
los clicks cambien el estado y lo guarden.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chrome_harness  # noqa: E402

HERE = Path(__file__).resolve().parent
MODULES = [HERE / "mastery.js", HERE / "dashboard.js"]


def _fact(fid, text, covered, weight=1, evidence=None, conflicts=None, **kw):
    d = {"id": fid, "text": text, "weight": weight, "covered": covered,
         "evidence": evidence or [], "conflicts": conflicts or []}
    d.update(kw)
    return d


def _concept(cid, domain, title, weight, score, status, facts, requires=None, conflict_hits=0, **kw):
    d = {"id": cid, "domain": domain, "title": title, "summary": "Resumen " + title, "bloom": "comprender",
         "weight": weight, "requires": requires or [], "score": score, "status": status, "mentions": 0,
         "conflict_hits": conflict_hits, "facts": facts, "questions": [], "practice": [], "sources": []}
    d.update(kw)
    return d


PAYLOAD = {
    "available": True, "errors": [], "generated_at": "2026-10-16 10:00:00", "files": ["00.json"],
    "meta": {"title": "Pack de prueba", "sources": [{"id": "pdf", "title": "PDF X", "kind": "pdf"}],
             "doc_conflicts": [{"title": "Choque entre docs", "a": {"where": "A.md", "says": "dice uno"},
                                "b": {"where": "B.md", "says": "dice dos"}, "note": "gana B"}]},
    "corpus": {"files": 2, "chunks": 10},
    "overall": {"score": 56, "counts": {"cubierto": 1, "parcial": 1, "mencionado": 0, "ausente": 1}},
    "domains": [{"id": "d1", "title": "Dominio Uno", "score": 40, "concepts": 2},
                {"id": "d2", "title": "Dominio Dos", "score": 100, "concepts": 1}],
    "reading_list": [{"id": "r1", "title": "CLAUDE.md del repo", "path": "CLAUDE.md", "covers": ["a"], "minutes": 10,
                      "why": "porque es la fuente"}],
    "work_notes": [{"id": "w1", "concept": "a", "title": "Solo repo uno", "text": "Texto del repo uno",
                    "evidence": "run/SKILL.md:9"},
                   {"id": "w2", "title": "Solo repo dos", "text": "Texto suelto dos"}],
    "concepts": [
        _concept("a", "d1", "Alfa", 3, 67, "parcial", [
            _fact("a.f1", "Hecho uno", True, 2,
                  evidence=[{"file": "notes/n.md", "line": 3, "heading": "H", "snippet": "El orquestador despacha"}],
                  taught_in="PDF X p1", repo_today={"status": "same", "evidence": "CLAUDE.md:7"}),
            _fact("a.f2", "Hecho dos", False, 1, taught_in="PDF X p2 y CLAUDE.md",
                  repo_today={"status": "nuance", "text": "Repo dice 12", "evidence": "x:1", "note": "matiz"})],
            questions=[{"bloom": "comprender", "q": "Por que alfa?"}],
            practice=[{"id": "a.p1", "text": "Haz algo con alfa"}],
            sources=[{"source": "pdf", "where": "p1"}, {"source": "repo", "path": "CLAUDE.md", "lines": "7-14"}]),
        _concept("b", "d1", "Beta", 2, 0, "ausente", [_fact("b.f1", "Hecho b", False)], requires=["a"]),
        _concept("c", "d2", "Gamma", 2, 100, "cubierto", [
            _fact("c.f1", "Hecho c", True, evidence=[{"file": "notes/m.md", "line": 9, "heading": "", "snippet": "snip c"}],
                  conflicts=[{"file": "notes/m.md", "line": 9, "heading": "", "snippet": "mal", "note": "Contradice la fuente"}],
                  taught_in="PDF X p3", repo_today={"status": "same"})], conflict_hits=1),
    ],
}

PRELUDE = "var PAYLOAD = " + json.dumps(PAYLOAD) + ";\n" + r"""
function clone(o) { return JSON.parse(JSON.stringify(o)); }
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function mk(opts) {
  opts = opts || {};
  var main = document.createElement('main'); var doc = document.createElement('div'); doc.id = 'doc';
  main.appendChild(doc); document.body.appendChild(main);
  var store = {}, sets = [], calls = { notes: [], posts: [], mermaid: 0, confirms: [], fetches: 0 };
  if (opts.stored !== undefined) store.k = opts.stored;
  var host = {
    container: doc, scroller: main, storeKey: 'k',
    fetchJson: function () {
      calls.fetches += 1;
      return opts.fetchFail ? Promise.reject(new Error('boom')) : Promise.resolve(clone(opts.payload || PAYLOAD));
    },
    postJson: function (url, body) {
      calls.posts.push([url, body]);
      if (opts.postFail) return Promise.reject(new Error('post boom'));
      return Promise.resolve(opts.postResult || { concept_id: body.concept_id, score: 50, status: 'parcial',
        facts: [{ id: 'a.f1', covered: true }, { id: 'a.f2', covered: false }] });
    },
    storage: { get: function (k) { return k in store ? store[k] : null; },
               set: function (k, v) { sets.push([k, v]); store[k] = v; } },
    confirm: function (m) { calls.confirms.push(m); return opts.confirm !== false; },
    openNote: function (rel, snip) { calls.notes.push([rel, snip]); },
    runMermaid: function (el) { calls.mermaid += 1; calls.mermaidText = el ? el.textContent : null; }
  };
  var dash = ReaderDashboard.create(host);
  return { dash: dash, doc: doc, main: main, store: store, sets: sets, calls: calls, done: function () { main.remove(); } };
}
function q(w, s) { return w.doc.querySelector(s); }
function qa(w, s) { return Array.prototype.slice.call(w.doc.querySelectorAll(s)); }
function txt(w, s) { var e = q(w, s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; }
function click(el) { el.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
function lastSaved(w) { return w.sets.length ? JSON.parse(w.sets[w.sets.length - 1][1]) : null; }
async function open(opts) { var w = mk(opts); await w.dash.show(); await sleep(0); return w; }
async function tab(w, id) {
  var el = q(w, '.dsh-tab[data-tab="' + id + '"]');
  if (!el) throw new Error('no existe la pesta\u00F1a ' + id);
  click(el); await sleep(0);
}
async function tabSafe(w, id) {
  var el = q(w, '.dsh-tab[data-tab="' + id + '"]');
  if (!el) return false;
  click(el); await sleep(0); return true;
}
function cardStatus(w, cid) { return txt(w, '.dsh-card[data-cid="' + cid + '"] .dsh-cstatus'); }
"""

CASES = {
    # ---- encabezado, tabs y casos sin datos ----
    "header_kpis_and_tab_counts": (
        "var w = await open(); var out = [txt(w, '.dsh h2'), qa(w, '.dsh-kpi b').map(function (e) { return e.textContent; }), "
        "qa(w, '.dsh-tab').map(function (e) { return e.textContent.replace(/\\s+/g, ' ').trim(); })]; w.done(); return out;",
        ["Pack de prueba", ["56%", "21%", "0/3"],
         ["Siguiente paso 3", "No lo entiendo 1", "Por revisar 2", "Por hacer 4", "Mapa completo 3", "Ruta",
          "Contradicciones 1", "Lecturas 1"]]),
    "dashboard_shows_nothing_about_the_repo_even_if_the_payload_has_it": (
        "var w = await open(); var ids = qa(w, '.dsh-tab').map(function (e) { return e.getAttribute('data-tab'); }); "
        "var seen = '', n = 0; for (var i = 0; i < ids.length; i++) { await tab(w, ids[i]); "
        "if (ids[i] === 'mapa') { click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); } "
        "seen += ' ' + w.doc.textContent; n += w.doc.querySelectorAll('.dsh-vb, .dsh-frepo, .dsh-vsum').length; } "
        "var banned = ['Repo hoy', 'repo hoy', 'Hoy en el repo', 'Repo dice 12', 'Texto del repo uno', 'Texto suelto dos', "
        "'Solo repo uno', 'lo matiza', 'hace otra cosa']; "
        "var out = [banned.filter(function (s) { return seen.indexOf(s) >= 0; }), n, ids.length]; w.done(); return out;",
        [[], 0, 8]),
    "progress_and_tabs_are_the_same_with_or_without_repo_today_and_work_notes": (
        "var bare = clone(PAYLOAD); bare.work_notes = []; "
        "bare.concepts.forEach(function (c) { c.facts.forEach(function (f) { delete f.repo_today; }); }); "
        "var snap = async function (p) { var w = await open({payload: p}); await tab(w, 'mapa'); "
        "var s = [qa(w, '.dsh-kpi').length, qa(w, '.dsh-kpi b').map(function (e) { return e.textContent; }), "
        "qa(w, '.dsh-tab').map(function (e) { return e.textContent.replace(/\\s+/g, ' ').trim(); }), "
        "['a', 'b', 'c'].map(function (id) { return cardStatus(w, id); })]; w.done(); return s; }; "
        "var withRepo = await snap(PAYLOAD), withoutRepo = await snap(bare); "
        "return [JSON.stringify(withRepo) === JSON.stringify(withoutRepo), withRepo[0]];",
        [True, 3]),
    "malformed_repo_today_and_work_notes_in_the_payload_do_not_break_the_dashboard": (
        "var p = clone(PAYLOAD); p.concepts[0].facts[0].repo_today = {status: 'raro'}; "
        "p.concepts[0].facts[1].repo_today = 'suelto'; p.work_notes = 'no es lista'; "
        "var w = await open({payload: p}); await tab(w, 'mapa'); "
        "var out = [qa(w, '.dsh-card').length, txt(w, '.dsh h2')]; w.done(); return out;",
        [3, "Pack de prueba"]),
    "unavailable_with_errors_lists_them_and_shows_no_tabs": (
        "var p = clone(PAYLOAD); p.available = false; p.concepts = []; p.errors = ['x.json: JSON ilegible'];"
        "var w = await open({payload: p}); var out = [txt(w, '#dash').indexOf('tiene errores') >= 0, "
        "txt(w, '#dash').indexOf('x.json: JSON ilegible') >= 0, qa(w, '.dsh-tab').length]; w.done(); return out;",
        [True, True, 0]),
    "unavailable_without_errors_says_there_is_no_knowhow": (
        "var p = clone(PAYLOAD); p.available = false; p.concepts = [];"
        "var w = await open({payload: p}); var out = [txt(w, '#dash').indexOf('No hay know-how') >= 0, qa(w, '.dsh-tab').length]; "
        "w.done(); return out;",
        [True, 0]),
    "fetch_failure_shows_the_message": (
        "var w = await open({fetchFail: true}); var out = txt(w, '#dash'); w.done(); "
        "return out.indexOf('No se pudo leer /api/knowhow: boom') >= 0;",
        True),
    # ---- autoevaluacion y estado local ----
    "self_rating_updates_the_card_and_is_saved_with_key_and_value": (
        "var w = await open(); await tab(w, 'mapa'); var before = cardStatus(w, 'a'); "
        "click(q(w, '.dsh-card[data-cid=\"a\"] [data-act=\"self\"][data-v=\"3\"]')); await sleep(0); "
        "var after = cardStatus(w, 'a'); var set = w.sets[w.sets.length - 1]; "
        "var out = [before, after, set[0], JSON.parse(set[1]).self, "
        "q(w, '.dsh-card[data-cid=\"a\"] [data-v=\"3\"]').getAttribute('aria-pressed')]; w.done(); return out;",
        ["en progreso", "dominado", "k", {"a": 3}, "true"]),
    "clicking_the_same_rating_again_clears_it": (
        "var w = await open(); var sel = '.dsh-card[data-cid=\"a\"] [data-act=\"self\"][data-v=\"2\"]'; "
        "click(q(w, sel)); await sleep(0); click(q(w, sel)); await sleep(0); "
        "var out = [lastSaved(w).self, cardStatus(w, 'a')]; w.done(); return out;",
        [{}, "en progreso"]),
    "saved_state_is_restored_and_junk_is_ignored": (
        "var w = await open({stored: JSON.stringify({self: {a: 2, zzz: 1}, reading: {r9: true}})}); "
        "var out = [q(w, '.dsh-card[data-cid=\"a\"] [data-v=\"2\"]').getAttribute('aria-pressed'), "
        "q(w, '.dsh-card[data-cid=\"a\"] [data-v=\"3\"]').getAttribute('aria-pressed')]; w.done(); return out;",
        ["true", "false"]),
    "unreadable_saved_state_does_not_break_the_page": (
        "var w = await open({stored: 'esto no es json'}); var out = qa(w, '.dsh-card').length; w.done(); return out;",
        3),
    # ---- tarjeta expandida ----
    "card_detail_is_collapsed_until_clicked_and_shows_facts_with_evidence_links": (
        "var w = await open(); var closed = !q(w, '.dsh-detail'); "
        "click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var facts = qa(w, '.dsh-card[data-cid=\"a\"] .dsh-fact').map(function (f) { return f.className; }); "
        "var marks = qa(w, '.dsh-card[data-cid=\"a\"] .dsh-mark').map(function (m) { return m.textContent; }); "
        "var link = q(w, '.dsh-card[data-cid=\"a\"] [data-act=\"open-note\"]'); "
        "var out = [closed, facts, marks, link.getAttribute('data-rel'), link.textContent, "
        "txt(w, '.dsh-card[data-cid=\"a\"] .dsh-detail').indexOf('PDF X') >= 0]; w.done(); return out;",
        [True, ["dsh-fact ok", "dsh-fact miss"], ["✓ En tus notas", "✗ Falta"], "notes/n.md", "notes/n.md:3", True]),
    "fact_shows_where_it_is_taught_and_carries_nothing_about_the_repo": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var facts = qa(w, '.dsh-card[data-cid=\"a\"] .dsh-fact'); "
        "var out = [(facts[0].querySelector('.dsh-ftaught') || {}).textContent, "
        "(facts[1].querySelector('.dsh-ftaught') || {}).textContent, "
        "facts.map(function (f) { return f.querySelectorAll('.dsh-vb, .dsh-frepo').length; })]; w.done(); return out;",
        ["Lo enseña: PDF X p1", "Lo enseña: PDF X p2 y CLAUDE.md", [0, 0]]),
    "evidence_link_calls_the_host_with_file_and_snippet": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "click(q(w, '[data-act=\"open-note\"]')); var out = w.calls.notes; w.done(); return out;",
        [["notes/n.md", "El orquestador despacha"]]),
    "keyboard_enter_on_the_header_toggles_the_detail": (
        "var w = await open(); var h = q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead'); "
        "h.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); await sleep(0); "
        "var out = !!q(w, '.dsh-detail'); w.done(); return out;",
        True),
    "conflict_with_the_source_is_shown_in_red_text_with_its_note": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"c\"] .dsh-chead')); await sleep(0); "
        "var out = [cardStatus(w, 'c'), txt(w, '.dsh-card[data-cid=\"c\"] .dsh-fconf')]; w.done(); return out;",
        ["no entiendo", "⚠ Posible contradicción con lo que enseñan los PDF en notes/m.md:9: Contradice la fuente"]),
    # ---- escape de HTML ----
    "all_text_is_escaped_so_nothing_injects_markup": (
        "var p = clone(PAYLOAD); p.meta.title = '<img src=x onerror=\"window.__xss=0\">';"
        "var c = p.concepts[0]; c.title = '<img src=x onerror=\"window.__xss=1\">'; c.summary = '<i>cursiva</i>';"
        "c.facts[0].text = '\"><scr' + 'ipt>window.__xss=2</scr' + 'ipt>'; c.facts[0].evidence[0].snippet = '<b>negrita</b>';"
        "c.facts[1].taught_in = '<s>t</s>'; p.reading_list[0].title = '<s>r</s>'; "
        "var k = p.meta.doc_conflicts[0]; k.title = '<b>c</b>'; k.a.where = '<u>w</u>'; k.a.says = '<i>x</i>'; "
        "k.b.says = '<s>y</s>'; k.note = '<u>n</u>'; "
        "var w = await open({payload: p}); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var inFact = w.doc.querySelectorAll('.dsh-fact u, .dsh-fact s').length; "
        "await tab(w, 'lecturas'); var found = await tabSafe(w, 'contradicciones'); "
        "var inConf = w.doc.querySelectorAll('.dsh-body b.x, .dsh-body u, .dsh-body i, .dsh-body s').length; "
        "await tab(w, 'mapa'); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); "
        "click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var out = [w.doc.querySelectorAll('img, script, u, s, .dsh-summary i').length + inFact + inConf, "
        "w.doc.querySelectorAll('.dsh-fev b').length, window.__xss === undefined, "
        "txt(w, '.dsh-top h2').indexOf('<img') >= 0, found]; w.done(); return out;",
        [0, 0, True, True, True]),
    # ---- explicalo con tus palabras ----
    "typed_answer_is_scored_through_the_host_and_saved": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var ta = q(w, 'textarea[data-draft=\"a\"]'); ta.value = 'El orquestador manda esclavos'; "
        "ta.dispatchEvent(new Event('input', {bubbles: true})); "
        "click(q(w, '[data-act=\"check\"][data-cid=\"a\"]')); await sleep(0); await sleep(0); "
        "var out = [w.calls.posts, txt(w, '.dsh-checkres').indexOf('cubre 50%') >= 0, "
        "lastSaved(w).answers.a.text, lastSaved(w).answers.a.score]; w.done(); return out;",
        [[["/api/knowhow/check", {"concept_id": "a", "text": "El orquestador manda esclavos"}]], True,
         "El orquestador manda esclavos", 50]),
    "empty_answer_is_not_sent": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "click(q(w, '[data-act=\"check\"][data-cid=\"a\"]')); await sleep(0); "
        "var out = [w.calls.posts.length, txt(w, '.dsh-card[data-cid=\"a\"] .dsh-fconf')]; w.done(); return out;",
        [0, "Escribe algo primero."]),
    "answer_check_failure_is_reported": (
        "var w = await open({postFail: true}); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var ta = q(w, 'textarea[data-draft=\"a\"]'); ta.value = 'algo'; ta.dispatchEvent(new Event('input', {bubbles: true})); "
        "click(q(w, '[data-act=\"check\"][data-cid=\"a\"]')); await sleep(0); await sleep(0); "
        "var out = txt(w, '.dsh-card[data-cid=\"a\"] .dsh-fconf'); w.done(); return out;",
        "No se pudo evaluar: post boom"),
    # ---- lecturas y practicas ----
    "reading_checkbox_is_saved_and_updates_the_tab_count": (
        "var w = await open(); await tab(w, 'lecturas'); var cb = q(w, 'input[data-act=\"reading\"][data-rid=\"r1\"]'); "
        "cb.checked = true; cb.dispatchEvent(new Event('change', {bubbles: true})); await sleep(0); "
        "var out = [lastSaved(w).reading, txt(w, '.dsh-tab[data-tab=\"lecturas\"]')]; w.done(); return out;",
        [{"r1": True}, "Lecturas 0"]),
    "practice_checkbox_is_saved": (
        "var w = await open(); await tab(w, 'por_hacer'); var cb = q(w, 'input[data-act=\"practice\"][data-pid=\"a.p1\"]'); "
        "cb.checked = true; cb.dispatchEvent(new Event('change', {bubbles: true})); await sleep(0); "
        "var out = lastSaved(w).practice; w.done(); return out;",
        {"a.p1": True}),
    "por_hacer_groups_actions_by_type": (
        "var w = await open(); await tab(w, 'por_hacer'); "
        "var out = qa(w, '.dsh-body h3').map(function (h) { return h.textContent.replace(/^\\S+\\s/, ''); }); w.done(); return out;",
        ["Corregir (1)", "Leer (1)", "Escribir (1)", "Practicar (1)"]),
    "action_texts_do_not_repeat_the_verb_of_their_label": (
        "var w = await open(); var out = txt(w, '.dsh-card[data-cid=\"a\"] .dsh-next'); w.done(); return out;",
        "📖 Leer: CLAUDE.md del repo"),
    # ---- filtros y navegacion ----
    "domain_filter_limits_the_cards_and_toggles_off": (
        "var w = await open(); await tab(w, 'mapa'); var all = qa(w, '.dsh-card').length; "
        "click(q(w, '.dsh-dom[data-id=\"d2\"]')); await sleep(0); var only = qa(w, '.dsh-card').map(function (c) { return c.getAttribute('data-cid'); }); "
        "click(q(w, '.dsh-dom[data-id=\"d2\"]')); await sleep(0); var back = qa(w, '.dsh-card').length; w.done(); return [all, only, back];",
        [3, ["c"], 3]),
    "status_chips_filter_the_map_and_reset_when_changing_tab": (
        "var w = await open(); await tab(w, 'mapa'); "
        "click(q(w, '[data-act=\"status\"][data-st=\"no_entiendo\"]')); await sleep(0); "
        "var filtered = qa(w, '.dsh-card').map(function (c) { return c.getAttribute('data-cid'); }); "
        "await tab(w, 'siguiente'); await tab(w, 'mapa'); var reset = qa(w, '.dsh-card').length; w.done(); return [filtered, reset];",
        [["c"], 3]),
    "goto_link_opens_the_concept_in_the_map": (
        "var w = await open(); await tab(w, 'por_hacer'); click(q(w, '[data-act=\"goto\"][data-cid=\"a\"]')); await sleep(0); "
        "var out = [q(w, '.dsh-tab[aria-selected=\"true\"]').getAttribute('data-tab'), !!q(w, '.dsh-card[data-cid=\"a\"] .dsh-detail')]; "
        "w.done(); return out;",
        ["mapa", True]),
    "siguiente_marks_what_to_learn_first_for_a_blocked_concept": (
        "var p = clone(PAYLOAD); p.concepts[0].score = 0; p.concepts[0].status = 'ausente'; "
        "var w = await open({payload: p}); var out = txt(w, '.dsh-card[data-cid=\"b\"] .dsh-blocked'); w.done(); return out;",
        "Antes: Alfa"),
    "siguiente_shows_five_and_counts_the_rest": (
        "var p = clone(PAYLOAD); for (var i = 0; i < 6; i++) { var c = clone(p.concepts[1]); c.id = 'x' + i; c.title = 'X' + i; "
        "c.requires = []; p.concepts.push(c); } var w = await open({payload: p}); "
        "var out = [qa(w, '.dsh-card').length, txt(w, '.dsh-body').indexOf('y 4 m\\u00E1s') >= 0]; w.done(); return out;",
        [5, True]),
    "contradictions_tab_lists_each_conflict_with_both_sides_and_its_note": (
        "var w = await open(); var found = await tabSafe(w, 'contradicciones'); var t = txt(w, '.dsh-body') || ''; "
        "var out = [found, t.indexOf('Choque entre docs') >= 0, t.indexOf('A.md') >= 0, t.indexOf('dice uno') >= 0, "
        "t.indexOf('B.md') >= 0, t.indexOf('dice dos') >= 0, t.indexOf('gana B') >= 0, qa(w, '.dsh-body .dsh-diff').length]; "
        "w.done(); return out;",
        [True, True, True, True, True, True, True, 1]),
    "contradictions_tab_ignores_the_domain_filter_because_conflicts_have_no_domain": (
        "var w = await open(); var found = await tabSafe(w, 'contradicciones'); "
        "if (found) { click(q(w, '.dsh-dom[data-id=\"d2\"]')); await sleep(0); } "
        "var out = [found, (txt(w, '.dsh-body') || '').indexOf('Choque entre docs') >= 0]; w.done(); return out;",
        [True, True]),
    "contradictions_tab_without_conflicts_says_so_and_counts_zero": (
        "var p = clone(PAYLOAD); p.meta.doc_conflicts = []; var w = await open({payload: p}); "
        "var found = await tabSafe(w, 'contradicciones'); "
        "var out = [found, (txt(w, '.dsh-body') || '').indexOf('No hay documentos que se contradigan') >= 0, "
        "txt(w, '.dsh-tab[data-tab=\"contradicciones\"]'), qa(w, '.dsh-body .dsh-diff').length]; w.done(); return out;",
        [True, True, "Contradicciones 0", 0]),
    "contradictions_tab_survives_a_payload_without_meta": (
        "var p = clone(PAYLOAD); delete p.meta; var w = await open({payload: p}); "
        "var found = await tabSafe(w, 'contradicciones'); "
        "var out = [found, (txt(w, '.dsh-body') || '').indexOf('No hay documentos que se contradigan') >= 0, "
        "txt(w, '.dsh-tab[data-tab=\"contradicciones\"]')]; w.done(); return out;",
        [True, True, "Contradicciones 0"]),
    "contradictions_tab_skips_entries_that_are_not_well_formed": (
        "var p = clone(PAYLOAD); p.meta.doc_conflicts.push({title: 'Sin lados'}, 'suelto', "
        "{title: 'Un lado', a: {where: 'X.md', says: 'x'}}); "
        "var w = await open({payload: p}); var found = await tabSafe(w, 'contradicciones'); "
        "var out = [found, qa(w, '.dsh-body .dsh-diff').length, txt(w, '.dsh-tab[data-tab=\"contradicciones\"]')]; "
        "w.done(); return out;",
        [True, 1, "Contradicciones 1"]),
    "work_notes_do_not_become_cards_or_change_the_progress": (
        "var w = await open(); await tab(w, 'mapa'); "
        "var out = [qa(w, '.dsh-card').length, qa(w, '.dsh-kpi b')[1].textContent, "
        "txt(w, '.dsh-body').indexOf('Texto del repo uno') >= 0]; w.done(); return out;",
        [3, "21%", False]),
    "ruta_tab_hands_the_mermaid_source_to_the_host": (
        "var w = await open(); await tab(w, 'ruta'); var out = [w.calls.mermaid, w.calls.mermaidText.indexOf('flowchart LR') === 0, "
        "w.calls.mermaidText.indexOf('Alfa') >= 0]; w.done(); return out;",
        [1, True, True]),
    # ---- ciclo de vida ----
    "hidden_dashboard_ignores_clicks_and_show_fetches_again": (
        "var w = await open(); w.dash.hide(); var cb = q(w, '.dsh-tab[data-tab=\"mapa\"]'); click(cb); await sleep(0); "
        "var still = q(w, '.dsh-tab[aria-selected=\"true\"]').getAttribute('data-tab'); await w.dash.show(); "
        "var out = [still, w.calls.fetches]; w.done(); return out;",
        ["siguiente", 2]),
    "refresh_keeps_the_open_card_and_the_typed_draft": (
        "var w = await open(); click(q(w, '.dsh-card[data-cid=\"a\"] .dsh-chead')); await sleep(0); "
        "var ta = q(w, 'textarea[data-draft=\"a\"]'); ta.value = 'borrador a medias'; ta.dispatchEvent(new Event('input', {bubbles: true})); "
        "await w.dash.refresh(); await sleep(0); "
        "var out = [!!q(w, '.dsh-card[data-cid=\"a\"] .dsh-detail'), q(w, 'textarea[data-draft=\"a\"]').value, w.calls.fetches]; "
        "w.done(); return out;",
        [True, "borrador a medias", 2]),
    # ---- copia de seguridad ----
    "export_fills_the_box_with_the_local_state": (
        "var w = await open(); click(q(w, '[data-act=\"self\"][data-cid=\"a\"][data-v=\"2\"]')); await sleep(0); "
        "click(q(w, '[data-act=\"export\"]')); await sleep(0); var out = JSON.parse(q(w, '[data-backup]').value).self; w.done(); return out;",
        {"a": 2}),
    "import_applies_valid_json_and_drops_unknown_ids": (
        "var w = await open(); var box = q(w, '[data-backup]'); box.value = JSON.stringify({self: {a: 3, zzz: 2}, reading: {r1: true}}); "
        "click(q(w, '[data-act=\"import\"]')); await sleep(0); var s = lastSaved(w); w.done(); return [s.self, s.reading];",
        [{"a": 3}, {"r1": True}]),
    "import_rejects_invalid_json_without_touching_the_state": (
        "var w = await open(); click(q(w, '[data-act=\"self\"][data-cid=\"a\"][data-v=\"2\"]')); await sleep(0); var before = w.sets.length; "
        "q(w, '[data-backup]').value = '{no json'; click(q(w, '[data-act=\"import\"]')); await sleep(0); "
        "var out = [w.sets.length === before, q(w, '[data-backup]').value.indexOf('JSON no valido') === 0]; w.done(); return out;",
        [True, True]),
    "reset_asks_first_and_only_clears_when_confirmed": (
        "var w = await open({confirm: false}); click(q(w, '[data-act=\"self\"][data-cid=\"a\"][data-v=\"2\"]')); await sleep(0); "
        "click(q(w, '[data-act=\"reset\"]')); await sleep(0); var kept = lastSaved(w).self; w.done(); "
        "var w2 = await open({confirm: true}); click(q(w2, '[data-act=\"self\"][data-cid=\"a\"][data-v=\"2\"]')); await sleep(0); "
        "click(q(w2, '[data-act=\"reset\"]')); await sleep(0); var cleared = lastSaved(w2).self; w2.done(); "
        "return [kept, cleared, w.calls.confirms.length];",
        [{"a": 2}, {}, 1]),
}


@pytest.fixture(scope="module")
def results():
    return chrome_harness.run_cases(MODULES, PRELUDE, {name: js for name, (js, _) in CASES.items()})


@pytest.mark.parametrize("name", list(CASES))
def test_dashboard_case(results, name):
    got = results[name]
    assert got["ok"], "el JS lanzo: %s" % got.get("error")
    assert got["value"] == CASES[name][1]
