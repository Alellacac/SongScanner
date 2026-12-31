from __future__ import annotations

import shutil
from pathlib import Path

from app.core.utils.filenames import safe_filename


def export_midi_files(title: str, midi: dict[str, Path], destination: Path) -> list[Path]:
    # Copia los .mid a `destination` como «<título> - <pista>.mid» (título limpio de caracteres prohibidos)."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    safe_title = safe_filename(title)
    exported = []
    for stem, source in midi.items():
        target = destination / f"{safe_title} - {stem}.mid"
        shutil.copy2(source, target)
        exported.append(target)
    return exported
