# -*- mode: python ; coding: utf-8 -*-
# Spec de PyInstaller para SongScanner. Funciona igual en Windows y Linux.
# No se ejecuta a mano: lo lanza  python scripts/build.py
import os

ENTRY = os.environ.get("SONGSCANNER_ENTRY", "app/cli.py")             # build.py --gui: app/main.py
NAME = os.environ.get("SONGSCANNER_NAME", "songscanner-cli")
WINDOWED = os.environ.get("SONGSCANNER_WINDOWED", "0") == "1"         # 1 = sin consola (para la GUI)

from importlib.util import find_spec
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# ---------------------------------------------------------------------------------------------------------
# Archivos que NO son código y que PyInstaller no copia solo (los carga el propio paquete en ejecución).
# Si uno falta, el .exe arranca pero falla al usar esa función. scripts/build.py lo comprueba al terminar
# (verify_bundle) para que se vea en la build y no al usar la aplicación.
#   basic_pitch  saved_models/icassp_2022/nmp.onnx             -> la transcripción
#   resampy      data/*.npz                                   -> filtros de remuestreo (los usa Basic Pitch)
#   pretty_midi  SIN TimGM6mb.sf2 (GPL-2): el SoundFont lo descarga la app (GeneralUser GS)
#   music21      datos de tablas, sin el corpus (60 MB que no se usan)
#   librosa      ficheros .pyi (lazy_loader los lee al importar)
# ---------------------------------------------------------------------------------------------------------
DATA_PACKAGES = {
    "basic_pitch": {},
    "resampy": {},
    "pretty_midi": {"excludes": ["**/*.sf2"]},          # TimGM6mb.sf2 es GPL: nunca dentro del ejecutable
    "librosa": {},
    "music21": {"excludes": ["**/corpus/**", "**/test/**"]},
}
# Módulos que se cargan por nombre en ejecución y que PyInstaller no ve al analizar el código.
DYNAMIC_PACKAGES = []

# Componentes apagados para esta distribución (SONGSCANNER_DISTRIBUTION=release, SONGSCANNER_DISABLED=...): sus
# paquetes no se meten en el ejecutable. La lista está en app/config/distribution.py.
import sys
sys.path.insert(0, SPECPATH)
from app.config.distribution import excluded_packages
EXCLUDED = excluded_packages()
for package in EXCLUDED:
    DATA_PACKAGES.pop(package, None)
DYNAMIC_PACKAGES = [p for p in DYNAMIC_PACKAGES if p not in EXCLUDED]
print("SongScanner: paquetes excluidos de esta distribución:", ", ".join(EXCLUDED) or "ninguno")

# Módulos de Qt solo GPL/comercial (no se usan) y paquetes opcionales que algunas dependencias intentan importar
# (pandas, music21…) pero SongScanner no necesita: fuera, para no inflar el ejecutable ni arrastrar más licencias.
GPL_QT_MODULES = ["PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtGraphsWidgets",
                  "PySide6.QtVirtualKeyboard", "PySide6.QtQuick3D", "PySide6.QtNetworkAuth"]
UNUSED = [
    "matplotlib", "mpl_toolkits", "pylab",                          # gráficos: los dibujamos con QPainter
    "tensorflow", "tensorflow_estimator", "tensorflow_io_gcs_filesystem", "tensorboard", "keras", "tf_keras",
    "tflite_runtime", "coremltools",                                # Basic Pitch va con ONNX Runtime, no con estos
    "pytest", "_pytest", "pluggy", "iniconfig", "pygments",          # herramientas de desarrollo
    "openpyxl", "odf", "xlsxwriter", "python_calamine", "lxml", "bs4", "IPython", "notebook", "jedi", "tornado",
    "zmq",                                                           # opcionales de pandas / music21
]

datas = []
for package, options in DATA_PACKAGES.items():
    if find_spec(package) is not None:                       # solo los que estén instalados en este entorno
        datas += collect_data_files(package, **options)

# Archivos propios que se leen del disco al ejecutarse: el manual y las preguntas frecuentes (Inicio), el icono y el
# vídeo explicativo (app/gui/resources/video.mp4, video_en.webm…). Las notas internas (LEEME, README) no se copian.
import re
INTERNAL_DOCS = re.compile(r"^(LEEME|README)([._-].*)?$", re.IGNORECASE)
VIDEO = re.compile(r"^video(_[a-z]{2})?\.(mp4|webm|mkv|mov|m4v|avi)$", re.IGNORECASE)
RESOURCES = "app/gui/resources"
for folder in (f"{RESOURCES}/manual", f"{RESOURCES}/app_icon"):
    for current, _dirs, files in os.walk(os.path.join(SPECPATH, folder)):
        relative = os.path.relpath(current, SPECPATH)
        for name in files:
            if not INTERNAL_DOCS.match(name):
                datas.append((os.path.join(current, name), relative))
for name in os.listdir(os.path.join(SPECPATH, RESOURCES)):
    if VIDEO.match(name):
        datas.append((os.path.join(SPECPATH, RESOURCES, name), RESOURCES))

# Perfil grabado en el ejecutable (lo lee app/config/distribution.py): lo apagado al compilar sigue apagado aunque
# alguien cambie el .env, porque sus paquetes ya no están dentro.
import json
from app.config.distribution import build_profile_data
WORK = os.path.join(SPECPATH, "build")
os.makedirs(WORK, exist_ok=True)
profile_file = os.path.join(WORK, "build_profile.json")
with open(profile_file, "w", encoding="utf-8") as f:
    json.dump(build_profile_data(), f)
datas.append((profile_file, "app/config"))

hiddenimports = ["pkg_resources"]                            # resampy lo importa; va con setuptools<81
for package in DYNAMIC_PACKAGES:
    if find_spec(package) is not None:
        hiddenimports += collect_submodules(package)
# Los separadores se buscan solos al arrancar (registry.py), sin un import que PyInstaller pueda ver: se meten todos.
hiddenimports += collect_submodules("app.core.processors.separation")

a = Analysis(
    [os.path.join(SPECPATH, ENTRY)],
    pathex=[SPECPATH],               # raíz del proyecto, para que encuentre el paquete "app"
    binaries=[],
    datas=datas,                     # vendor/  lo copia scripts/build.py DESPUÉS del build
    hiddenimports=hiddenimports,
    excludes=["tkinter", *GPL_QT_MODULES, *UNUSED, *EXCLUDED],
    noarchive=False,
)
# Bibliotecas y plugins de Qt que solo existen con licencia GPL o comercial (p. ej. el teclado virtual, que el plugin
# de métodos de entrada de Linux arrastra): fuera, aunque PyInstaller los haya recogido. build.py comprueba que no hay.
sys.path.insert(0, os.path.join(SPECPATH, "scripts"))
from third_party import GPL_QT, is_gpl_qt
a.binaries = [entry for entry in a.binaries if not is_gpl_qt(entry[0])]
a.datas = [entry for entry in a.datas if not is_gpl_qt(entry[0])]
pyz = PYZ(a.pure)

# Qué paquetes de Python han entrado: scripts/build.py copia sus licencias a dist/<app>/licenses/python/.
from third_party import distributions_for_modules, top_level_names
bundled = top_level_names([entry[0] for toc in (a.pure, a.binaries, a.datas) for entry in toc])
with open(os.path.join(WORK, "bundled_distributions.json"), "w", encoding="utf-8") as f:
    json.dump({"distributions": distributions_for_modules(bundled), "excluded": EXCLUDED}, f, indent=1)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,           # --onedir (obligatorio por la licencia LGPL de Qt)
    name=NAME,
    console=not WINDOWED,
    upx=False,
    icon=os.environ.get("SONGSCANNER_ICON") or None,   # lo prepara scripts/build.py (app/gui/resources/app_icon/)
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=NAME)
