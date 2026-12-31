from __future__ import annotations

# Descarga lo que la síntesis necesita y SongScanner no incluye:
#   - FluidSynth (librería nativa, LGPL-2.1): solo en Windows. En Linux se instala con el sistema (apt).
#   - Un SoundFont: GeneralUser GS (licencia propia que permite uso, también comercial, y modificación).
# Todo se descarga a la carpeta de datos de la aplicación, con comprobación de tamaño y SHA-256 (si el archivo
# no coincide con el que se verificó, se descarta). No se incluye nada en el código ni en el instalador.
#
# AVISO DE LICENCIA de FluidSynth (LGPL-2.1): las DLL se guardan SUELTAS en <datos>/fluidsynth/bin (el usuario puede
# sustituirlas) junto a un archivo con su licencia y la dirección de su código fuente.

import hashlib
import os
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

from app.config.settings import settings

FLUIDSYNTH_VERSION = "2.4.8"
FLUIDSYNTH_URL = f"https://github.com/FluidSynth/fluidsynth/releases/download/v{FLUIDSYNTH_VERSION}/fluidsynth-{FLUIDSYNTH_VERSION}-win10-x64.zip"
FLUIDSYNTH_BYTES = 5_479_598
FLUIDSYNTH_SHA256 = "4a0882a942c42ae94e1d22f9f08664056cf53e11fc2eb79380c323c494a6088c"
FLUIDSYNTH_SOURCE = f"https://github.com/FluidSynth/fluidsynth/tree/v{FLUIDSYNTH_VERSION}"
LIBRARY_DLL = "libfluidsynth-3.dll"

SOUNDFONT_NAME = "GeneralUser-GS.sf2"
SOUNDFONT_URL = "https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/GeneralUser-GS.sf2"
SOUNDFONT_BYTES = 32_319_396
SOUNDFONT_SHA256 = "9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe"
SOUNDFONT_LICENSE = "https://github.com/mrbumpy409/GeneralUser-GS/blob/main/documentation/LICENSE.txt"
SOUNDFONT_HOME = "https://www.schristiancollins.com/generaluser"

ProgressCallback = Callable[[Optional[float], str], None]


class ProvisionError(RuntimeError):
    # Algo falló al descargar o comprobar: el mensaje se puede enseñar tal cual.
    pass


def fluidsynth_dir() -> Path:
    return settings.DATA_DIR / "fluidsynth"


def fluidsynth_bin_dir() -> Path:
    return fluidsynth_dir() / "bin"


def soundfont_dir() -> Path:
    return settings.DATA_DIR / "soundfonts"


def soundfont_path() -> Path:
    return soundfont_dir() / SOUNDFONT_NAME


def _open_url(url: str):
    return urllib.request.urlopen(url, timeout=60)         # con tiempo límite: una conexión colgada no bloquea para siempre


def can_download_fluidsynth() -> bool:
    # Solo hay paquete descargable para Windows; en Linux/macOS lo instala el gestor de paquetes del sistema.
    return sys.platform == "win32"


def fluidsynth_downloaded() -> bool:
    return (fluidsynth_bin_dir() / LIBRARY_DLL).is_file()


def register_local_fluidsynth() -> bool:
    """
    Hace visible la FluidSynth descargada para pyfluidsynth (debe llamarse ANTES de importarlo).
    Windows busca las DLL en el PATH y en las carpetas añadidas con add_dll_directory: se hacen las dos cosas.
    """
    bin_dir = fluidsynth_bin_dir()
    if not (bin_dir / LIBRARY_DLL).is_file():
        return False
    text = str(bin_dir)
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(text)
        except OSError:
            pass
    parts = os.environ.get("PATH", "").split(os.pathsep)
    if text not in parts:
        os.environ["PATH"] = os.pathsep.join([text, *parts])
    return True


def _download(url: str, destination: Path, expected_bytes: int, expected_sha256: str,
              progress: Optional[ProgressCallback], label: str,
              opener: Callable = _open_url) -> Path:
    """Descarga a un .part, comprueba tamaño y SHA-256 y solo entonces lo renombra."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + ".part")
    digest = hashlib.sha256()
    try:
        with opener(url) as response, open(part, "wb") as out:
            total = int(response.headers.get("Content-Length") or expected_bytes)
            done = 0
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                out.write(block)
                digest.update(block)
                done += len(block)
                if progress:
                    progress(min(1.0, done / total), f"Descargando {done // 10**6}/{total // 10**6} MB")
        if done != expected_bytes or digest.hexdigest() != expected_sha256:
            raise ProvisionError(
                f"El archivo descargado de {label} no coincide con el esperado (tamaño o SHA-256). "
                "Se ha descartado; vuelve a intentarlo o instálalo a mano.")
        os.replace(part, destination)
    except ProvisionError:
        part.unlink(missing_ok=True)
        raise
    except Exception as exc:
        part.unlink(missing_ok=True)
        raise ProvisionError(f"No se pudo descargar {label}: {exc}") from exc
    return destination


def download_soundfont(progress: Optional[ProgressCallback] = None, opener: Callable = _open_url) -> Path:
    target = soundfont_path()
    if target.is_file() and target.stat().st_size == SOUNDFONT_BYTES:
        return target
    path = _download(SOUNDFONT_URL, target, SOUNDFONT_BYTES, SOUNDFONT_SHA256, progress, "GeneralUser GS", opener)
    write_soundfont_notice()
    return path


def write_soundfont_notice() -> Path:
    """Junto al SoundFont, de dónde viene y su licencia (uso libre, también comercial; ver el enlace)."""
    notice = soundfont_dir() / "LICENCIA.txt"
    notice.write_text(
        "GeneralUser GS - SoundFont de S. Christian Collins.\n"
        f"Web: {SOUNDFONT_HOME}\n"
        f"Licencia (permite usarlo libremente, también de forma comercial y dentro de software): {SOUNDFONT_LICENSE}\n"
        f"Descargado de {SOUNDFONT_URL}\n", encoding="utf-8")
    return notice


def download_fluidsynth(progress: Optional[ProgressCallback] = None, opener: Callable = _open_url) -> Path:
    """Descarga el zip oficial de FluidSynth y extrae SOLO las DLL de bin/ (nunca rutas del archivo)."""
    if not can_download_fluidsynth():
        raise ProvisionError("La descarga automática de FluidSynth solo existe para Windows. "
                             "En Linux: sudo apt install libfluidsynth3")
    if fluidsynth_downloaded():
        register_local_fluidsynth()
        return fluidsynth_bin_dir()
    archive = fluidsynth_dir() / "fluidsynth.zip"
    _download(FLUIDSYNTH_URL, archive, FLUIDSYNTH_BYTES, FLUIDSYNTH_SHA256, progress, f"FluidSynth {FLUIDSYNTH_VERSION}", opener)
    bin_dir = fluidsynth_bin_dir()
    staging = bin_dir.with_name(bin_dir.name + ".part")   # se extrae aparte: nunca queda un bin/ a medias
    try:
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        with zipfile.ZipFile(archive) as zf:
            for member in zf.namelist():
                path = Path(member)
                if len(path.parts) == 2 and path.parts[0] == "bin" and path.suffix.lower() == ".dll":
                    (staging / path.name).write_bytes(zf.read(member))     # solo el nombre: sin rutas del zip
        if not (staging / LIBRARY_DLL).is_file():
            raise ProvisionError(f"El zip de FluidSynth no contiene {LIBRARY_DLL}.")
        shutil.rmtree(bin_dir, ignore_errors=True)
        os.replace(staging, bin_dir)
        (fluidsynth_dir() / "LICENCIA.txt").write_text(
            f"FluidSynth {FLUIDSYNTH_VERSION} - GNU Lesser General Public License v2.1 o posterior (LGPL-2.1+).\n"
            f"Código fuente: {FLUIDSYNTH_SOURCE}\n"
            "Las DLL de esta carpeta (bin) son de FluidSynth y sus dependencias (glib, libinstpatch, SDL3, libsndfile),\n"
            "cada una con su propia licencia. Se pueden sustituir por otras versiones compatibles.\n"
            f"Descargado de {FLUIDSYNTH_URL}\n", encoding="utf-8")
    except zipfile.BadZipFile as exc:
        raise ProvisionError(f"El zip de FluidSynth está dañado: {exc}") from exc
    except OSError as exc:                              # p. ej. disco lleno al extraer
        raise ProvisionError(f"No se pudo extraer FluidSynth: {exc}") from exc
    finally:
        archive.unlink(missing_ok=True)
        shutil.rmtree(staging, ignore_errors=True)
    register_local_fluidsynth()
    return bin_dir
