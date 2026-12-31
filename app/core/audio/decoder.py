from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np

from app.config.runtime import bundled_path, is_frozen
from app.config.settings import settings

SAMPLE_RATE = 44100
CHANNELS = 2

log = logging.getLogger(__name__)

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_READ_CHUNK = 4 * 1024 * 1024           # bytes leídos de FFmpeg por llamada


def _exe_name() -> str:
    return "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"


def resolve_ffmpeg_path(configured_path: str | Path | None = None) -> str:
    """
    Orden de búsqueda:
        1. Ruta indicada por parámetro o por FFMPEG_PATH (.env)
        2. vendor/ffmpeg/ffmpeg(.exe) dentro del bundle o junto al ejecutable
        3. ffmpeg en el PATH del sistema
    """
    candidates: list[Path] = []

    for configured in (configured_path, settings.FFMPEG_PATH):
        if configured:
            candidates.append(Path(configured))

    candidates.append(bundled_path("vendor", "ffmpeg", _exe_name()))

    if is_frozen():
        # scripts/build.py copia vendor/ junto al ejecutable (no dentro de _internal)
        candidates.append(
            Path(sys.executable).resolve().parent / "vendor" / "ffmpeg" / _exe_name()
        )

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    in_path = shutil.which("ffmpeg")
    if in_path:
        return in_path

    raise FileNotFoundError(
        "No se ha encontrado FFmpeg. Instálalo (Linux: 'sudo apt install ffmpeg', "
        "Windows: https://ffmpeg.org) o indica su ruta en FFMPEG_PATH del .env."
    )


def _popen_kwargs() -> dict:
    kwargs: dict = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW        # sin parpadeo de consola
    return kwargs


def probe_duration(path: str | Path, ffmpeg_path: str | Path | None = None) -> Optional[float]:
    # Duración en segundos leída de la cabecera (no decodifica el audio), o None si no se puede.

    try:
        command = [resolve_ffmpeg_path(ffmpeg_path), "-hide_banner", "-nostdin", "-i", str(path)]
        result = subprocess.run(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=20, **_popen_kwargs()
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        log.debug("No se pudo leer la duración de %s: %s", path, exc)
        return None

    # Sin archivo de salida FFmpeg termina con error, pero antes imprime la duración.
    match = _DURATION_RE.search(result.stderr.decode("utf-8", errors="replace"))
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def decode_audio(
        path: str | Path,
        ffmpeg_path: str | Path | None = None,
        dtype: type = np.float32,
) -> np.ndarray:
    """
    Decodifica cualquier formato que FFmpeg a un array (frames, 2) a 44,1 kHz.

    dtype=np.float32: valores en [-1, 1]; es lo que necesitan los separadores y los análisis.
    dtype=np.int16: la MITAD de memoria: para reproducir.

    Se lee en streaming a un búfer preasignado.
    """
    path = Path(path).expanduser().resolve()
    dtype = np.dtype(dtype)

    if dtype == np.float32:
        fmt, codec = "f32le", "pcm_f32le"
    elif dtype == np.int16:
        fmt, codec = "s16le", "pcm_s16le"
    else:
        raise ValueError("dtype debe ser np.float32 o np.int16")

    if not path.is_file():
        raise FileNotFoundError(path)

    ffmpeg = resolve_ffmpeg_path(ffmpeg_path)
    command = [
        ffmpeg, "-nostdin", "-v", "error", "-i", str(path),
        "-vn",                      # ignora carátulas incrustadas en MP3/FLAC
        "-f", fmt, "-acodec", codec,
        "-ar", str(SAMPLE_RATE), "-ac", str(CHANNELS),
        "pipe:1",
    ]

    frame_bytes = CHANNELS * dtype.itemsize
    duration = probe_duration(path, ffmpeg)
    # +1 s de margen por si la duración de la cabecera es aproximada; si falta, se va ampliando
    capacity_frames = int(duration * SAMPLE_RATE) + SAMPLE_RATE if duration else SAMPLE_RATE * 60

    buffer = np.empty(capacity_frames * CHANNELS, dtype=dtype)
    view = memoryview(buffer).cast("B")
    filled = 0

    with tempfile.TemporaryFile() as stderr_file:            # a un archivo: evita bloqueos por tubería llena
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=stderr_file, **_popen_kwargs())
        try:
            while True:
                if filled == len(view):                       # sin duración fiable: duplicar capacidad
                    grown = np.empty(len(buffer) * 2, dtype=dtype)
                    grown[: len(buffer)] = buffer
                    buffer, view = grown, memoryview(grown).cast("B")
                read = process.stdout.readinto(view[filled: min(len(view), filled + _READ_CHUNK)])
                if not read:
                    break
                filled += read
        finally:
            process.stdout.close()
            returncode = process.wait()

        if returncode != 0:
            stderr_file.seek(0)
            error = stderr_file.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"FFmpeg no pudo decodificar '{path.name}':\n{error}")

    frames = filled // frame_bytes
    if frames == 0:
        raise RuntimeError(f"FFmpeg no produjo audio para '{path.name}'.")

    audio = buffer[: frames * CHANNELS].reshape(frames, CHANNELS)
    if len(buffer) > frames * CHANNELS * 1.05:                # la estimación sobró: suelta el exceso
        audio = audio.copy()
    return audio
