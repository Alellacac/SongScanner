"""
Fija la versión de FFmpeg que va DENTRO del instalador (Windows y Linux).

    python scripts/fetch_ffmpeg.py              # descarga la compilación LGPL de BtbN de la rama FFMPEG_BRANCH,
                                                # deja ffmpeg.exe, ffmpeg y LICENSE.txt en vendor/ffmpeg/ y
                                                # escribe installer/ffmpeg.lock.json con sus SHA-256
    python scripts/fetch_ffmpeg.py --from-vendor   # no descarga: fija lo que ya tienes en vendor/ffmpeg/

Por qué: BtbN solo conserva en su release «latest» las ramas vigentes y borra el resto (la n9.0 empezó a dar 404 en
noviembre de 2026 y rompió todos los instaladores ya repartidos). Ahora el instalador NO descarga FFmpeg: lo lleva
dentro, y make_installer.py se niega a crearlo si los binarios de vendor/ffmpeg/ no son los de ffmpeg.lock.json.

Úsalo solo cuando quieras cambiar de FFmpeg a propósito; después haz commit de installer/ffmpeg.lock.json.
Los binarios no van al repositorio (.gitignore): guarda una copia de vendor/ffmpeg/ por si BtbN los borra.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import third_party  # noqa: E402

FFMPEG_BRANCH = "9.1"          # rama de FFmpeg que se fija (ver VERSIONES.md para las compatibles)
BASE = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest"
SOURCES = {
    "windows": f"{BASE}/ffmpeg-n{FFMPEG_BRANCH}-latest-win64-lgpl-{FFMPEG_BRANCH}.zip",
    "linux": f"{BASE}/ffmpeg-n{FFMPEG_BRANCH}-latest-linux64-lgpl-{FFMPEG_BRANCH}.tar.xz",
}
BINARY = {"windows": "ffmpeg.exe", "linux": "ffmpeg"}
VENDOR = ROOT / "vendor" / "ffmpeg"
LOCK = ROOT / "installer" / "ffmpeg.lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str) -> bytes:
    print(f"  descargando {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "SongScanner-build"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def extract(system: str, data: bytes) -> None:
    """Saca bin/ffmpeg(.exe) y LICENSE.txt del archivo de BtbN a vendor/ffmpeg/."""
    wanted = {f"bin/{BINARY[system]}": BINARY[system], "LICENSE.txt": "LICENSE.txt"}
    found = set()
    if system == "windows":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                inner = name.split("/", 1)[-1]
                if inner in wanted:
                    (VENDOR / wanted[inner]).write_bytes(archive.read(name))
                    found.add(inner)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
            for member in archive.getmembers():
                inner = member.name.split("/", 1)[-1]
                if inner in wanted and member.isfile():
                    (VENDOR / wanted[inner]).write_bytes(archive.extractfile(member).read())
                    found.add(inner)
        (VENDOR / "ffmpeg").chmod(0o755)
    missing = set(wanted) - found
    if missing:
        raise SystemExit(f"El archivo de FFmpeg para {system} no contiene: {', '.join(sorted(missing))}")


def write_lock(downloaded: bool) -> None:
    files = {}
    for system, binary in BINARY.items():
        path = VENDOR / binary
        if not path.is_file():
            raise SystemExit(f"Falta {path}. Ejecuta este script sin --from-vendor para descargarlo.")
        files[system] = {"file": binary, "sha256": sha256(path), "size": path.stat().st_size}
    license_file = VENDOR / "LICENSE.txt"
    if not license_file.is_file():
        raise SystemExit(f"Falta {license_file} (la licencia LGPL que trae el archivo de BtbN).")
    problems = third_party.audit_ffmpeg(VENDOR)
    if problems:
        raise SystemExit("; ".join(problems))
    lock = {
        "branch": FFMPEG_BRANCH,
        "version": third_party.ffmpeg_version(VENDOR) or f"n{FFMPEG_BRANCH} (sin comprobar en este sistema)",
        "build": "BtbN FFmpeg-Builds, LGPL, estático",
        "pinned": date.today().isoformat(),
        "sources": SOURCES if downloaded else "vendor/ffmpeg (copia local)",
        "license": {"file": "LICENSE.txt", "sha256": sha256(license_file)},
        "binaries": files,
    }
    LOCK.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{LOCK.relative_to(ROOT)} actualizado: FFmpeg {lock['version']}")
    for system, info in files.items():
        print(f"  {system:8} {info['file']:11} {info['size'] / 2**20:6.1f} MB  sha256 {info['sha256']}")
    print("Haz commit de installer/ffmpeg.lock.json y guarda una copia de vendor/ffmpeg/.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fija el FFmpeg que va dentro del instalador")
    parser.add_argument("--from-vendor", action="store_true", help="no descargar: fijar lo que ya hay en vendor/ffmpeg/")
    args = parser.parse_args()
    VENDOR.mkdir(parents=True, exist_ok=True)
    if not args.from_vendor:
        for system, url in SOURCES.items():
            extract(system, download(url))
        for extra in ("ffprobe.exe", "ffprobe", "ffplay.exe", "ffplay"):    # no se usan
            if (VENDOR / extra).exists():
                (VENDOR / extra).unlink()
    write_lock(downloaded=not args.from_vendor)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
