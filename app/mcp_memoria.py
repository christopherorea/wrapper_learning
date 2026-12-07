#!/usr/bin/env python3
"""Servidor MCP (stdio) de memoria a largo plazo: da al agente acceso a las colecciones del lector.yaml.

Solo usa la biblioteca estandar (mas el lector de configuracion del proyecto), sin el SDK de mcp.
Fase 1: solo lectura. Herramientas:
  listar(coleccion?)            indice: ruta, titulo y primera linea de cada archivo
  buscar(texto, coleccion?)     fragmentos que contienen el texto
  leer(coleccion, ruta)         contenido de un archivo (recortado a MAX_LEER caracteres)

Uso:  python app/mcp_memoria.py [--config lector.yaml]
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
SKILLS = Path(os.environ.get("SKILLS_DIR") or RAIZ.parent / "skills")
sys.path.insert(0, str(AQUI))
import configuracion as C  # noqa: E402

EXTENSIONES = {".md", ".html", ".txt"}
MAX_LEER = 12000
MAX_RESULTADOS = 15
VERSION_PROTOCOLO = "2024-11-05"


def cargar_config(argv):
    if "--config" in argv:
        ruta = argv[argv.index("--config") + 1]
    else:
        ruta = str(AQUI.parent / "lector.yaml")
    return C.cargar(ruta)


def archivos(coleccion):
    raiz = coleccion.ruta.resolve()
    if not raiz.is_dir():
        return []
    return sorted(p for p in raiz.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONES)


def resumen(ruta):
    """Titulo (primer encabezado) y primera linea de texto."""
    titulo, primera = ruta.stem, ""
    try:
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            t = linea.strip()
            if not t:
                continue
            if t.startswith("#") and titulo == ruta.stem:
                titulo = t.lstrip("# ").strip()
            elif not t.startswith("#"):
                primera = t[:160]
                break
    except OSError:
        pass
    return titulo, primera


def elegir(cfg, id_):
    if not id_:
        return list(cfg.colecciones)
    sel = [c for c in cfg.colecciones if c.id == id_]
    if not sel:
        raise ValueError("coleccion desconocida: %r. Disponibles: %s" % (id_, ", ".join(c.id for c in cfg.colecciones)))
    return sel


def herramienta_listar(cfg, args):
    salida = []
    for col in elegir(cfg, args.get("coleccion")):
        salida.append("## %s (%s)" % (col.titulo, col.id))
        for p in archivos(col):
            titulo, primera = resumen(p)
            rel = p.relative_to(col.ruta.resolve()).as_posix()
            salida.append("- %s | %s | %s" % (rel, titulo, primera))
    return "\n".join(salida) or "(vacio)"


def herramienta_buscar(cfg, args):
    texto = (args.get("texto") or "").strip().lower()
    if not texto:
        raise ValueError("texto es obligatorio")
    salida = []
    for col in elegir(cfg, args.get("coleccion")):
        raiz = col.ruta.resolve()
        for p in archivos(col):
            try:
                lineas = p.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for n, linea in enumerate(lineas, 1):
                if texto in linea.lower():
                    salida.append("%s/%s:%d: %s" % (col.id, p.relative_to(raiz).as_posix(), n, linea.strip()[:200]))
                    if len(salida) >= MAX_RESULTADOS:
                        return "\n".join(salida) + "\n(resultados recortados)"
    return "\n".join(salida) or "sin resultados"


def herramienta_leer(cfg, args):
    col = elegir(cfg, args.get("coleccion"))
    if len(col) != 1:
        raise ValueError("coleccion es obligatoria")
    raiz = col[0].ruta.resolve()
    destino = (raiz / (args.get("ruta") or "")).resolve()
    if raiz != destino and raiz not in destino.parents:
        raise ValueError("ruta fuera de la coleccion")
    if not destino.is_file() or destino.suffix.lower() not in EXTENSIONES:
        raise ValueError("archivo no encontrado: %s" % args.get("ruta"))
    texto = destino.read_text(encoding="utf-8", errors="replace")
    if len(texto) > MAX_LEER:
        texto = texto[:MAX_LEER] + "\n\n[recortado: %d caracteres mas]" % (len(texto) - MAX_LEER)
    return texto


def _rutas_texto(cfg=None):
    cmd = [sys.executable, str(RAIZ / "exec.py"), "rutas"]
    if cfg is not None and getattr(cfg, "archivo", None):
        cmd += ["--config", str(cfg.archivo)]
    hecho = subprocess.run(cmd, cwd=str(RAIZ),
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
    return (hecho.stdout or hecho.stderr).strip()


def _frontmatter(texto):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", texto, re.S)
    campos = {}
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                k, v = linea.split(":", 1)
                campos[k.strip()] = v.strip()
    return campos


def herramienta_skills_listar(cfg, args):
    salida = []
    for d in sorted(p for p in SKILLS.glob("*") if (p / "SKILL.md").is_file()):
        fm = _frontmatter((d / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
        salida.append("- %s: %s" % (d.name, fm.get("description", "")))
    return "\n".join(salida) or "(sin skills en %s)" % SKILLS


def herramienta_skill_cargar(cfg, args):
    nombre = (args.get("nombre") or "").strip()
    d = (SKILLS / nombre).resolve()
    if not nombre or SKILLS.resolve() not in d.parents or not (d / "SKILL.md").is_file():
        raise ValueError("skill desconocida: %r. Usa skills_listar." % nombre)
    texto = (d / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    texto = re.sub(r"^---\r?\n.*?\r?\n---\r?\n", "", texto, count=1, flags=re.S)
    # inyeccion de Claude Code (una linea !`...exec.py rutas`): aqui se pega el resultado
    texto = re.sub(r"^!`[^`]*exec\.py\"? rutas`[ \t]*$", lambda _m: _rutas_texto(cfg), texto, flags=re.M)
    texto = texto.replace("${CLAUDE_SKILL_DIR}", str(d)).replace("${CLAUDE_PROJECT_DIR}", str(RAIZ))
    extra = [p.name for p in d.iterdir() if p.is_file() and p.name != "SKILL.md" and not p.name.startswith("test_")]
    if extra:
        texto += "\n\n[archivos de la skill: %s]" % ", ".join(extra)
    return texto


def herramienta_rutas(cfg, args):
    return _rutas_texto(cfg)


def herramienta_verificar_numeracion(cfg, args):
    ruta = (args.get("ruta") or "").strip()
    destino = None
    for col in cfg.colecciones:
        raiz = col.ruta.resolve()
        cand = (raiz / ruta).resolve()
        if cand.exists() and (cand == raiz or raiz in cand.parents):
            destino = cand
            break
    if destino is None:
        raise ValueError("ruta inexistente o fuera de las colecciones: %s" % ruta)
    script = SKILLS / "task-workflow" / "check_numeracion.py"
    hecho = subprocess.run([sys.executable, str(script), str(destino)], capture_output=True, text=True,
                           encoding="utf-8", timeout=30)
    return ((hecho.stdout or "") + (hecho.stderr or "")).strip() + "\n(exit %d)" % hecho.returncode


HERRAMIENTAS = {
    "skills_listar": (herramienta_skills_listar, "Lista las skills de metodologia (nombre y descripcion).", {}, []),
    "skill_cargar": (herramienta_skill_cargar, "Devuelve las instrucciones completas de una skill. Cargala solo cuando la vayas a seguir.",
                     {"nombre": {"type": "string"}}, ["nombre"]),
    "rutas": (herramienta_rutas, "Mapa de donde vive cada cosa (tasks, notas, metodologia, indice) segun lector.yaml.", {}, []),
    "verificar_numeracion": (herramienta_verificar_numeracion,
                             "Revisa la numeracion de una task o nota (.md) o de una carpeta. Ruta relativa a una coleccion.",
                             {"ruta": {"type": "string"}}, ["ruta"]),
    "listar": (herramienta_listar, "Indice de notas y tasks (ruta, titulo, primera linea). Usalo primero, antes de leer.",
               {"coleccion": {"type": "string", "description": "id de la coleccion (opcional)"}}, []),
    "buscar": (herramienta_buscar, "Busca texto en notas y tasks y devuelve coleccion/ruta:linea: fragmento.",
               {"texto": {"type": "string"}, "coleccion": {"type": "string"}}, ["texto"]),
    "leer": (herramienta_leer, "Lee un archivo de una coleccion. ruta es relativa a la coleccion, como la devuelve listar.",
             {"coleccion": {"type": "string"}, "ruta": {"type": "string"}}, ["coleccion", "ruta"]),
}


def definiciones():
    return [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r}}
            for n, (_f, d, p, r) in HERRAMIENTAS.items()]


def manejar(cfg, msg):
    """Devuelve la respuesta JSON-RPC, o None si es una notificacion."""
    metodo, id_ = msg.get("method"), msg.get("id")
    if id_ is None:
        return None
    try:
        if metodo == "initialize":
            res = {"protocolVersion": VERSION_PROTOCOLO, "capabilities": {"tools": {}},
                   "serverInfo": {"name": "memoria-lector", "version": "0.1.0"}}
        elif metodo == "ping":
            res = {}
        elif metodo == "tools/list":
            res = {"tools": definiciones()}
        elif metodo == "tools/call":
            p = msg.get("params") or {}
            if p.get("name") not in HERRAMIENTAS:
                return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32602, "message": "herramienta desconocida"}}
            try:
                texto = HERRAMIENTAS[p["name"]][0](cfg, p.get("arguments") or {})
                res = {"content": [{"type": "text", "text": texto}]}
            except (ValueError, OSError) as e:
                res = {"content": [{"type": "text", "text": "Error: %s" % e}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": "metodo no soportado"}}
    except Exception as e:  # nunca tumbar el servidor
        return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32603, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": id_, "result": res}


def correr_stdio(cfg):
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for linea in sys.stdin:
        linea = linea.strip()
        if not linea:
            continue
        try:
            msg = json.loads(linea)
        except json.JSONDecodeError:
            continue
        resp = manejar(cfg, msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def crear_app_http(cfg):
    from flask import Flask, Response, request

    app = Flask(__name__)

    @app.get("/")
    def index():
        return {"status": "ok", "server": "memoria-lector", "mcp": "/mcp", "health": "/health"}, 200

    @app.get("/health")
    def health():
        return {"status": "ok", "server": "memoria-lector"}, 200

    @app.route("/mcp", methods=["POST", "GET", "DELETE"])
    def mcp_endpoint():
        if request.method == "GET":
            return Response("SSE no habilitado; usa POST /mcp", status=405)
        if request.method == "DELETE":
            return Response(status=204)
        payload = request.get_json(silent=True)
        if payload is None:
            return Response(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON invalido"}}),
                status=400, mimetype="application/json",
            )
        if isinstance(payload, list):
            resps = [r for r in (manejar(cfg, m) for m in payload if isinstance(m, dict)) if r is not None]
            if not resps:
                return Response(status=202)
            return Response(json.dumps(resps, ensure_ascii=False), status=200, mimetype="application/json")
        if not isinstance(payload, dict):
            return Response(status=400)
        resp = manejar(cfg, payload)
        if resp is None:
            return Response(status=202)
        return Response(json.dumps(resp, ensure_ascii=False), status=200, mimetype="application/json")

    return app


def main(argv):
    cfg = cargar_config(argv)
    usar_http = "--http" in argv or (
        "--stdio" not in argv and os.environ.get("MCP_TRANSPORT", "").lower() == "http"
    )
    if usar_http:
        host = os.environ.get("HOST", "0.0.0.0")
        port = int(os.environ.get("PORT", "8001"))
        crear_app_http(cfg).run(host=host, port=port, threaded=True)
    else:
        correr_stdio(cfg)


if __name__ == "__main__":
    main(sys.argv[1:])
