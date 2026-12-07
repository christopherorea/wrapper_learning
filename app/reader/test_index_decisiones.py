"""Pruebas de integracion de index.html con las decisiones: la pagina real, en Chrome, con un servidor simulado.

Las demas pruebas del lector cubren modulos sueltos. Esta cubre el pegamento que vive dentro de index.html:
  - el renderer de markdown dibuja las etiquetas <tema> ... </tema> como cajas anidadas, y deja intactas las
    que estan en un bloque de codigo, las que cierran sin abrir y las que quedan abiertas;
  - el boton Decisiones abre la seccion, un clic en "siguiente" abre la task en ese tema, el segundo clic del
    boton vuelve a la nota, y Decisiones y Dominio no se muestran a la vez;
  - la vista se recuerda entre recargas.

La pagina se copia a una carpeta temporal (un <script src> dentro de OneDrive dejaba a Chrome sin salida), se le
antepone un fetch falso con los datos de abajo y se le pospone un guion que hace los clicks y devuelve lo que ve.
READER_INDEX apunta a una copia de index.html con un defecto metido a proposito, para comprobar que da rojo.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import chrome_harness  # noqa: E402
import decisiones as D  # noqa: E402

INDEX = Path(os.environ.get("READER_INDEX", HERE / "index.html"))

NOTE = """# Titulo de la task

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
STRAY = "# Suelta\n\n</x>\n\nTexto.\n\n<a>\nSin cerrar.\n"
AFTER_LIST = "# Lista\n\n- item uno\n<a>\nPregunta.\n</a>\n"
IN_CODE = "# Codigo\n\n```\n<a>\nejemplo\n</a>\n```\n"
TASKS = {"52_caso.md": NOTE, "53_suelta.md": STRAY, "54_lista.md": AFTER_LIST, "55_codigo.md": IN_CODE}


def _decisions_payload():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "tasks"
        folder.mkdir()
        (folder / "52_caso.md").write_text(NOTE, encoding="utf-8")
        return D.build_payload(tmp)


def _safe(obj):
    return json.dumps(obj).replace("</", "<\\/")


def _stub(seed_state):
    data = {"generated_at": "2026-10-26 10:00:00", "notes": [], "pres": [], "notes_html": [], "tasks_html": [],
            "pres_html": [], "tasks": [{"name": n, "content": c} for n, c in TASKS.items()]}
    knowhow = {"available": False, "errors": [], "generated_at": "", "files": [], "meta": {}, "concepts": [],
               "domains": [], "overall": {}, "corpus": {}, "reading_list": [], "work_notes": []}
    # el tiempo virtual de Chrome no produce cuadros de animacion: sin esto un requestAnimationFrame pedido
    # tras el arranque nunca corre, y el salto al tema (que espera dos cuadros) no se podria ver
    return ("<script>\n"
            "window.requestAnimationFrame = function (cb) { return setTimeout(function () { cb(performance.now()); }, 0); };\n"
            "var STUB = {'/api/data': %s, '/api/version': {version: 'v1'}, '/api/decisiones': %s, '/api/knowhow': %s};\n"
            "window.fetch = function (url) { var k = String(url).split('?')[0]; "
            "return k in STUB ? Promise.resolve({ok: true, status: 200, json: function () { return Promise.resolve(k === '/api/version' ? {version: window.__ver || 'v1'} : STUB[k]); }}) "
            ": Promise.resolve({ok: false, status: 404, json: function () { return Promise.resolve({}); }}); };\n"
            "%s</script>\n") % (_safe(data), _safe(_decisions_payload()), _safe(knowhow),
                                ("try { localStorage.setItem('reader-ui-state', %s); } catch (e) {}\n" % json.dumps(
                                    json.dumps(seed_state))) if seed_state else "try { localStorage.clear(); } catch (e) {}\n")


DRIVER = r"""
<script>
(async function () {
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function q(s) { return document.querySelector(s); }
  function qa(s) { return Array.prototype.slice.call(document.querySelectorAll(s)); }
  function txt(s) { var e = q(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; }
  function openTask(name) {
    var b = qa('#list-tasks .file-item').filter(function (x) { return x.textContent === name; })[0];
    if (!b) throw new Error('no esta la task ' + name);
    b.click();
  }
  var R = {};
  var pageErrors = []; window.addEventListener('error', function (e) { pageErrors.push(String(e.message)); });
  await sleep(300);
  var jumps = [];
  var realScroll = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function () { jumps.push(this.getAttribute('data-tema')); };

  if (SEEDED) {
    R.seeded_view = [!!q('#decs'), q('main').className.indexOf('dec-view') >= 0];
    console.log('HARNESSRESULT:' + JSON.stringify(R));
    return;
  }

  openTask('52_caso.md'); await sleep(50);
  R.boxes = qa('#doc .tema').length;
  R.resolved_boxes = qa('#doc .tema-res').length;
  R.names = qa('#doc .tema-name').map(function (e) { return e.textContent; });
  R.nesting = [q('#doc .tema[data-tema="orden"]').parentElement.closest('.tema').getAttribute('data-tema'),
               q('#doc .tema[data-tema="tax-position"]').parentElement.closest('.tema').getAttribute('data-tema'),
               q('#doc .tema[data-tema="union-con-main"]').parentElement.closest('.tema')];
  R.question = txt('#doc .tema[data-tema="orden"] > p:nth-of-type(2)');
  R.decision = txt('#doc .tema-res p:nth-of-type(2)');
  var body = q('#doc').textContent;
  R.no_raw_tags = [body.indexOf('<orden>') >= 0, body.indexOf('</orden>') >= 0, body.indexOf('TEMAMARK') >= 0];
  R.reads_names_and_questions = qa('#doc p').map(function (e) { return e.textContent.trim(); }).slice(0, 4);

  openTask('53_suelta.md'); await sleep(50);
  R.stray = [qa('#doc p').map(function (e) { return e.textContent; }), qa('#doc .tema').length, txt('#doc .tema')];
  openTask('54_lista.md'); await sleep(50);
  R.after_list = [qa('#doc li').length, txt('#doc li'), qa('#doc .tema').length, txt('#doc .tema p:nth-of-type(2)')];
  openTask('55_codigo.md'); await sleep(50);
  R.in_code = [qa('#doc .tema').length, txt('#doc pre code')];

  openTask('52_caso.md'); await sleep(50);
  q('#btn-decisiones').click(); await sleep(100);
  R.section = [!!q('#decs'), qa('.dec-task').length, txt('.dec-count'), q('main').className.indexOf('dec-view') >= 0,
               q('#btn-decisiones').className.indexOf('on') >= 0, txt('#current-file')];

  function savedView() { try { return JSON.parse(localStorage.getItem('reader-ui-state') || '{}').lastView || null; } catch (e) { return 'ilegible'; } }
  var viewInSection = savedView();
  q(".dec-nextbtn").click(); await sleep(150);
  R.saved_view = [viewInSection, savedView()];
  R.next_opens_the_task = [q('main').className.indexOf('dec-view') >= 0, txt('#current-file'), qa('#doc .tema').length,
                           jumps, q('#btn-decisiones').className.indexOf('on') >= 0];

  q('#btn-decisiones').click(); await sleep(100);
  q('#btn-decisiones').click(); await sleep(100);
  R.second_click_returns = [q('main').className.indexOf('dec-view') >= 0, !!q('#decs'), qa('#doc .tema').length];

  q('#btn-decisiones').click(); await sleep(100);
  q('#btn-dashboard').click(); await sleep(150);
  R.exclusive = [q('main').className.indexOf('dec-view') >= 0, q('main').className.indexOf('dash-view') >= 0,
                 q('#btn-decisiones').className.indexOf('on') >= 0, q('#btn-dashboard').className.indexOf('on') >= 0];
  q('#btn-decisiones').click(); await sleep(100);
  R.exclusive_back = [q('main').className.indexOf('dec-view') >= 0, q('main').className.indexOf('dash-view') >= 0,
                      q('#btn-dashboard').className.indexOf('on') >= 0, !!q('#decs')];
  // la huella de /api/version cambia (alguien resolvio una decision en el archivo): la seccion se redibuja sola
  var beforeLive = txt('.dec-count');
  window.__ver = 'v2';
  STUB['/api/decisiones'].tasks[0].resolved = 3; STUB['/api/decisiones'].tasks[0].open = 2;
  await sleep(3600);
  R.live_refresh = [beforeLive, txt('.dec-count'), qa('#decs').length];
  Element.prototype.scrollIntoView = realScroll;
  R.page_errors = pageErrors;
  console.log('HARNESSRESULT:' + JSON.stringify(R));
})().catch(function (e) { console.log('HARNESSRESULT:' + JSON.stringify({driver_error: String(e)})); });
</script>
"""


def _run_page(seed_state=None):
    if chrome_harness.CHROME is None:
        pytest.skip("Chrome no encontrado (definir CHROME_PATH)")
    work = Path(tempfile.gettempdir()) / ("index_" + uuid.uuid4().hex[:8])
    work.mkdir()
    try:
        for js in HERE.glob("*.js"):
            shutil.copy(js, work / js.name)
        shutil.copytree(HERE / "vendor", work / "vendor")
        html = INDEX.read_text(encoding="utf-8")
        html = html.replace("<head>", "<head>\n" + _stub(seed_state), 1)
        html = html.replace("</body>", "<script>var SEEDED = %s;</script>\n%s</body>" % (
            "true" if seed_state else "false", DRIVER), 1)
        (work / "index.html").write_text(html, encoding="utf-8")
        log = work / "chrome.log"
        subprocess.run(
            [chrome_harness.CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--enable-logging", "--v=0",
             "--log-file=" + str(log), "--user-data-dir=" + str(work / "profile"), "--virtual-time-budget=20000",
             "--dump-dom", (work / "index.html").as_uri()],
            capture_output=True, text=True, timeout=90)
        text, deadline = "", time.time() + 20
        while time.time() < deadline:
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            m = re.search(r'CONSOLE:\d+\] "HARNESSRESULT:(.*)", source:', text)
            if m:
                return json.loads(m.group(1))
            time.sleep(0.3)
        pytest.fail("la pagina no devolvio resultados; log:\n" + text[-1200:])
    finally:
        shutil.rmtree(work, ignore_errors=True)


@pytest.fixture(scope="module")
def page():
    out = _run_page()
    assert "driver_error" not in out, out.get("driver_error")
    return out


@pytest.fixture(scope="module")
def seeded():
    return _run_page({"lastView": "dec"})


EXPECTED = {
    "page_errors": [],
    "boxes": 5,
    "resolved_boxes": 1,
    "names": ["Union con main", "Orden", "Ubicacion", "Tax position", "Ticket"],
    "nesting": ["union-con-main", "ubicacion", None],
    "question": "Unir primero o arreglar primero.",
    "decision": "Se reescribe el viernes.",
    "no_raw_tags": [False, False, False],
    "reads_names_and_questions": ["Union con main", "Como llevar la rama al dia con main.", "Orden",
                                  "Unir primero o arreglar primero."],
    "stray": [["</x>", "Texto.", "A", "Sin cerrar."], 1, "A Sin cerrar."],
    "after_list": [1, "item uno", 1, "Pregunta."],
    "in_code": [0, "<a> ejemplo </a>"],
    "section": [True, 1, "1 de 5 decididos", True, True, "(decisiones) Que falta decidir por task"],
    "next_opens_the_task": [False, "(tasks) 52_caso.md", 5, ["orden"], False],
    "second_click_returns": [False, False, 5],
    "exclusive": [False, True, False, True],
    "exclusive_back": [True, False, False, True],
    "live_refresh": ["1 de 5 decididos", "3 de 5 decididos", 1],
    "saved_view": ["dec", "doc"],
}


@pytest.mark.parametrize("name", list(EXPECTED))
def test_index_case(page, name):
    got = page[name]
    if name == "in_code":  # el bloque de codigo conserva el texto tal cual, con sus saltos de linea
        assert got[0] == 0 and "<a>" in got[1] and "ejemplo" in got[1] and "</a>" in got[1]
    else:
        assert got == EXPECTED[name]


def test_the_last_view_is_restored_after_a_reload(seeded):
    assert seeded["seeded_view"] == [True, True]
