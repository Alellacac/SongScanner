from __future__ import annotations

import threading

from app.config import distribution
from app.core.processors.transcription.base import Transcriber, TranscriberUnavailable
from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
from app.core.processors.transcription.demo_transcriber import SimplePitchTranscriber

# Para añadir un algoritmo nuevo (MakeMySheet...): una línea aquí.
_REGISTRY: dict[str, type[Transcriber]] = {
    BasicPitchTranscriber.id: BasicPitchTranscriber,
    SimplePitchTranscriber.id: SimplePitchTranscriber,
}

DEFAULT_TRANSCRIBER = BasicPitchTranscriber.id
_INSTANCES: dict[tuple, Transcriber] = {}
_LOCK = threading.Lock()


def available_transcribers() -> list[dict]:
    """Lista para mostrar en la GUI: id, nombre, si se puede usar y por qué no."""
    result = []
    for transcriber_id, cls in _REGISTRY.items():
        if not distribution.is_enabled(transcriber_id):    # no incluido en esta versión: ni se nombra
            continue
        ok, reason = cls.availability()
        result.append({
            "id": transcriber_id, "name": cls.display_name, "description": cls.description,
            "available": ok, "reason": reason, "placeholder": cls.is_placeholder,
        })
    return result


def create_transcriber(transcriber_id: str, **options) -> Transcriber:
    try:
        cls = _REGISTRY[transcriber_id]
    except KeyError:
        raise ValueError(
            f"Transcriptor desconocido '{transcriber_id}'. Disponibles: {', '.join(_REGISTRY)}") from None
    if not distribution.is_enabled(transcriber_id):
        raise TranscriberUnavailable(distribution.reason(transcriber_id))
    return cls(**options)


def get_transcriber(transcriber_id: str, **options) -> Transcriber:
    """Como create_transcriber, pero devuelve la MISMA instancia para las mismas opciones."""
    key = (transcriber_id, tuple(sorted((k, str(v)) for k, v in options.items())))
    with _LOCK:
        instance = _INSTANCES.get(key)
        if instance is None:
            instance = create_transcriber(transcriber_id, **options)
            _INSTANCES[key] = instance
    return instance


def release_transcribers() -> None:
    with _LOCK:
        instances = list(_INSTANCES.values())
        _INSTANCES.clear()
    for instance in instances:
        instance.unload()
