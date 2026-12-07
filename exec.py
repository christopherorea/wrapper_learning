#!/usr/bin/env python3
"""Runs the notes/tasks/pres reader (app/server.py's Flask app). Lives at the
repo root as a personal shortcut, not committed via the usual review flow.

Usage (from this folder, any shell):
    python exec.py [port] [--config lector.yaml]    # default port 8765
    python exec.py rutas [--config lector.yaml]     # the map of where things live, as text

Reads a lector.yaml: which folders the reader shows, where the decisions and the
know-how live, where each skill finds its documents, host and port. It looks, in
this order, for the file given with --config, the one in the folder the command
is run from, and the one in this folder. Without any, the usual notes/tasks/pres
under app/. A port on the command line beats the one in the yaml. A yaml that
cannot be used stops the reader here, with what is wrong and on which line (see
app/configuracion.py).

`rutas` prints that map (each location with its path and whether it exists) and
always ends well, even with a broken yaml: the skills run it when they open, and a
skill whose command fails does not open at all. It only talks about paths: it
reads no credentials, does not go to the network and writes nothing.

By default binds to every interface (0.0.0.0) so the reader opens from a phone on the
same Wi-Fi. See app/server.py's own docstring for what it actually serves.

Needs `flask` and `pyyaml` installed (`python -m pip install flask pyyaml`).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "app"))

import configuracion  # noqa: E402
import server  # noqa: E402


def _utf8_stdout():
    # la consola de Windows suele ser cp1252: una ruta con acento saldria rota o rompia la orden
    if (getattr(sys.stdout, "encoding", None) or "").lower().replace("-", "") != "utf8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None, root=ROOT, cwd=None):
    """root: la carpeta del lector; cwd: la carpeta desde donde se corre (la actual si no se dice)."""
    cwd = Path(cwd) if cwd is not None else Path.cwd()
    parser = argparse.ArgumentParser(prog="exec.py", description="Levanta el lector de notes, tasks y pres.")
    parser.add_argument("puerto", nargs="?", help="puerto (manda sobre el del yaml; por defecto 8765), o la orden rutas")
    parser.add_argument("--config", help="un lector.yaml (por defecto, el de la carpeta actual o el de la del lector)")
    args = parser.parse_args(argv)
    if args.puerto == "rutas":
        _utf8_stdout()
        sys.stdout.write(configuracion.texto_rutas(root, args.config, cwd))
        return 0
    if args.puerto is not None and not args.puerto.isdigit():
        parser.error("el puerto debe ser un numero, o la orden rutas: %r" % args.puerto)
    port = int(args.puerto) if args.puerto else None
    try:
        cfg = configuracion.resolver(root, args.config, cwd)
    except configuracion.ConfigError as exc:
        print("No arranca el lector: %s" % exc, file=sys.stderr)
        return 1
    server.run(cfg, port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
