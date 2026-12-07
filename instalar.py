#!/usr/bin/env python3
"""Primera configuracion del proyecto, en un solo comando. Solo usa la biblioteca estandar.

    python instalar.py                  pregunta por el gestor de proyectos opcional (Enter para saltar)
    python instalar.py --sin-preguntas  no pregunta nada: deja el .env como plantilla
    python instalar.py --sin-venv       no crea el entorno ni instala dependencias

Hace, en orden, y nunca pisa un archivo que ya existe (se puede correr de nuevo sin riesgo):
  1. crea .venv e instala requirements.txt
  2. copia lector.ejemplo.yaml como lector.yaml
  3. crea las carpetas que declara el lector.yaml (colecciones y know-how)
  4. copia .env.example como .env y, si se quiere, completa PROJECT_TRACKER (trello | ado | github) y su token
  5. imprime el mapa de ubicaciones (python exec.py rutas) para que veas que quedo bien
"""
import argparse
import getpass
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAMPOS_ENV = (
    ("MEMORIA_DIR", "Carpeta donde guardas tu memoria (Enter para usar ./seed/memoria)", False),
    ("SKILLS_DIR", "Carpeta donde guardas tus skills (Enter para usar ./seed/skills)", False),
    ("PROJECT_TRACKER", "Gestor de proyectos opcional: trello, ado o github (Enter para saltar)", False),
    ("PROJECT_TRACKER_URL", "URL de la organizacion o repositorio (opcional)", False),
    ("PROJECT_TRACKER_BOARD", "Nombre o ID del proyecto o tablero (opcional)", False),
    ("PROJECT_TRACKER_TOKEN", "Token de solo lectura (opcional, no se muestra)", True),
)


def sembrar_carpeta(origen, destino):
    """Copia archivos de seed/ hacia destino solo si no existen; nunca pisa nada."""
    origen, destino = Path(origen), Path(destino)
    if not origen.is_dir():
        return 0
    copiados = 0
    for src in origen.rglob("*"):
        if not src.is_file():
            continue
        dst = destino / src.relative_to(origen)
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copiados += 1
    return copiados


def python_del_venv(root):
    sub = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return Path(root) / ".venv" / sub


def preparar_venv(root):
    """Crea .venv si falta e instala requirements.txt. Devuelve el python del entorno."""
    root = Path(root)
    py = python_del_venv(root)
    if not py.is_file():
        print("Creando .venv ...", flush=True)
        venv.EnvBuilder(with_pip=True).create(root / ".venv")
    print("Instalando dependencias ...", flush=True)
    subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(root / "requirements.txt")], check=True)
    return py


def copiar_si_falta(origen, destino):
    """Copia origen a destino solo si destino no existe. True si copio."""
    if Path(destino).exists():
        return False
    shutil.copyfile(origen, destino)
    return True


def preparar_carpetas(root, python):
    """Crea las carpetas que declara el lector.yaml, leyendolo con el python del entorno."""
    codigo = (
        "import sys; sys.path.insert(0, 'app'); import configuracion as C\n"
        "cfg = C.cargar('lector.yaml')\n"
        "carpetas = [c.ruta for c in cfg.colecciones] + ([cfg.knowhow] if cfg.knowhow else [])\n"
        "[p.mkdir(parents=True, exist_ok=True) for p in carpetas]\n"
        "print('\\n'.join(str(p) for p in carpetas))\n"
    )
    done = subprocess.run([str(python), "-I", "-c", codigo], cwd=str(root), capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit("El lector.yaml no se pudo leer:\n" + (done.stderr or done.stdout).strip())
    return done.stdout.split("\n")[:-1]


def escribir_env(ruta, valores):
    """Pone cada valor no vacio en su linea CLAVE= del .env, sin tocar el resto."""
    texto = Path(ruta).read_text(encoding="utf-8")
    for clave, valor in valores.items():
        if not valor:
            continue
        texto, n = re.subn(rf"^{clave}=.*$", lambda _m, c=clave, v=valor: f"{c}={v}", texto, flags=re.MULTILINE)
        if n == 0:
            texto += f"\n{clave}={valor}\n"
    Path(ruta).write_text(texto, encoding="utf-8")


def pedir_valores():
    """Pregunta los datos de Azure Boards; en blanco = lo completas despues."""
    print("\nReferencia de proyecto opcional (Trello, ADO o GitHub Projects). Enter para saltar.")
    valores = {}
    for clave, texto, secreto in CAMPOS_ENV:
        pedir = getpass.getpass if secreto else input
        valores[clave] = pedir(f"  {texto}: ").strip()
    return valores


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description="Primera configuracion del proyecto.")
    parser.add_argument("--sin-preguntas", action="store_true", help="no pregunta; deja el .env como plantilla")
    parser.add_argument("--sin-venv", action="store_true", help="no crea .venv ni instala dependencias")
    args = parser.parse_args(argv)
    root = Path(root)

    python = python_del_venv(root) if args.sin_venv else preparar_venv(root)
    if not python.is_file():
        python = Path(sys.executable)

    print("lector.yaml:", "creado desde lector.ejemplo.yaml" if copiar_si_falta(
        root / "lector.ejemplo.yaml", root / "lector.yaml") else "ya existia, no se toca")
    for carpeta in preparar_carpetas(root, python):
        print("  carpeta lista:", carpeta)

    creado = copiar_si_falta(root / ".env.example", root / ".env")
    print(".env:", "creado desde .env.example" if creado else "ya existia, no se toca")
    if creado and not args.sin_preguntas:
        valores = pedir_valores()
        escribir_env(root / ".env", valores)
        if valores.get("MEMORIA_DIR"):
            n = sembrar_carpeta(root / "seed" / "memoria", valores["MEMORIA_DIR"])
            if n:
                print(f"  seed memoria: {n} archivos base copiados a {valores['MEMORIA_DIR']}")
        if valores.get("SKILLS_DIR"):
            n = sembrar_carpeta(root / "seed" / "skills", valores["SKILLS_DIR"])
            if n:
                print(f"  seed skills: {n} archivos base copiados a {valores['SKILLS_DIR']}")

    print("\nMapa de ubicaciones:\n", flush=True)
    subprocess.run([str(python), "-I", str(root / "exec.py"), "rutas"], cwd=str(root), check=False)
    print("\nListo. Para levantar el lector:  %s exec.py" % python.relative_to(root) if python.is_relative_to(root)
          else "\nListo. Para levantar el lector:  python exec.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
