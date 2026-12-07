"""Guardas del paquete antes de compartirlo: nada de un cliente o engagement concreto, y que lo que el ejemplo
declara exista de verdad. No prueban comportamiento del lector (eso lo hacen las demas pruebas)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import configuracion as C  # noqa: E402

# Lo que no debe aparecer en ningun archivo de texto del paquete. Las siglas llevan limite de palabra.
PROHIBIDO = re.compile(
    r"usuario-local|C:/Users/|C:\\\\Users\\\\|cliente-confidencial|\b999001\b",
    re.IGNORECASE,
)
EXTENSIONES = {".py", ".md", ".yaml", ".yml", ".txt", ".js", ".html", ".json", ".example", ".toml", ".cfg"}
OMITIR_CARPETAS = {".venv", ".git", "__pycache__", ".pytest_cache", "node_modules", "private_data"}
OMITIR_ARCHIVOS = {"test_repo_limpio.py", "mermaid.min.js"}  # este archivo nombra los terminos; mermaid es de terceros


def buscar_rastros(raiz):
    """[(ruta relativa, linea, texto)] de cada linea de texto que nombre algo prohibido."""
    raiz = Path(raiz)
    hallazgos = []
    for p in sorted(raiz.rglob("*")):
        rel = p.relative_to(raiz)
        if not p.is_file() or OMITIR_CARPETAS & set(rel.parts) or p.name in OMITIR_ARCHIVOS:
            continue
        if p.suffix.lower() not in EXTENSIONES and p.name not in {".gitignore", ".env.example"}:
            continue
        for n, linea in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if PROHIBIDO.search(linea):
                hallazgos.append((rel.as_posix(), n, linea.strip()[:80]))
    return hallazgos


def test_the_package_names_no_client_engagement_or_real_ticket():
    assert buscar_rastros(ROOT) == []


def test_the_scanner_does_detect_a_trace(tmp_path):
    # un control que da verde tiene que poder dar rojo
    (tmp_path / "nota.md").write_text("ok\nel cliente-confidencial y el ticket 999001\n", encoding="utf-8")
    (tmp_path / "limpio.md").write_text("nada que ver\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "x.py").write_text("cliente-confidencial\n", encoding="utf-8")  # las carpetas omitidas no cuentan
    assert [(r, n) for r, n, _ in buscar_rastros(tmp_path)] == [("nota.md", 2)]


def test_the_env_template_ships_without_a_token():
    texto = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^PROJECT_TRACKER_TOKEN=\s*$", texto, re.MULTILINE)


def test_everything_the_example_config_declares_exists():
    if not (ROOT.parent / "memoria").is_dir():
        pytest.skip("no hay carpeta de memoria junto al repo")
    cfg = C.cargar(ROOT / "lector.ejemplo.yaml")
    faltan = [c.ruta.name for c in cfg.colecciones if not c.ruta.is_dir()]
    assert faltan == [], "colecciones sin carpeta: %s" % faltan
    assert cfg.knowhow is None or cfg.knowhow.is_dir()
    for nombre in C.RUTAS_UBICACION:
        ruta = cfg.ubicacion(nombre)
        assert ruta is None or Path(ruta).is_file(), "%s apunta a un archivo que no existe: %s" % (nombre, ruta)


def test_the_repo_holds_only_the_tool_not_the_notes():
    """Las notas, tasks y know-how viven en la carpeta de memoria (volumen), no en este repo."""
    for carpeta in ("docs", "app/knowhow", "private_data"):
        assert not (ROOT / carpeta).exists(), "%s no debe vivir en el repo de la herramienta" % carpeta
