"""
Licencias de terceros en la build: las recoge y comprueba que no falta ni sobra nada.

Lo usa scripts/build.py después de PyInstaller (no hace falta ejecutarlo a mano):

    collect_python_licenses(...)   copia el LICENSE / COPYING / NOTICE de cada paquete de Python que ha entrado en el
                                   ejecutable a dist/<app>/licenses/python/<paquete>/ y escribe un INDEX.md
    copy_python_license(...)       la licencia del propio intérprete de Python (PSF + sus componentes)
    audit(...)                     lista de problemas de licencia en la carpeta final (la build falla si hay alguno)

Qué paquetes han entrado lo sabe songscanner.spec (escribe build/bundled_distributions.json con los nombres).
Algunos paquetes no traen su licencia en el wheel (PySide6, shiboken6): para esos se usa el texto de licenses/
(FALLBACK). Si aparece un paquete sin licencia y sin entrada en FALLBACK, el INDEX lo marca con ⚠ y audit avisa.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
LICENSES_DIR = ROOT / "licenses"                      # textos de licencia que mantenemos nosotros
NOTICE_FILES = ("LICENSE", "NOTICE", "THIRD_PARTY_LICENSES.md")
LICENSE_FILE = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE|AUTHORS|COPYRIGHT|LICENSES?[._-]|THIRDPARTY|THIRD[-_]PARTY)",
                          re.IGNORECASE)

# Paquetes cuyo wheel no trae el texto de la licencia → archivos de licenses/ que lo cubren.
# Además, cualquier paquete Apache-2.0 sin archivo recibe el texto estándar (Apache no lleva copyright propio en el
# texto, así que el genérico es exactamente el suyo): keras, flatbuffers, tensorflow-estimator…
FALLBACK: dict[str, tuple[str, list[str]]] = {
    "pyside6": ("LGPL-3.0-only", ["LGPL-3.0.txt", "GPL-3.0.txt"]),
    "pyside6-essentials": ("LGPL-3.0-only", ["LGPL-3.0.txt", "GPL-3.0.txt"]),
    "pyside6-addons": ("LGPL-3.0-only", ["LGPL-3.0.txt", "GPL-3.0.txt"]),
    "shiboken6": ("LGPL-3.0-only", ["LGPL-3.0.txt", "GPL-3.0.txt"]),
    "keras": ("Apache-2.0", ["Apache-2.0.txt"]),
    "flatbuffers": ("Apache-2.0", ["Apache-2.0.txt"]),
    "tensorflow-estimator": ("Apache-2.0", ["Apache-2.0.txt"]),
}
# Para Qt usamos la LGPL: su texto se añade SIEMPRE, aunque el wheel traiga otros archivos (algunos wheels de PySide6
# solo traen LicenseRef-Qt-Commercial.txt, que es la licencia comercial y no la que usamos).
ALWAYS_ADD = {"pyside6", "pyside6-essentials", "pyside6-addons", "shiboken6"}
SKIP_FILES = re.compile(r"^LicenseRef-Qt-Commercial", re.IGNORECASE)
# Etiqueta de licencia cuando los metadatos del paquete no la dicen en corto.
KNOWN_LABELS = {"basic-pitch": "Apache-2.0", "llvmlite": "BSD-2-Clause", "numba": "BSD-2-Clause"}
# Siempre se documentan aunque PyInstaller no los meta como módulo (su cargador sí va dentro del ejecutable).
ALWAYS = ("pyinstaller",)

# Módulos de Qt que solo existen con licencia GPL o comercial: nunca dentro del ejecutable.
GPL_QT = ("Qt6Charts", "QtCharts", "Qt6DataVisualization", "QtDataVisualization", "Qt6Graphs", "QtGraphs",
          "Qt6VirtualKeyboard", "QtVirtualKeyboard", "Qt6Quick3D", "QtQuick3D", "Qt6Lottie", "Qt6NetworkAuth",
          "QtNetworkAuth")
def is_gpl_qt(name: str) -> bool:
    """¿Este archivo (biblioteca, plugin) es de un módulo de Qt solo GPL/comercial?"""
    base = name.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return any(key.lower() in base for key in GPL_QT) or "virtualkeyboard" in base


FORBIDDEN_FILES = ("TimGM6mb.sf2",)
# Solo BIBLIOTECAS de NVIDIA (cudnn64_9.dll, libcublas.so.12…). Los .py de torch.cuda (nccl.py, cudnn/…) vienen
# también en el PyTorch de CPU y no cuentan.
CUDA_LIB = re.compile(r"(cudnn|cublas|cufft|curand|cusolver|cusparse|nvrtc|cudart|nccl|nvjitlink)[^/\\]*"
                      r"\.(dll|so(\.\d+)*|dylib)$", re.IGNORECASE)
UNWANTED = ("tensorflow", "keras", "matplotlib", "_pytest")    # pesados o de desarrollo; no hacen falta                    # SoundFont GPL de pretty_midi
INTERNAL_DOCS = re.compile(r"^(LEEME|README)([._-].*)?$", re.IGNORECASE)


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


# ---------------------------------------------------------------------------------------------- qué ha entrado

def distributions_for_modules(modules: Iterable[str]) -> list[str]:
    """Nombres de las distribuciones (pip) que aportan estos módulos de primer nivel."""
    mapping = metadata.packages_distributions()
    names = {dist for module in modules for dist in mapping.get(module, [])}
    return sorted(names, key=normalize)


def top_level_names(entries: Iterable[str]) -> set[str]:
    """«numpy.core.x», «numpy/core/x.so», «PySide6\\Qt\\…» → {«numpy», «PySide6»}."""
    names = set()
    for entry in entries:
        first = re.split(r"[\\/]", entry, maxsplit=1)[0]
        first = first.split(".", 1)[0] if "/" not in entry and "\\" not in entry else first
        if first:
            names.add(first)
    return names


# ---------------------------------------------------------------------------------------------- recoger

@dataclass
class Entry:
    name: str
    version: str
    license: str
    files: list[str] = field(default_factory=list)          # relativos a licenses/python/
    note: str = ""


def license_label(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression.strip()
    text = (meta.get("License") or "").strip()
    if text and len(text) <= 80 and "\n" not in text and text.upper() != "UNKNOWN":
        return text
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or []
                   if c.startswith("License ::")]
    return " / ".join(classifiers) or "(ver archivo de licencia)"


def license_paths(dist: metadata.Distribution) -> list[Path]:
    found = []
    for file in dist.files or []:
        parts = Path(str(file)).parts
        name = parts[-1]
        in_info = parts[0].endswith((".dist-info", ".egg-info"))
        in_licenses = in_info and any(p.lower() in ("licenses", "license_files") for p in parts[:-1])
        if SKIP_FILES.match(name):
            continue
        # en <paquete>.dist-info/licenses/ todo es licencia (p. ej. LGPL-3.0-only.txt); fuera, solo LICENSE*, COPYING*…
        if in_licenses or ((in_info or len(parts) <= 2) and LICENSE_FILE.match(name)):
            path = Path(dist.locate_file(file))
            if path.is_file():
                found.append(path)
    return found


def collect_python_licenses(dist_names: Iterable[str], target: Path,
                            licenses_dir: Path = LICENSES_DIR, path: Optional[list[str]] = None) -> list[Entry]:
    """Copia los archivos de licencia de cada distribución a target/<nombre>/ y devuelve el resumen.
    `path`: buscar los paquetes en esas carpetas en vez de en este Python (make_installer.py, para otro sistema)."""
    target.mkdir(parents=True, exist_ok=True)
    found = None if path is None else {normalize(d.metadata["Name"]): d for d in metadata.distributions(path=path)}
    always = [a for a in ALWAYS if _installed(a)] if path is None else []
    entries = []
    for name in sorted({*dist_names, *always}, key=normalize):
        try:
            dist = metadata.distribution(name) if found is None else found[normalize(name)]
        except (metadata.PackageNotFoundError, KeyError):
            continue
        real = dist.metadata["Name"] or name
        label = license_label(dist)
        if label == "(ver archivo de licencia)":
            label = KNOWN_LABELS.get(normalize(real), label)
        entry = Entry(real, dist.version, label)
        folder = target / normalize(real)
        for path in license_paths(dist):
            folder.mkdir(exist_ok=True)
            destination = folder / path.name
            if destination.exists():                         # dos LICENSE en carpetas distintas (paquetes internos)
                destination = folder / "-".join(path.parts[-3:])
            counter = 2
            while destination.exists():
                destination = destination.with_name(f"{destination.stem}-{counter}{destination.suffix}")
                counter += 1
            shutil.copy2(path, destination)
            entry.files.append(destination.relative_to(target).as_posix())
        key = normalize(real)
        fallback = FALLBACK.get(key)
        if fallback is None and not entry.files and "apache" in entry.license.lower():
            fallback = ("Apache-2.0", ["Apache-2.0.txt"])
        if fallback and (not entry.files or key in ALWAYS_ADD):
            label, texts = fallback
            entry.license = entry.license if entry.license != "(ver archivo de licencia)" else label
            entry.files += [f"../{t}" for t in texts if (licenses_dir / t).is_file()]
            entry.note = ("el paquete no trae su licencia; texto en licenses/" if key not in ALWAYS_ADD
                          else "se usa bajo LGPL-3.0; texto en licenses/")
        if not entry.files:
            entry.note = "⚠ SIN ARCHIVO DE LICENCIA: añádelo a FALLBACK en scripts/third_party.py"
        entries.append(entry)
    write_index(entries, target / "INDEX.md")
    return entries


def _installed(name: str) -> bool:
    try:
        metadata.distribution(name)
        return True
    except metadata.PackageNotFoundError:
        return False


def write_index(entries: list[Entry], path: Path) -> None:
    lines = [
        "# Paquetes de Python de esta versión de SongScanner",
        "",
        "Generado automáticamente (al compilar con scripts/build.py o al instalar con install.ps1 / install.sh).",
        "Cada carpeta contiene los archivos de licencia",
        "(LICENSE, COPYING, NOTICE…) tal y como los publica el paquete. Lista general: ../../THIRD_PARTY_LICENSES.md",
        "",
        "| Paquete | Versión | Licencia | Archivos |",
        "|---|---|---|---|",
    ]
    for e in entries:
        files = ", ".join(f"[{Path(f).name}]({f})" for f in e.files) or "—"
        note = f" ({e.note})" if e.note else ""
        lines.append(f"| {e.name} | {e.version} | {e.license.replace('|', '/')} | {files}{note} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def copy_python_license(target: Path, licenses_dir: Path = LICENSES_DIR) -> Optional[Path]:
    """LICENSE del intérprete (PSF-2.0 y las licencias de OpenSSL, libffi, zlib… que lleva dentro)."""
    candidates = [Path(sys.base_prefix) / "LICENSE.txt",
                  Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt",
                  Path("/usr/lib") / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt",
                  licenses_dir / "PSF-2.0.txt"]
    source = next((c for c in candidates if c.is_file()), None)
    if source is None:
        return None
    target.mkdir(parents=True, exist_ok=True)
    destination = target / "Python-LICENSE.txt"
    shutil.copy2(source, destination)
    return destination


# ---------------------------------------------------------------------------------------------- comprobar

def audit(app_dir: Path, *, release: bool = False, excluded: Iterable[str] = ()) -> list[str]:
    """Problemas de licencia en la carpeta final de la build. Lista vacía = todo correcto."""
    problems = []
    for name in NOTICE_FILES:
        if not (app_dir / name).is_file():
            problems.append(f"falta {name} junto al ejecutable")
    if not (app_dir / "licenses" / "python" / "INDEX.md").is_file():
        problems.append("falta licenses/python/INDEX.md (licencias de los paquetes de Python)")
    index = app_dir / "licenses" / "python" / "INDEX.md"
    if index.is_file() and "⚠" in index.read_text(encoding="utf-8"):
        problems.append("hay paquetes sin archivo de licencia (marcados con ⚠ en licenses/python/INDEX.md)")
    internal = app_dir / "_internal"
    base = internal if internal.is_dir() else app_dir
    for path in app_dir.rglob("*"):
        if path.name in FORBIDDEN_FILES:
            problems.append(f"archivo no redistribuible: {path.relative_to(app_dir)}")
        elif path.is_file() and is_gpl_qt(path.name):
            problems.append(f"módulo de Qt solo GPL/comercial: {path.relative_to(app_dir)}")
    for path in (base / "app").rglob("*") if (base / "app").is_dir() else []:
        if path.is_file() and INTERNAL_DOCS.match(path.name):
            problems.append(f"documento interno dentro del paquete: {path.relative_to(app_dir)}")
    cuda = [p for p in base.rglob("*") if p.is_file() and CUDA_LIB.search(p.name)] if base.is_dir() else []
    if cuda:
        problems.append(f"PyTorch con CUDA dentro ({cuda[0].name}…): instala el de CPU "
                        "(pip install torch --index-url https://download.pytorch.org/whl/cpu)")
    for name in UNWANTED:                                  # excluidos en el .spec: si están, algo los ha arrastrado
        if (base / name).is_dir():
            problems.append(f"{name} se ha colado en el paquete (debería excluirlo songscanner.spec)")
    if (app_dir / "vendor" / "where_to_obtain_vendors.txt").exists():
        problems.append("vendor/where_to_obtain_vendors.txt es una nota interna: no debe ir en la build")
    problems += audit_ffmpeg(app_dir / "vendor" / "ffmpeg")
    for path in (app_dir / "vendor").rglob("*") if (app_dir / "vendor").is_dir() else []:
        if other_platform_binary(path):
            problems.append(f"binario de otro sistema operativo en la build: {path.relative_to(app_dir)}")
    for package in excluded:
        leftovers = [p for p in base.glob(f"{package}*") if p.name == package or p.name.startswith(f"{package}-")]
        for p in leftovers:
            problems.append(f"{p.name} está dentro pero esta distribución lo excluye")
    if release:
        baked = base / "app" / "config" / "build_profile.json"
        try:
            data = json.loads(baked.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if data.get("profile") != "release":
            problems.append("el ejecutable no lleva grabado el perfil release (app/config/build_profile.json)")
    return problems


WINDOWS = sys.platform.startswith("win")


def other_platform_binary(path: Path, windows: bool = WINDOWS) -> bool:
    """¿Es un ejecutable o biblioteca del OTRO sistema? (en vendor/ puedes tener los de Windows y los de Linux juntos:
    cada build se lleva solo los suyos). Windows: .exe/.dll. Linux: binarios ELF (ffmpeg, ffprobe, .so)."""
    if not path.is_file():
        return False
    if windows:
        try:
            with open(path, "rb") as f:
                return f.read(4) == b"\x7fELF"
        except OSError:
            return False
    return path.suffix.lower() in (".exe", ".dll")


def audit_ffmpeg(folder: Path) -> list[str]:
    exe = folder / ("ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg")
    if not exe.is_file():
        return []
    problems = []
    if not any(LICENSE_FILE.match(p.name) for p in folder.iterdir()):
        problems.append("vendor/ffmpeg no lleva su archivo de licencia")
    try:
        out = subprocess.run([str(exe), "-hide_banner", "-version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return problems
    if "--enable-gpl" in out or "--enable-nonfree" in out:
        problems.append("el FFmpeg de vendor/ es una compilación GPL o nonfree: usa la LGPL de BtbN")
    return problems


def ffmpeg_version(folder: Path) -> str:
    exe = folder / ("ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg")
    try:
        out = subprocess.run([str(exe), "-hide_banner", "-version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    match = re.search(r"ffmpeg version (\S+)", out)
    return match.group(1) if match else ""
