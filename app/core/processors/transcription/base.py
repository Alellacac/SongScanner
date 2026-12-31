from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, ClassVar, Optional

import numpy as np

from app.core.models.note import NoteEvent

ProgressCallback = Callable[[float, str], None]
CancelCheck = Callable[[], bool]


class TranscriptionCancelled(Exception):
    """El usuario canceló la transcripción."""


class TranscriberUnavailable(RuntimeError):
    """Falta una dependencia; el mensaje explica cómo arreglarlo."""


@dataclass
class Transcription:
    """Resultado de transcribir UNA pista: las notas y el MIDI correspondiente."""

    notes: list[NoteEvent]
    midi: bytes                       # contenido de un archivo .mid
    duration: float                   # segundos de audio analizados
    info: dict = field(default_factory=dict)


class Transcriber(ABC):
    """
    Contrato común de los algoritmos de transcripción audio -> notas.
    Igual que Separator: para añadir otro (MakeMySheet...) basta una clase y una línea en registry.py.

    `transcribe` recibe audio (frames, 1|2) float32 y devuelve las notas. `stem` ("bass", "vocals"...)
    permite ajustar el algoritmo al instrumento.
    """

    id: ClassVar[str]
    display_name: ClassVar[str]
    description: ClassVar[str] = ""
    is_placeholder: ClassVar[bool] = False
    cold_start_hint: ClassVar[str] = ""        # aviso para el usuario sobre la primera carga (lenta)

    @classmethod
    @abstractmethod
    def availability(cls) -> tuple[bool, str]:
        """(¿se puede usar ahora?, motivo/instrucciones si no)."""

    @abstractmethod
    def transcribe(
            self,
            audio: np.ndarray,
            sample_rate: int,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
            stem: Optional[str] = None,
    ) -> Transcription:
        """Lanza TranscriptionCancelled si `is_cancelled()` devuelve True."""

    def describe(self) -> dict:
        """Parámetros que se guardan junto a los resultados (reproducibilidad)."""
        return {"transcriber": self.id}

    def prepare(self) -> None:
        """Carga el modelo (si hace falta) ANTES de medir, para no contar el arranque en frío."""

    def unload(self) -> None:
        """Libera el modelo cargado (si lo hay)."""
