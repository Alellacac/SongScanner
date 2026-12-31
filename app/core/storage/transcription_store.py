from __future__ import annotations

import json
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.config.settings import settings
from app.core.models.note import NoteEvent
from app.core.processors.transcription.base import Transcription
from app.core.storage.atomic import make_temp_dir, read_json_object, swap_in

log = logging.getLogger(__name__)
_SAFE_NAME = re.compile(r"[A-Za-z0-9_\-]+")


def transcriber_key(description: dict) -> str:
    # 'basic_pitch', 'basic_pitch-on60', 'demo'... Incluye los parámetros que CAMBIAN el resultado
    # (umbrales, duración mínima...); los valores por defecto no añaden sufijo. Así, cambiar un umbral
    # no devuelve en silencio las notas guardadas con otro (mismo problema que tuvo la separación).

    key = str(description.get("transcriber", "unknown"))
    onset, frame, min_note = (description.get(n) for n in ("onset_threshold", "frame_threshold", "min_note_ms"))
    if onset is not None and abs(float(onset) - 0.5) > 1e-9:
        key += f"-on{int(round(float(onset) * 100))}"
    if frame is not None and abs(float(frame) - 0.3) > 1e-9:
        key += f"-fr{int(round(float(frame) * 100))}"
    if min_note is not None and abs(float(min_note) - 127.7) > 1e-6:
        key += f"-mn{int(round(float(min_note)))}"
    if description.get("melodia_trick") is False:
        key += "-nm"
    if description.get("stem_presets") is False:
        key += "-np"
    return key


@dataclass
class StoredStemNotes:
    stem: str
    midi_path: Path
    notes_path: Path
    note_count: int


@dataclass
class StoredTranscription:
    song_id: str
    separator_key: str
    key: str
    directory: Path
    stems: dict[str, StoredStemNotes]
    info: dict


class TranscriptionStore:
    #
    # Guarda las notas transcritas junto a los stems de los que salieron:

    #    <LIBRARY_DIR>/<song_id>/transcriptions/<separator_key>/<transcriber_key>/<stem>.mid
    #                                                                             <stem>.notes.json
    #                                                                             transcription.json

    # El MIDI es el formato de intercambio (MuseScore, DAWs…); el JSON de notas es el que lee la propia
    # aplicación sin depender de ninguna librería.

    INFO_FILE = "transcription.json"

    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = Path(root) if root else settings.LIBRARY_DIR

    @staticmethod
    def _check(name: str) -> None:
        if not _SAFE_NAME.fullmatch(name):
            raise ValueError(f"Nombre no válido para usar en una ruta: {name!r}")

    def transcription_dir(self, song_id: str, separator_key: str, key: str) -> Path:
        for part in (song_id, separator_key, key):
            self._check(part)
        return self.root / song_id / "transcriptions" / separator_key / key

    # escritura

    def save(
            self,
            song_id: str,
            separator_key: str,
            key: str,
            results: dict[str, Transcription],
            info: dict,
    ) -> StoredTranscription:
        if not results:
            raise ValueError("No hay transcripciones que guardar")
        for stem in results:
            self._check(stem)

        final = self.transcription_dir(song_id, separator_key, key)
        temp = make_temp_dir(final.parent, key)
        try:
            counts = {}
            for stem, result in results.items():
                (temp / f"{stem}.mid").write_bytes(result.midi)
                payload = {"stem": stem, "duration": round(result.duration, 3),
                           "notes": [note.to_list() for note in result.notes]}
                (temp / f"{stem}.notes.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                counts[stem] = len(result.notes)

            full_info = dict(info)
            full_info["stems"] = counts
            (temp / self.INFO_FILE).write_text(
                json.dumps(full_info, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            swap_in(temp, final)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise

        return self._build(song_id, separator_key, key, final, full_info)

    # lectura

    def load(self, song_id: str, separator_key: str, key: str) -> Optional[StoredTranscription]:
        directory = self.transcription_dir(song_id, separator_key, key)
        info_path = directory / self.INFO_FILE
        if not info_path.is_file():
            return None
        info = read_json_object(info_path)
        try:
            stored = self._build(song_id, separator_key, key, directory, info)
        except (AttributeError, TypeError, ValueError):     # info.json dañado o con otro formato
            log.warning("Transcripción dañada en %s", directory)
            return None
        if not stored.stems or not all(
                s.midi_path.is_file() and s.notes_path.is_file() for s in stored.stems.values()):
            return None                      # incompleta o dañada: se considera inexistente
        return stored

    @staticmethod
    def _build(song_id, separator_key, key, directory, info) -> StoredTranscription:
        stems = {
            stem: StoredStemNotes(stem, directory / f"{stem}.mid", directory / f"{stem}.notes.json", int(count))
            for stem, count in info.get("stems", {}).items()
        }
        return StoredTranscription(song_id, separator_key, key, directory, stems, info)

    @staticmethod
    def load_notes(stored: StoredStemNotes) -> list[NoteEvent]:
        payload = json.loads(stored.notes_path.read_text(encoding="utf-8"))
        return [NoteEvent.from_list(item) for item in payload["notes"]]

    def list_transcriptions(self, song_id: str, separator_key: str) -> list[str]:
        self._check(song_id)
        self._check(separator_key)
        base = self.root / song_id / "transcriptions" / separator_key
        if not base.is_dir():
            return []
        return sorted(p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith("."))

    def delete(self, song_id: str, separator_key: str, key: Optional[str] = None) -> None:
        target = (self.transcription_dir(song_id, separator_key, key) if key
                  else self.root / song_id / "transcriptions" / separator_key)
        shutil.rmtree(target, ignore_errors=True)
