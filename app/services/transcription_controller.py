from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject

from app.core.processors.transcription.base import Transcriber, TranscriptionCancelled
from app.services.job_controller import JobController
from app.services.transcription_service import TranscriptionService


class TranscriptionController(JobController):
    #
    # Transcribe en un hilo aparte (señales: progress, finished(TranscriptionReport), failed, cancelled).
    #
    #    controller.start(ruta, transcriptor)
    #    controller.cancel()

    CANCELLED_EXCEPTIONS = (TranscriptionCancelled,)

    def __init__(self, service: Optional[TranscriptionService] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._service = service or TranscriptionService()

    def start(self, song_path: str | Path, transcriber: Transcriber, separator_key: Optional[str] = None,
              force: bool = False) -> bool:
        # False si ya hay un trabajo en curso.
        path = Path(song_path)
        return self._submit(
            f"La transcripción de {path.name}",
            lambda progress, cancelled: self._service.transcribe_song(
                path, transcriber, separator_key=separator_key, progress=progress,
                is_cancelled=cancelled, force=force)
        )
