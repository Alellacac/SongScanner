from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject

from app.core.synth.fluid import SynthesisCancelled
from app.services.job_controller import JobController
from app.services.synthesis_service import SynthesisService


class SynthesisController(JobController):
    # Sintetiza en un hilo aparte (señales: progress, finished(SynthesisReport), failed, cancelled).

    CANCELLED_EXCEPTIONS = (SynthesisCancelled,)

    def __init__(self, service: Optional[SynthesisService] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._service = service or SynthesisService()

    def start(self, midi: dict[str, Path], *, soundfont=None, programs=None, stems=None, force: bool = False) -> bool:
        # False si ya hay un trabajo en curso.
        return self._submit(
            "La síntesis",
            lambda progress, cancelled: self._service.synthesize_song(
                midi, soundfont=soundfont, programs=programs, stems=stems,
                progress=progress, is_cancelled=cancelled, force=force)
        )
