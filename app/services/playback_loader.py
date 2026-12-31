from __future__ import annotations

from pathlib import Path

import numpy as np

from app.core.audio.decoder import decode_audio
from app.core.audio.wav import open_wav_int16


def load_playback_audio(path: str | Path, ffmpeg_path=None) -> np.ndarray:
    # Audio listo para el AudioEngine: (frames, 2) int16.

    path = Path(path)
    if path.suffix.lower() == ".wav":
        data = open_wav_int16(path)
        if data is not None:
            return data
    return decode_audio(path, ffmpeg_path, dtype=np.int16)
