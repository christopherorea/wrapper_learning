#!/usr/bin/env python3
"""Scorer: compara tus notas y tasks (app/notes, app/tasks) contra el know-how
ideal (app/knowhow/*.json) y dice, por concepto, cuanto de lo que deberias
saber ya esta escrito en tus palabras.

Mide COBERTURA DE EVIDENCIA en tus notas, no comprension: un concepto puede
estar cubierto en una nota y no entenderse, o entenderse y no estar escrito.
La comprension la confirma el checkpoint (tasks/00_METODOLOGIA_TASK.md); el
lector combina las dos senales (cobertura automatica + tu autoevaluacion).

Como funciona
- Cada .md se trocea en fragmentos (parrafo, item de lista, fila de tabla,
  bloque de codigo o diagrama), cada uno con su ruta de encabezados.
- Un hecho del know-how esta cubierto cuando TODOS sus patrones (regex, sin
  distinguir mayusculas ni acentos) aparecen en un mismo fragmento. El
  encabezado cuenta como contexto del fragmento.
- Un concepto vale lo que pesan sus hechos cubiertos: >= 75 es "cubierto",
  mas de 0 "parcial"; con 0 es "mencionado" si algun fragmento nombra el tema
  y "ausente" si no.
- Un hecho puede traer patrones "stale": si un fragmento los cumple (y no
  cumple los "unless"), se marca como posible contradiccion con lo que
  ensenan los PDF.

Que cuenta como ideal
- Los hechos dicen lo que ensenan los PDF y los documentos a los que ellos
  enlazan (taught_in dice donde). Solo eso puntua.
- Lo que el repo hace hoy distinto de eso va aparte, como nota para trabajar:
  repo_today en el hecho (coincide, matiza, difiere, no esta, fuera del repo)
  y work_notes para lo que solo existe en el repo. Ninguna de las dos cuenta
  en el puntaje ni se busca en tus notas.

Uso por consola:
    python app/scorer.py                 resumen, dominios y mayores brechas
    python app/scorer.py --concept ID    detalle de un concepto con evidencia
    python app/scorer.py --validate      solo valida el know-how
    python app/scorer.py --json          lo mismo que /api/knowhow

El lector (app/server.py) usa build_payload() y score_text().
"""
import argparse
import fnmatch
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
KNOWHOW_DIRNAME = "knowhow"
CORPUS_CATEGORIES = ("notes", "tasks")
COVERED_AT = 75
MAX_EVIDENCE = 3
SNIPPET_CHARS = 180
MAX_MENTIONS = 25  # el conteo de menciones es informativo: se corta aqui
MAX_WINDOW = 400  # un fragmento mas largo se parte en ventanas de oraciones contiguas
BLOOM_LEVELS = ("recordar", "comprender", "aplicar", "analizar", "evaluar", "crear")
WEIGHTS = (1, 2, 3)
# Lo que el repo hace hoy frente a lo que ensenan los PDF (nota para trabajar: no puntua).
REPO_STATUSES = ("same", "nuance", "differs", "missing", "external", "unchecked")
REPO_NEEDS_TEXT = ("nuance", "differs", "missing")
RETIRED_FACT_FIELDS = ("verification", "pdf_claim", "repo_says")
STATUSES = ("cubierto", "parcial", "mencionado", "ausente")

# Campos que viajan al lector (los patrones regex se quedan en el servidor).
CONCEPT_FIELDS = ("id", "domain", "title", "summary", "bloom", "weight", "requires", "questions",
                  "practice", "sources", "tags")
FACT_FIELDS = ("id", "text", "weight", "taught_in", "repo_today")
WORK_NOTE_FIELDS = ("id", "concept", "title", "text", "evidence")
DOMAIN_FIELDS = ("id", "title", "summary")


@dataclass
class Chunk:
    file: str
    line: int
    heading: str
    kind: str
    text: str
    norm: str = ""     # con la ruta de encabezados delante (contexto)
    own: str = ""      # solo el texto del fragmento
    lnorm: str = ""    # norm y own en minuscula: es lo que se compara (ver _matcher)
    lown: str = ""
    group: int = 0     # fragmentos partidos del mismo parrafo comparten grupo
    span: tuple = (0, 1)  # oraciones del parrafo que cubre esta ventana: [desde, hasta)


@dataclass
class Corpus:
    chunks: list = field(default_factory=list)
    files: list = field(default_factory=list)


# ---------------------------------------------------------------- texto
_PUNCT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                        "–": "-", "—": "-", " ": " ", "→": "->", "•": "-"})
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG = re.compile(r"<[^>]+>")
_EMPH_OPEN = re.compile(r"(?<!\S)\*(?=\S)")
_EMPH_CLOSE = re.compile(r"(?<=\S)\*(?!\S)")


def normalize(text):
    """Sin acentos y con la puntuacion tipografica unificada; conserva mayusculas."""
    text = unicodedata.normalize("NFKD", text.translate(_PUNCT))
    return "".join(c for c in text if not unicodedata.combining(c))


def strip_markdown(text):
    text = _MD_LINK.sub(r"\1", text)
    text = _HTML_TAG.sub(" ", text)
    text = text.replace("`", "").replace("**", "")
    text = _EMPH_OPEN.sub("", text)
    text = _EMPH_CLOSE.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------- troceo
_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
_TABLE = re.compile(r"^\s*\|.*\|\s*$")
_TABLE_SEP = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
_QUOTE = re.compile(r"^\s*>\s?(.*)$")
_HRULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z\u00c1\u00c9\u00cd\u00d3\u00da\u00d1\u00bf\u00a10-9`\[(\"'*-])")


def _make_chunk(rel_path, line, heading, kind, text, group=0, span=(0, 1)):
    own = normalize(strip_markdown(text))
    norm = normalize(strip_markdown(heading + " || " + text)) if heading else own
    return Chunk(rel_path, line, heading, kind, text, norm, own, lnorm=norm.lower(), lown=own.lower(),
                 group=group, span=span)


def _windows(kind, pieces):
    """Parte un fragmento largo: [(linea, texto)] -> [(linea, texto, desde, hasta)].
    Codigo: una ventana por linea. Parrafos e items: ventanas de oraciones
    contiguas de hasta MAX_WINDOW caracteres; cada ventana repite la ultima
    oracion de la anterior para que un par de oraciones vecinas nunca quede
    cortado entre dos ventanas."""
    if kind == "code":
        return [(ln, text, 0, 1) for ln, text in pieces]
    joined = " ".join(t for _, t in pieces)
    offsets, pos = [], 0
    for ln, text in pieces:
        offsets.append((pos, ln))
        pos += len(text) + 1

    def line_at(offset):
        found = offsets[0][1]
        for off, ln in offsets:
            if off <= offset:
                found = ln
        return found

    sentences, start = [], 0
    for m in _SENT_SPLIT.finditer(joined):
        sentences.append((start, joined[start:m.start()]))
        start = m.end()
    sentences.append((start, joined[start:]))
    windows, i = [], 0
    while i < len(sentences):
        j, size = i, 0
        while j < len(sentences) and (j == i or size + len(sentences[j][1]) + 1 <= MAX_WINDOW):
            size += len(sentences[j][1]) + 1
            j += 1
        windows.append((line_at(sentences[i][0]), " ".join(t for _, t in sentences[i:j]), i, j))
        i = j - 1 if (j - i > 1 and j < len(sentences)) else j
    return windows


def chunk_markdown(text, rel_path):
    """Trocea un .md en fragmentos con su ruta de encabezados (ver docstring del modulo)."""
    lines = text.lstrip("\ufeff").splitlines()
    n = len(lines)
    i = 0
    if n and lines[0].strip() == "---":
        for j in range(1, min(n, 40)):
            if lines[j].strip() == "---":
                i = j + 1
                break
    chunks, stack = [], []
    cur = None
    groups = [0]

    def path():
        return " > ".join(t for _, t in stack)

    def emit(kind, parts, fence_line=None):
        pieces = [(ln, t.strip()) for ln, t in parts if t.strip()]
        if not pieces:
            return
        groups[0] += 1
        joined = " ".join(t for _, t in pieces)
        if kind == "row" or len(joined) <= MAX_WINDOW:
            line = fence_line if fence_line is not None else pieces[0][0]
            chunks.append(_make_chunk(rel_path, line, path(), kind, joined, groups[0]))
            return
        for ln, window, lo, hi in _windows(kind, pieces):
            chunks.append(_make_chunk(rel_path, ln, path(), kind, window, groups[0], (lo, hi)))

    def flush():
        nonlocal cur
        if cur:
            emit(cur["kind"], cur["parts"])
            cur = None

    while i < n:
        raw = lines[i]
        s = raw.strip()
        fence = _FENCE.match(raw)
        if fence:
            flush()
            start, marker, body = i + 1, fence.group(1), []
            i += 1
            while i < n and not lines[i].strip().startswith(marker):
                body.append((i + 1, lines[i]))
                i += 1
            i += 1
            emit("code", body, fence_line=start)
            continue
        heading = _HEADING.match(s)
        if heading:
            flush()
            level = len(heading.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, strip_markdown(heading.group(2))))
            i += 1
            continue
        if not s or _HRULE.match(raw):
            flush()
            i += 1
            continue
        if _TABLE.match(raw):
            flush()
            if not _TABLE_SEP.match(raw):
                cells = [c.strip() for c in s.strip("|").split("|")]
                emit("row", [(i + 1, " | ".join(c for c in cells if c))])
            i += 1
            continue
        item = _ITEM.match(raw)
        if item:
            flush()
            cur = {"kind": "item", "parts": [(i + 1, item.group(1))]}
            i += 1
            continue
        quote = _QUOTE.match(raw)
        if cur is None:
            cur = {"kind": "para", "parts": []}
        cur["parts"].append((i + 1, quote.group(1) if quote else raw))
        i += 1
    flush()
    return chunks


def build_corpus(app_dir, exclude=(), folders=None):
    """Los .md que estan directamente en cada carpeta (nada de subcarpetas): las de folders, pares
    (coleccion, carpeta), o notes/ y tasks/ dentro de app_dir. La evidencia sale como coleccion/archivo."""
    if folders is None:
        folders = [(cat, Path(app_dir) / cat) for cat in CORPUS_CATEGORIES]
    patterns = [p.lower() for p in exclude]
    corpus = Corpus()
    for cat, folder in folders:
        folder = Path(folder)
        if not folder.is_dir():
            continue
        for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
            if not p.is_file() or p.suffix.lower() != ".md":
                continue
            rel = "%s/%s" % (cat, p.name)
            if any(fnmatch.fnmatchcase(rel.lower(), pat) for pat in patterns):
                continue
            try:
                text = p.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            corpus.files.append(rel)
            corpus.chunks.extend(chunk_markdown(text, rel))
    return corpus


# ---------------------------------------------------------------- know-how: carga y validacion
def _as_list(value):
    return value if isinstance(value, list) else []


def _merge_meta(into, meta):
    if not isinstance(meta, dict):
        return
    for key, value in meta.items():
        if isinstance(value, list):
            into.setdefault(key, [])
            into[key] = into[key] + value
        elif key not in into:
            into[key] = value


def load_knowhow(knowhow_dir):
    """Junta todos los *.json de la carpeta (en orden de nombre). Si algo no
    valida, available=False y errors dice que arreglar: no se muestra a medias. Con knowhow_dir
    None (el lector.yaml no trae el modulo de dominio) no hay know-how."""
    kh = {"available": False, "errors": [], "files": [], "meta": {}, "domains": [],
          "concepts": [], "reading_list": [], "work_notes": []}
    folder = Path(knowhow_dir) if knowhow_dir is not None else None
    paths = sorted(folder.glob("*.json"), key=lambda p: p.name.lower()) if folder is not None and folder.is_dir() else []
    if not paths:
        return kh
    for p in paths:
        kh["files"].append(p.name)
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            kh["errors"].append("%s: JSON ilegible: %s" % (p.name, exc))
            continue
        if not isinstance(data, dict):
            kh["errors"].append("%s: la raiz debe ser un objeto JSON" % p.name)
            continue
        _merge_meta(kh["meta"], data.get("meta"))
        for key in ("domains", "concepts", "reading_list", "work_notes"):
            kh[key].extend(_as_list(data.get(key)))
    kh["errors"].extend(validate_knowhow(kh))
    if kh["errors"]:
        kh["domains"], kh["concepts"], kh["reading_list"], kh["work_notes"] = [], [], [], []
    else:
        kh["available"] = True
    return kh


def _regex_error(pattern):
    if not isinstance(pattern, str) or not pattern:
        return "no es un texto"
    try:
        re.compile(normalize(pattern), re.IGNORECASE)
    except re.error as exc:
        return str(exc)
    return None


def _find_cycle(requires):
    state, stack = {}, []

    def visit(node):
        state[node] = 1
        stack.append(node)
        for nxt in requires.get(node, ()):
            if nxt == node or nxt not in requires:
                continue
            if state.get(nxt) == 1:
                return stack[stack.index(nxt):] + [nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return None

    for node in requires:
        if node not in state:
            found = visit(node)
            if found:
                return found
    return None


def validate_knowhow(kh):
    errs = []
    domain_ids = set()
    for d in _as_list(kh.get("domains")):
        if not isinstance(d, dict) or not d.get("id") or not d.get("title"):
            errs.append("dominio invalido (falta id o title): %r" % (d,))
            continue
        if d["id"] in domain_ids:
            errs.append("dominio duplicado: %s" % d["id"])
        domain_ids.add(d["id"])

    concept_ids, fact_ids, requires = set(), set(), {}
    concepts = _as_list(kh.get("concepts"))
    for c in concepts:
        if isinstance(c, dict) and isinstance(c.get("id"), str) and c["id"]:
            concept_ids.add(c["id"])
    seen = set()
    for c in concepts:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"]:
            errs.append("concepto invalido (falta id): %r" % (c,))
            continue
        cid = c["id"]
        if cid in seen:
            errs.append("concepto duplicado: %s" % cid)
        seen.add(cid)
        if c.get("domain") not in domain_ids:
            errs.append("%s: dominio desconocido '%s'" % (cid, c.get("domain")))
        for key in ("title", "summary"):
            if not isinstance(c.get(key), str) or not c[key].strip():
                errs.append("%s: falta %s" % (cid, key))
        if c.get("bloom") not in BLOOM_LEVELS:
            errs.append("%s: bloom invalido '%s'" % (cid, c.get("bloom")))
        if c.get("weight") not in WEIGHTS:
            errs.append("%s: weight invalido '%s' (1, 2 o 3)" % (cid, c.get("weight")))
        reqs = _as_list(c.get("requires"))
        requires[cid] = [r for r in reqs if isinstance(r, str)]
        for r in reqs:
            if r == cid:
                errs.append("%s: requires a si mismo" % cid)
            elif r not in concept_ids:
                errs.append("%s: requires desconocido '%s'" % (cid, r))
        for pat in _as_list(c.get("anchors")):
            problem = _regex_error(pat)
            if problem:
                errs.append("%s: anchor con regex invalida '%s': %s" % (cid, pat, problem))
        for q in _as_list(c.get("questions")):
            if not isinstance(q, dict) or not q.get("q"):
                errs.append("%s: pregunta sin texto 'q'" % cid)
        for pr in _as_list(c.get("practice")):
            if not isinstance(pr, dict) or not pr.get("id") or not pr.get("text"):
                errs.append("%s: practica sin id o text" % cid)
        facts = _as_list(c.get("facts"))
        if not facts:
            errs.append("%s: sin hechos" % cid)
        for f in facts:
            errs.extend(_validate_fact(cid, f, fact_ids))
    cycle = _find_cycle(requires)
    if cycle:
        errs.append("ciclo en requires: %s" % " -> ".join(cycle))

    reading_ids = set()
    for r in _as_list(kh.get("reading_list")):
        if not isinstance(r, dict) or not r.get("id") or not r.get("title"):
            errs.append("lectura invalida (falta id o title): %r" % (r,))
            continue
        if r["id"] in reading_ids:
            errs.append("lectura duplicada: %s" % r["id"])
        reading_ids.add(r["id"])
        for cov in _as_list(r.get("covers")):
            if cov not in concept_ids:
                errs.append("lectura %s: covers desconocido '%s'" % (r["id"], cov))

    note_ids = set()
    for w in _as_list(kh.get("work_notes")):
        if not isinstance(w, dict) or not isinstance(w.get("id"), str) or not w["id"]:
            errs.append("nota para trabajar invalida (falta id): %r" % (w,))
            continue
        if w["id"] in note_ids:
            errs.append("nota para trabajar duplicada: %s" % w["id"])
        note_ids.add(w["id"])
        if not isinstance(w.get("text"), str) or not w["text"].strip():
            errs.append("%s: nota para trabajar sin text" % w["id"])
        if w.get("concept") is not None and w["concept"] not in concept_ids:
            errs.append("%s: concept desconocido '%s'" % (w["id"], w["concept"]))
    return errs


def _validate_fact(cid, f, fact_ids):
    errs = []
    if not isinstance(f, dict) or not isinstance(f.get("id"), str) or not f["id"]:
        return ["%s: hecho invalido (falta id): %r" % (cid, f)]
    fid = f["id"]
    if fid in fact_ids:
        errs.append("hecho duplicado: %s" % fid)
    fact_ids.add(fid)
    if not isinstance(f.get("text"), str) or not f["text"].strip():
        errs.append("%s: falta text" % fid)
    if f.get("weight", 1) not in WEIGHTS:
        errs.append("%s: weight invalido '%s'" % (fid, f.get("weight")))
    match = f.get("match")
    if not isinstance(match, list) or not match:
        errs.append("%s: sin match (lista de regex)" % fid)
    else:
        for pat in match:
            problem = _regex_error(pat)
            if problem:
                errs.append("%s: regex invalida '%s': %s" % (fid, pat, problem))
    for spec in _as_list(f.get("stale")):
        if not isinstance(spec, dict) or not isinstance(spec.get("match"), list) or not spec["match"]:
            errs.append("%s: stale sin match" % fid)
            continue
        for pat in list(spec["match"]) + _as_list(spec.get("unless")):
            problem = _regex_error(pat)
            if problem:
                errs.append("%s: stale con regex invalida '%s': %s" % (fid, pat, problem))
    for old in RETIRED_FACT_FIELDS:
        if old in f:
            errs.append("%s: el campo %s ya no existe; lo que hace el repo hoy va en repo_today" % (fid, old))
    taught = f.get("taught_in")
    if taught is not None and (not isinstance(taught, str) or not taught.strip()):
        errs.append("%s: taught_in debe ser un texto no vacio" % fid)
    rt = f.get("repo_today")
    if rt is not None:
        if not isinstance(rt, dict):
            errs.append("%s: repo_today debe ser un objeto con status" % fid)
        elif rt.get("status") not in REPO_STATUSES:
            errs.append("%s: repo_today.status invalido '%s'" % (fid, rt.get("status")))
        elif rt["status"] in REPO_NEEDS_TEXT and (not isinstance(rt.get("text"), str) or not rt["text"].strip()):
            errs.append("%s: repo_today.text es obligatorio cuando el repo %s" % (
                fid, {"nuance": "matiza lo que ensenan los PDF", "differs": "hace otra cosa",
                      "missing": "no lo tiene"}[rt["status"]]))
    return errs


# ---------------------------------------------------------------- puntaje
_ESCAPES = re.compile(r"(\\.)|([A-Z])")
_SAME_CLASS = re.compile(r"\[(.)\1+\]")
_PLAIN_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789 _/#:<>@,'&%=~-")


def _lower_regex(pattern):
    """Minuscula sin tocar los escapes (\\S, \\B...)."""
    return _ESCAPES.sub(lambda m: m.group(1) or m.group(2).lower(), pattern)


def _plain_literals(pattern):
    """['a', 'b'] si el patron son solo alternativas de texto literal; None si usa regex de verdad."""
    literals, current, i = [], [], 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            nxt = pattern[i + 1] if i + 1 < len(pattern) else ""
            if nxt and not nxt.isalnum() and not nxt.isspace():
                current.append(nxt)
                i += 2
                continue
            return None
        if ch == "|":
            literals.append("".join(current))
            current = []
        elif ch in _PLAIN_CHARS:
            current.append(ch)
        else:
            return None
        i += 1
    literals.append("".join(current))
    return literals if all(literals) else None


def _split_top(pattern):
    """Parte un patron en sus alternativas de primer nivel (la '|' fuera de grupos, clases y llaves)."""
    parts, current, depth, in_class, i = [], [], 0, False, 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            current.append(pattern[i:i + 2])
            i += 2
            continue
        if in_class:
            in_class = ch != "]"
        elif ch == "[":
            in_class = True
        elif ch in "({":
            depth += 1
        elif ch in ")}":
            depth -= 1
        elif ch == "|" and depth == 0:
            parts.append("".join(current))
            current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    parts.append("".join(current))
    return parts


def _required_literal(alternative):
    """La subcadena literal mas larga (>= 2 caracteres) que TODA coincidencia de la alternativa contiene,
    para descartar rapido los textos que no la traen. None si no hay una confiable."""
    runs, current, depth, in_class, i, n = [], [], 0, False, 0, len(alternative)

    def close():
        if current:
            runs.append("".join(current))
            current.clear()

    while i < n:
        ch = alternative[i]
        if ch == "\\":
            close()
            i += 2
        elif in_class:
            in_class = ch != "]"
            i += 1
        elif ch == "[":
            close()
            in_class = True
            i += 1
        elif ch == "(":
            close()
            depth += 1
            i += 1
        elif ch == ")":
            depth -= 1
            i += 1
        elif ch == "{":
            close()
            i = alternative.find("}", i) + 1 or n
        elif depth > 0:
            i += 1
        elif ch in _PLAIN_CHARS:
            if i + 1 < n and alternative[i + 1] in "?*+{":
                close()          # el caracter es opcional o repetido: no es obligatorio
            else:
                current.append(ch)
            i += 1
        else:
            close()
            i += 1
    close()
    best = max(runs, key=len) if runs else ""
    return best if len(best) >= 2 else None


_MATCHERS = {}


def _matcher(pattern):
    """Funcion texto_en_minuscula -> verdadero/falso. Sin distinguir mayusculas ni acentos: el patron
    se normaliza igual que el texto. Cada alternativa de primer nivel que es texto literal se resuelve
    con 'in'; las que son regex de verdad llevan un prefiltro con su subcadena obligatoria, asi la regex
    solo corre en los pocos textos que la contienen (unas veinte veces mas rapido que una regex que falla)."""
    found = _MATCHERS.get(pattern)
    if found is not None:
        return found
    prepared = _lower_regex(_SAME_CLASS.sub(lambda m: m.group(1), normalize(pattern)))
    plains, regexes = [], []
    for alt in _split_top(prepared):
        literals = _plain_literals(alt)
        if literals is not None:
            plains.extend(literals)
        else:
            regexes.append((_required_literal(alt), re.compile(alt).search))
    plains, regexes = tuple(plains), tuple(regexes)
    if not regexes:
        if len(plains) == 1:
            found = lambda text, lit=plains[0]: lit in text
        else:
            def found(text):
                for lit in plains:
                    if lit in text:
                        return True
                return False
    else:
        def found(text):
            for lit in plains:
                if lit in text:
                    return True
            for required, search in regexes:
                if (required is None or required in text) and search(text):
                    return True
            return False
    _MATCHERS[pattern] = found
    return found


def _compile(kh):
    facts, anchors = {}, {}
    for c in kh["concepts"]:
        first_patterns = []
        for f in c["facts"]:
            match = [_matcher(p) for p in f["match"]]
            first_patterns.append(match[0])
            facts[f["id"]] = {
                "match": match,
                "stale": [{"match": [_matcher(p) for p in s["match"]],
                           "unless": [_matcher(p) for p in _as_list(s.get("unless"))],
                           "note": s.get("note", "")} for s in _as_list(f.get("stale"))],
            }
        listed = [_matcher(p) for p in _as_list(c.get("anchors"))]
        anchors[c["id"]] = listed or first_patterns
    return {"facts": facts, "anchors": anchors}


def _evidence(chunk):
    snippet = chunk.text if len(chunk.text) <= SNIPPET_CHARS else chunk.text[:SNIPPET_CHARS].rstrip() + "..."
    return {"file": chunk.file, "line": chunk.line, "heading": chunk.heading, "snippet": snippet}


def _percent(part, total):
    return int(100 * part / total + 0.5) if total else 0


def _status(score, mentioned):
    if score >= COVERED_AT:
        return "cubierto"
    if score > 0:
        return "parcial"
    return "mencionado" if mentioned else "ausente"


def _any(matchers, text):
    for m in matchers:
        if m(text):
            return True
    return False


def _hits(rxs, ch, first_known=False):
    """Todos los patrones aparecen en el fragmento (con su encabezado como contexto) y
    al menos la mitad aparece en el texto del propio fragmento: un encabezado solo no
    alcanza para dar por escrito un hecho."""
    lnorm, lown, own_hits = ch.lnorm, ch.lown, 0
    for k, m in enumerate(rxs):
        if not (first_known and k == 0) and not m(lnorm):
            return False
        if m(lown):
            own_hits += 1
    return own_hits >= (len(rxs) + 1) // 2


def _overlaps(ch, used):
    return any(g == ch.group and f == ch.file and ch.span[0] < hi and lo < ch.span[1] for f, g, lo, hi in used)


def _score_concept(c, comp, chunks):
    facts_out, covered_w, total_w, conflict_hits = [], 0, 0, 0
    for f in c["facts"]:
        weight = f.get("weight", 1)
        cf = comp["facts"][f["id"]]
        first = cf["match"][0]
        evidence, used = [], []
        for ch in [ch for ch in chunks if first(ch.lnorm)]:
            if _hits(cf["match"], ch, True) and not _overlaps(ch, used):
                evidence.append(_evidence(ch))
                used.append((ch.file, ch.group, ch.span[0], ch.span[1]))
                if len(evidence) >= MAX_EVIDENCE:
                    break
        conflicts, used = [], []
        for spec in cf["stale"]:
            first = spec["match"][0]
            for ch in [ch for ch in chunks if first(ch.lnorm)]:
                if (_hits(spec["match"], ch, True) and not _any(spec["unless"], ch.lnorm)
                        and not _overlaps(ch, used)):
                    conflicts.append(dict(_evidence(ch), note=spec["note"]))
                    used.append((ch.file, ch.group, ch.span[0], ch.span[1]))
                    if len(conflicts) >= MAX_EVIDENCE:
                        break
        total_w += weight
        if evidence:
            covered_w += weight
        conflict_hits += len(conflicts)
        facts_out.append({"id": f["id"], "covered": bool(evidence), "evidence": evidence,
                          "conflicts": conflicts})
    anchors, mentions = comp["anchors"][c["id"]], 0
    for ch in chunks:
        if _any(anchors, ch.lown):
            mentions += 1
            if mentions >= MAX_MENTIONS:
                break
    score = _percent(covered_w, total_w)
    return {"id": c["id"], "score": score, "status": _status(score, mentions > 0),
            "covered_weight": covered_w, "total_weight": total_w, "mentions": mentions,
            "conflict_hits": conflict_hits, "facts": facts_out}


def _roll_up(items):
    """items: [(weight, concept_result)] -> {score, counts}"""
    counts = {s: 0 for s in STATUSES}
    weighted = total = 0
    for weight, res in items:
        counts[res["status"]] += 1
        weighted += weight * res["score"]
        total += weight
    return {"score": int(weighted / total + 0.5) if total else 0, "counts": counts}


def score_knowhow(kh, corpus):
    comp = _compile(kh)
    concepts = {c["id"]: _score_concept(c, comp, corpus.chunks) for c in kh["concepts"]}
    domains = []
    for d in kh["domains"]:
        items = [(c["weight"], concepts[c["id"]]) for c in kh["concepts"] if c["domain"] == d["id"]]
        domains.append(dict({k: d[k] for k in DOMAIN_FIELDS if k in d}, concepts=len(items), **_roll_up(items)))
    overall = _roll_up([(c["weight"], concepts[c["id"]]) for c in kh["concepts"]])
    return {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "corpus": {"files": len(corpus.files), "chunks": len(corpus.chunks)},
            "overall": overall, "domains": domains, "concepts": concepts}


def score_text(kh, concept_id, text):
    """Una respuesta escrita en el momento, tratada como un solo fragmento."""
    concept = next((c for c in kh["concepts"] if c["id"] == concept_id), None)
    if concept is None:
        return None
    norm = normalize(strip_markdown(text))
    chunk = Chunk("respuesta", 1, "", "answer", text, norm, norm, norm.lower(), norm.lower())
    res = _score_concept(concept, _compile({"concepts": [concept]}), [chunk])
    return {"concept_id": concept_id, "score": res["score"], "status": res["status"],
            "facts": [{"id": f["id"], "covered": f["covered"]} for f in res["facts"]]}


# ---------------------------------------------------------------- payload del lector
def build_payload(app_dir=None):
    """El payload del lector con el know-how de app_dir/knowhow contra app_dir/notes y app_dir/tasks."""
    app_dir = Path(app_dir) if app_dir else APP_DIR
    return payload_from(app_dir / KNOWHOW_DIRNAME, [(cat, app_dir / cat) for cat in CORPUS_CATEGORIES])


def payload_from(knowhow_dir, folders):
    """El payload del lector con el know-how de knowhow_dir (None: no hay) contra folders, pares
    (coleccion, carpeta). Es lo que usa el servidor con la configuracion del lector.yaml."""
    kh = load_knowhow(knowhow_dir)
    payload = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "available": kh["available"], "errors": kh["errors"], "files": kh["files"],
               "meta": kh["meta"], "domains": [], "concepts": [], "reading_list": [], "work_notes": [],
               "overall": {"score": 0, "counts": {s: 0 for s in STATUSES}},
               "corpus": {"files": 0, "chunks": 0}}
    if not kh["available"]:
        return payload
    corpus = build_corpus(None, exclude=_as_list(kh["meta"].get("corpus_exclude")), folders=folders)
    report = score_knowhow(kh, corpus)
    payload["generated_at"] = report["generated_at"]
    payload["corpus"] = report["corpus"]
    payload["overall"] = report["overall"]
    payload["domains"] = report["domains"]
    payload["reading_list"] = kh["reading_list"]
    payload["work_notes"] = [{k: w[k] for k in WORK_NOTE_FIELDS if k in w} for w in kh["work_notes"]]
    for c in kh["concepts"]:
        res = report["concepts"][c["id"]]
        static_facts = {f["id"]: f for f in c["facts"]}
        facts = []
        for sf in res["facts"]:
            fact = {k: static_facts[sf["id"]][k] for k in FACT_FIELDS if k in static_facts[sf["id"]]}
            fact.update(covered=sf["covered"], evidence=sf["evidence"], conflicts=sf["conflicts"])
            facts.append(fact)
        item = {k: c[k] for k in CONCEPT_FIELDS if k in c}
        item.update(score=res["score"], status=res["status"], mentions=res["mentions"],
                    conflict_hits=res["conflict_hits"], facts=facts)
        payload["concepts"].append(item)
    return payload


# ---------------------------------------------------------------- consola
def _bar(pct, width=20):
    filled = int(round(width * pct / 100.0))
    return "[" + "#" * filled + "." * (width - filled) + "]"


def _print_report(payload, gaps, domain_id):
    meta = payload["meta"]
    print("Know-how: %s" % meta.get("title", "(sin titulo)"))
    print("Corpus: %d archivos, %d fragmentos (%s)" % (payload["corpus"]["files"], payload["corpus"]["chunks"],
                                                       payload["generated_at"]))
    print("Cobertura global: %d%% %s" % (payload["overall"]["score"], _bar(payload["overall"]["score"])))
    print("")
    print("Por dominio:")
    for d in payload["domains"]:
        c = d["counts"]
        print("  %-34s %3d%% %s  cubierto %d, parcial %d, mencionado %d, ausente %d" % (
            d["title"][:34], d["score"], _bar(d["score"], 12), c["cubierto"], c["parcial"],
            c["mencionado"], c["ausente"]))
    concepts = [c for c in payload["concepts"] if not domain_id or c["domain"] == domain_id]
    ranked = sorted([c for c in concepts if c["status"] != "cubierto"],
                    key=lambda c: (-(c["weight"] * (100 - c["score"])), c["id"]))
    print("")
    print("Mayores brechas (peso x lo que falta):")
    for c in ranked[:gaps]:
        missing = [f["text"] for f in c["facts"] if not f["covered"]]
        print("  %-28s %3d%% %-10s %s" % (c["id"], c["score"], c["status"], c["title"]))
        for text in missing[:2]:
            print("      falta: %s" % text)
    conflicts = [(c, f, s) for c in concepts for f in c["facts"] for s in f["conflicts"]]
    if conflicts:
        print("")
        print("Posibles contradicciones con lo que ensenan los PDF:")
        for c, f, s in conflicts:
            print("  %s:%d  %s -> %s" % (s["file"], s["line"], f["id"], s["note"]))


def _print_concept(payload, concept_id):
    c = next((x for x in payload["concepts"] if x["id"] == concept_id), None)
    if c is None:
        print("No existe el concepto '%s'." % concept_id)
        return 1
    print("%s  %s  %d%% %s" % (c["id"], c["title"], c["score"], c["status"]))
    print(c["summary"])
    for f in c["facts"]:
        print("  [%s] %s" % ("x" if f["covered"] else " ", f["text"]))
        for e in f["evidence"][:1]:
            print("        en %s:%d  %s" % (e["file"], e["line"], e["snippet"][:90]))
        for s in f["conflicts"]:
            print("        POSIBLE CONTRADICCION en %s:%d: %s" % (s["file"], s["line"], s["note"]))
    return 0


def _from_config(root=None, cwd=None):
    """(carpeta del know-how o None, [(coleccion, carpeta)], nombre del yaml o None) segun el lector.yaml de la
    carpeta desde donde se corre, o el de la carpeta del lector; sin ninguno, notes y tasks de app/."""
    if str(APP_DIR) not in sys.path:  # corrida con -I, la carpeta del script no esta en la ruta de imports
        sys.path.insert(0, str(APP_DIR))
    import configuracion
    cfg = configuracion.resolver(Path(root) if root is not None else APP_DIR.parent, None,
                                 Path(cwd) if cwd is not None else Path.cwd())
    folders = [(c, cfg.coleccion(c).ruta) for c in cfg.corpus]
    return cfg.knowhow, folders, (cfg.archivo.name if cfg.archivo else None)


def main(argv=None, root=None, cwd=None):
    ap = argparse.ArgumentParser(description="Compara tus notas contra el know-how ideal.")
    ap.add_argument("--app-dir", default=None,
                    help="carpeta app/ con notes, tasks y knowhow (por defecto, lo que diga el lector.yaml)")
    ap.add_argument("--validate", action="store_true", help="solo validar el know-how")
    ap.add_argument("--json", action="store_true", help="imprimir el payload JSON")
    ap.add_argument("--gaps", type=int, default=10, help="cuantas brechas listar")
    ap.add_argument("--domain", help="limitar el resumen a un dominio")
    ap.add_argument("--concept", help="detalle de un concepto")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    if args.app_dir is not None:
        app_dir = Path(args.app_dir)
        knowhow_dir, folders, yaml_name = app_dir / KNOWHOW_DIRNAME, [(c, app_dir / c) for c in CORPUS_CATEGORIES], None
    else:
        try:
            knowhow_dir, folders, yaml_name = _from_config(root, cwd)
        except ImportError as exc:
            print("para leer el lector.yaml hace falta pyyaml (%s); o pasa --app-dir <carpeta>" % exc, file=sys.stderr)
            return 1
        except Exception as exc:  # ConfigError: el yaml no se puede usar
            print("error: %s" % exc, file=sys.stderr)
            return 1
    where = "%s (no declara el modulo dominio)" % yaml_name if yaml_name and knowhow_dir is None else knowhow_dir

    if args.validate:
        kh = load_knowhow(knowhow_dir)
        if kh["errors"]:
            for e in kh["errors"]:
                print("ERROR: %s" % e)
            return 1
        if not kh["available"]:
            print("No hay know-how en %s" % where)
            return 0
        facts = sum(len(c["facts"]) for c in kh["concepts"])
        print("know-how OK: %d conceptos, %d hechos, %d dominios, %d notas para trabajar (%s)" % (
            len(kh["concepts"]), facts, len(kh["domains"]), len(kh["work_notes"]), ", ".join(kh["files"])))
        return 0

    payload = payload_from(knowhow_dir, folders)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if not payload["available"]:
        if payload["errors"]:
            for e in payload["errors"]:
                print("ERROR: %s" % e)
            return 1
        print("No hay know-how en %s (esperaba archivos *.json)." % where)
        return 0
    if args.concept:
        return _print_concept(payload, args.concept)
    _print_report(payload, args.gaps, args.domain)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
