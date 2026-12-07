"""Pruebas de decisiones.js (la seccion Decisiones del lector y los ayudantes de las etiquetas).

Chrome headless da un DOM real: se instancia la seccion con un "host" falso (fetch, openNote... en memoria) y
se hacen clicks de verdad. El payload NO se inventa: sale de decisiones.build_payload sobre tasks de prueba,
asi la forma que dibuja el JS es la que entrega el servidor (si cambia una, se rompe la otra aqui).

Lo que protege: que todo texto de las notas se escape, que los clicks abran la task en el tema correcto, que
una respuesta tardia no dibuje sobre una vista que ya se cerro, y los ayudantes que usa el renderer de markdown
para dibujar las etiquetas dentro de una nota.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import chrome_harness  # noqa: E402
import decisiones as D  # noqa: E402

# DECISIONES_JS apunta a una copia con un defecto metido a proposito, para comprobar que las pruebas dan rojo
MODULES = [Path(os.environ.get("DECISIONES_JS", HERE / "decisiones.js"))]

DOC = """# Titulo de la task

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
DONE = "# Task terminada\n\n<a>\nUna pregunta.\n   <resuelto>\n   Hecho.\n   </resuelto>\n</a>\n"
BROKEN = "# Task rota\n\n<a>\nSin cerrar.\n"


def _payload():
    with tempfile.TemporaryDirectory() as tmp:
        tasks = Path(tmp) / "tasks"
        tasks.mkdir()
        (tasks / "52_caso.md").write_text(DOC, encoding="utf-8")
        (tasks / "53_listo.md").write_text(DONE, encoding="utf-8")
        (tasks / "54_roto.md").write_text(BROKEN, encoding="utf-8")
        return D.build_payload(tmp)


PRELUDE = "var PAYLOAD = " + json.dumps(_payload()) + ";\n" + r"""
function clone(o) { return JSON.parse(JSON.stringify(o)); }
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function mk(opts) {
  opts = opts || {};
  var main = document.createElement('main'); var doc = document.createElement('div'); doc.id = 'doc';
  main.appendChild(doc); document.body.appendChild(main);
  var calls = { notes: [], fetches: 0, urls: [] };
  var host = {
    container: doc, scroller: main,
    fetchJson: function (url) {
      calls.fetches += 1; calls.urls.push(url);
      if (opts.fetchFail) return Promise.reject(new Error('boom'));
      var value = opts.payload === undefined ? PAYLOAD : opts.payload;
      var out = value === null ? null : clone(value);
      return opts.delay ? sleep(opts.delay).then(function () { return out; }) : Promise.resolve(out);
    },
    openNote: function (file, topic) { calls.notes.push([file, topic]); }
  };
  var dec = ReaderDecisiones.create(host);
  return { dec: dec, doc: doc, main: main, calls: calls, done: function () { main.remove(); } };
}
function q(w, s) { return w.doc.querySelector(s); }
function qa(w, s) { return Array.prototype.slice.call(w.doc.querySelectorAll(s)); }
function txt(w, s) { var e = q(w, s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; }
function click(el) { el.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
async function open(opts) { var w = mk(opts); await w.dec.show(); await sleep(0); return w; }
function card(w, file) { return '.dec-task[data-file="' + file + '"] '; }
"""

CASES = {
    # ---- ayudantes puros ----
    "tag_line_reads_only_a_lone_lowercase_tag": (
        "var D = ReaderDecisiones; return [D.tagLine('<a>'), D.tagLine('</a>'), D.tagLine('  <orden-de-union>  '), "
        "D.tagLine('<A>'), D.tagLine('texto <a>'), D.tagLine('<a b>'), D.tagLine('')];",
        [{"kind": "open", "name": "a"}, {"kind": "close", "name": "a"}, {"kind": "open", "name": "orden-de-union"},
         None, None, None, None]),
    "title_from_slug": (
        "var D = ReaderDecisiones; return [D.titleFromSlug('orden-de-union'), D.titleFromSlug('x'), "
        "D.titleFromSlug('tax-position')];",
        ["Orden de union", "X", "Tax position"]),
    "status_word_names_each_state_and_passes_unknown_through": (
        "var D = ReaderDecisiones; return ['resuelto', 'listo', 'espera', 'raro'].map(D.statusWord);",
        ["Decidido", "Para decidir ahora", "Espera a sus subtemas", "raro"]),
    "mark_tags_replaces_only_the_lines_that_are_tags": (
        "return ReaderDecisiones.markTags('<a>\\nTexto <b> en medio\\n</a>\\r\\nfin');",
        {"text": "TEMAMARK0\nTexto <b> en medio\nTEMAMARK1\nfin",
         "tags": [{"kind": "open", "name": "a"}, {"kind": "close", "name": "a"}]}),
    "is_mark_and_mark_index": (
        "var D = ReaderDecisiones; return [D.isMark('TEMAMARK3'), D.isMark(' TEMAMARK3 '), D.isMark('TEMAMARK'), "
        "D.isMark('xTEMAMARK3'), D.markIndex('TEMAMARK12')];",
        [True, True, False, False, 12]),
    "block_html_opens_and_closes_boxes_with_a_stack": (
        "var D = ReaderDecisiones, st = []; var a = D.blockHtml({kind: 'open', name: 'orden-de-union'}, st); "
        "var b = D.blockHtml({kind: 'open', name: 'resuelto'}, st); var depth = st.length; "
        "var c = D.blockHtml({kind: 'close', name: 'resuelto'}, st); var d = D.blockHtml({kind: 'close', name: 'orden-de-union'}, st); "
        "return [a.indexOf('class=\"tema\" data-tema=\"orden-de-union\"') >= 0, a.indexOf('Orden de union') >= 0, "
        "b.indexOf('tema-res') >= 0, b.indexOf('Decidido') >= 0, depth, c, d, st.length];",
        [True, True, True, True, 2, "</div>", "</div>", 0]),
    "block_html_leaves_a_closing_tag_that_does_not_match_as_text": (
        "var D = ReaderDecisiones, st = ['a']; var r = D.blockHtml({kind: 'close', name: 'b'}, st); "
        "var e = D.blockHtml({kind: 'close', name: 'x'}, []); return [r, e, st];",
        [None, None, ["a"]]),
    "close_all_closes_every_open_box": (
        "var D = ReaderDecisiones, st = ['a', 'b']; var h = D.closeAll(st); return [h, st.length, D.closeAll([])];",
        ["</div></div>", 0, ""]),
    # ---- la seccion ----
    "it_asks_the_server_for_the_decisions": (
        "var w = await open(); var out = w.calls.urls; w.done(); return out;",
        ["/api/decisiones"]),
    "header_counts_open_decisions_and_tasks": (
        "var w = await open(); var out = [txt(w, '#decs h2'), txt(w, '.dec-sub')]; w.done(); return out;",
        ["Decisiones", "5 decisiones abiertas en 3 tasks"]),  # 4 de la task 52 y 1 que se lee de la rota
    "header_uses_the_singular": (
        "var p = clone(PAYLOAD); p.tasks = [p.tasks[0]]; p.tasks[0].open = 1; p.totals = {tasks: 1, open: 1}; "
        "var w = await open({payload: p}); var out = txt(w, '.dec-sub'); w.done(); return out;",
        "1 decision abierta en 1 task"),
    "tasks_with_open_work_or_errors_come_before_finished_ones": (
        "var w = await open(); var out = qa(w, '.dec-task').map(function (e) { return e.getAttribute('data-file'); }); "
        "w.done(); return out;",
        ["52_caso.md", "54_roto.md", "53_listo.md"]),
    "card_shows_title_file_progress_bar_and_next_topic": (
        "var w = await open(); var c = card(w, '52_caso.md'); var out = [txt(w, c + '.dec-open'), txt(w, c + '.dec-file'), "
        "txt(w, c + '.dec-count'), q(w, c + '.dec-bar i').style.width, txt(w, c + '.dec-nextbtn'), "
        "txt(w, c + '.dec-next')]; w.done(); return out;",
        ["Titulo de la task", "52_caso.md", "1 de 5 decididos", "20%", "union-con-main > orden",
         "Siguiente: union-con-main > orden Unir primero o arreglar primero."]),
    "tree_lists_every_topic_in_document_order_with_its_state": (
        "var w = await open(); var c = card(w, '52_caso.md'); "
        "var nodes = qa(w, c + '.dec-node'); var out = [nodes.map(function (e) { return e.getAttribute('data-tema'); }), "
        "nodes.map(function (e) { return e.getAttribute('data-status'); })]; w.done(); return out;",
        [["union-con-main", "orden", "ubicacion", "tax-position", "ticket"],
         ["espera", "listo", "espera", "listo", "resuelto"]]),
    "each_state_is_written_in_words_next_to_its_mark": (
        "var w = await open(); var c = card(w, '52_caso.md'); var out = ['union-con-main', 'orden', 'ticket'].map(function (n) { "
        "return txt(w, c + '.dec-node[data-tema=\"' + n + '\"] > .dec-nhead .dec-mark'); }); w.done(); return out;",
        ["… Espera a sus subtemas", "▶ Para decidir ahora", "✔ Decidido"]),
    "a_resolved_topic_shows_what_was_decided": (
        "var w = await open(); var out = txt(w, card(w, '52_caso.md') + '.dec-node[data-tema=\"ticket\"] .dec-res'); "
        "w.done(); return out;",
        "Se reescribe el viernes."),
    "a_topic_settled_by_its_subtopics_says_so_and_shows_the_summary": (
        "var p = clone(PAYLOAD); var n = p.tasks[0].tree[0]; n.status = 'resuelto'; n.resolved = true; n.derived = true; "
        "n.resolution = 'orden: Se une primero.'; var w = await open({payload: p}); "
        "var head = card(w, '52_caso.md') + '.dec-node[data-tema=\"union-con-main\"] > '; "
        "var out = [txt(w, head + '.dec-nhead .dec-derived'), txt(w, head + '.dec-res'), "
        "txt(w, head + '.dec-nhead .dec-mark')]; w.done(); return out;",
        ["resumen de sus subtemas", "orden: Se une primero.", "✔ Decidido"]),
    "an_explicit_decision_has_no_summary_label": (
        "var w = await open(); var out = !!q(w, card(w, '52_caso.md') + '.dec-node[data-tema=\"ticket\"] .dec-derived'); "
        "w.done(); return out;",
        False),
    "a_finished_task_says_everything_is_decided_and_has_no_next": (
        "var w = await open(); var c = card(w, '53_listo.md'); var out = [txt(w, c + '.dec-alldone'), "
        "q(w, c).className.indexOf('dec-done') >= 0, !!q(w, c + '.dec-next'), txt(w, c + '.dec-count')]; w.done(); return out;",
        ["Todo decidido", True, False, "1 de 1 decididos"]),
    "a_broken_task_lists_its_errors_and_draws_no_tree": (
        "var w = await open(); var c = card(w, '54_roto.md'); var out = [qa(w, c + '.dec-errors li').map(function (e) { "
        "return e.textContent; }), !!q(w, c + '.dec-tree'), !!q(w, c + '.dec-alldone')]; w.done(); return out;",
        [["linea 3: <a> sin cerrar"], False, False]),
    "a_task_with_errors_never_says_everything_is_decided": (
        "var p = clone(PAYLOAD); p.tasks[2].open = 0; p.tasks[2].resolved = p.tasks[2].total; "
        "var w = await open({payload: p}); var c = card(w, '54_roto.md'); "
        "var out = [!!q(w, c + '.dec-alldone'), q(w, c).className.indexOf('dec-done') >= 0, "
        "qa(w, '.dec-task').map(function (e) { return e.getAttribute('data-file'); })]; w.done(); return out;",
        [False, False, ["52_caso.md", "54_roto.md", "53_listo.md"]]),
    "an_inconsistent_topic_is_flagged": (
        "var p = clone(PAYLOAD); p.tasks[0].tree[0].inconsistent = true; var w = await open({payload: p}); "
        "var out = txt(w, card(w, '52_caso.md') + '.dec-node[data-tema=\"union-con-main\"] > .dec-nhead .dec-warn'); "
        "w.done(); return out;",
        "resuelto con subtemas abiertos"),
    # ---- clicks ----
    "clicking_the_next_topic_opens_the_task_at_that_topic": (
        "var w = await open(); click(q(w, card(w, '52_caso.md') + '.dec-nextbtn')); var out = w.calls.notes; w.done(); return out;",
        [["52_caso.md", "orden"]]),
    "clicking_the_title_opens_the_task_without_a_topic": (
        "var w = await open(); click(q(w, card(w, '52_caso.md') + '.dec-open')); var out = w.calls.notes; w.done(); return out;",
        [["52_caso.md", None]]),
    "clicking_a_topic_name_opens_the_task_at_that_topic": (
        "var w = await open(); click(q(w, card(w, '52_caso.md') + '.dec-node[data-tema=\"tax-position\"] .dec-jump')); "
        "var out = w.calls.notes; w.done(); return out;",
        [["52_caso.md", "tax-position"]]),
    # ---- texto ajeno, vacios y fallas ----
    "text_from_the_notes_is_never_interpreted_as_html": (
        "var p = clone(PAYLOAD); p.tasks[0].title = '<img src=x onerror=\"window.PWNED=1\">'; "
        "p.tasks[0].tree[0].title = '<script>window.PWNED=1<' + '/script>'; p.tasks[1].errors = ['<b>negrita</b>']; "
        "var w = await open({payload: p}); await sleep(30); "
        "var out = [w.doc.querySelectorAll('img, script, b').length, !!window.PWNED, "
        "txt(w, card(w, '52_caso.md') + '.dec-open')]; w.done(); return out;",
        [0, False, '<img src=x onerror="window.PWNED=1">']),
    "no_tasks_says_so": (
        "var w = await open({payload: {tasks: [], totals: {tasks: 0, open: 0}}}); var out = [txt(w, '.dec-empty'), "
        "!!q(w, '.dec-sub')]; w.done(); return out;",
        ["Ninguna task tiene decisiones con etiquetas.", False]),
    "a_malformed_payload_does_not_break_the_section": (
        "var out = []; var bad = [{tasks: 'no'}, null, {}, {tasks: [{file: 'x.md', total: 0, resolved: 0, open: 0}]}]; "
        "for (var i = 0; i < bad.length; i++) { var w = await open({payload: bad[i]}); "
        "out.push(!!q(w, '#decs')); w.done(); } return out;",
        [True, True, True, True]),
    "fetch_failure_shows_the_message": (
        "var w = await open({fetchFail: true}); var out = txt(w, '.dec-error'); w.done(); return out;",
        "No se pudo leer /api/decisiones: boom"),
    # ---- ciclo de vida ----
    "showing_twice_draws_one_section": (
        "var w = await open(); await w.dec.show(); await sleep(0); var out = qa(w, '#decs').length; w.done(); return out;",
        1),
    "refresh_fetches_only_while_visible": (
        "var w = mk(); await w.dec.refresh(); var a = w.calls.fetches; await w.dec.show(); await w.dec.refresh(); "
        "var b = w.calls.fetches; w.dec.hide(); await w.dec.refresh(); var c = w.calls.fetches; w.done(); return [a, b, c];",
        [0, 2, 2]),
    "a_late_answer_does_not_draw_over_a_closed_view": (
        "var w = mk({delay: 20}); var p = w.dec.show(); w.dec.hide(); await p; await sleep(40); "
        "var out = w.doc.textContent; w.done(); return out;",
        ""),
    "refresh_redraws_with_the_new_state_without_duplicating": (
        "var w = await open(); var p = clone(PAYLOAD); p.tasks[0].resolved = 5; p.tasks[0].open = 0; "
        "w.calls.fetches = 0; var before = txt(w, card(w, '52_caso.md') + '.dec-count'); await w.dec.refresh(); await sleep(0); "
        "var out = [before, qa(w, '#decs').length, qa(w, '.dec-task').length]; w.done(); return out;",
        ["1 de 5 decididos", 1, 3]),
}


@pytest.fixture(scope="module")
def results():
    return chrome_harness.run_cases(MODULES, PRELUDE, {name: js for name, (js, _) in CASES.items()})


@pytest.mark.parametrize("name", list(CASES))
def test_decisiones_case(results, name):
    got = results[name]
    assert got["ok"], "el JS lanzo: %s" % got.get("error")
    assert got["value"] == CASES[name][1]
