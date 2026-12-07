#!/usr/bin/env python3
"""La configuracion del lector: que carpetas muestra (colecciones), cual tiene las decisiones, contra
que know-how se comparan las notas, y donde escucha el servidor.

Sale de un lector.yaml. Se busca, en este orden: el que se pase con --config, el de la carpeta desde
donde se corre, y el de la carpeta del lector. Sin archivo queda lo de siempre: notes, tasks y pres
dentro de app/, el know-how en app/knowhow, y el servidor en 0.0.0.0:8765.

    servidor:                 opcional; sin el, 0.0.0.0 y 8765 (el puerto de la consola manda)
      host: 127.0.0.1
      puerto: 8765
    colecciones:              obligatoria; una por grupo de la barra lateral, en este orden
      - id: tasks             minusculas, numeros y guiones; va en la URL y en el navegador
        titulo: Tasks         opcional (por defecto el id)
        ruta: app/tasks       relativa a la carpeta del yaml, o absoluta
        color: "#d97706"      opcional; entre comillas, porque en YAML # empieza un comentario
    excluir:                  opcional; ninguna coleccion puede estar adentro (por defecto private_data)
      - private_data
    modulos:                  opcional; sin un modulo, esa seccion del lector queda vacia
      decisiones:
        coleccion: tasks
      dominio:
        knowhow: app/knowhow
        corpus: [notes, tasks]  opcional (por defecto, todas las colecciones)
    ubicaciones:              opcional; donde vive cada cosa, para las skills (python exec.py rutas)
      tasks: tasks            id de la coleccion donde van las investigaciones
      notas: notes            id de la coleccion donde van las notas
      metodologia: app/tasks/00_METODOLOGIA_TASK.md    cada una es un archivo; las que no estan, no se declaran
      metodologia_tdd: ...    indice_notas: ...    glosario: ...    tabla_de_skills: ...
      codigo:
        repo: ../codigo       carpeta del codigo del proyecto
        pruebas: tests/       dentro del repo, donde van las pruebas (es un texto)
        reglas: [../codigo/CLAUDE.md]    documentos donde el repo escribe sus reglas

Un yaml que no se puede usar no arranca el lector: ConfigError dice que esta mal y en que linea. Las
claves desconocidas, las repetidas y los valores vacios son error, no se ignoran.
"""
import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

APP_DIR = Path(__file__).resolve().parent
ARCHIVO = "lector.yaml"
HOST = "0.0.0.0"
PUERTO = 8765
EXCLUIR = ("private_data",)
RESERVADOS = ("api", "vendor")  # rutas propias del servidor
ID_VALIDO = re.compile(r"^[a-z0-9][a-z0-9-]*$")
COLOR_VALIDO = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
CLAVES = ("servidor", "colecciones", "excluir", "modulos", "ubicaciones")
RUTAS_UBICACION = ("metodologia", "metodologia_tdd", "indice_notas", "glosario", "tabla_de_skills")
UBICACIONES = ("tasks", "notas") + RUTAS_UBICACION + ("codigo.repo", "codigo.pruebas", "codigo.reglas")
CLAVES_UBICACIONES = ("tasks", "notas") + RUTAS_UBICACION + ("codigo",)
CLAVES_CODIGO = ("repo", "pruebas", "reglas")


class ConfigError(ValueError):
    """El lector.yaml no se puede usar: dice que y en que linea."""


@dataclass(frozen=True)
class Coleccion:
    id: str
    titulo: str
    ruta: Path
    color: str = None


@dataclass(frozen=True)
class Config:
    colecciones: tuple
    decisiones: str = None   # id de la coleccion con las tasks, o None si el modulo no esta
    knowhow: Path = None     # carpeta del know-how, o None si el modulo de dominio no esta
    corpus: tuple = ()       # ids de las colecciones que lee el comparador
    host: str = HOST
    puerto: int = PUERTO
    archivo: Path = None     # el yaml leido; None son los valores de siempre
    ubicaciones: tuple = ()  # pares (nombre, valor) de lo que el yaml declara; ver UBICACIONES

    def coleccion(self, id_):
        return next((c for c in self.colecciones if c.id == id_), None)

    def ubicacion(self, nombre):
        return next((v for n, v in self.ubicaciones if n == nombre), None)


def por_defecto(app_dir=None):
    """Lo que el lector mostro siempre: notes, tasks y pres dentro de app_dir."""
    app_dir = Path(app_dir) if app_dir else APP_DIR
    titulos = (("notes", "Notes"), ("tasks", "Tasks"), ("pres", "Presentaciones"))
    return Config(colecciones=tuple(Coleccion(i, t, app_dir / i) for i, t in titulos), decisiones="tasks",
                  knowhow=app_dir / "knowhow", corpus=("notes", "tasks"),
                  ubicaciones=(("tasks", "tasks"), ("notas", "notes"),
                               ("metodologia", app_dir / "tasks" / "00_METODOLOGIA_TASK.md")))


def _buscar(raiz, archivo, cwd):
    """El yaml que corresponde: el pedido a mano, el de la carpeta actual, el de la carpeta del lector; o None."""
    if archivo is not None:
        return Path(archivo)
    for carpeta in (cwd, raiz):
        if carpeta is not None and (Path(carpeta) / ARCHIVO).is_file():
            return Path(carpeta) / ARCHIVO
    return None


def resolver(raiz, archivo=None, cwd=None):
    """Con la que arranca el lector: archivo si se paso (tiene que existir), si no el lector.yaml de cwd (la
    carpeta desde donde se corre; None no la mira), si no el de raiz (la carpeta del lector), y si ninguno
    esta, la de siempre."""
    ruta = _buscar(raiz, archivo, cwd)
    return cargar(ruta) if ruta is not None else por_defecto()


def cargar(ruta):
    ruta = Path(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ConfigError("%s: no existe" % ruta) from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError("%s: no se puede leer (%s)" % (ruta, exc)) from None
    try:
        return _validar(yaml.load(texto, Loader=_Cargador), ruta.resolve())
    except _Falla as falla:
        donde = ", linea %d" % falla.linea if falla.linea else ""
        raise ConfigError("%s%s: %s" % (ruta.name, donde, falla.texto)) from None
    except yaml.YAMLError as exc:
        marca = getattr(exc, "problem_mark", None)
        donde = ", linea %d" % (marca.line + 1) if marca else ""
        raise ConfigError("%s%s: YAML mal escrito (%s)" % (ruta.name, donde, getattr(exc, "problem", None) or exc)) from None


# ---------------------------------------------------------------- lectura del yaml
class _Falla(Exception):
    def __init__(self, linea, texto):
        super().__init__(texto)
        self.linea, self.texto = linea, texto


class _Mapa(dict):
    """Un mapeo del yaml que recuerda en que linea empieza y en cual esta cada clave."""
    linea = None
    lineas = {}


class _Cargador(yaml.SafeLoader):
    """SafeLoader que no deja pasar una clave repetida (PyYAML se queda con la ultima sin avisar)."""


def _mapeo(loader, node):
    loader.flatten_mapping(node)
    mapa = _Mapa()
    mapa.linea, mapa.lineas = node.start_mark.line + 1, {}
    for nodo_clave, nodo_valor in node.value:
        clave = loader.construct_object(nodo_clave, deep=True)
        linea = nodo_clave.start_mark.line + 1
        if not isinstance(clave, str):
            raise _Falla(linea, "las claves son texto: %r no sirve" % (clave,))
        if clave in mapa:
            raise _Falla(linea, "la clave '%s' esta repetida (la primera esta en la linea %d)" % (
                clave, mapa.lineas[clave]))
        mapa[clave] = loader.construct_object(nodo_valor, deep=True)
        mapa.lineas[clave] = linea
    return mapa


_Cargador.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapeo)


# ---------------------------------------------------------------- validacion
def _nombre(donde, clave):
    return "%s.%s" % (donde, clave) if donde else clave


def _claves(mapa, permitidas, donde):
    """Ninguna clave fuera de permitidas, ninguna vacia."""
    for clave, valor in mapa.items():
        if clave not in permitidas:
            raise _Falla(mapa.lineas[clave], "clave desconocida '%s'%s (se esperaba una de: %s)" % (
                clave, " en " + donde if donde else "", ", ".join(permitidas)))
        if valor is None:
            raise _Falla(mapa.lineas[clave], "%s esta vacio (si el valor empieza con #, va entre comillas)" % (
                _nombre(donde, clave)))


def _mapa_de(valor, linea, nombre):
    if not isinstance(valor, dict):
        raise _Falla(linea, "%s debe ser un mapeo (clave: valor)" % nombre)
    return valor


def _texto(mapa, clave, donde):
    valor = mapa[clave]
    if not isinstance(valor, str) or not valor.strip():
        raise _Falla(mapa.lineas[clave], "%s debe ser un texto no vacio" % _nombre(donde, clave))
    return valor


def _dentro(carpeta, otra):
    """carpeta es otra o esta adentro de ella (sin distinguir mayusculas donde el sistema no las distingue)."""
    c, o = os.path.normcase(str(carpeta)), os.path.normcase(str(otra))
    return c == o or c.startswith(o.rstrip("\\/") + os.sep)


def _validar(datos, archivo):
    if datos is None:
        raise _Falla(None, "esta vacio")
    if not isinstance(datos, dict):
        raise _Falla(1, "la raiz debe ser un mapeo (clave: valor), no una lista ni un texto suelto")
    _claves(datos, CLAVES, "")
    base = archivo.parent
    host, puerto = _servidor(datos)
    excluir = _excluir(datos, base)
    colecciones = _colecciones(datos, base, excluir)
    ids = [c.id for c in colecciones]
    decisiones, knowhow, corpus = _modulos(datos, base, ids)
    return Config(colecciones=colecciones, decisiones=decisiones, knowhow=knowhow, corpus=corpus,
                  host=host, puerto=puerto, archivo=archivo, ubicaciones=_ubicaciones(datos, base, excluir, ids))


def _servidor(datos):
    if "servidor" not in datos:
        return HOST, PUERTO
    servidor = _mapa_de(datos["servidor"], datos.lineas["servidor"], "servidor")
    _claves(servidor, ("host", "puerto"), "servidor")
    host = _texto(servidor, "host", "servidor") if "host" in servidor else HOST
    puerto = servidor.get("puerto", PUERTO)
    if isinstance(puerto, bool) or not isinstance(puerto, int) or not 1 <= puerto <= 65535:
        raise _Falla(servidor.lineas["puerto"], "servidor.puerto debe ser un numero entre 1 y 65535")
    return host, puerto


def _excluir(datos, base):
    if "excluir" not in datos:
        return tuple((base / e).resolve() for e in EXCLUIR)
    lista = datos["excluir"]
    if not isinstance(lista, list) or not all(isinstance(e, str) and e.strip() for e in lista):
        raise _Falla(datos.lineas["excluir"], "excluir debe ser una lista de rutas")
    return tuple((base / e).resolve() for e in lista)


def _colecciones(datos, base, excluir):
    if "colecciones" not in datos:
        raise _Falla(None, "falta colecciones: la lista de carpetas que muestra el lector")
    lista, linea = datos["colecciones"], datos.lineas["colecciones"]
    if not isinstance(lista, list) or not lista:
        raise _Falla(linea, "colecciones debe ser una lista con al menos una coleccion")
    vistas, out = {}, []
    for i, item in enumerate(lista):
        donde = "colecciones[%d]" % i
        item = _mapa_de(item, linea, donde)
        _claves(item, ("id", "titulo", "ruta", "color"), donde)
        for clave in ("id", "ruta"):
            if clave not in item:
                raise _Falla(item.linea, "%s: falta %s" % (donde, clave))
        id_ = item["id"]
        if not isinstance(id_, str) or not ID_VALIDO.match(id_) or id_ in RESERVADOS:
            raise _Falla(item.lineas["id"], "%s.id %r no sirve: solo minusculas sin acentos, numeros y guiones, "
                         "empezando por letra o numero, y ni %s" % (donde, id_, " ni ".join(RESERVADOS)))
        if id_ in vistas:
            raise _Falla(item.lineas["id"], "%s.id '%s' esta repetido (ya lo usa colecciones[%d])" % (
                donde, id_, vistas[id_]))
        vistas[id_] = i
        titulo = _texto(item, "titulo", donde) if "titulo" in item else id_
        color = item.get("color")
        if color is not None and not (isinstance(color, str) and COLOR_VALIDO.match(color)):
            raise _Falla(item.lineas["color"], "%s.color debe ser un color #rgb o #rrggbb, entre comillas" % donde)
        ruta = (base / _texto(item, "ruta", donde)).resolve()
        if _dentro(base, ruta):
            raise _Falla(item.lineas["ruta"], "%s.ruta apunta a la carpeta del yaml o a una de arriba: una "
                         "coleccion es una carpeta propia" % donde)
        for prohibida in excluir:
            if _dentro(ruta, prohibida):
                raise _Falla(item.lineas["ruta"], "%s.ruta queda dentro de %s, que esta en excluir" % (
                    donde, prohibida.name))
        out.append(Coleccion(id_, titulo, ruta, color))
    return tuple(out)


def _id_de_coleccion(valor, linea, nombre, ids):
    if valor not in ids:
        raise _Falla(linea, "%s '%s' no es ninguna coleccion (hay: %s)" % (nombre, valor, ", ".join(ids)))
    return valor


def _modulos(datos, base, ids):
    if "modulos" not in datos:
        return None, None, ()
    modulos = _mapa_de(datos["modulos"], datos.lineas["modulos"], "modulos")
    _claves(modulos, ("decisiones", "dominio"), "modulos")
    decisiones = knowhow = None
    corpus = ()
    if "decisiones" in modulos:
        dec = _mapa_de(modulos["decisiones"], modulos.lineas["decisiones"], "modulos.decisiones")
        _claves(dec, ("coleccion",), "modulos.decisiones")
        if "coleccion" not in dec:
            raise _Falla(dec.linea, "modulos.decisiones: falta coleccion (la que tiene las tasks)")
        decisiones = _id_de_coleccion(dec["coleccion"], dec.lineas["coleccion"], "modulos.decisiones.coleccion", ids)
    if "dominio" in modulos:
        dom = _mapa_de(modulos["dominio"], modulos.lineas["dominio"], "modulos.dominio")
        _claves(dom, ("knowhow", "corpus"), "modulos.dominio")
        if "knowhow" not in dom:
            raise _Falla(dom.linea, "modulos.dominio: falta knowhow (la carpeta con los *.json)")
        knowhow = (base / _texto(dom, "knowhow", "modulos.dominio")).resolve()
        lista = dom.get("corpus", ids)
        if not isinstance(lista, list) or not lista:
            raise _Falla(dom.lineas["corpus"], "modulos.dominio.corpus debe ser una lista de colecciones")
        corpus = tuple(_id_de_coleccion(c, dom.lineas.get("corpus"), "modulos.dominio.corpus", ids) for c in lista)
    return decisiones, knowhow, corpus



def _ruta_de(base, texto, linea, nombre, excluir):
    ruta = (base / texto).resolve()
    for prohibida in excluir:
        if _dentro(ruta, prohibida):
            raise _Falla(linea, "%s queda dentro de %s, que esta en excluir" % (nombre, prohibida.name))
    return ruta


def _ubicaciones(datos, base, excluir, ids):
    """Los pares (nombre, valor) que el yaml declara, en el orden de UBICACIONES. tasks y notas valen el id de
    una coleccion; las demas, la ruta absoluta (codigo.pruebas es un texto, una ruta dentro del repositorio)."""
    if "ubicaciones" not in datos:
        return ()
    ub = _mapa_de(datos["ubicaciones"], datos.lineas["ubicaciones"], "ubicaciones")
    _claves(ub, CLAVES_UBICACIONES, "ubicaciones")
    found = {}
    for nombre in ("tasks", "notas"):
        if nombre in ub:
            _texto(ub, nombre, "ubicaciones")
            found[nombre] = _id_de_coleccion(ub[nombre], ub.lineas[nombre], "ubicaciones." + nombre, ids)
    for nombre in RUTAS_UBICACION:
        if nombre in ub:
            found[nombre] = _ruta_de(base, _texto(ub, nombre, "ubicaciones"), ub.lineas[nombre],
                                     "ubicaciones." + nombre, excluir)
    if "codigo" in ub:
        cod = _mapa_de(ub["codigo"], ub.lineas["codigo"], "ubicaciones.codigo")
        _claves(cod, CLAVES_CODIGO, "ubicaciones.codigo")
        if "repo" in cod:
            found["codigo.repo"] = _ruta_de(base, _texto(cod, "repo", "ubicaciones.codigo"), cod.lineas["repo"],
                                            "ubicaciones.codigo.repo", excluir)
        if "pruebas" in cod:
            found["codigo.pruebas"] = _texto(cod, "pruebas", "ubicaciones.codigo")
        if "reglas" in cod:
            lista = cod["reglas"]
            if not isinstance(lista, list) or not lista or not all(isinstance(r, str) and r.strip() for r in lista):
                raise _Falla(cod.lineas["reglas"], "ubicaciones.codigo.reglas debe ser una lista de rutas")
            found["codigo.reglas"] = tuple(_ruta_de(base, r, cod.lineas["reglas"], "ubicaciones.codigo.reglas", excluir)
                                           for r in lista)
    return tuple((n, found[n]) for n in UBICACIONES if n in found)


# ---------------------------------------------------------------- python exec.py rutas
def _con_existencia(ruta):
    return "%s (%s)" % (ruta, "existe" if Path(ruta).exists() else "no existe")


def texto_rutas(raiz, archivo=None, cwd=None):
    """El mapa de donde vive cada cosa, en texto, para que una skill lo lea al abrirse. Nunca falla: si el
    lector.yaml no se puede usar, lo dice en el texto (una skill que no abre no ayuda a nadie). Solo habla
    de rutas: no lee credenciales, no sale a la red y no escribe nada."""
    ruta = _buscar(raiz, archivo, cwd)
    try:
        cfg = cargar(ruta) if ruta is not None else por_defecto()
    except ConfigError as exc:
        return ("Configuracion: ERROR: %s\n"
                "Mientras no se arregle, las skills usan su resumen interno.\n" % exc)
    lines = ["Configuracion: %s" % (cfg.archivo or "la de siempre (no hay lector.yaml)"),
             "Carpeta del proyecto: %s" % (cfg.archivo.parent if cfg.archivo else Path(raiz).resolve()),
             "Ubicaciones:"]
    for nombre in UBICACIONES:
        valor = cfg.ubicacion(nombre)
        if valor is None:
            texto = "no declarada"
        elif nombre in ("tasks", "notas"):
            texto = "coleccion %s -> %s" % (valor, _con_existencia(cfg.coleccion(valor).ruta))
        elif nombre == "codigo.pruebas":
            texto = valor
        elif nombre == "codigo.reglas":
            texto = "; ".join(_con_existencia(r) for r in valor)
        else:
            texto = _con_existencia(valor)
        lines.append("  %s: %s" % (nombre, texto))
    lines.append("Una ubicacion no declarada no existe en este proyecto: la skill usa su resumen y lo dice en el reporte.")
    return "\n".join(lines) + "\n"
