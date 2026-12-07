"""Ejecuta fragmentos de JS puro (sin DOM) en Chrome headless desde pytest.

No hay Node en esta maquina. Todos los casos de un archivo de pruebas van en
UNA sola pagina (un solo arranque del navegador): cada caso es el cuerpo de
una funcion JS (async: puede usar await) que devuelve un valor JSON, y cada
prueba de pytest compara ese valor con el esperado. Los casos corren uno
tras otro, asi que pueden compartir la pagina pero no deben dejar basura.

Detalles que costaron encontrarse:
- Chrome lanzado desde Python no escribe --dump-dom a stdout en esta maquina
  (desde la consola si), asi que el resultado sale por el log de consola a un
  archivo (--enable-logging --log-file) y se lee de ahi.
- La pagina se arma con el JS inline y vive bajo %TEMP%: un <script src> a un
  archivo dentro de OneDrive dejaba a Chrome sin salida.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import pytest

CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    shutil.which("chrome") or "",
    shutil.which("google-chrome") or "",
]
CHROME = next((c for c in CHROME_CANDIDATES if c and Path(c).exists()), None)

HARNESS = """<!doctype html><meta charset="utf-8"><pre id="out"></pre>
{modules}
<script>
{prelude}
var CASES = {{
{cases}
}};
var results = {{}};
(async function () {{
  var names = Object.keys(CASES);
  for (var i = 0; i < names.length; i++) {{
    try {{ results[names[i]] = {{ok: true, value: await CASES[names[i]]()}}; }}
    catch (e) {{ results[names[i]] = {{ok: false, error: String(e)}}; }}
  }}
  console.log("HARNESSRESULT:" + JSON.stringify(results));
}})();
</script>
"""


def run_cases(module_paths, prelude, cases):
    """module_paths: archivos .js a cargar antes; cases: nombre -> cuerpo JS que hace `return`."""
    if CHROME is None:
        pytest.skip("Chrome no encontrado (definir CHROME_PATH)")
    cases_js = ",\n".join("  %s: async function () { %s }" % (json.dumps(name), js) for name, js in cases.items())
    modules_js = "\n".join("<script>\n%s\n</script>" % Path(p).read_text(encoding="utf-8")
                           for p in module_paths)
    work = Path(tempfile.gettempdir()) / ("harness_" + uuid.uuid4().hex[:8])
    work.mkdir()
    try:
        page = work / "harness.html"
        page.write_text(HARNESS.format(modules=modules_js, prelude=prelude, cases=cases_js), encoding="utf-8")
        log = work / "chrome.log"
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
             "--enable-logging", "--v=0", "--log-file=" + str(log),
             "--user-data-dir=" + str(work / "profile"),
             "--virtual-time-budget=20000",  # sin esto Chrome sale al cargar y corta los await pendientes
             "--dump-dom", page.as_uri()],
            capture_output=True, text=True, timeout=90,
        )
        text, deadline = "", time.time() + 15
        while time.time() < deadline:
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            m = re.search(r'CONSOLE:\d+\] "HARNESSRESULT:(.*)", source:', text)
            if m:
                return json.loads(m.group(1))
            time.sleep(0.3)
        pytest.fail("el arnes no escribio resultados; log:\n" + text[-800:])
    finally:
        shutil.rmtree(work, ignore_errors=True)
