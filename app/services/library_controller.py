from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from app.core.audio.decoder import probe_duration
from app.core.models.song import Song
from app.core.processors.separation.base import Separator
from app.core.processors.transcription.base import Transcriber
from app.core.storage.stem_store import StemStore, compute_song_id
from app.core.storage.transcription_store import TranscriptionStore
from app.services.library_service import LibraryService
from app.services.midi_export import export_midi_files
from app.services.separation_controller import SeparationController
from app.services.separation_service import SeparationReport
from app.services.transcription_controller import TranscriptionController
from app.services.transcription_service import TranscriptionReport, TranscriptionService

log = logging.getLogger(__name__)


class SongState(Enum):
    IDLE = "idle"                    # importada, sin separar
    SEPARATING = "separating"
    READY = "ready"                  # tiene stems
    ERROR = "error"
    MISSING = "missing"              # el archivo ya no existe


@dataclass
class SongEntry:
    # TODO lo que la aplicación sabe de una canción de la biblioteca. Las pantallas se dibujan
    # a partir de esto; no guardan estado propio.

    song: Song
    state: SongState = SongState.IDLE
    song_id: Optional[str] = None
    progress: float = 0.0
    stems: dict[str, Path] = field(default_factory=dict)
    placeholder: bool = False                       # los stems vienen del separador demo
    audio_seconds: Optional[float] = None
    error: Optional[str] = None
    separator_key: Optional[str] = None             # con qué separación se hicieron los stems
    midi: dict[str, Path] = field(default_factory=dict)          # stem -> archivo .mid
    note_counts: dict[str, int] = field(default_factory=dict)    # stem -> nº de notas
    transcribing: bool = False

    @property
    def key(self) -> Path:
        return self.song.path.resolve()


class _ResolveJob(QRunnable):
    # Calcula el id (lee el archivo entero) y la duración FUERA del hilo de la interfaz."""

    def __init__(self, controller: "LibraryController", key: Path, ffmpeg_path):
        super().__init__()
        self._c, self._key, self._ffmpeg = controller, key, ffmpeg_path

    def run(self) -> None:
        song_id = duration = None
        try:
            song_id = compute_song_id(self._key)
            duration = probe_duration(self._key, self._ffmpeg)
        except OSError as exc:
            log.warning("No se pudo leer %s: %s", self._key, exc)
        except Exception:
            log.exception("Error inesperado al resolver %s", self._key)
        self._c._resolved.emit(self._key, song_id, duration)


class LibraryController(QObject):
    # Cerebro de la biblioteca, SIN widgets (se puede probar y usar sin interfaz):
    #  importa canciones, mantiene el estado de cada una, lanza la separación y decide qué pistas abrir

    entry_changed = Signal(object)          # SongEntry: algo cambió, hay que redibujar esa fila
    progress = Signal(float, str)           # de la separación en curso
    busy_changed = Signal(bool)             # empieza / termina una separación
    notice = Signal(str)                    # mensaje breve informativo
    problem = Signal(str, str)              # (título, mensaje): algo que el usuario debe saber

    _resolved = Signal(object, object, object)

    def __init__(
            self,
            store: Optional[StemStore] = None,
            separation: Optional[SeparationController] = None,
            library_service: Optional[LibraryService] = None,
            ffmpeg_path=None,
            transcription: Optional[TranscriptionController] = None,
            parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.store = store or StemStore()
        self.transcription_store = TranscriptionStore(self.store.root)
        self.separation = separation or SeparationController(parent=self)
        self.transcription = transcription or TranscriptionController(
            TranscriptionService(self.store, self.transcription_store), parent=self)
        self._service = library_service or LibraryService()
        self._ffmpeg_path = ffmpeg_path

        self._entries: dict[Path, SongEntry] = {}
        self._current: Optional[SongEntry] = None
        self._pending_resolutions = 0

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)                      # un archivo a la vez: es trabajo de disco

        self._resolved.connect(self._on_resolved)
        self.separation.progress.connect(self._on_progress)
        self.separation.finished.connect(self._on_finished)
        self.separation.failed.connect(self._on_failed)
        self.separation.cancelled.connect(self._on_cancelled)
        self.transcription.progress.connect(self._on_progress)
        self.transcription.finished.connect(self._on_transcribed)
        self.transcription.failed.connect(self._on_transcription_failed)
        self.transcription.cancelled.connect(self._on_transcription_cancelled)

    # consulta

    def entries(self) -> list[SongEntry]:
        return list(self._entries.values())

    def entry_for(self, song: Song) -> Optional[SongEntry]:
        return self._entries.get(song.path.resolve())

    @property
    def is_resolving(self) -> bool:
        # True mientras se calculan ids y duraciones en segundo plano
        return self._pending_resolutions > 0

    @property
    def is_separating(self) -> bool:
        return self.separation.is_running

    @property
    def is_busy(self) -> bool:
        # Hay una separación o una transcripción en marcha (solo se permite un trabajo pesado a la vez).
        return self.separation.is_running or self.transcription.is_running

    # Importar

    def add_files(self, paths: Iterable[Path]) -> tuple[list[SongEntry], list[str]]:
        added: list[SongEntry] = []
        errors: list[str] = []
        for path in paths:
            try:
                song = self._service.import_song(path)
            except (FileNotFoundError, ValueError) as exc:
                errors.append(str(exc))
                continue
            if song.path.resolve() in self._entries:
                errors.append(f"Ya estaba en la biblioteca: {song.title}")
                continue

            entry = SongEntry(song)
            self._entries[entry.key] = entry
            added.append(entry)
            self._pending_resolutions += 1
            self._pool.start(_ResolveJob(self, entry.key, self._ffmpeg_path))
        return added, errors

    def _on_resolved(self, key: Path, song_id: Optional[str], duration: Optional[float]) -> None:
        self._pending_resolutions -= 1
        entry = self._entries.get(key)
        if entry is None:
            return
        entry.song_id = song_id
        if song_id is None and not key.is_file():
            entry.state = SongState.MISSING
        if duration and entry.audio_seconds is None:
            entry.audio_seconds = duration
            entry.song.duration = duration
        if song_id and entry.state == SongState.IDLE:
            self._load_from_store(entry)
        self.entry_changed.emit(entry)

    def _load_from_store(self, entry: SongEntry) -> None:
        # Si esta canción ya se separó en otra sesión, se marca como lista.
        keys = sorted(self.store.list_separations(entry.song_id), key=lambda k: k.startswith("demo"))
        for key in keys:                                      # primero las reales, luego la demo
            stored = self.store.load(entry.song_id, key)
            if stored:
                entry.stems = stored.stems
                entry.separator_key = key
                entry.placeholder = bool(stored.info.get("placeholder"))
                entry.audio_seconds = stored.info.get("audio_seconds") or entry.audio_seconds
                entry.state = SongState.READY
                self._load_transcription(entry)
                return

    def _load_transcription(self, entry: SongEntry) -> None:
        # Recupera las notas ya transcritas de esta separación (si las hay)
        entry.midi, entry.note_counts = {}, {}
        if not (entry.song_id and entry.separator_key):
            return
        keys = sorted(self.transcription_store.list_transcriptions(entry.song_id, entry.separator_key),
                      key=lambda k: k.startswith("demo"))           # primero las reales
        for key in keys:
            stored = self.transcription_store.load(entry.song_id, entry.separator_key, key)
            if stored:
                entry.midi = {s: v.midi_path for s, v in stored.stems.items()}
                entry.note_counts = {s: v.note_count for s, v in stored.stems.items()}
                return

    # Separar

    def start_separation(self, song: Song, separator: Separator) -> bool:
        entry = self.entry_for(song)
        if entry is None:
            return False
        if self.is_busy:
            self.problem.emit("Separación en curso", "Espera a que termine el trabajo actual.")
            return False
        if not entry.song.path.is_file():
            self._mark_missing(entry)
            return False

        self._current = entry
        entry.state, entry.progress, entry.error = SongState.SEPARATING, 0.0, None
        self.entry_changed.emit(entry)
        self.busy_changed.emit(True)
        if not self.separation.start(entry.song.path, separator):
            self._finish_without_result(entry)
            return False
        return True

    def cancel_job(self) -> None:
        # Cancela el trabajo en curso, sea una separación o una transcripción.
        self.separation.cancel()
        self.transcription.cancel()

    cancel_separation = cancel_job

    def _on_progress(self, fraction: float, message: str) -> None:
        if self._current:
            self._current.progress = fraction
            self.entry_changed.emit(self._current)
        self.progress.emit(fraction, message)

    def _on_finished(self, report: SeparationReport) -> None:
        entry = self._current
        self.busy_changed.emit(False)
        if entry is None:
            return
        entry.state = SongState.READY
        entry.stems = report.stems
        entry.song_id = report.song_id
        entry.separator_key = report.separator_key
        self._load_transcription(entry)                  # los stems pueden ser otros: busca sus notas
        entry.placeholder = bool(report.info.get("placeholder"))
        entry.audio_seconds = entry.song.duration = report.audio_seconds
        entry.progress, entry.error = 1.0, None
        self.entry_changed.emit(entry)
        self.notice.emit("Resultados reutilizados" if report.from_cache else f"Separada en {report.elapsed_seconds:.1f} s (RTF {report.realtime_factor:.2f})")

    def _on_failed(self, message: str) -> None:
        self.busy_changed.emit(False)
        entry = self._current
        if entry:
            entry.state, entry.error = SongState.ERROR, message
            self.entry_changed.emit(entry)
        self.problem.emit("No se pudo separar la canción", message)

    def _on_cancelled(self) -> None:
        self.busy_changed.emit(False)
        if self._current:
            self._finish_without_result(self._current)

    def _finish_without_result(self, entry: SongEntry) -> None:
        entry.state = SongState.READY if entry.stems else SongState.IDLE
        self.entry_changed.emit(entry)

    def _mark_missing(self, entry: SongEntry) -> None:
        entry.state = SongState.MISSING
        self.entry_changed.emit(entry)
        self.problem.emit(
            "Archivo no encontrado",
            f"«{entry.song.title}» ya no está en:\n{entry.song.path}\n\nPuede que lo hayas movido o borrado.")

    # Transcribir

    def start_transcription(self, song: Song, transcriber: Transcriber) -> bool:
        entry = self.entry_for(song)
        if entry is None:
            return False
        if self.is_busy:
            self.problem.emit("Trabajo en curso", "Espera a que termine el trabajo actual.")
            return False
        if not entry.song.path.is_file():
            self._mark_missing(entry)
            return False
        if entry.state != SongState.READY or not entry.stems:
            self.problem.emit("Primero hay que separarla", "La transcripción se hace sobre los stems: separa la canción antes de transcribirla.")
            return False

        self._current = entry
        entry.transcribing, entry.progress = True, 0.0
        self.entry_changed.emit(entry)
        self.busy_changed.emit(True)
        if not self.transcription.start(entry.song.path, transcriber, separator_key=entry.separator_key):
            entry.transcribing = False
            self.entry_changed.emit(entry)
            self.busy_changed.emit(False)
            return False
        return True

    def _on_transcribed(self, report: TranscriptionReport) -> None:
        self.busy_changed.emit(False)
        entry = self._current
        if entry is None:
            return
        entry.transcribing = False
        entry.midi = {stem: result.midi_path for stem, result in report.stems.items()}
        entry.note_counts = {stem: result.note_count for stem, result in report.stems.items()}
        entry.progress = 1.0
        self.entry_changed.emit(entry)
        self.notice.emit("Transcripción reutilizada" if report.from_cache else f"Transcritas {len(report.stems)} pistas ({report.total_notes} notas) en {report.elapsed_seconds:.1f} s")

    def _on_transcription_failed(self, message: str) -> None:
        self.busy_changed.emit(False)
        if self._current:
            self._current.transcribing = False
            self.entry_changed.emit(self._current)
        self.problem.emit("No se pudo transcribir la canción", message)

    def _on_transcription_cancelled(self) -> None:
        self.busy_changed.emit(False)
        if self._current:
            self._current.transcribing = False
            self.entry_changed.emit(self._current)

    def export_midi(self, song: Song, destination: Path) -> list[Path]:
        # Copia los .mid de una canción a `destination` como «<título> - <pista>.mid». [] si no hay.
        entry = self.entry_for(song)
        if entry is None or not entry.midi:
            self.problem.emit("No hay MIDI", "Transcribe primero la canción para poder exportar su MIDI.")
            return []
        return export_midi_files(entry.song.title, entry.midi, destination)

    # Abrir

    def playback_sources(self, song: Song) -> Optional[dict[str, Path]]:
        # {id de pista: archivo} para reproducir: la original ("mix") y, si existen, sus stems.
        # None si el archivo original ya no existe (y se avisa al usuario).

        entry = self.entry_for(song)
        if entry is None or not entry.song.path.is_file():
            if entry is not None:
                self._mark_missing(entry)
            return None

        if entry.state in (SongState.IDLE, SongState.ERROR) and not entry.stems:
            try:                                              # ids aún sin resolver en segundo plano
                entry.song_id = entry.song_id or compute_song_id(entry.song.path)
                self._load_from_store(entry)
            except OSError:
                pass
        return {"mix": entry.song.path, **entry.stems}

    # Cierre

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        finished = self.separation.shutdown(timeout_ms)
        finished = self.transcription.shutdown(timeout_ms) and finished
        return self._pool.waitForDone(timeout_ms) and finished
