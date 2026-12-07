#!/usr/bin/env python3
"""Las decisiones de una task como etiquetas anidadas, y la pila para irlas resolviendo.

Formato (el nombre de la etiqueta es el nombre del tema; cada etiqueta va sola en su linea):

    <tema>
    Esto es lo que hay que decidir
       <subtema>
       subdecision
       </subtema>
       <resuelto>
       texto de lo decidido
       </resuelto>
    </tema>

Un tema sin <resuelto> esta abierto. <resuelto> es la unica etiqueta reservada. La pila entrega
primero la subdecision mas profunda cuyas hijas ya estan resueltas; al resolverla, su padre pasa
a ser la siguiente. Nada se guarda en memoria: el estado es el propio .md.

    python app/decisiones.py estado [task]            avance de una task, o de todas
    python app/decisiones.py siguiente <task>         el tema que toca decidir ahora
    python app/decisiones.py resolver <task> <tema> <texto...> [--forzar]
    python app/decisiones.py reabrir <task> <tema>
    python app/decisiones.py check [task o carpeta]   revisa la estructura (sale 1 si hay error)

<task> es una ruta o el numero de la task (52). Con --tareas <carpeta> antes del comando se usa
otra carpeta de tasks. El servidor del lector llama a build_payload para su seccion Decisiones.
"""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
TAG_OPEN = re.compile(r"^\s*<([a-z0-9][a-z0-9-]*)>\s*$")
TAG_CLOSE = re.compile(r"^\s*</([a-z0-9][a-z0-9-]*)>\s*$")
RESERVED = "resuelto"
INDENT = "   "
FENCE = "```"
BOM = b"\xef\xbb\xbf"


class DecisionError(ValueError):
    """Un pedido que no se puede cumplir (tema desconocido, hijas abiertas, archivo roto)."""


class Node:
    """Un tema: nombre, texto propio, hijas y, si ya se decidio, el texto de la decision."""

    def __init__(self, name, line):
        self.name = name
        self.line = line
        self.end = None
        self.text = []
        self.children = []
        self.resolution = None
        self.resolution_line = None
        self.resolution_end = None
        self.derived = False

    @property
    def resolved(self):
        """Tiene su propio bloque <resuelto>."""
        return self.resolution is not None

    @property
    def settled(self):
        """Ya no hay nada que preguntar: lo decidio el usuario, o lo deciden sus subtemas ya resueltos."""
        return self.resolved or self.derived


def tag_of(line):
    """('open' | 'close', nombre) si la linea es una etiqueta sola; si no, None."""
    opened, closed = TAG_OPEN.match(line), TAG_CLOSE.match(line)
    if opened:
        return "open", opened.group(1)
    if closed:
        return "close", closed.group(1)
    return None


class _Parser:
    """Recorre las lineas con una pila de temas abiertos y junta los errores de estructura."""

    def __init__(self):
        self.roots, self.errors, self.stack, self.seen = [], [], [], {}
        self.res = None  # <resuelto> abierto: {"line", "topic", "valid", "lines"}

    def error(self, line, message):
        self.errors.append(f"linea {line}: {message}")

    def feed(self, number, line):
        tag = tag_of(line)
        if self.res is not None:
            self.inside_resuelto(number, line, tag)
        elif tag and tag[0] == "open":
            self.open_tag(number, tag[1])
        elif tag:
            self.close_tag(number, tag[1])
        elif self.stack and line.strip():
            self.stack[-1].text.append(line.strip())

    def inside_resuelto(self, number, line, tag):
        if tag == ("close", RESERVED):
            self.finish_resuelto(number)
        elif tag:
            self.error(number, f"etiqueta dentro de <{RESERVED}>")
        else:
            self.res["lines"].append(line.strip())

    def finish_resuelto(self, number):
        res, self.res = self.res, None
        text = "\n".join(res["lines"]).strip()
        if res["valid"] and not text:
            self.error(res["line"], f"<{RESERVED}> sin texto")
        elif res["valid"]:
            res["topic"].resolution, res["topic"].resolution_line, res["topic"].resolution_end = text, res["line"], number

    def open_tag(self, number, name):
        if name == RESERVED:
            self.open_resuelto(number)
            return
        node = Node(name, number)
        if name in self.seen:
            self.error(number, f"tema '{name}' repetido (ya existe en la linea {self.seen[name]})")
        else:
            self.seen[name] = number
        (self.stack[-1].children if self.stack else self.roots).append(node)
        self.stack.append(node)

    def open_resuelto(self, number):
        topic = self.stack[-1] if self.stack else None
        if topic is None:
            self.error(number, f"<{RESERVED}> fuera de un tema")
        elif topic.resolution_line is not None:
            self.error(number, f"<{RESERVED}> repetido en '{topic.name}'")
        self.res = {"line": number, "topic": topic, "lines": [],
                    "valid": topic is not None and topic.resolution_line is None}

    def close_tag(self, number, name):
        if name == RESERVED or not self.stack:
            self.error(number, f"</{name}> cierra algo que no esta abierto")
        elif self.stack[-1].name != name:
            top = self.stack[-1]
            self.error(number, f"</{name}> no corresponde a <{top.name}> abierto en la linea {top.line}")
        else:
            node = self.stack.pop()
            node.end = number
            if not node.text:
                self.error(node.line, f"tema '{node.name}' sin texto")

    def finish(self):
        if self.res is not None:
            self.error(self.res["line"], f"<{RESERVED}> sin cerrar")
        for node in self.stack:
            self.error(node.line, f"<{node.name}> sin cerrar")


def parse(text):
    """(temas raiz, errores de estructura). Los errores son 'linea N: ...'; lo legible se devuelve igual."""
    parser, in_fence = _Parser(), False
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.rstrip("\r")
        if line.lstrip().startswith(FENCE):
            in_fence = not in_fence
        elif not in_fence:
            parser.feed(number, line)
    parser.finish()
    _settle(parser.roots)
    return parser.roots, parser.errors


def _settle(roots):
    """Un tema con subtemas, todos resueltos y sin <resuelto> propio, queda resuelto por ellos: no se pregunta."""
    for node in _post_order(roots):
        node.derived = not node.resolved and bool(node.children) and all(c.settled for c in node.children)


def _post_order(roots):
    """Los temas con una pila explicita: las hijas antes que su padre, en el orden del documento."""
    stack = [(node, False) for node in reversed(roots)]
    while stack:
        node, expanded = stack.pop()
        if expanded:
            yield node
        else:
            stack.append((node, True))
            stack.extend((child, False) for child in reversed(node.children))


def _pre_order(roots):
    """Los temas en el orden del documento, sin recursion."""
    stack = list(reversed(roots))
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def open_in_order(roots):
    """Los temas abiertos en el orden en que toca decidirlos."""
    return [node for node in _post_order(roots) if not node.settled]


def next_open(roots):
    """El tema que toca decidir ahora: el primero abierto de la pila, o None."""
    return next((node for node in _post_order(roots) if not node.settled), None)


def _first_open_below(node):
    return next((n for n in _post_order(node.children) if not n.settled), None)


GIST_MAX = 240


def _gist(node):
    """Lo decidido en una frase: la primera de su <resuelto>, o las de sus subtemas si lo resolvieron ellos."""
    if node.resolved:
        first = node.resolution.split("\n")[0].split(". ")[0].rstrip(".") + "."
        return first if len(first) <= GIST_MAX else first[:GIST_MAX - 3] + "..."
    return " ".join(_gist(child) for child in node.children)


def summary(node):
    """El resumen de un tema con subtemas: una linea por subtema con lo que se decidio."""
    return "\n".join(f"{child.name}: {_gist(child)}" for child in node.children)


def warnings(roots):
    """Avisos de estado: un tema resuelto con un subtema que sigue abierto."""
    found = []
    for node in _pre_order(roots):
        child = _first_open_below(node) if node.resolved else None
        if child is not None:
            found.append(f"linea {node.line}: '{node.name}' esta resuelto pero '{child.name}' sigue abierto")
    return found


def _find(roots, name):
    node = next((n for n in _pre_order(roots) if n.name == name), None)
    if node is None:
        known = ", ".join(n.name for n in _pre_order(roots)) or "ninguno"
        raise DecisionError(f"el tema '{name}' no existe; temas: {known}")
    return node


def _checked(text):
    roots, errors = parse(text)
    if errors:
        raise DecisionError("el archivo tiene errores de estructura: " + "; ".join(errors))
    return roots


def _newline(text):
    return "\r\n" if "\r\n" in text else "\n"


def resolve_text(text, name, decision, force=False):
    """El texto con <resuelto> agregado al final del tema. No toca ninguna otra linea."""
    node = _find(_checked(text), name)
    body = [line.strip() for line in str(decision).strip().split("\n")]
    if not body or not body[0]:
        raise DecisionError("falta el texto de la decision")
    if any(tag_of(line) for line in body):
        raise DecisionError("el texto no puede tener una linea que parezca una etiqueta (<x> o </x> sola)")
    if node.resolved:
        raise DecisionError(f"el tema '{name}' ya esta resuelto")
    if node.derived:
        raise DecisionError(f"el tema '{name}' ya esta resuelto por sus subtemas; reabre uno de ellos si hay que cambiarlo")
    pending = _first_open_below(node)
    if pending is not None and not force:
        raise DecisionError(f"'{name}' tiene subtemas abiertos (por ejemplo '{pending.name}'); "
                            f"resuelvelos primero o usa --forzar")
    newline = _newline(text)
    lines = text.split(newline)
    opening = lines[node.line - 1]
    indent = opening[:len(opening) - len(opening.lstrip())] + INDENT
    block = [indent + f"<{RESERVED}>"] + [indent + line for line in body] + [indent + f"</{RESERVED}>"]
    lines[node.end - 1:node.end - 1] = block
    return newline.join(lines)


def reopen_text(text, name):
    """El texto sin el <resuelto> del tema."""
    node = _find(_checked(text), name)
    if node.derived:
        raise DecisionError(f"el tema '{name}' se resuelve por sus subtemas; reabre un subtema")
    if not node.resolved:
        raise DecisionError(f"el tema '{name}' no esta resuelto")
    lines = text.split(_newline(text))
    del lines[node.resolution_line - 1:node.resolution_end]
    return _newline(text).join(lines)


# ---------------------------------------------------------------- lectura de archivos
def _read(path):
    """(texto, tenia_bom). Falla con DecisionError si el archivo no es utf-8."""
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig"), raw.startswith(BOM)
    except UnicodeDecodeError as exc:
        raise DecisionError(f"{Path(path).name}: no es utf-8 valido ({exc.reason})") from exc


def _write(path, text, bom):
    """Escribe sin perder el BOM ni los saltos de linea, y sin dejar el archivo a medias."""
    data = (BOM if bom else b"") + text.encode("utf-8")
    handle, tmp = tempfile.mkstemp(dir=str(Path(path).parent), suffix=".tmp")
    with os.fdopen(handle, "wb") as out:
        out.write(data)
    os.replace(tmp, path)


def _status(node):
    if node.settled:
        return "resuelto"
    return "listo" if _first_open_below(node) is None else "espera"


def _node_dict(node):
    return {"name": node.name, "title": node.text[0] if node.text else "", "text": list(node.text),
            "status": _status(node), "resolved": node.settled,
            "resolution": summary(node) if node.derived else node.resolution,
            "line": node.line, "inconsistent": node.resolved and _first_open_below(node) is not None,
            "derived": node.derived,
            "children": [_node_dict(child) for child in node.children]}


def _path_to(roots, target):
    """Los nombres desde la raiz hasta el tema."""
    stack = [(node, [node.name]) for node in reversed(roots)]
    while stack:
        node, path = stack.pop()
        if node is target:
            return path
        stack.extend((child, path + [child.name]) for child in reversed(node.children))
    return []


def _title_of(text, path):
    heading = next((ln[2:].strip() for ln in text.split("\n") if ln.startswith("# ")), "")
    return heading or Path(path).stem


def _task_entry(path):
    """El resumen de una task con etiquetas, o None si no tiene ninguna ni errores."""
    path = Path(path)
    try:
        text, _ = _read(path)
    except DecisionError as exc:
        return {"file": path.name, "title": path.stem, "total": 0, "resolved": 0, "open": 0,
                "next": None, "tree": [], "errors": [str(exc)]}
    roots, errors = parse(text)
    if not roots and not errors:
        return None
    nodes = list(_pre_order(roots))
    resolved = sum(1 for n in nodes if n.settled)
    following = next_open(roots)
    return {"file": path.name, "title": _title_of(text, path), "total": len(nodes), "resolved": resolved,
            "open": len(nodes) - resolved,
            "next": None if following is None else {
                "name": following.name, "path": _path_to(roots, following),
                "title": following.text[0] if following.text else "", "line": following.line},
            "tree": [_node_dict(root) for root in roots], "errors": errors}


def payload_from(tasks_dir):
    """Lo que muestra la seccion Decisiones del lector para la carpeta tasks_dir (None: no hay tasks)."""
    tasks = []
    folder = Path(tasks_dir) if tasks_dir is not None else None
    files = sorted(folder.glob("*.md"), key=lambda p: p.name.lower()) if folder is not None and folder.is_dir() else []
    for path in files:
        entry = _task_entry(path)
        if entry is not None:
            tasks.append(entry)
    return {"tasks": tasks, "totals": {"tasks": len(tasks), "open": sum(t["open"] for t in tasks)}}


def build_payload(app_dir):
    """Lo que muestra la seccion Decisiones del lector: una entrada por task con etiquetas de app_dir/tasks."""
    return payload_from(Path(app_dir) / "tasks")


# ---------------------------------------------------------------- CLI
def configuracion_tareas(root=None, cwd=None):
    """La carpeta de tasks cuando no se dijo una (--tareas): la coleccion que el lector.yaml asigna al modulo
    decisiones. El yaml es el de la carpeta desde donde se corre (cwd), o el de la carpeta del lector (root);
    sin ninguno queda la de siempre, app/tasks. Solo se lee cuando hace falta: con --tareas, o con una ruta
    como argumento, esta consola sigue sin depender de nada mas que de Python."""
    if str(APP_DIR) not in sys.path:  # corrida con -I, la carpeta del script no esta en la ruta de imports
        sys.path.insert(0, str(APP_DIR))
    try:
        import configuracion
    except ImportError as exc:
        raise DecisionError("para leer el lector.yaml hace falta pyyaml (%s); o pasa --tareas <carpeta>" % exc) from None
    root = Path(root) if root is not None else APP_DIR.parent
    cwd = Path(cwd) if cwd is not None else Path.cwd()
    try:
        cfg = configuracion.resolver(root, None, cwd)
    except configuracion.ConfigError as exc:
        raise DecisionError(str(exc)) from None
    if cfg.decisiones is None:
        raise DecisionError("el %s no declara el modulo decisiones (modulos: decisiones: coleccion: ...); "
                            "pasa --tareas <carpeta> o agregalo" % (cfg.archivo.name if cfg.archivo else "lector.yaml"))
    return str(cfg.coleccion(cfg.decisiones).ruta)


def _tareas(args):
    """La carpeta de tasks de este comando; se resuelve la primera vez que hace falta."""
    if args.tareas is None:
        args.tareas = configuracion_tareas(args.root, args.cwd)
    return args.tareas


def _task_path(arg, tasks_dir):
    """Una ruta, o el numero de una task dentro de la carpeta de tasks."""
    if not arg.isdigit():
        return Path(arg)
    folder = Path(tasks_dir)
    found = [p for p in sorted(folder.glob("*.md")) if p.name.split("_")[0].lstrip("0") == arg.lstrip("0")]
    if not found:
        raise DecisionError(f"no hay una task numero {arg} en {folder}")
    return found[0]


def _summary(entry):
    nxt = entry["next"]["name"] if entry["next"] else "nada"
    errors = f"; ERRORES: {len(entry['errors'])}" if entry["errors"] else ""
    return f"{entry['file']}: {entry['resolved']} de {entry['total']} decididos; siguiente: {nxt}{errors}"


def _cmd_estado(args):
    if args.task:
        entry = _task_entry(_task_path(args.task, _tareas(args)))
        entries = [entry] if entry else []
    else:
        entries = payload_from(_tareas(args))["tasks"]
    for entry in entries:
        print(_summary(entry))
    return 0


def _describe_next(path, roots):
    node = next_open(roots)
    if node is None:
        print(f"Nada abierto en {Path(path).name}")
        return
    print(f"{' > '.join(_path_to(roots, node))}  ({Path(path).name}, linea {node.line})")
    for line in node.text:
        print(line)


def _cmd_siguiente(args):
    path = _task_path(args.task, _tareas(args))
    text, _ = _read(path)
    _describe_next(path, _checked(text))
    return 0


def _edit(args, change):
    path = _task_path(args.task, _tareas(args))
    text, bom = _read(path)
    _write(path, change(text), bom)
    return path


def _cmd_resolver(args):
    path = _edit(args, lambda text: resolve_text(text, args.tema, " ".join(args.texto), args.forzar))
    print(f"resuelto: {args.tema} en {path.name}")
    _describe_next(path, _checked(_read(path)[0]))
    return 0


def _cmd_reabrir(args):
    path = _edit(args, lambda text: reopen_text(text, args.tema))
    print(f"reabierto: {args.tema} en {path.name}")
    return 0


def _check_one(path, quiet_when_empty):
    text, _ = _read(path)
    roots, errors = parse(text)
    found = warnings(roots)
    if quiet_when_empty and not roots and not errors:
        return 0
    status = "OK" if not (errors or found) else f"{len(errors)} error(es), {len(found)} aviso(s)"
    print(f"{Path(path).name}: {status}")
    for message in errors:
        print(f"  ERROR {message}")
    for message in found:
        print(f"  AVISO {message}")
    return len(errors)


def _cmd_check(args):
    target = _task_path(args.task, _tareas(args)) if args.task else Path(_tareas(args))
    files = sorted(target.glob("*.md")) if target.is_dir() else [target]
    return 1 if sum(_check_one(path, target.is_dir()) for path in files) else 0


def _parser():
    parser = argparse.ArgumentParser(prog="decisiones.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--tareas", default=None,
                        help="carpeta de tasks (por defecto, la coleccion de decisiones del lector.yaml)")
    commands = parser.add_subparsers(dest="command", required=True)
    estado = commands.add_parser("estado")
    estado.add_argument("task", nargs="?")
    estado.set_defaults(run=_cmd_estado)
    siguiente = commands.add_parser("siguiente")
    siguiente.add_argument("task")
    siguiente.set_defaults(run=_cmd_siguiente)
    resolver = commands.add_parser("resolver")
    resolver.add_argument("task")
    resolver.add_argument("tema")
    resolver.add_argument("texto", nargs="+")
    resolver.add_argument("--forzar", action="store_true")
    resolver.set_defaults(run=_cmd_resolver)
    reabrir = commands.add_parser("reabrir")
    reabrir.add_argument("task")
    reabrir.add_argument("tema")
    reabrir.set_defaults(run=_cmd_reabrir)
    check = commands.add_parser("check")
    check.add_argument("task", nargs="?")
    check.set_defaults(run=_cmd_check)
    return parser


def main(argv, root=None, cwd=None):
    """Corre un comando; 0 bien, 1 error de uso o de estructura, 2 argumentos mal puestos.
    root y cwd (donde se busca el lector.yaml) son para las pruebas; por defecto, la carpeta del lector y la actual."""
    args = _parser().parse_args(argv)
    args.root, args.cwd = root, cwd
    try:
        return args.run(args)
    except (DecisionError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
