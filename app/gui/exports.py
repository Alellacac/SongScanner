from __future__ import annotations

# Exportar desde el reproductor: los MIDI (con el nombre que elija el usuario) y las imágenes de piano roll.
# Los MIDI los copia el backend (app/services/midi_export.py). Las imágenes ya las genera el backend al
# analizar la canción (app/services/analysis_images.py), junto a analysis.json: aquí solo se copian.

import shutil
from pathlib import Path

from app.core.utils.filenames import safe_filename
from app.services.midi_export import export_midi_files
from app.services.score_service import ScoreService

ROLL_PATTERN = "piano_roll*.jpg"


def safe_name(text: str, fallback: str = "cancion") -> str:
    """Quita lo que Windows no admite en un nombre de archivo."""
    return safe_filename(text, fallback)


def export_midis(name: str, midi: dict[str, Path], destination: Path) -> list[Path]:
    """Copia los .mid a `destination` como «<name> - <pista>.mid»."""
    return export_midi_files(safe_name(name), midi, Path(destination))


def roll_images(midi: dict[str, Path]) -> list[Path]:
    """Las imágenes de piano roll que hay guardadas para esta transcripción (puede no haber ninguna)."""
    if not midi:
        return []
    folder = ScoreService().analysis_path(midi).parent
    return sorted(folder.glob(ROLL_PATTERN))


def ensure_roll_images(midi: dict[str, Path], analysis, notes: dict, title: str) -> list[Path]:
    """Las imágenes guardadas; si todavía no existen y hay análisis, le pide al backend que las dibuje."""
    images = roll_images(midi)
    if not images and analysis is not None and notes:
        ScoreService().write_images(midi, analysis, notes, title, refresh=True)
        images = roll_images(midi)
    return images


def export_rolls(images: list[Path], name: str, destination: Path) -> list[Path]:
    """Copia las imágenes a `destination` como «<name> - piano_roll_<pista>.jpg»."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    prefix = safe_name(name)
    exported = []
    for image in images:
        target = destination / f"{prefix} - {image.name}"
        shutil.copy2(image, target)
        exported.append(target)
    return exported
