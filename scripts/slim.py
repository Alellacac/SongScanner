"""
Adelgaza la carpeta de paquetes de Python de una instalación (install_finish.py lo hace al instalar): quita lo que
SongScanner nunca usa y no cambia nada de lo que hace. Es lo mismo que la build de PyInstaller deja fuera
(songscanner.spec), pero sobre los paquetes ya instalados con pip/uv.

    python slim.py <site-packages>          # muestra lo que ocupa cada parte y lo borra

Qué se quita:
  * Qt: QtWebEngine (un Chromium entero), 3D, Designer, los controles QML/Quick, herramientas de desarrollo
    (designer, linguist, uic…), sus traducciones, los envoltorios de Python de módulos que no se importan y los
    módulos de Qt que solo tienen licencia GPL o comercial. Se quedan Core, Gui, Widgets, Multimedia (con el Quick
    mínimo que necesita su plugin de FFmpeg), Pdf, Svg, Network y UiTools (LGPL), que es lo que usa la aplicación.
  * Traducciones de Qt: solo qtbase_*.qm, la única que carga app/gui/i18n.py.
  * PyTorch: cabeceras C++, bibliotecas .lib, cmake y protoc: solo sirven para compilar, no para ejecutar.
  * ONNX Runtime: sus herramientas de cuantización y de transformers (Python que nunca se importa).
  * Las carpetas tests/ de los paquetes, el corpus de partituras y las escalas Scala de music21 (no se usan) y el
    SoundFont TimGM6mb.sf2 de pretty_midi (GPL; la app descarga GeneralUser GS).
  * Del Python instalado (slim_python): Tcl/Tk y tkinter, IDLE, ensurepip, los tests de la biblioteca estándar y
    las cabeceras C y los lanzadores .exe de Scripts/.
matplotlib y scikit-learn ni se instalan (installer/install-excludes.txt).

Rendimiento y avance: _outermost() era cuadrático (comparaba cada ruta con todas las demás creando objetos Path) y con
~7000 candidatos tardaba más de 6 minutos con la CPU al 100 % y sin tocar el disco. Ahora es lineal. El borrado se
reparte entre varios hilos (son árboles disjuntos) y slim()/slim_python() aceptan `progress(fase, hecho, total, texto)`
para informar de lo que van haciendo («buscar» y «borrar»).
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from third_party import is_gpl_qt  # noqa: E402

# Partes de Qt que no usa SongScanner (por nombre de archivo o carpeta, sin distinguir mayúsculas).
QT_UNUSED = re.compile(r"webengine|qt6?3d|quick3d|designer|scxml|statemachine|remoteobjects|sensors|serialport|"
                       r"serialbus|bluetooth|nfc|location|positioning|texttospeech|httpserver|spatialaudio|"
                       r"webchannel|websockets|webview|lottie|qt6?help|shadertools|waylandcompositor|"
                       r"labs(animation|folderlistmodel|platform|qmlmodels|settings|sharedimage|wavefrontmesh)|"
                       r"quick(controls2|dialogs2|effects|layouts|particles|templates2|test|timeline|vectorimage|"
                       r"widgets)|multimediaquick|pdfquick|qml(compiler|core|localstorage|network|xmllistmodel)",
                       re.IGNORECASE)
QT_PLUGINS_UNUSED = {"sqldrivers", "assetimporters", "wayland-graphics-integration-server", "renderplugins",
                     "geometryloaders", "geoservices", "qmllint", "canbus", "qmltooling", "position", "renderers",
                     "sceneparsers"}
# Módulos de PySide6 que importa SongScanner (y qt-material): el resto de envoltorios Qt*.pyd / .abi3.so sobran.
QT_PYTHON_USED = {"QtCore", "QtGui", "QtWidgets", "QtMultimedia", "QtMultimediaWidgets", "QtNetwork", "QtPdf",
                  "QtPdfWidgets", "QtSvg", "QtSvgWidgets", "QtUiTools"}
QT_DIRS = {"qml", "metatypes", "typesystems", "include", "glue", "doc", "resources"}   # resources = la de WebEngine
QT_TOOLS = {"assistant", "balsam", "balsamui", "designer", "linguist", "lrelease", "lupdate", "qmlcachegen",
            "qmlformat", "qmlimportscanner", "qmllint", "qmlls", "qmltyperegistrar", "qsb", "rcc", "uic",
            "svgtoqml", "qtwebengineprocess"}
QT_TRANSLATIONS_KEPT = ("qtbase_",)                             # la única que carga app/gui/i18n.py
TORCH_DEV = ("include", "share", "test")                         # torch/<estas>: solo para compilar o probar torch
# Partes de otros paquetes que solo sirven para desarrollar o probar (no se importan al usarlos).
EXTRAS = ("torch/bin/protoc*", "onnxruntime/transformers", "onnxruntime/quantization", "onnxruntime/tools",
          "music21/musicxml/lilypondTestSuite/*.xml", "music21/audioSearch/test_audio.wav")
# Del intérprete. Por separado: en Windows las rutas no distinguen mayúsculas y "lib/thread*" (Tcl de Linux) se
# llevaría Lib/threading.py. terminfo se queda: la usa la terminal de SongScanner.
PYTHON_UNUSED_LINUX = ("lib/python3.*/ensurepip", "lib/python3.*/idlelib", "lib/python3.*/tkinter",
                       "lib/python3.*/turtledemo", "lib/python3.*/test", "lib/python3.*/lib-dynload/_tkinter*",
                       "lib/libtcl*", "lib/libtk*", "lib/tcl[0-9]*", "lib/tk[0-9]*", "lib/itcl*", "lib/thread[0-9]*",
                       "include", "share/man")
PYTHON_UNUSED_WINDOWS = ("Lib/ensurepip", "Lib/idlelib", "Lib/tkinter", "Lib/turtledemo", "Lib/test", "tcl",
                         "DLLs/_tkinter.pyd", "DLLs/tcl[0-9]*.dll", "DLLs/tk[0-9]*.dll", "include", "libs",
                         "Scripts")                               # lanzadores .exe de los paquetes


REMOVE_WORKERS = 8                                               # hilos para borrar (árboles independientes)
SEARCH_PASSES = 5                                                # pasos de unused_parts, para informar del avance


def _size(path: Path) -> int:
    """Bytes de ficheros regulares bajo `path` (sin seguir enlaces). Con scandir: en Windows el tamaño ya viene en la
    entrada del directorio, sin una llamada más por fichero."""
    try:
        if path.is_symlink() or path.is_file():
            return path.lstat().st_size
    except OSError:
        return 0
    total, pending = 0, [str(path)]
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def _qt_unused(pyside: Path) -> list[Path]:
    found = []
    for path in pyside.rglob("*"):
        name = path.name.lower()
        stem = name.split(".")[0]
        relative = path.relative_to(pyside).parts
        if path.is_dir() and ((name in QT_DIRS and relative[0] in (name, "Qt")) or QT_UNUSED.search(name)
                              or (path.parent.name == "plugins" and name in QT_PLUGINS_UNUSED)):
            found.append(path)                                   # PySide6/<x>, PySide6/Qt/<x>, qtwebengine_locales…
        elif path.is_file() and len(relative) == 1 and (
                name.endswith(".pyi") or (stem.startswith("qt") and name.endswith((".pyd", ".so"))
                                          and path.name.split(".")[0] not in QT_PYTHON_USED)):
            found.append(path)                                   # envoltorio de Python de un módulo que no se usa
        elif path.is_file() and (stem in QT_TOOLS or QT_UNUSED.search(name) or is_gpl_qt(str(path))):
            found.append(path)
        elif path.is_file() and path.parent.name == "translations" and name.endswith(".qm") \
                and not name.startswith(QT_TRANSLATIONS_KEPT):
            found.append(path)
    return found


def unused_parts(site: Path, progress=None) -> list[Path]:
    """Lo que se puede borrar de `site` (carpetas antes que su contenido, sin repetir).
    `progress("buscar", paso, SEARCH_PASSES, texto)` se llama al terminar cada paso de la búsqueda."""
    site = Path(site)
    found: list[Path] = []

    def step(number: int, text: str) -> None:
        if progress:
            progress("buscar", number, SEARCH_PASSES, text)

    if (site / "PySide6").is_dir():
        found += _qt_unused(site / "PySide6")
    step(1, "Qt (PySide6)")
    torch = site / "torch"
    if torch.is_dir():
        found += [torch / name for name in TORCH_DEV if (torch / name).is_dir()]
        found += list((torch / "lib").glob("*.lib"))
    step(2, "PyTorch")
    found += [p for p in site.glob("*/**/tests") if p.is_dir()]                  # también <paquete>/tests
    step(3, "carpetas tests/ de todos los paquetes")
    corpus = site / "music21" / "corpus"
    if corpus.is_dir():
        found += [p for p in corpus.iterdir() if p.is_dir() and p.name != "__pycache__"]
    found += list((site / "music21" / "scale" / "scala" / "scl").glob("*.scl"))   # sin tocar su __init__.py
    found += [p for p in (site / "pretty_midi").glob("*.sf2")]
    found += [p for pattern in EXTRAS for p in site.glob(pattern)]
    step(4, "music21, pretty_midi y otros")
    result = _outermost(found)
    step(5, f"{len(result)} elementos que se pueden borrar")
    return result


def _outermost(found: list[Path]) -> list[Path]:
    """Se queda solo con las rutas que no están dentro de otra de la lista. Lineal: cada ruta se compara con SUS
    carpetas padre (unas 10) en un conjunto, en vez de con todas las demás (antes: cuadrático, minutos)."""
    kept: set[Path] = set()                                      # Path: misma comparación (mayúsculas en Windows)
    unique: list[Path] = []
    for path in sorted(set(found), key=lambda p: (len(p.parts), str(p))):
        if not any(parent in kept for parent in path.parents):
            kept.add(path)
            unique.append(path)
    return unique


def unused_python_parts(prefix: Path) -> list[Path]:
    """Lo que sobra del intérprete instalado en `prefix` (la carpeta python/ de SongScanner)."""
    prefix = Path(prefix)
    patterns = PYTHON_UNUSED_WINDOWS if (prefix / "python.exe").is_file() else PYTHON_UNUSED_LINUX
    return _outermost([p for pattern in patterns for p in prefix.glob(pattern)])


def slim_python(prefix: Path, progress=None) -> int:
    return _remove(unused_python_parts(prefix), progress)


def slim(site: Path, progress=None) -> int:
    """Borra lo que no se usa. Devuelve los bytes liberados."""
    return _remove(unused_parts(site, progress), progress)


def _remove_one(path: Path) -> int:
    size = _size(path)
    try:
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
        return size
    except OSError:
        return 0                                                 # no es grave: solo ocupa más


def _remove(paths: list[Path], progress=None) -> int:
    """Borra en paralelo (las rutas son disjuntas: _outermost). `progress("borrar", hechos, total, texto)`."""
    freed, done, total = 0, 0, len(paths)
    if progress:
        progress("borrar", 0, total, "0 MB liberados")
    if not paths:
        return 0
    with ThreadPoolExecutor(max_workers=REMOVE_WORKERS, thread_name_prefix="borrar") as pool:
        for future in as_completed([pool.submit(_remove_one, path) for path in paths]):
            freed += future.result()
            done += 1
            if progress:
                progress("borrar", done, total, f"{freed / 2**20:.0f} MB liberados")
    return freed


if __name__ == "__main__":
    print(f"Liberados {slim(Path(sys.argv[1])) / 2**20:.0f} MB")
