from __future__ import annotations

# Fase 7: de las notas transcritas a análisis musical + partitura. No depende de Qt.
# Los resultados se guardan junto al MIDI (misma carpeta de la transcripción):
#     analysis.json      tempo, compás, tonalidad (+ lo que se haya forzado)
#     score.musicxml     partitura que abren MuseScore, Finale, Dorico...
#     *.jpg              piano roll de cada pista y del conjunto, y partitura de cada pista (ver analysis_images)

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.audio.midi_io import read_midi_notes
from app.core.models.note import NoteEvent
from app.core.music.analysis import MusicAnalysis, analyze
from app.core.music.score import build_score, score_summary, write_musicxml
from app.core.storage.atomic import write_text_atomic

log = logging.getLogger(__name__)

ANALYSIS_FILE = "analysis.json"
SCORE_FILE = "score.musicxml"


def load_stem_notes(midi_path: Path) -> list[NoteEvent]:
    # Las notas de un stem: del JSON que guardó la transcripción (rápido, sin librerías) o, si no está, del .mid
    notes_path = midi_path.with_name(midi_path.stem + ".notes.json")
    if notes_path.is_file():
        payload = json.loads(notes_path.read_text(encoding="utf-8"))
        return [NoteEvent.from_list(item) for item in payload["notes"]]
    return read_midi_notes(midi_path, include_drums=True)


def load_all_notes(midi: dict[str, Path]) -> dict[str, list[NoteEvent]]:
    return {stem: load_stem_notes(path) for stem, path in midi.items()}


@dataclass
class ScoreResult:
    analysis: MusicAnalysis
    analysis_path: Path
    musicxml_path: Optional[Path]
    from_cache: bool

    @property
    def summary(self) -> str:
        return score_summary(self.analysis)


class ScoreService:
    def analysis_path(self, midi: dict[str, Path]) -> Path:
        return next(iter(midi.values())).parent / ANALYSIS_FILE

    def load_cached(self, midi: dict[str, Path]) -> Optional[MusicAnalysis]:
        if not midi:
            return None
        path = self.analysis_path(midi)
        try:
            return MusicAnalysis.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):     # caché dañada: se recalcula
            return None

    def analyze_song(
            self,
            midi: dict[str, Path],
            *,
            bpm: Optional[float] = None,
            beats_per_bar: Optional[int] = None,
            key: Optional[tuple[int, str]] = None,
            force: bool = False,
            images: bool = False,
            title: str = "",
    ) -> tuple[MusicAnalysis, dict[str, list[NoteEvent]], bool]:
        # (análisis, notas, venía_de_caché). Se reutiliza el guardado salvo que se fuerce algún valor.
        # images=True deja además los JPG (piano rolls y partituras) junto a analysis.json si faltan o si el
        # análisis ha cambiado; nunca falla por ellos.
        analysis, notes, cached = self._analyze(midi, bpm=bpm, beats_per_bar=beats_per_bar, key=key, force=force)
        if images:
            self.write_images(midi, analysis, notes, title, refresh=not cached)
        return analysis, notes, cached

    def write_images(self, midi: dict[str, Path], analysis: MusicAnalysis, notes: dict[str, list[NoteEvent]],
                     title: str = "", *, refresh: bool = False) -> list[Path]:
        from app.services import analysis_images
        folder = self.analysis_path(midi).parent
        if not refresh and analysis_images.images_complete(folder, [s for s, n in notes.items() if n]):
            return []
        try:
            return analysis_images.write_analysis_images(folder, notes, analysis, title)
        except ImportError as exc:
            log.info("Sin imágenes del análisis (falta PySide6): %s", exc)
        except Exception as exc:
            log.warning("No se pudieron generar las imágenes del análisis: %s", exc)
        return []

    def _analyze(
            self,
            midi: dict[str, Path],
            *,
            bpm: Optional[float] = None,
            beats_per_bar: Optional[int] = None,
            key: Optional[tuple[int, str]] = None,
            force: bool = False,
    ) -> tuple[MusicAnalysis, dict[str, list[NoteEvent]], bool]:
        if not midi:
            raise ValueError("No hay notas transcritas: transcribe la canción primero.")
        notes = load_all_notes(midi)
        if not any(notes.values()):
            raise ValueError("La transcripción no contiene ninguna nota.")
        overrides = bpm is not None or beats_per_bar is not None or key is not None
        if not (force or overrides):
            cached = self.load_cached(midi)
            if cached is not None:
                return cached, notes, True
        analysis = analyze(notes, bpm=bpm, beats_per_bar=beats_per_bar, key=key)
        write_text_atomic(self.analysis_path(midi), json.dumps(analysis.to_dict(), indent=2, ensure_ascii=False))
        return analysis, notes, False

    def build(self, midi: dict[str, Path], title: str, *, write_score: bool = True, **kwargs) -> ScoreResult:
        kwargs.setdefault("images", True)
        kwargs.setdefault("title", title)
        analysis, notes, cached = self.analyze_song(midi, **kwargs)
        musicxml = None
        if write_score:
            musicxml = next(iter(midi.values())).parent / SCORE_FILE
            if not (cached and musicxml.is_file()):
                score = build_score(notes, analysis, title=title)
                write_musicxml(score, musicxml)
        return ScoreResult(analysis, self.analysis_path(midi), musicxml, cached)

    def export_musicxml(self, midi: dict[str, Path], title: str, destination: Path, **kwargs) -> Path:
        # Copia la partitura a `destination` (carpeta o archivo .musicxml). La genera si hace falta.
        import shutil
        result = self.build(midi, title, **kwargs)
        destination = Path(destination)
        if destination.suffix.lower() not in (".musicxml", ".xml"):
            destination = destination / f"{_safe(title)}.musicxml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(result.musicxml_path, destination)
        return destination


def _safe(title: str) -> str:
    from app.core.utils.filenames import safe_filename
    return safe_filename(title)


_KEY_NAMES = {"do": 0, "c": 0, "re": 2, "d": 2, "mi": 4, "e": 4, "fa": 5, "f": 5, "sol": 7, "g": 7, "la": 9, "a": 9, "si": 11, "b": 11}


def parse_key(text: str) -> tuple[int, str]:
    # 'Sol mayor', 're menor', 'F# major', 'Bb minor', 'C' -> (tónica 0-11, modo)
    words = text.replace("-", " ").lower().split()
    if not words:
        raise ValueError("Tonalidad vacía")
    name = words[0]
    base = next((n for n in sorted(_KEY_NAMES, key=len, reverse=True)
                 if name.startswith(n) and set(name[len(n):]) <= set("#b♯♭")), None)
    if base is None:
        raise ValueError(f"Tonalidad no reconocida: {text!r} (ejemplo: 'Sol mayor', 'Re menor', 'F# minor')")
    tonic = _KEY_NAMES[base]
    for ch in name[len(base):]:
        tonic += 1 if ch in "#♯" else -1
    mode = "minor" if any(w in ("menor", "minor", "m", "min") for w in words[1:]) else "major"
    return tonic % 12, mode


def parse_score_args(args: list[str]) -> dict:
    # 'bpm 120 compas 3 tono Re menor force' -> kwargs para ScoreService.build
    out: dict = {}
    i = 0
    while i < len(args):
        word = args[i].lower()
        if word == "bpm" and i + 1 < len(args):
            out["bpm"] = float(args[i + 1])
            if not 30 <= out["bpm"] <= 300:
                raise ValueError("El BPM debe estar entre 30 y 300")
            i += 2
        elif word in ("compas", "compás", "meter") and i + 1 < len(args):
            value = int(args[i + 1].split("/")[0])
            if value not in (3, 4):
                raise ValueError("Compases soportados: 3 (3/4) o 4 (4/4)")
            out["beats_per_bar"] = value
            i += 2
        elif word in ("tono", "key") and i + 1 < len(args):
            end = i + 2
            if end < len(args) and args[end].lower() in ("mayor", "menor", "major", "minor", "m"):
                end += 1
            out["key"] = parse_key(" ".join(args[i + 1:end]))
            i = end
        elif word == "force":
            out["force"] = True
            i += 1
        else:
            raise ValueError(f"No entiendo {args[i]!r}. Uso: score [bpm N] [compas 3|4] [tono Sol mayor] [force]")
    return out
