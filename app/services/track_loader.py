from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from app.core.audio.audio_engine import AudioEngine
from app.services.playback_loader import load_playback_audio

log = logging.getLogger(__name__)

class _Job(QRunnable):
    def __init__(self, loader: "TrackLoader", track_id: str, name: str, path: Path):
        super().__init__()
        self._loader, self._id, self._name, self._path = loader, track_id, name, path

    def run(self) -> None:
        try:
            data = load_playback_audio(self._path, self._loader._ffmpeg_path)
        except Exception as exc:
            log.warning("No se pudo cargar la pista %s (%s): %s", self._id, self._path, exc)
            self._loader._job_failed.emit(self._id, str(exc))
        else:
            self._loader._job_done.emit(self._id, self._name, data)


class TrackLoader(QObject):
    # Decodifica varias pistas en paralelo fuera del hilo de la interfaz y las añade al
    # AudioEngine desde el hilo principal
    #   loader.batch_finished.connect(lambda n_ok: ...)
    #   loader.load_batch([("mix", "Original", ruta), ("bass", "Bajo", ruta2)])

    batch_finished = Signal(int)            # nº de pistas cargadas correctamente
    failed = Signal(str, str)               # id de pista, mensaje

    _job_done = Signal(str, str, object)
    _job_failed = Signal(str, str)

    def __init__(self, engine: AudioEngine, ffmpeg_path: str | Path | None = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._engine = engine
        self._ffmpeg_path = ffmpeg_path
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._order: list[str] = []
        self._results: dict[str, tuple[str, object]] = {}
        self._pending = 0
        self._ok = 0

        self._job_done.connect(self._on_done)
        self._job_failed.connect(self._on_failed)

    @property
    def is_busy(self) -> bool:
        return self._pending > 0

    def load_batch(self, items: list[tuple[str, str, Path]]) -> None:
        # items: [(id_de_pista, nombre, ruta), ...]
        if self._pending:
            raise RuntimeError("Ya hay una carga en curso")
        if not items:
            self.batch_finished.emit(0)
            return
        self._order = [i[0] for i in items]
        self._results.clear()
        self._pending = len(items)
        self._ok = 0
        for track_id, name, path in items:
            self._pool.start(_Job(self, track_id, name, Path(path)))

    # slots, se ejecutan en el hilo principal

    def _on_done(self, track_id: str, name: str, data) -> None:
        self._results[track_id] = (name, data)
        self._ok += 1
        self._one_less()

    def _on_failed(self, track_id: str, message: str) -> None:
        self.failed.emit(track_id, message)
        self._one_less()

    def _one_less(self) -> None:
        self._pending -= 1
        if self._pending:
            return
        for track_id in self._order:                    # en el orden pedido, no en el de llegada
            if track_id in self._results:
                name, data = self._results[track_id]
                self._engine.add_track(track_id, name, data)
        self._results.clear()
        self.batch_finished.emit(self._ok)
