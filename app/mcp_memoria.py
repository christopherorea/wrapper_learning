#!/usr/bin/env python3
"""Servidor MCP (stdio y HTTP) de memoria a largo plazo: da al agente acceso a las colecciones del lector.yaml.

Solo usa la biblioteca estandar (mas el lector de configuracion del proyecto), sin el SDK de mcp.
Herramientas:
  listar(coleccion?)                        indice: ruta, titulo y primera linea de cada archivo
  buscar(texto, coleccion?)                 fragmentos que contienen el texto
  leer(coleccion, ruta)                     contenido de un archivo (recortado a MAX_LEER caracteres)
  escribir(coleccion, ruta, contenido, ...) crea o sobrescribe un archivo dentro de una coleccion
  editar(coleccion, ruta, ...)              edita o agrega texto a un archivo existente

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
MAX_LEER = 6000
MAX_RESULTADOS = 10
MAX_TITULO = 70
MAX_SKILL_DESC = 100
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


def titulo_archivo(ruta):
    """Primer encabezado markdown (o nombre del archivo), recortado."""
    titulo = ruta.stem
    try:
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            t = linea.strip()
            if not t:
                continue
            if t.startswith("#"):
                titulo = t.lstrip("# ").strip()
            break
    except OSError:
        pass
    return titulo[:MAX_TITULO] + ("..." if len(titulo) > MAX_TITULO else "")


def elegir(cfg, id_):
    if not id_:
        return list(cfg.colecciones)
    sel = [c for c in cfg.colecciones if c.id == id_]
    if not sel:
        raise ValueError("coleccion desconocida: %r. Disponibles: %s" % (id_, ", ".join(c.id for c in cfg.colecciones)))
    return sel


def herramienta_listar(cfg, args):
    filtro = (args.get("filtro") or "").strip().lower()
    salida = []
    for col in elegir(cfg, args.get("coleccion")):
        items = []
        raiz = col.ruta.resolve()
        for p in archivos(col):
            rel = p.relative_to(raiz).as_posix()
            titulo = titulo_archivo(p)
            if filtro and filtro not in rel.lower() and filtro not in titulo.lower():
                continue
            items.append("- %s | %s" % (rel, titulo))
        if items:
            salida.append("## %s (%s)" % (col.titulo, col.id))
            salida.extend(items)
    return "\n".join(salida) or "(vacio)"


def herramienta_buscar(cfg, args):
    texto = (args.get("texto") or "").strip().lower()
    if not texto:
        raise ValueError("texto es obligatorio")
    limite = min(max(int(args.get("limite") or MAX_RESULTADOS), 1), 30)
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
                    salida.append("%s/%s:%d: %s" % (col.id, p.relative_to(raiz).as_posix(), n, linea.strip()[:120]))
                    if len(salida) >= limite:
                        return "\n".join(salida) + "\n(recortado a %d)" % limite
    return "\n".join(salida) or "sin resultados"


def _resolver_destino(cfg, args):
    col = elegir(cfg, args.get("coleccion"))
    if len(col) != 1:
        raise ValueError("coleccion es obligatoria")
    ruta_rel = (args.get("ruta") or "").strip()
    if not ruta_rel:
        raise ValueError("ruta es obligatoria")
    raiz = col[0].ruta.resolve()
    destino = (raiz / ruta_rel).resolve()
    if raiz not in destino.parents:
        raise ValueError("ruta fuera de la coleccion")
    if destino.suffix.lower() not in EXTENSIONES:
        raise ValueError("extension no permitida (%s); usa: %s" % (destino.suffix or "sin extension", ", ".join(sorted(EXTENSIONES))))
    return col[0], raiz, destino


def herramienta_leer(cfg, args):
    _col, _raiz, destino = _resolver_destino(cfg, args)
    if not destino.is_file():
        raise ValueError("archivo no encontrado: %s" % args.get("ruta"))
    todas = destino.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(todas)
    inicio = max(int(args.get("inicio") or 1), 1)
    lineas_max = args.get("lineas")
    fin = total if lineas_max is None else min(total, inicio - 1 + max(int(lineas_max), 1))
    seleccion = todas[inicio - 1:fin]

    acum, salida = 0, []
    ultima = inicio - 1
    for offset, linea in enumerate(seleccion):
        if salida and acum + len(linea) + 1 > MAX_LEER:
            break
        salida.append(linea)
        acum += len(linea) + 1
        ultima = inicio + offset

    texto = "\n".join(salida)
    if ultima < total:
        texto += "\n\n[mostradas lineas %d-%d de %d; usa inicio=%d para continuar]" % (inicio, ultima, total, ultima + 1)
    return texto


def herramienta_escribir(cfg, args):
    col, raiz, destino = _resolver_destino(cfg, args)
    contenido = args.get("contenido")
    if contenido is None or not isinstance(contenido, str):
        raise ValueError("contenido es obligatorio")
    sobrescribir = bool(args.get("sobrescribir", False))
    if destino.exists() and not sobrescribir:
        rel = destino.relative_to(raiz).as_posix()
        raise ValueError("el archivo ya existe: %s/%s (usa sobrescribir=true o editar)" % (col.id, rel))
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(contenido, encoding="utf-8")
    rel = destino.relative_to(raiz).as_posix()
    lineas = len(contenido.splitlines())
    return "Escrito: %s/%s (%d caracteres, %d lineas)" % (col.id, rel, len(contenido), lineas)


def _aplicar_reemplazo(texto, buscar, reemplazar, reemplazar_todo):
    if not buscar:
        raise ValueError("buscar no puede estar vacio")
    conteo = texto.count(buscar)
    if conteo == 0:
        raise ValueError("texto a buscar no encontrado: %r" % buscar[:80])
    if conteo > 1 and not reemplazar_todo:
        raise ValueError("texto a buscar aparece %d veces; hazlo mas especifico o usa reemplazar_todo=true" % conteo)
    return texto.replace(buscar, reemplazar) if reemplazar_todo else texto.replace(buscar, reemplazar, 1)


def herramienta_editar(cfg, args):
    col, raiz, destino = _resolver_destino(cfg, args)
    if not destino.is_file():
        raise ValueError("archivo no encontrado: %s" % args.get("ruta"))
    texto = destino.read_text(encoding="utf-8", errors="replace")
    cambios = args.get("cambios")
    buscar = args.get("buscar")
    agregar = args.get("agregar")
    reemplazar_todo = bool(args.get("reemplazar_todo", False))

    if cambios is None and buscar is None and agregar is None:
        raise ValueError("indica 'buscar'+'reemplazar', 'cambios', o 'agregar'")

    nuevo = texto
    aplicados = 0
    if cambios is not None:
        if not isinstance(cambios, list) or not cambios:
            raise ValueError("cambios debe ser una lista no vacia de {buscar, reemplazar}")
        for c in cambios:
            if not isinstance(c, dict) or "buscar" not in c or "reemplazar" not in c:
                raise ValueError("cada cambio requiere 'buscar' y 'reemplazar'")
            nuevo = _aplicar_reemplazo(nuevo, c["buscar"], c["reemplazar"], reemplazar_todo)
            aplicados += 1
    if buscar is not None:
        reemplazar = args.get("reemplazar")
        if reemplazar is None:
            raise ValueError("reemplazar es obligatorio cuando se usa buscar")
        nuevo = _aplicar_reemplazo(nuevo, buscar, reemplazar, reemplazar_todo)
        aplicados += 1
    if agregar is not None:
        if not isinstance(agregar, str) or not agregar:
            raise ValueError("agregar debe ser un texto no vacio")
        sep = "" if (not nuevo or nuevo.endswith("\n")) else "\n"
        nuevo = nuevo + sep + agregar
        aplicados += 1

    destino.write_text(nuevo, encoding="utf-8")
    rel = destino.relative_to(raiz).as_posix()
    return "Editado: %s/%s (%d cambio(s), %d caracteres)" % (col.id, rel, aplicados, len(nuevo))


def _rutas_texto(cfg=None):
    cmd = [sys.executable, str(RAIZ / "exec.py"), "rutas"]
    if cfg is not None and getattr(cfg, "archivo", None):
        cmd += ["--config", str(cfg.archivo)]
    hecho = subprocess.run(cmd, cwd=str(RAIZ),
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
    texto = (hecho.stdout or hecho.stderr).strip()
    return texto + "\nNOTA MCP: Estas rutas son internas del servidor. Para leer, crear o editar usa las herramientas MCP (leer, escribir, editar) con 'coleccion' y 'ruta' relativa; NO uses el editor local sobre estas rutas."


def _frontmatter(texto):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", texto, re.S)
    campos = {}
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                k, v = linea.split(":", 1)
                campos[k.strip()] = v.strip()
    return campos


def _resumen_skill(desc):
    desc = (desc or "").strip()
    if len(desc) <= MAX_SKILL_DESC:
        return desc
    corte = desc[:MAX_SKILL_DESC].rsplit(" ", 1)[0]
    return (corte or desc[:MAX_SKILL_DESC]) + "..."


def herramienta_skills_listar(cfg, args):
    salida = []
    for d in sorted(p for p in SKILLS.glob("*") if (p / "SKILL.md").is_file()):
        fm = _frontmatter((d / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
        salida.append("- %s: %s" % (d.name, _resumen_skill(fm.get("description", ""))))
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
    "rutas": (herramienta_rutas, "Mapa de ubicaciones (referencia interna; para operar archivos usa leer/escribir/editar del MCP).", {}, []),
    "verificar_numeracion": (herramienta_verificar_numeracion,
                             "Revisa la numeracion de una task o nota (.md) o de una carpeta. Ruta relativa a una coleccion.",
                             {"ruta": {"type": "string"}}, ["ruta"]),
    "listar": (herramienta_listar, "Indice compacto (ruta | titulo). Usa 'coleccion' y 'filtro' para ahorrar tokens.",
               {"coleccion": {"type": "string", "description": "id de la coleccion (opcional)"},
                "filtro": {"type": "string", "description": "texto para filtrar por nombre o titulo (opcional)"}}, []),
    "buscar": (herramienta_buscar, "Busca texto y devuelve coleccion/ruta:linea: fragmento.",
               {"texto": {"type": "string"}, "coleccion": {"type": "string"},
                "limite": {"type": "integer", "description": "maximo de resultados (defecto 10)"}}, ["texto"]),
    "leer": (herramienta_leer, "Lee un archivo de una coleccion (soporta inicio y lineas para leer solo un tramo).",
             {"coleccion": {"type": "string"}, "ruta": {"type": "string"},
              "inicio": {"type": "integer", "description": "linea inicial 1-based (opcional)"},
              "lineas": {"type": "integer", "description": "cantidad de lineas a leer (opcional)"}}, ["coleccion", "ruta"]),
    "escribir": (herramienta_escribir,
                 "Crea o sobrescribe un archivo (.md, .html, .txt) dentro de una coleccion. Ideal para redactar primero el borrador y luego estilizarlo con editar.",
                 {"coleccion": {"type": "string"},
                  "ruta": {"type": "string"},
                  "contenido": {"type": "string"},
                  "sobrescribir": {"type": "boolean", "description": "true para sobrescribir si ya existe (por defecto false)"}},
                 ["coleccion", "ruta", "contenido"]),
    "editar": (herramienta_editar,
               "Edita un archivo existente en una coleccion: reemplaza texto ('buscar'+'reemplazar' o lista 'cambios') y/o agrega al final ('agregar').",
               {"coleccion": {"type": "string"},
                "ruta": {"type": "string"},
                "buscar": {"type": "string"},
                "reemplazar": {"type": "string"},
                "reemplazar_todo": {"type": "boolean"},
                "cambios": {"type": "array", "items": {"type": "object", "properties": {"buscar": {"type": "string"}, "reemplazar": {"type": "string"}}, "required": ["buscar", "reemplazar"]}},
                "agregar": {"type": "string"}},
               ["coleccion", "ruta"]),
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
