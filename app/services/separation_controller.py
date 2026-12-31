from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject

from app.core.processors.separation.base import SeparationCancelled, Separator
from app.services.job_controller import JobController
from app.services.separation_service import SeparationService


class SeparationController(JobController):
    #
    # Separa una canción en un hilo aparte (señales: progress, finished(SeparationReport), failed, cancelled).
    #   controller.start(ruta, separador)
    #    controller.cancel()

    CANCELLED_EXCEPTIONS = (SeparationCancelled,)

    def __init__(self, service: Optional[SeparationService] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._service = service or SeparationService()

    def start(self, song_path: str | Path, separator: Separator, force: bool = False) -> bool:
        # False si ya hay un trabajo en curso.
        path = Path(song_path)
        return self._submit(
            f"La separación de {path.name}",
            lambda progress, cancelled: self._service.separate_song(path, separator, progress=progress, is_cancelled=cancelled, force=force))
