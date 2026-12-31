from __future__ import annotations

# Exportar una MEZCLA de pistas separadas a un solo WAV (p. ej. «batería + guitarra»).
# Lee los WAV de la biblioteca, aplica el volumen de cada pista, los suma y, si la suma satura, baja el
# volumen de todo por igual (normalizar) para que no haya distorsión. Escribe WAV 16 bits estéreo 44,1 kHz.
#
# Las claves son ids de pista del reproductor, así que pueden repetir audio: «bass» y su copia «bass~2» apuntan
# al mismo WAV y el bajo sale dos veces. Si una pista está en `synth`, en vez de su WAV se usa su MIDI
# sintetizado con el instrumento elegido (mismo motor que la síntesis en vivo: suena igual que en el reproductor).

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional

import numpy as np

from app.core.audio.decoder import decode_audio
from app.core.audio.wav import open_wav_int16, write_wav

HEADROOM = 0.98                     # pico máximo tras normalizar (deja un poco de margen)

Progress = Callable[[float, str], None]
RENDER_BLOCK = 1 << 16


@dataclass(frozen=True)
class SynthPart:
    """Una pista que se exporta SINTETIZADA: su MIDI, el instrumento (en batería, el kit) y si es percusión."""
    midi: Path
    program: int
    drums: bool = False


def render_synth(part: SynthPart, frames: int, soundfont: Optional[str | Path] = None) -> np.ndarray:
    """Sintetiza el MIDI de `part` a un array (frames, 2) de la misma duración que la pista original."""
    from app.core.synth.live import LiveSynthSource
    from app.services.score_service import load_stem_notes
    from app.services.synthesis_service import SynthesisService
    notes = load_stem_notes(Path(part.midi))
    if not notes or frames <= 0:
        return np.zeros((max(0, frames), 2), dtype=np.float32)
    source = LiveSynthSource(notes, SynthesisService().resolve_soundfont(soundfont), part.program,
                             drums=part.drums, total_frames=frames)
    try:
        return np.concatenate([source.read(start, min(RENDER_BLOCK, frames - start))
                               for start in range(0, frames, RENDER_BLOCK)])
    finally:
        source.close()


def read_stem(path: Path) -> np.ndarray:
    data = open_wav_int16(path)
    return np.asarray(data, dtype=np.float32) / 32768.0 if data is not None else decode_audio(path)


def mix_stems(paths: Mapping[str, Path], volumes: Optional[Mapping[str, float]] = None, normalize: bool = True,
              progress: Optional[Progress] = None, synth: Optional[Mapping[str, SynthPart]] = None,
              soundfont: Optional[str | Path] = None) -> np.ndarray:
    """Suma las pistas (cada una por su volumen 0..1). Las de `synth` van sintetizadas. Devuelve (frames, 2) float32."""
    if not paths:
        raise ValueError("Elige al menos una pista para exportar.")
    mix: Optional[np.ndarray] = None
    for index, (stem, path) in enumerate(paths.items()):
        if progress:
            progress(index / len(paths), stem)
        audio = read_stem(Path(path))
        if synth and stem in synth:                      # misma duración que la original
            audio = render_synth(synth[stem], len(audio), soundfont)
        if audio.ndim == 1:
            audio = np.stack([audio, audio], axis=1)
        gain = 1.0 if volumes is None else float(volumes.get(stem, 1.0))
        audio = audio * gain
        if mix is None:
            mix = audio.astype(np.float32)
        else:
            frames = max(len(mix), len(audio))
            padded = np.zeros((frames, 2), dtype=np.float32)
            padded[:len(mix)] += mix
            padded[:len(audio)] += audio
            mix = padded
    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if normalize and peak > HEADROOM:
        mix = mix * (HEADROOM / peak)
    return np.clip(mix, -1.0, 1.0).astype(np.float32)


def export_mix(paths: Mapping[str, Path], destination: Path, volumes: Optional[Mapping[str, float]] = None,
               normalize: bool = True, progress: Optional[Progress] = None,
               synth: Optional[Mapping[str, SynthPart]] = None, soundfont: Optional[str | Path] = None) -> Path:
    """Mezcla y guarda en `destination` (se añade .wav si falta)."""
    destination = Path(destination)
    if destination.suffix.lower() != ".wav":
        destination = destination.with_suffix(".wav")
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_wav(destination, mix_stems(paths, volumes, normalize, progress, synth, soundfont))
    if progress:
        progress(1.0, destination.name)
    return destination
