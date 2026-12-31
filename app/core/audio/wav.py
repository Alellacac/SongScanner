from __future__ import annotations

import os
import struct
import wave
from pathlib import Path

import numpy as np

from app.core.audio.decoder import CHANNELS, SAMPLE_RATE


def write_wav(path: str | Path, data: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    """
    Escribe un array float32 (frames, 2) como WAV PCM de 16 bits.

    Solo usa la librería estándar (módulo `wave`)
    Los valores fuera de [-1, 1] se recortan.
    """
    data = np.asarray(data, dtype=np.float32)

    if data.ndim != 2 or data.shape[1] != CHANNELS:
        raise ValueError(f"Se esperaba (frames, {CHANNELS}), llegó {data.shape}")

    pcm = np.rint(np.clip(data, -1.0, 1.0) * 32767.0).astype("<i2")

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(CHANNELS)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())


def open_wav_int16(path: str | Path) -> "np.ndarray | None":
    """
    Abre un WAV PCM de 16 bits, estéreo, a 44,1 kHz como un `np.memmap` (frames, 2) int16:
    el audio se lee del disco a medida que suena
    """
    try:
        with open(path, "rb") as f:
            if f.read(4) != b"RIFF":
                return None
            f.read(4)
            if f.read(4) != b"WAVE":
                return None

            fmt = None
            while True:
                header = f.read(8)
                if len(header) < 8:
                    return None
                chunk_id, size = struct.unpack("<4sI", header)
                if chunk_id == b"fmt ":
                    fmt = struct.unpack("<HHIIHH", f.read(16))
                    f.seek(size - 16 + (size & 1), 1)
                elif chunk_id == b"data":
                    offset = f.tell()
                    break
                else:
                    f.seek(size + (size & 1), 1)

        if fmt is None:
            return None
        tag, channels, rate, _byte_rate, _align, bits = fmt
        if (tag, channels, rate, bits) != (1, CHANNELS, SAMPLE_RATE, 16):
            return None

        available = os.path.getsize(path) - offset
        size = min(size, available)                 # cabeceras de streaming o archivos truncados
        frames = size // (CHANNELS * 2)
        if frames == 0:
            return None
        return np.memmap(path, dtype="<i2", mode="r", offset=offset, shape=(frames, CHANNELS))
    except (OSError, struct.error, ValueError):
        return None
