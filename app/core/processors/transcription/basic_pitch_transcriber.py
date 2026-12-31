from __future__ import annotations

import importlib.util
import io
import logging
import sys
from math import gcd
from typing import Optional

import numpy as np

from app.core.models.note import NoteEvent
from app.core.processors.transcription.base import (
    CancelCheck,
    ProgressCallback,
    Transcriber,
    TranscriberUnavailable,
    Transcription,
    TranscriptionCancelled,
)

log = logging.getLogger(__name__)

# Rango de frecuencias (Hz) donde buscar notas, por instrumento. Evita que Basic Pitch "invente"
# notas imposibles (armónicos del bajo, ruido grave en una voz...). Son valores HEURÍSTICOS
# razonables, no validados con un conjunto de datos: ajústalos con tus canciones.
STEM_PRESETS: dict[str, dict[str, float]] = {
    "bass": {"minimum_frequency": 30.0, "maximum_frequency": 450.0},       # B0 (bajo de 5 cuerdas) .. ~A4
    "vocals": {"minimum_frequency": 70.0, "maximum_frequency": 1400.0},    # voz humana hablada y cantada
    "guitar": {"minimum_frequency": 75.0, "maximum_frequency": 1400.0},
}


_basic_pitch_ready = False
_OTHER_BACKENDS = ("tensorflow", "tflite_runtime", "coremltools")


def _quiet_basic_pitch_import() -> None:
    """
    Importa Basic Pitch FORZANDO el backend ONNX y sin sus avisos.

    Basic Pitch, al importarse, mira qué motores hay y se queda con el primero que encuentra en este
    orden: TensorFlow > CoreML > TFLite > ONNX. Si tienes TensorFlow instalado (p. ej. porque lo trajo
    Spleeter) lo usaría aunque haya onnxruntime: tarda mucho en cargar, imprime mensajes de oneDNN y
    en Windows suele dar problemas. Como nosotros solo queremos ONNX, mientras se importa se "oculta"
    el resto de motores (sys.modules[nombre] = None hace que `import nombre` falle limpiamente) y luego
    se restaura todo. También se silencia el nivel WARNING durante el import, porque avisa de que faltan
    motores que no necesitamos; los errores reales se siguen viendo.
    """
    global _basic_pitch_ready
    if _basic_pitch_ready:
        return

    hidden: dict[str, object] = {}
    if importlib.util.find_spec("onnxruntime") is not None:
        for name in _OTHER_BACKENDS:
            if name not in sys.modules or sys.modules[name] is not None:
                hidden[name] = sys.modules.get(name, _MISSING)
                sys.modules[name] = None                      # type: ignore[assignment]
    previous = logging.root.manager.disable
    handlers_before = list(logging.root.handlers)
    logging.disable(logging.WARNING)
    try:
        for module in ("basic_pitch", "basic_pitch.constants", "basic_pitch.inference", "basic_pitch.note_creation"):
            importlib.import_module(module)
        _basic_pitch_ready = True
    except Exception:           # el error de verdad lo explica quien importa después, con su pista
        pass
    finally:
        logging.disable(previous)
        # basic_pitch llama a logging.warning() al importarse y eso instala SIN QUERER un manejador en el logger
        # raíz, que luego imprimiría todos los INFO de la app en medio de la barra de progreso. Se quita.
        for handler in list(logging.root.handlers):
            if handler not in handlers_before:
                logging.root.removeHandler(handler)
        for name, original in hidden.items():                 # el resto de la aplicación ve TensorFlow como siempre
            if original is _MISSING:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = original                  # type: ignore[assignment]


_MISSING = object()


def _model_rate() -> int:
    _quiet_basic_pitch_import()
    from basic_pitch.constants import AUDIO_SAMPLE_RATE
    return AUDIO_SAMPLE_RATE


class BasicPitchTranscriber(Transcriber):
    """
    Basic Pitch (Spotify): audio -> notas polifónicas -> MIDI.  https://github.com/spotify/basic-pitch

    - Funciona SIN TensorFlow: si está instalado `onnxruntime` usa el modelo ONNX que viene en el
      paquete (230 KB). Con TensorFlow instalado, Basic Pitch elige TensorFlow (mucho más pesado).
    - No usa `predict()`: reproduce su bucle por ventanas con el audio ya en memoria, para poder
      informar del progreso y cancelar, y para no depender de `librosa.load`.
    - Lo que sale es una APROXIMACIÓN: puede fallar con instrumentos solapados o sucios.
    """

    cold_start_hint = ("NO se instala nada (el modelo ya viene con el paquete). La primera vez puede tardar uno o dos minutos "
                       "mientras Python prepara las librerías de audio; las siguientes veces, unos segundos.")
    id = "basic_pitch"
    display_name = "Basic Pitch (IA)"
    description = "Transcripción polifónica a MIDI de Spotify. Rápida incluso en CPU."

    def __init__(
            self,
            onset_threshold: float = 0.5,
            frame_threshold: float = 0.3,
            min_note_ms: float = 127.7,
            melodia_trick: bool = True,
            use_stem_presets: bool = True,
            midi_tempo: float = 120.0,
    ) -> None:
        self._onset = onset_threshold
        self._frame = frame_threshold
        self._min_note_ms = min_note_ms
        self._melodia = melodia_trick
        self._presets = use_stem_presets
        self._tempo = midi_tempo
        self._model = None
        self._backend: Optional[str] = None

    # ------------------------------------------------------------ contrato

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        if importlib.util.find_spec("basic_pitch") is None:
            return False, (
                "Falta instalar Basic Pitch. Recomendado (sin TensorFlow): "
                "pip install onnxruntime librosa mir_eval pretty_midi \"resampy<0.4.3\" scikit-learn scipy "
                "\"setuptools<81\" && pip install --no-deps basic-pitch==0.4.0   "
                "(ver requirements-fases-futuras.txt)."
            )
        backends = ("onnxruntime", "tensorflow", "tflite_runtime", "coremltools")
        if not any(importlib.util.find_spec(name) for name in backends):
            return False, "Basic Pitch necesita un motor de inferencia: instala onnxruntime (recomendado, ~15 MB)."
        return True, ""

    def describe(self) -> dict:
        return {
            "transcriber": self.id,
            "onset_threshold": self._onset,
            "frame_threshold": self._frame,
            "min_note_ms": self._min_note_ms,
            "melodia_trick": self._melodia,
            "stem_presets": self._presets,
            "backend": self._backend,
        }

    def prepare(self) -> None:
        self._ensure_model()

    def unload(self) -> None:
        self._model = None

    # --------------------------------------------------------------- carga

    def _ensure_model(self) -> None:
        if self._model is not None:
            return
        ok, reason = self.availability()
        if not ok:
            raise TranscriberUnavailable(reason)
        _quiet_basic_pitch_import()
        try:
            from basic_pitch import ICASSP_2022_MODEL_PATH
            from basic_pitch.inference import Model
        except Exception as exc:         # ImportError, falta pkg_resources (setuptools), NumPy incompatible...
            hint = (" Instala 'setuptools<81' (resampy necesita pkg_resources)."
                    if "pkg_resources" in str(exc) else "")
            raise TranscriberUnavailable(
                f"Basic Pitch está instalado pero no se puede cargar: {exc}.{hint}") from exc

        self._model = Model(ICASSP_2022_MODEL_PATH)
        self._backend = self._model.model_type.name
        log.info("Basic Pitch cargado (backend %s)", self._backend)

    # ------------------------------------------------------------ transcribir

    @staticmethod
    def _to_model_rate(mono: np.ndarray, sample_rate: int) -> np.ndarray:
        target = _model_rate()
        if sample_rate == target:
            return mono.astype(np.float32, copy=False)
        from scipy.signal import resample_poly              # polifásico: calidad alta y sin numba
        g = gcd(sample_rate, target)
        return resample_poly(mono, target // g, sample_rate // g).astype(np.float32)

    def _run_windows(self, audio: np.ndarray, progress, is_cancelled) -> dict[str, np.ndarray]:
        """El bucle de basic_pitch.inference.run_inference, ventana a ventana."""
        from basic_pitch.constants import AUDIO_N_SAMPLES, FFT_HOP
        from basic_pitch.inference import unwrap_output, window_audio_file

        n_overlap_frames = 30
        overlap = n_overlap_frames * FFT_HOP
        hop = AUDIO_N_SAMPLES - overlap
        padded = np.concatenate([np.zeros(overlap // 2, dtype=np.float32), audio])
        total = max(1, -(-len(padded) // hop))               # división hacia arriba

        outputs: dict[str, list[np.ndarray]] = {}
        for index, (window, _times) in enumerate(window_audio_file(padded, hop)):
            if is_cancelled is not None and is_cancelled():
                raise TranscriptionCancelled()
            if progress:
                progress(0.02 + 0.88 * index / total, "Analizando")
            for name, value in self._model.predict(np.expand_dims(window, 0)).items():
                outputs.setdefault(name, []).append(value)

        return {name: unwrap_output(np.concatenate(chunks), len(audio), n_overlap_frames)
                for name, chunks in outputs.items()}

    def transcribe(
            self,
            audio: np.ndarray,
            sample_rate: int,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
            stem: Optional[str] = None,
    ) -> Transcription:
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim not in (1, 2) or len(audio) == 0:
            raise ValueError(f"Se esperaba audio (frames,) o (frames, canales) no vacío, llegó {audio.shape}")

        if progress:
            progress(0.0, "Cargando modelo")
        if is_cancelled and is_cancelled():
            raise TranscriptionCancelled()
        self._ensure_model()

        from basic_pitch.constants import AUDIO_SAMPLE_RATE, FFT_HOP
        from basic_pitch.note_creation import model_output_to_notes

        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        duration = len(mono) / sample_rate
        model_audio = self._to_model_rate(mono, sample_rate)

        if len(model_audio) < 2 * FFT_HOP:                   # demasiado corto para analizar
            return Transcription([], notes_to_midi_empty(self._tempo), duration, self._info(stem, 0))

        output = self._run_windows(model_audio, progress, is_cancelled)
        if is_cancelled and is_cancelled():
            raise TranscriptionCancelled()
        if progress:
            progress(0.92, "Creando notas")

        preset = STEM_PRESETS.get(stem, {}) if self._presets else {}
        with np.errstate(invalid="ignore", divide="ignore"):    # con silencio, Basic Pitch divide 0/0 (inofensivo)
            midi, events = model_output_to_notes(
                output,
                onset_thresh=self._onset,
                frame_thresh=self._frame,
                min_note_len=int(np.round(self._min_note_ms / 1000 * (AUDIO_SAMPLE_RATE / FFT_HOP))),
                min_freq=preset.get("minimum_frequency"),
                max_freq=preset.get("maximum_frequency"),
                multiple_pitch_bends=False,
                melodia_trick=self._melodia,
                midi_tempo=self._tempo,
            )

        notes = [
            NoteEvent(float(start), float(end), int(pitch), max(1, min(127, int(round(127 * amplitude)))))
            for start, end, pitch, amplitude, _bends in sorted(events, key=lambda e: (e[0], e[2]))
        ]
        buffer = io.BytesIO()
        midi.write(buffer)

        if progress:
            progress(1.0, "Listo")
        return Transcription(notes, buffer.getvalue(), duration, self._info(stem, len(notes), preset))

    def _info(self, stem: Optional[str], count: int, preset: Optional[dict] = None) -> dict:
        info = {"note_count": count, "backend": self._backend, "stem": stem}
        info.update(preset or {})
        return info


def notes_to_midi_empty(tempo: float) -> bytes:
    from app.core.audio.midi_io import notes_to_midi_bytes
    return notes_to_midi_bytes([], tempo_bpm=tempo)
