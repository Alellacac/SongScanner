from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

from app.core.audio.decoder import decode_audio
from app.core.audio.wav import open_wav_int16
from app.core.models.drums import is_drum_stem
from app.core.processors.transcription.base import (
    CancelCheck,
    ProgressCallback,
    Transcriber,
    Transcription,
    TranscriptionCancelled,
)
from app.core.processors.transcription.drum_transcriber import DrumTranscriber
from app.core.storage.stem_store import StemStore, compute_song_id
from app.core.storage.transcription_store import TranscriptionStore, transcriber_key
from app.core.utils.system_info import describe_system

log = logging.getLogger(__name__)

# Stems con altura tonal: los transcribe el transcriptor elegido (Basic Pitch...). La batería ("drums") no tiene
# altura: la transcribe SIEMPRE el transcriptor de batería (detección de golpes), sea cual sea el elegido.
PITCHED_STEMS = ("vocals", "bass", "other", "guitar", "piano")


@dataclass
class StemResult:
    stem: str
    note_count: int
    midi_path: Path
    notes_path: Path


@dataclass
class TranscriptionReport:
    song_id: str
    separator_key: str
    transcriber_key: str
    stems: dict[str, StemResult]
    skipped: dict[str, str]                 # stem -> por qué no se transcribió
    from_cache: bool
    audio_seconds: float                    # suma de la duración de los stems transcritos
    elapsed_seconds: float
    realtime_factor: float                  # elapsed / audio: < 1 = más rápido que el tiempo real
    info: dict = field(default_factory=dict)

    @property
    def total_notes(self) -> int:
        return sum(s.note_count for s in self.stems.values())


class TranscriptionService:
    #
    # Orquesta una transcripción: elegir los stems con altura -> transcribir cada uno -> guardar.
    # No depende de Qt. Necesita que la canción ya esté separada.

    SKIP_REASONS: dict[str, str] = {}

    def __init__(self, stem_store: Optional[StemStore] = None, store: Optional[TranscriptionStore] = None,
                 ffmpeg_path=None, drum_transcriber: Optional[Transcriber] = None) -> None:
        self.drum_transcriber = drum_transcriber or DrumTranscriber()
        self.stem_store = stem_store or StemStore()
        self.store = store or TranscriptionStore(self.stem_store.root)
        self._ffmpeg_path = ffmpeg_path

    # API

    def transcribe_song(
            self,
            song_path: str | Path,
            transcriber: Transcriber,
            separator_key: Optional[str] = None,
            stems: Optional[list[str]] = None,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
            force: bool = False,
    ) -> TranscriptionReport:
        song_path = Path(song_path).expanduser().resolve()
        if not song_path.is_file():
            raise FileNotFoundError(f"No existe el archivo: {song_path}")

        def report_progress(fraction: float, message: str) -> None:
            if progress:
                progress(max(0.0, min(1.0, fraction)), message)

        song_id = compute_song_id(song_path)
        separator_key = self._pick_separator_key(song_id, separator_key)
        separation = self.stem_store.load(song_id, separator_key)
        if separation is None:
            raise ValueError("Esta canción todavía no está separada: sepárala antes de transcribirla.")

        wanted, skipped = [], {}
        for stem in separation.stems:
            if stem not in PITCHED_STEMS and not is_drum_stem(stem):
                skipped[stem] = self.SKIP_REASONS.get(stem, "Este stem no tiene altura definida.")
            elif stems is None or stem in stems:
                wanted.append(stem)
        if not wanted:
            raise ValueError("No hay pistas que transcribir en esta separación.")

        key = transcriber_key(transcriber.describe())

        # Ya esta hecha?
        if not force:
            cached = self.store.load(song_id, separator_key, key)
            if cached and all(stem in cached.stems for stem in wanted):
                report_progress(1.0, "Ya estaba transcrita (caché)")
                return self._report(song_id, separator_key, key, cached.stems, wanted, skipped, True, cached.info)

        log.info("Transcribiendo '%s' (%s) con %s: %s", song_path.name, separator_key, key, ", ".join(wanted))
        report_progress(0.0, "Cargando modelo")
        t_load = time.perf_counter()
        transcriber.prepare()                                # el arranque no cuenta como tiempo de transcripcion
        self.drum_transcriber.prepare()
        load_seconds = time.perf_counter() - t_load

        started = time.perf_counter()
        results: dict[str, Transcription] = {}
        audio_seconds = 0.0

        for index, stem in enumerate(wanted):
            if is_cancelled is not None and is_cancelled():
                raise TranscriptionCancelled()
            audio = self._load_stem(separation.stems[stem])

            def scaled(fraction: float, message: str, _i=index) -> None:
                report_progress((_i + fraction) / len(wanted) * 0.97, f"{stem}: {message}")

            engine = self.drum_transcriber if is_drum_stem(stem) else transcriber
            results[stem] = engine.transcribe(audio, 44100, scaled, is_cancelled, stem=stem)
            audio_seconds += results[stem].duration
            del audio

        elapsed = time.perf_counter() - started
        report_progress(0.97, "Guardando")
        info = transcriber.describe()
        if any(is_drum_stem(stem) for stem in wanted):
            info["drum_transcriber"] = self.drum_transcriber.describe()
        info.update({
            "song_id": song_id,
            "separator_key": separator_key,
            "audio_seconds": round(audio_seconds, 3),
            "load_seconds": round(load_seconds, 3),
            "elapsed_seconds": round(elapsed, 3),
            "realtime_factor": round(elapsed / audio_seconds, 4) if audio_seconds else 0.0,
            "skipped": skipped,
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "system": describe_system(),
        })
        stored = self.store.save(song_id, separator_key, key, results, info)
        report_progress(1.0, "Listo")

        total = sum(len(r.notes) for r in results.values())
        log.info("'%s' transcrita: %d notas en %.1f s (RTF %.3f)", song_path.name, total, elapsed,
                 info["realtime_factor"])
        return self._report(song_id, separator_key, key, stored.stems, wanted, skipped, False, stored.info)

    # Interno

    def _pick_separator_key(self, song_id: str, requested: Optional[str]) -> str:
        available = sorted(self.stem_store.list_separations(song_id), key=lambda k: k.startswith("demo"))
        if requested:
            if requested not in available:
                raise ValueError(f"La canción no está separada con '{requested}'.")
            return requested
        if not available:
            raise ValueError("Esta canción todavía no está separada: sepárala antes de transcribirla.")
        return available[0]                  # primero las separaciones reales, luego la demo

    def _load_stem(self, path: Path) -> np.ndarray:
        # float32 (frames, 2). Los WAV se leen sin FFmpeg.
        data = open_wav_int16(path)
        if data is not None:
            return data.astype(np.float32) * np.float32(1.0 / 32768.0)
        return decode_audio(path, self._ffmpeg_path)

    @staticmethod
    def _report(song_id, separator_key, key, stored_stems, wanted, skipped, from_cache, info) -> TranscriptionReport:
        stems = {s: StemResult(s, v.note_count, v.midi_path, v.notes_path)
                 for s, v in stored_stems.items() if s in wanted}
        return TranscriptionReport(
            song_id=song_id, separator_key=separator_key, transcriber_key=key, stems=stems, skipped=skipped,
            from_cache=from_cache, audio_seconds=float(info.get("audio_seconds", 0.0)),
            elapsed_seconds=float(info.get("elapsed_seconds", 0.0)),
            realtime_factor=float(info.get("realtime_factor", 0.0)), info=info)
