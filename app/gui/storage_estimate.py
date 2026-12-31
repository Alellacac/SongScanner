from __future__ import annotations

# ¿Cuánto disco va a ocupar? El backend guarda cada pista separada como WAV PCM de 16 bits, estéreo, 44,1 kHz
# (app/core/audio/wav.py): 176 400 bytes por segundo y pista, unos 10 MB por minuto. Los MIDI, las imágenes y
# los informes pesan unos pocos KB y no se cuentan. Son ESTIMACIONES: sirven para decidir, no para facturar.

from pathlib import Path
from typing import Optional

from app.core.audio.decoder import SAMPLE_RATE, probe_duration
from app.gui.catalog_ui import format_size

BYTES_PER_SECOND = SAMPLE_RATE * 2 * 2            # 44 100 muestras × 2 canales × 2 bytes

_durations: dict[tuple[str, float], Optional[float]] = {}


def song_seconds(path: Optional[Path]) -> Optional[float]:
    """Duración de un archivo (lee solo la cabecera, con la función del backend). None si no se puede saber."""
    if path is None:
        return None
    try:
        key = (str(path), Path(path).stat().st_mtime)
    except OSError:
        return None
    if key not in _durations:
        try:
            _durations[key] = probe_duration(path)
        except Exception:                             # sin FFmpeg, archivo raro…
            _durations[key] = None
    return _durations[key]


def stems_bytes(seconds: Optional[float], stems: int) -> int:
    """`stems` pistas WAV de `seconds` segundos."""
    if not seconds or stems <= 0:
        return 0
    return int(seconds * BYTES_PER_SECOND * stems)


def process_bytes(seconds: Optional[float], stems: int) -> int:
    """Procesar una canción: una pista por stem."""
    return stems_bytes(seconds, stems)


def benchmark_bytes(audio_seconds: Optional[float], stems: int) -> int:
    """Evaluar contra ground truth: por cada canción se guardan todas las pistas que entrega el separador."""
    return stems_bytes(audio_seconds, stems)


def describe(size: int) -> str:
    """«≈ 212 MB», o cadena vacía si no se pudo calcular."""
    return f"≈ {format_size(size)}" if size > 0 else ""


def folder_bytes(folder: Path) -> int:
    try:
        return sum(f.stat().st_size for f in Path(folder).rglob("*") if f.is_file())
    except OSError:
        return 0
