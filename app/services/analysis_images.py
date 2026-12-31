from __future__ import annotations

# Imágenes del análisis de una canción, guardadas junto a analysis.json (carpeta de la transcripción):
#     piano_roll.jpg              piano roll de todas las pistas (el "final")
#     piano_roll_<stem>.jpg       piano roll de cada pista por separado
#     partitura_<stem>.jpg        partitura simplificada de cada pista
# Dibujar necesita Qt (PySide6). Si no está, o algo falla, se omite y se registra: nunca debe romper el análisis.

import logging
import re
from pathlib import Path
from typing import Optional

from app.core.models.note import NoteEvent
from app.core.models.drums import is_drum_stem
from app.core.models.stems import stem_display_name
from app.core.music.analysis import MusicAnalysis

log = logging.getLogger(__name__)

JPEG_QUALITY = 92
ALL_ROLL = "piano_roll.jpg"


def roll_name(stem: Optional[str] = None) -> str:
    return ALL_ROLL if stem is None else f"piano_roll_{_slug(stem)}.jpg"


def score_name(stem: str) -> str:
    return f"partitura_{_slug(stem)}.jpg"


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", text).strip("_") or "pista"


def expected_files(stems: list[str]) -> list[str]:
    # La batería no tiene pentagrama de alturas: solo su piano roll (cada fila es una pieza: bombo, caja...).
    return [ALL_ROLL] + [roll_name(s) for s in stems] + [score_name(s) for s in stems if not is_drum_stem(s)]


def images_complete(folder: Path, stems: list[str]) -> bool:
    return all((folder / name).is_file() for name in expected_files(stems))


def write_analysis_images(folder: Path, notes_by_stem: dict[str, list[NoteEvent]], analysis: MusicAnalysis,
                          title: str = "") -> list[Path]:
    """
    Escribe los JPG en `folder` y devuelve las rutas. Cada imagen se intenta por separado: un fallo en una
    no impide las demás. Lanza ImportError si PySide6 no está instalado (quien llama decide qué hacer).
    """
    from app.gui.qt_app import ensure_qt_app
    from app.gui.widgets.piano_roll import render_roll_image, save_roll_image
    from app.gui.widgets.score_render import render_score_image

    ensure_qt_app()
    notes_by_stem = {s: n for s, n in notes_by_stem.items() if n}
    if not notes_by_stem:
        return []
    folder.mkdir(parents=True, exist_ok=True)
    duration = max(n.end for ns in notes_by_stem.values() for n in ns)
    written: list[Path] = []

    def attempt(label: str, make) -> None:
        try:
            written.append(save_roll_image(make(), folder / label, quality=JPEG_QUALITY))
        except Exception as exc:                                   # una imagen que falla no tumba las demás
            log.warning("No se pudo generar %s: %s", label, exc)

    attempt(ALL_ROLL, lambda: render_roll_image(notes_by_stem, analysis, duration))
    for stem, notes in notes_by_stem.items():
        attempt(roll_name(stem), lambda s=stem, n=notes: render_roll_image({s: n}, analysis, duration))
        if not is_drum_stem(stem):
            attempt(score_name(stem), lambda s=stem, n=notes: render_score_image(
                n, analysis, stem=s, title=title, stem_name=stem_display_name(s)))
    return written
