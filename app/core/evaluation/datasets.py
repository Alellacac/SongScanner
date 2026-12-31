from __future__ import annotations

# Lectura de datasets con ground truth (stems reales) para evaluar separadores.
#
# Formatos que reconoce (se detecta solo, mirando las carpetas):
#   MUSDB18 / MUSDB18-HQ:   <raiz>/[train|test]/<canción>/mixture.wav + vocals.wav, drums.wav, bass.wav, other.wav
#   Slakh2100:              <raiz>/[train|validation|test]/TrackNNNNN/mix.flac + stems/SNN.flac + metadata.yaml
#   Genérico:               una carpeta por canción con mix.* o mixture.* y un <nombre>.* por cada stem real
# Los datasets NO se incluyen ni se descargan: el usuario los pone en una carpeta. Ver Datasets_Evaluacion.md.

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

AUDIO_EXTENSIONS = (".wav", ".flac", ".mp3", ".ogg", ".m4a")
MIX_NAMES = ("mixture", "mix")
# Clases de instrumento de Slakh -> stems de SongScanner; todo lo demás (cuerdas, metales...) cuenta como "other"
SLAKH_CLASSES = {"drums": "drums", "bass": "bass", "piano": "piano", "guitar": "guitar"}


@dataclass
class DatasetTrack:
    name: str
    mixture: Path
    stems: dict[str, list[Path]] = field(default_factory=dict)       # stem real -> archivos que se suman
    kind: str = "generic"


def _audio_in(folder: Path, stem: str) -> Optional[Path]:
    for ext in AUDIO_EXTENSIONS:
        candidate = folder / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def _slakh_classes(metadata: Path) -> dict[str, str]:
    # Lee {"S00": "Bass", ...} de metadata.yaml sin necesitar PyYAML (el formato de Slakh es muy regular).
    classes: dict[str, str] = {}
    current: Optional[str] = None
    in_stems = False
    for line in metadata.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.match(r"^stems:\s*$", line):
            in_stems = True
            continue
        if in_stems and re.match(r"^\S", line):
            in_stems = False
        if not in_stems:
            continue
        match = re.match(r"^\s+(S\d+):\s*$", line)
        if match:
            current = match.group(1)
            continue
        match = re.match(r"^\s+inst_class:\s*['\"]?([^'\"\n]+?)['\"]?\s*$", line)
        if match and current:
            classes[current] = match.group(1).strip()
    return classes


def _read_track(folder: Path) -> Optional[DatasetTrack]:
    mixture = next((m for name in MIX_NAMES if (m := _audio_in(folder, name))), None)
    if mixture is None:
        return None
    metadata, stems_dir = folder / "metadata.yaml", folder / "stems"
    if metadata.is_file() and stems_dir.is_dir():                                   # Slakh
        stems: dict[str, list[Path]] = {}
        for sid, cls in _slakh_classes(metadata).items():
            audio = _audio_in(stems_dir, sid)
            if audio is not None:
                stems.setdefault(SLAKH_CLASSES.get(cls.lower(), "other"), []).append(audio)
        return DatasetTrack(folder.name, mixture, stems, "slakh") if stems else None
    stems = {}
    for file in sorted(folder.iterdir()):
        if file.is_file() and file.suffix.lower() in AUDIO_EXTENSIONS and file.stem.lower() not in MIX_NAMES:
            stems.setdefault(file.stem.lower(), []).append(file)
    return DatasetTrack(folder.name, mixture, stems, "musdb" if {"vocals", "drums", "bass"} <= set(stems) else "generic") if stems else None


def discover_dataset(root: str | Path, limit: Optional[int] = None) -> list[DatasetTrack]:
    """Todas las canciones con ground truth que haya bajo `root`, en orden alfabético. Lanza FileNotFoundError si no existe."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del dataset: {root}")
    tracks = []
    for folder in sorted({p.parent for name in MIX_NAMES for ext in AUDIO_EXTENSIONS for p in root.rglob(f"{name}{ext}")}):
        track = _read_track(folder)
        if track is not None:
            tracks.append(track)
    return tracks[:limit] if limit else tracks


def ground_truth(track: DatasetTrack, model_stems: tuple[str, ...] | list[str], decode, sample_rate: int = 44100,
                 frames: Optional[int] = None) -> dict[str, np.ndarray]:
    """
    Stems reales agrupados como los entrega el modelo: un stem real con el mismo nombre que uno del modelo es ese;
    los demás cuentan como "other" (así un modelo de 4 stems se compara con "piano" y "guitar" dentro de "other").
    `decode(path)` -> audio float32 (frames, 2).
    """
    wanted = set(model_stems)
    out: dict[str, np.ndarray] = {}
    for real, files in track.stems.items():
        group = real if real in wanted else "other"
        for file in files:
            audio = decode(file)
            out[group] = audio if group not in out else _sum(out[group], audio)
    if frames is not None:
        out = {k: _fit(v, frames) for k, v in out.items()}
    return out


def _sum(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    n = max(len(a), len(b))
    result = np.zeros((n, 2), dtype=np.float32)
    result[:len(a)] += a
    result[:len(b)] += b
    return result


def _fit(x: np.ndarray, frames: int) -> np.ndarray:
    if len(x) >= frames:
        return x[:frames]
    return np.concatenate([x, np.zeros((frames - len(x), x.shape[1]), dtype=x.dtype)])
