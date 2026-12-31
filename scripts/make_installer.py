"""
Crea el instalador que se reparte:

    python scripts/make_installer.py               # comprueba las licencias y crea los dos instaladores en dist/
    python scripts/make_installer.py --no-check    # sin comprobar los paquetes (más rápido; no lo uses para repartir)

    dist/SongScanner-Setup.exe     Windows: doble clic (asistente). Hace lo mismo que install.bat
    dist/SongScanner-instalador.zip
    ├── install.bat          Windows: doble clic (lanza install.ps1 sin tocar la configuración de PowerShell)
    ├── install.ps1          Windows: el instalador de verdad
    ├── install.sh           Linux:   bash install.sh
    └── SongScanner/         lo que acaba en la carpeta instalada (+ installer/, que no se copia)

El .exe se crea con NSIS (licencia zlib: licenses/Zlib-NSIS.txt). Si no está instalado, se crea solo el zip y se
avisa:  Ubuntu: sudo apt install nsis   ·   Windows: winget install NSIS.NSIS

Todas las versiones van fijadas (VERSIONES.md): los paquetes de Python con requirements.lock y FFmpeg con
installer/ffmpeg.lock.json. FFmpeg NO se descarga al instalar: se mete dentro del instalador desde vendor/ffmpeg/
(la primera vez: python scripts/fetch_ffmpeg.py). Si los binarios no son los fijados, no se crea el instalador.

Antes de crear el zip comprueba lo mismo que comprobará install_finish.py en el ordenador de cada persona, para que
no le falle a nadie: tus ficheros de licencias y, PARA WINDOWS Y PARA LINUX, que todos los paquetes que instalará
el instalador (los mismos, resueltos con uv igual que él) traen su licencia y ninguno está prohibido. Si algo falla,
no crea el zip y dice qué arreglar. La primera vez descarga los paquetes de los dos sistemas (~1-2 GB, a la caché de
uv) y tarda unos minutos; las siguientes, segundos. Necesita uv: pip install uv
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "installer"))

import install_finish  # noqa: E402
import slim  # noqa: E402
import third_party  # noqa: E402
from app.config import distribution  # noqa: E402
from build import clean_env  # noqa: E402

OUT = ROOT / "dist" / "SongScanner-instalador.zip"
SETUP = ROOT / "dist" / "SongScanner-Setup.exe"
APP = "SongScanner"

# Espacio que ocupa SongScanner instalado en Windows (lo enseña el .exe antes de instalar). Los paquetes se miden al
# comprobar las licencias (ya adelgazados con slim.py); sin comprobarlas (--no-check) se usa la estimación.
WINDOWS_EXTRA_MB = 250              # Python (~80 MB), FFmpeg (~130 MB), la aplicación y el modelo de Basic Pitch
ESTIMATED_PACKAGES_MB = 900         # ~510 MB sin PyTorch + ~390 MB PyTorch CPU (medido en noviembre de 2026)
measured_mb: dict[str, int] = {}

# (origen en el repositorio, destino dentro del zip)
CONTENT = [
    ("installer/install.bat", "install.bat"),
    ("installer/install.ps1", "install.ps1"),
    ("installer/install.sh", "install.sh"),
    ("installer/install_finish.py", f"{APP}/installer/install_finish.py"),
    ("installer/install-excludes.txt", f"{APP}/installer/install-excludes.txt"),
    ("scripts/third_party.py", f"{APP}/installer/third_party.py"),
    ("scripts/slim.py", f"{APP}/installer/slim.py"),
    ("requirements.txt", f"{APP}/requirements.txt"),
    ("requirements.lock", f"{APP}/requirements.lock"),        # lo que se instala, con versiones exactas
    ("app", f"{APP}/app"),
    ("licenses", f"{APP}/licenses"),
    ("LICENSE", f"{APP}/LICENSE"),
    ("NOTICE", f"{APP}/NOTICE"),
    ("THIRD_PARTY_LICENSES.md", f"{APP}/THIRD_PARTY_LICENSES.md"),
    (".env.example", f"{APP}/.env.example"),
]

LOCK = ROOT / "requirements.lock"
FFMPEG_LOCK = ROOT / "installer" / "ffmpeg.lock.json"
FFMPEG_VENDOR = ROOT / "vendor" / "ffmpeg"
FFMPEG_ZIP_DIR = f"{APP}/installer/ffmpeg"                       # <sistema>/ffmpeg(.exe) + LICENSE.txt


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_ffmpeg() -> list[str]:
    """vendor/ffmpeg/ tiene que contener EXACTAMENTE los binarios fijados en installer/ffmpeg.lock.json."""
    if not FFMPEG_LOCK.is_file():
        return ["falta installer/ffmpeg.lock.json: ejecuta  python scripts/fetch_ffmpeg.py"]
    lock = json.loads(FFMPEG_LOCK.read_text(encoding="utf-8"))
    problems = []
    expected = [(info["file"], info["sha256"]) for info in lock["binaries"].values()]
    expected.append((lock["license"]["file"], lock["license"]["sha256"]))
    for name, digest in expected:
        path = FFMPEG_VENDOR / name
        if not path.is_file():
            problems.append(f"falta vendor/ffmpeg/{name} (FFmpeg {lock['version']}): recupera tu copia o ejecuta "
                            "python scripts/fetch_ffmpeg.py (eso fija una versión nueva)")
        elif sha256(path) != digest:
            problems.append(f"vendor/ffmpeg/{name} no es el FFmpeg fijado en installer/ffmpeg.lock.json "
                            f"({lock['version']}). Recupera tu copia o vuelve a fijarlo con scripts/fetch_ffmpeg.py")
    return problems


def ffmpeg_entries() -> list[tuple[Path, str]]:
    """(archivo en vendor/, nombre dentro del zip) para Windows y Linux."""
    lock = json.loads(FFMPEG_LOCK.read_text(encoding="utf-8"))
    entries = []
    for system, info in lock["binaries"].items():
        entries.append((FFMPEG_VENDOR / info["file"], f"{FFMPEG_ZIP_DIR}/{system}/{info['file']}"))
        entries.append((FFMPEG_VENDOR / lock["license"]["file"], f"{FFMPEG_ZIP_DIR}/{system}/LICENSE.txt"))
    entries.append((FFMPEG_LOCK, f"{APP}/installer/ffmpeg.lock.json"))     # qué versión es (para diagnosticar)
    return entries


def read_lock() -> dict[str, str]:
    """requirements.lock → {nombre normalizado: versión}."""
    pins = {}
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].split(";", 1)[0].strip()
        match = re.fullmatch(r"([A-Za-z0-9._-]+)==(\S+)", line)
        if match:
            pins[third_party.normalize(match.group(1))] = match.group(2)
    return pins


REMOVED = {
    "app/config/build_profile.json",                        # se escribe uno nuevo abajo
}


def files(source: str):
    path = ROOT / source
    for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
        relative = file.relative_to(ROOT).as_posix()
        if file.is_file() and "__pycache__" not in file.parts and relative not in REMOVED:
            yield file, relative


def add(archive: zipfile.ZipFile, name: str, data: bytes, executable: bool = False) -> None:
    info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o755 if executable else 0o644) << 16     # install.sh ejecutable al descomprimir
    archive.writestr(info, data)


# ------------------------------------------------------------------------------------------ licencias

PLATFORMS = {"Windows": "x86_64-pc-windows-msvc", "Linux": "x86_64-unknown-linux-gnu"}


def check_files() -> list[str]:
    """Tus ficheros: todo lo que va en el zip, los avisos de licencia y los textos que se enlazan desde licenses/."""
    problems = [f"falta {source}" for source, _ in CONTENT if not (ROOT / source).exists()]
    problems += [] if (ROOT / NSI).is_file() else [f"falta {NSI}"]
    licenses = ROOT / "licenses"
    needed = {"PSF-2.0.txt", "Zlib-NSIS.txt"} | {text for _, texts in third_party.FALLBACK.values() for text in texts}
    problems += [f"falta licenses/{name} (lo enlaza el índice de licencias)" for name in sorted(needed)
                 if not (licenses / name).is_file()]
    return problems


# ------------------------------------------------------------------------------------------ SongScanner-Setup.exe

NSI = "installer/songscanner.nsi"


def find_makensis() -> str | None:
    found = shutil.which("makensis")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):   # Windows
        if base and (Path(base) / "NSIS" / "makensis.exe").is_file():
            return str(Path(base) / "NSIS" / "makensis.exe")
    return None


def build_setup(makensis: str, archive: Path, target: Path) -> None:
    """Mete en el .exe lo mismo que el zip para Windows (install.ps1 + SongScanner/) y lo compila con NSIS."""
    from app.config import about
    from build import prepare_icon
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "stage"
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if name.startswith(f"{FFMPEG_ZIP_DIR}/linux/"):           # el .exe solo lleva el de Windows
                    continue
                if name == "install.ps1" or name.startswith(f"{APP}/"):
                    z.extract(name, stage)
        installed_mb = measured_mb.get("Windows", ESTIMATED_PACKAGES_MB) + WINDOWS_EXTRA_MB
        defines = [f"-DSTAGE={stage}", f"-DOUTFILE={target}", f"-DVERSION={about.VERSION}",
                   f"-DINSTALLED_KB={installed_mb * 1024}"]
        icon = prepare_icon()
        if icon:
            defines.append(f"-DICON={icon}")
        result = subprocess.run([makensis, "-V2", "-INPUTCHARSET", "UTF8", *defines, str(ROOT / NSI)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"NSIS no ha podido crear {target.name}:\n{(result.stdout + result.stderr)[-2000:]}")


def uv_command() -> list[str]:
    if shutil.which("uv"):
        return [shutil.which("uv")]
    try:
        from uv import find_uv_bin
        return [find_uv_bin()]
    except ImportError:
        raise SystemExit("Para comprobar las licencias hace falta uv:  pip install uv   (o usa --no-check)")


def check_packages(system: str, platform: str) -> list[str]:
    """Instala en una carpeta temporal lo mismo que el instalador en `system` y revisa sus licencias."""
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "site"
        result = subprocess.run(
            [*uv_command(), "pip", "install", "--quiet", "--target", str(site), "--python-platform", platform,
             "--python-version", "3.11", "--torch-backend", "cpu",
             "--excludes", str(ROOT / "installer" / "install-excludes.txt"),
             "-r", str(LOCK)],
            capture_output=True, text=True)
        if result.returncode != 0:
            return [f"{system}: no se pueden instalar las dependencias:\n{result.stderr.strip()[-1500:]}"]
        slim.slim(site)                                       # lo mismo que hace install_finish.py al instalar
        measured_mb[system] = round(sum(p.stat().st_size for p in site.rglob("*") if p.is_file()) / 2**20)
        problems = []
        names = []
        pins = read_lock()
        for dist in metadata.distributions(path=[str(site)]):
            name = third_party.normalize(dist.metadata["Name"])
            names.append(name)
            if name not in pins:
                problems.append(f"{system}: se instalaría «{name} {dist.version}», que no está en requirements.lock "
                                "(su versión no quedaría fijada): vuelve a generar el lock")
            elif dist.version.split("+")[0] != pins[name]:
                problems.append(f"{system}: «{name}» saldría en {dist.version} y el lock dice {pins[name]}")
            if install_finish.FORBIDDEN.match(name) or (name == "torch" and "+cu" in dist.version):
                problems.append(f"{system}: se instalaría «{name} {dist.version}», que no se puede repartir")
        entries = third_party.collect_python_licenses(names, Path(tmp) / "licencias", path=[str(site)])
        problems += [f"{system}: {e.name} {e.version} no trae licencia (añádelo a FALLBACK en scripts/third_party.py)"
                     for e in entries if "⚠" in e.note]
        if not problems:
            print(f"  {system}: {len(entries)} paquetes, todos con su licencia ({measured_mb[system]} MB instalados)")
        return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Crea dist/SongScanner-instalador.zip")
    parser.add_argument("--no-check", action="store_true",
                        help="no comprobar las licencias de los paquetes de Windows y Linux (no lo uses para repartir)")
    args = parser.parse_args()
    os.environ["SONGSCANNER_DISTRIBUTION"] = "release"     # el .env y el perfil que se generan

    print("Comprobando licencias…")
    problems = check_files() + check_ffmpeg()          # FFmpeg se comprueba SIEMPRE, también con --no-check
    if not args.no_check and not problems:
        for system, platform in PLATFORMS.items():
            problems += check_packages(system, platform)
    if problems:
        print("\nNO se ha creado el instalador. Arregla esto:\n" + "\n".join(f"  - {p}" for p in problems))
        return 1
    OUT.parent.mkdir(exist_ok=True)
    count = 0
    with zipfile.ZipFile(OUT, "w") as archive:
        for source, target in CONTENT:
            for file, relative in files(source):
                name = target + relative[len(source):]
                add(archive, name, file.read_bytes(), executable=name.endswith(".sh"))
                count += 1
        for file, name in ffmpeg_entries():                     # FFmpeg fijado: va dentro, no se descarga
            add(archive, name, file.read_bytes(), executable=name.endswith("/linux/ffmpeg"))
            count += 1
        env = clean_env((ROOT / ".env.example").read_text(encoding="utf-8"), release=True,
                        removed=tuple(sorted(distribution.disabled())))
        add(archive, f"{APP}/.env", env.encode("utf-8"))
        add(archive, f"{APP}/app/config/build_profile.json", json.dumps(distribution.build_profile_data()).encode())
    print(f"\n{OUT}  ({count + 2} archivos, {OUT.stat().st_size / 1e6:.1f} MB, sin: {', '.join(sorted(distribution.disabled())) or 'nada'})")
    makensis = find_makensis()
    if makensis:
        build_setup(makensis, OUT, SETUP)
        installed = measured_mb.get("Windows", ESTIMATED_PACKAGES_MB) + WINDOWS_EXTRA_MB
        print(f"{SETUP}  ({SETUP.stat().st_size / 1e6:.1f} MB; instalado ocupa ≈ {installed / 1024:.1f} GB"
              f"{'' if 'Windows' in measured_mb else ', estimado'})")
    else:
        SETUP.unlink(missing_ok=True)                        # que no quede uno viejo
        print("AVISO: no se ha creado SongScanner-Setup.exe porque falta NSIS "
              "(Ubuntu: sudo apt install nsis · Windows: winget install NSIS.NSIS). El zip sí está.")
    if args.no_check:
        print("AVISO: no se han comprobado las licencias de los paquetes (--no-check).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
