"""Check the numbers in a task or note before it is delivered.

A Markdown ordered list starts at the first number written and then counts 1 up, so a
list written 1, 22, 2 shows as 1, 2, 3 and every citation of "22" points to the wrong
item. A number that other sections cite is therefore written as a text label, for
example "- **Decision 22.** text", never as "22. text".

Checks, per file:
  ERROR  an ordered list whose written numbers differ from the numbers a reader sees.
  ERROR  a label family ("Decision", "Fuente", ...) with a gap or a repeat in 1..N.
  WARN   a line that starts with "N. " in the middle of a paragraph; some viewers turn
         it into a list item.

Usage:
    python check_numeracion.py <file.md or folder> [more paths]

Exit code 1 when there is any ERROR. Folders are searched for .md files.
"""
import re
import sys
from pathlib import Path

ITEM = re.compile(r"^(\d+)[.)] ")
LABEL = re.compile(r"^- \*\*([^\W\d_]+) (\d+)\.\*\*")
FENCE = "```"
BLOCK_STARTS = ("#", "|", ">", "-", "*", "+", FENCE)


def outside_fences(lines: list[str]) -> list[tuple[int, str]]:
    """(1-based line number, text) for every line that is not inside a code fence."""
    kept, inside = [], False
    for number, line in enumerate(lines, 1):
        if line.startswith(FENCE):
            inside = not inside
        elif not inside:
            kept.append((number, line))
    return kept


def wrapped_items(lines: list[tuple[int, str]]) -> set[int]:
    """Line numbers of 'N. ' lines that continue a paragraph instead of starting a block."""
    found = set()
    for (_, before), (number, line) in zip(lines, lines[1:]):
        text = before.strip() and not before.startswith(" ") and not before.startswith(BLOCK_STARTS)
        if text and not ITEM.match(before) and ITEM.match(line):
            found.add(number)
    return found


def ordered_lists(lines: list[tuple[int, str]]) -> list[list[tuple[int, int]]]:
    """Groups of (line, written number) that a viewer renders as one ordered list."""
    groups: list[list[tuple[int, int]]] = []
    current: list[tuple[int, int]] = []
    wrapped = wrapped_items(lines)
    for number, line in lines:
        match = ITEM.match(line)
        if match and number in wrapped:
            continue
        if match:
            current.append((number, int(match.group(1))))
        elif current and line.strip() and not line.startswith(" "):
            groups.append(current)
            current = []
    return groups + ([current] if current else [])


def list_errors(lines: list[tuple[int, str]]) -> list[str]:
    """One message per list item whose shown number differs from the written one."""
    errors = []
    for group in ordered_lists(lines):
        start = group[0][1]
        for offset, (number, written) in enumerate(group):
            if written != start + offset:
                errors.append(f"linea {number}: escrito {written}, el visor muestra {start + offset}")
    return errors


def label_errors(lines: list[tuple[int, str]]) -> list[str]:
    """One message per label family whose numbers are not exactly 1..N."""
    families: dict[str, list[int]] = {}
    for _, line in lines:
        match = LABEL.match(line)
        if match:
            families.setdefault(match.group(1), []).append(int(match.group(2)))
    errors = []
    for word, numbers in families.items():
        expected = list(range(1, max(numbers) + 1))
        missing = sorted(set(expected) - set(numbers))
        repeated = sorted({n for n in numbers if numbers.count(n) > 1})
        if missing or repeated:
            errors.append(f"etiquetas '{word}': faltan {missing or 'ninguna'}, repetidas {repeated or 'ninguna'}")
    return errors


def paragraph_warnings(lines: list[tuple[int, str]]) -> list[str]:
    """One message per 'N. ' line that continues a paragraph instead of starting a block."""
    return [f"linea {number}: empieza con numero dentro de un parrafo; reflujar la frase"
            for number in sorted(wrapped_items(lines))]


def check(path: Path) -> int:
    """Print the findings of one file and return its error count."""
    lines = outside_fences(path.read_text(encoding="utf-8-sig").split("\n"))
    errors = list_errors(lines) + label_errors(lines)
    warnings = paragraph_warnings(lines)
    status = "OK" if not (errors or warnings) else f"{len(errors)} error(es), {len(warnings)} aviso(s)"
    print(f"{path.name}: {status}")
    for message in errors:
        print(f"  ERROR {message}")
    for message in warnings:
        print(f"  AVISO {message}")
    return len(errors)


def markdown_files(targets: list[str]) -> list[Path]:
    """Every .md file named by the arguments, folders searched one level deep and below."""
    files: list[Path] = []
    for target in targets:
        path = Path(target)
        files.extend(sorted(path.rglob("*.md")) if path.is_dir() else [path])
    return files


def main(argv: list[str]) -> int:
    """Check every file named on the command line."""
    if not argv:
        print(__doc__)
        return 2
    return 1 if sum(check(path) for path in markdown_files(argv)) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
