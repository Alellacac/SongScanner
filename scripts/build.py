"""
Genera el ejecutable de SongScanner para el sistema operativo ACTUAL (Windows y Linux se compilan por separado).

    python scripts/build.py --gui                 # la aplicación con ventanas (dist/songscanner/)
    python scripts/build.py                       # la versión de terminal (dist/songscanner-cli/)
    python scripts/build.py --gui --release       # versión para repartir: solo lo que se puede redistribuir
    python scripts/build.py --gui --disable score,synth     # quitar componentes concretos
    python scripts/build.py --gui --with-my-env   # mete TU .env (solo para tus pruebas: no lo repartas)

Qué hace, en orden:
  1. PyInstaller con songscanner.spec. Los componentes apagados (perfil release, --disable) no entran: ni su código
     ni sus paquetes (la lista está en app/config/distribution.py) y el perfil queda grabado dentro del ejecutable.
  2. Copia vendor/ (FFmpeg LGPL) con su licencia. La nota interna where_to_obtain_vendors.txt no se copia.
  3. Licencias: LICENSE, NOTICE, THIRD_PARTY_LICENSES.md y licenses/ junto al ejecutable, más la licencia de cada
     paquete de Python que haya entrado (licenses/python/, con un INDEX.md) y la del propio Python.
  4. Un .env limpio sacado de .env.example (con el perfil elegido), nunca tu .env salvo --with-my-env.
  5. Comprueba el resultado (archivos de datos, licencias, nada GPL ni excluido dentro). Si algo falla, NO crea el
     .zip/.tar.gz y termina con error.

Nota de futuro: compilar la versión de Linux en un Ubuntu antiguo (glibc más vieja = funciona en más equipos).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import third_party  # noqa: E402

EXPECTED_PYTHON = (3, 11)
EXPECTED_PYINSTALLER = "6.22.3"
VENDOR_NOTES = {"where_to_obtain_vendors.txt"}           # notas para ti, no para el usuario
FFMPEG_SOURCE = "https://ffmpeg.org/download.html#releases · https://github.com/BtbN/FFmpeg-Builds"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Empaqueta SongScanner con PyInstaller")
    parser.add_argument("--gui", action="store_true", help="usa app/main.py sin consola")
    parser.add_argument("--release", action="store_true",
                        help="versión para repartir: quita lo que no se puede redistribuir")
    parser.add_argument("--disable", default="", help="componentes a quitar, separados por comas (score,synth…)")
    parser.add_argument("--with-my-env", action="store_true",
                        help="copia tu .env en vez de uno limpio (solo para pruebas en tu equipo)")
    parser.add_argument("--no-archive", action="store_true", help="no crea el .zip/.tar.gz")
    args = parser.parse_args(argv)

    if sys.version_info[:2] != EXPECTED_PYTHON:
        print(f"AVISO: el proyecto está probado con Python {EXPECTED_PYTHON[0]}.{EXPECTED_PYTHON[1]}, "
              f"estás usando {sys.version_info.major}.{sys.version_info.minor}.")

    try:
        import PyInstaller
        import PyInstaller.__main__ as pyinstaller_main
    except ImportError:
        print("ERROR: falta PyInstaller. Ejecuta: pip install -r requirements-build.txt")
        return 1

    if PyInstaller.__version__ != EXPECTED_PYINSTALLER:
        print(f"AVISO: versión probada de PyInstaller = {EXPECTED_PYINSTALLER}, "
              f"instalada = {PyInstaller.__version__}.")

    entry = "app/main.py" if args.gui else "app/cli.py"
    name = "songscanner" if args.gui else "songscanner-cli"
    if not (ROOT / entry).is_file():
        print(f"ERROR: no existe {entry}")
        return 1

    # El perfil se decide AQUÍ (no con tu .env): songscanner.spec lo lee de estas variables.
    os.environ["SONGSCANNER_DISTRIBUTION"] = "release" if args.release else "full"
    os.environ["SONGSCANNER_DISABLED"] = args.disable
    os.environ["SONGSCANNER_ENABLED"] = ""
    from app.config import distribution
    excluded = distribution.excluded_packages()
    print(f"  Perfil: {distribution.profile()} · componentes quitados: "
          f"{', '.join(sorted(distribution.disabled())) or 'ninguno'}")

    os.environ["SONGSCANNER_ENTRY"] = entry
    os.environ["SONGSCANNER_NAME"] = name
    os.environ["SONGSCANNER_WINDOWED"] = "1" if args.gui else "0"
    os.chdir(ROOT)
    ico = prepare_icon()
    if ico:
        os.environ["SONGSCANNER_ICON"] = str(ico)
        print(f"  + icono del ejecutable: {ico}")

    pyinstaller_main.run([
        "--noconfirm", "--clean",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        str(ROOT / "songscanner.spec"),
    ])

    app_dir = ROOT / "dist" / name
    copy_vendor(app_dir)
    copy_licenses(app_dir)
    write_env(app_dir, release=args.release, disabled=args.disable, mine=args.with_my_env)

    missing = verify_bundle(app_dir)
    problems = third_party.audit(app_dir, release=args.release, excluded=excluded)
    if missing or problems:
        if missing:
            print("\nERROR: faltan archivos de datos (el ejecutable arrancaría pero esas funciones fallarían):")
            for package, relative in missing:
                print(f"  - {package}: {relative}")
            print("Revisa DATA_PACKAGES en songscanner.spec.")
        if problems:
            print("\nERROR: la build no cumple las licencias:")
            for problem in problems:
                print(f"  - {problem}")
            print("Detalle en THIRD_PARTY_LICENSES.md. No se ha creado el paquete.")
        return 2
    print("  Licencias: todo en orden.")

    if not args.no_archive:
        suffix = "-release" if args.release else ""
        label = f"{name}{suffix}-{platform.system().lower()}-{platform.machine().lower()}"
        archive = make_archive(app_dir, ROOT / "dist", label)
        print(f"  + paquete: {archive}  ({archive.stat().st_size / 1e6:.0f} MB)")

    exe = app_dir / (name + (".exe" if sys.platform.startswith("win") else ""))
    print(f"\nListo: {exe}")
    return 0


# ---------------------------------------------------------------------------------------------- pasos

def copy_vendor(app_dir: Path) -> None:
    """vendor/ va FUERA de _internal (así PyInstaller no analiza las DLL de FFmpeg) y con la licencia de cada cosa."""
    vendor = ROOT / "vendor"
    if not vendor.is_dir():
        print("  AVISO: no hay carpeta vendor/ (FFmpeg). La app buscará 'ffmpeg' en el PATH del usuario.")
        return
    target = app_dir / "vendor"
    if target.exists():
        shutil.rmtree(target)                        # nada de restos de una build anterior
    shutil.copytree(vendor, target, ignore=lambda folder, names: [
        n for n in names if n in VENDOR_NOTES or n.startswith("ffprobe")              # ffprobe no se usa
        or third_party.other_platform_binary(Path(folder) / n)])
    ffmpeg = target / "ffmpeg"
    if ffmpeg.is_dir() and any(ffmpeg.glob("ffmpeg*")):
        if not any(third_party.LICENSE_FILE.match(p.name) for p in ffmpeg.iterdir()):
            # El zip de BtbN trae LICENSE.txt; si solo copiaste los .exe, se pone el texto LGPL-2.1.
            shutil.copy2(ROOT / "licenses" / "LGPL-2.1.txt", ffmpeg / "LICENSE.txt")
        version = third_party.ffmpeg_version(ffmpeg) or "(versión desconocida)"
        (ffmpeg / "SOURCE.txt").write_text(
            f"FFmpeg {version} - compilación LGPL de BtbN (https://github.com/BtbN/FFmpeg-Builds).\n"
            "Licencia: GNU Lesser General Public License v2.1 o posterior (LICENSE.txt).\n"
            f"Código fuente: {FFMPEG_SOURCE}\n"
            "SongScanner lo ejecuta como programa aparte; puedes sustituir estos archivos por otra versión.\n",
            encoding="utf-8")
    print(f"  + vendor/ copiado a {target}")


def copy_licenses(app_dir: Path) -> None:
    for name in third_party.NOTICE_FILES:
        if (ROOT / name).is_file():
            shutil.copy2(ROOT / name, app_dir / name)
    target = app_dir / "licenses"
    shutil.copytree(ROOT / "licenses", target, dirs_exist_ok=True)
    manifest = ROOT / "build" / "bundled_distributions.json"
    try:
        dists = json.loads(manifest.read_text(encoding="utf-8")).get("distributions", [])
    except (OSError, ValueError):
        print("  AVISO: songscanner.spec no ha escrito build/bundled_distributions.json")
        dists = []
    entries = third_party.collect_python_licenses(dists, target / "python")
    third_party.copy_python_license(target / "python")
    print(f"  + licencias: {len(entries)} paquetes de Python en {target / 'python' / 'INDEX.md'}")


def write_env(app_dir: Path, *, release: bool, disabled: str, mine: bool) -> None:
    """El .env que viaja con la build. Por defecto, la plantilla limpia (.env.example): DATA_DIR=data, así que todos los
    datos (biblioteca, modelos, evaluaciones, preferencias) van a la carpeta data JUNTO AL EJECUTABLE (portable)."""
    source = ROOT / (".env" if mine and (ROOT / ".env").is_file() else ".env.example")
    text = source.read_text(encoding="utf-8")
    if not mine:
        from app.config import distribution
        text = clean_env(text, release=release, disabled=disabled, removed=tuple(sorted(distribution.disabled())))
    (app_dir / ".env").write_text(text, encoding="utf-8")
    shutil.copy2(ROOT / ".env.example", app_dir / ".env.example")
    print(f"  + .env ({'tu .env' if mine else 'limpio, desde .env.example'})")




def clean_env(text: str, *, release: bool, disabled: str = "", removed: tuple[str, ...] = ()) -> str:
    """Plantilla → .env de una build: modo producción, las carpetas de la plantilla (data/ junto al .exe) y el perfil.
    `removed`: componentes quitados de esta build; se borran también de las listas de los comentarios."""
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            for component in removed:
                line = re.sub(rf"\b{re.escape(component)}, ", "", line)
        key = line.split("=", 1)[0].strip().lstrip("# ").strip()
        if key == "APP_ENV":
            line = "APP_ENV=production"
        elif key == "SONGSCANNER_DISTRIBUTION":
            line = f"SONGSCANNER_DISTRIBUTION={'release' if release else 'full'}"
        elif key == "SONGSCANNER_DISABLED" and disabled:
            line = f"SONGSCANNER_DISABLED={disabled}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def make_archive(app_dir: Path, folder: Path, label: str) -> Path:
    if sys.platform.startswith("win"):
        archive = folder / f"{label}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for f in app_dir.rglob("*"):
                z.write(f, f.relative_to(app_dir.parent))
    else:                                   # tar.gz conserva el bit de ejecución
        archive = folder / f"{label}.tar.gz"
        with tarfile.open(archive, "w:gz") as t:
            t.add(app_dir, arcname=app_dir.name)
    return archive


def prepare_icon() -> Path | None:
    """El .exe necesita un .ico. Si en app/gui/resources/app_icon/ hay app.ico se usa; si hay otra imagen
    (app.png, app.jpg…) se convierte con Pillow. Sin Pillow ni .ico, el ejecutable queda con el icono por defecto
    (la ventana sí tendrá el tuyo: lo pone app/gui/app_icon.py al arrancar)."""
    folder = ROOT / "app" / "gui" / "resources" / "app_icon"
    if (folder / "app.ico").is_file():
        return folder / "app.ico"
    source = next((folder / n for n in ("app.png", "app.jpg", "app.jpeg", "app.webp", "placeholder.png")
                   if (folder / n).is_file()), None)
    if source is None:
        return None
    try:
        from PIL import Image
    except ImportError:
        print("  AVISO: sin Pillow no se puede crear el icono del .exe (pip install pillow, o pon un app.ico).")
        return None
    target = ROOT / "build" / "songscanner.ico"
    target.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(source).convert("RGBA")
    side = min(image.size)
    left, top = (image.width - side) // 2, (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    image.save(target, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return target


# (paquete, archivo que debe existir dentro de _internal/). Solo se exige si el paquete está instalado al compilar
# y no está excluido de esta distribución.
REQUIRED_DATA = [
    ("basic_pitch", "basic_pitch/saved_models/icassp_2022/nmp.onnx"),
    ("resampy", "resampy/data/kaiser_best.npz"),
    # pretty_midi/TimGM6mb.sf2 ya NO se incluye (GPL-2): el SoundFont lo descarga la app (GeneralUser GS)
    ("app", "app/gui/resources/manual/es/manual.md"),
    ("app", "app/gui/resources/manual/en/manual.md"),
    ("app", "app/gui/resources/app_icon/*"),      # tu icono (app.png, app.ico…) o el provisional: cualquiera vale
]


def verify_bundle(app_dir: Path) -> list[tuple[str, str]]:
    """Lista de (paquete, archivo) que deberían estar en el paquete y no están."""
    from importlib.util import find_spec
    from app.config import distribution
    excluded = set(distribution.excluded_packages())
    internal = app_dir / "_internal"
    base = internal if internal.is_dir() else app_dir          # PyInstaller < 6 no usa _internal
    missing = []
    checked = 0
    for package, relative in REQUIRED_DATA:
        if package != "app" and (package in excluded or find_spec(package) is None):
            continue
        checked += 1
        found = any(p.is_file() for p in base.glob(relative)) if "*" in relative else (base / relative).is_file()
        if not found:
            missing.append((package, relative))
    print(f"  Comprobación del paquete: {checked - len(missing)} archivos de datos presentes"
          f"{'' if not missing else f', {len(missing)} FALTAN'}")
    return missing


if __name__ == "__main__":
    # En Windows, con la salida redirigida (tests, PyCharm, «> log.txt») Python usa cp1252 y fallaría al
    # escribir ✓, ⚠ o →: se fuerza UTF-8 (lo que no se pueda mostrar sale como «?»).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
