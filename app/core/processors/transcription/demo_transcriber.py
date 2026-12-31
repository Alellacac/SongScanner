from __future__ import annotations

from typing import Optional

import numpy as np

from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.note import NoteEvent
from app.core.processors.transcription.base import (
    CancelCheck,
    ProgressCallback,
    Transcriber,
    Transcription,
    TranscriptionCancelled,
)

# Rango de búsqueda (Hz) por instrumento
DEMO_RANGES: dict[str, tuple[float, float]] = {
    "bass": (35.0, 400.0),
    "vocals": (80.0, 1200.0),
}


class SimplePitchTranscriber(Transcriber):
    """
    PLACEHOLDER: detecta UN solo tono a la vez (el pico del espectro). NO es Basic Pitch: no es
    polifónico y falla con ruido o armónicos fuertes. Existe para desarrollar y probar toda la tubería
    (almacenamiento, exportación MIDI, interfaz) sin instalar Basic Pitch.
    """

    id = "demo"
    display_name = "Demo (un solo tono a la vez, NO es Basic Pitch)"
    description = "Solo para pruebas y desarrollo de la interfaz. No usa IA."
    is_placeholder = True

    FRAME = 4096
    HOP = 1024
    CHUNK = 256                       # frames por lote
    MIN_NOTE_SECONDS = 0.08
    ENERGY_GATE = 0.01                # RMS mínimo para considerar que suena algo
    PEAKINESS = 8.0                   # el pico debe superar N veces la mediana del espectro
    # Un tono se detecta cuando ocupa ~18 % de la ventana (medido con tonos sintéticos; con instrumentos
    # reales variará). De ahí se corrigen los tiempos: inicio = comienzo de la 1ª ventana + 82 % de ventana,
    # fin = comienzo de la última ventana + 18 %.
    DETECT_FRACTION = 0.18

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        return True, ""

    def describe(self) -> dict:
        return {"transcriber": self.id, "placeholder": True}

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
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        duration = len(mono) / sample_rate

        fmin, fmax = DEMO_RANGES.get(stem, (60.0, 2000.0))
        freqs = np.fft.rfftfreq(self.FRAME, 1.0 / sample_rate)
        lo, hi = int(np.searchsorted(freqs, fmin)), int(np.searchsorted(freqs, fmax))
        window = np.hanning(self.FRAME).astype(np.float32)

        padded = np.pad(mono, (0, max(0, self.FRAME - len(mono))))
        n_frames = 1 + (len(padded) - self.FRAME) // self.HOP
        pitches = np.full(n_frames, -1, dtype=int)
        loudness = np.zeros(n_frames, dtype=np.float32)

        for first in range(0, n_frames, self.CHUNK):
            if is_cancelled is not None and is_cancelled():
                raise TranscriptionCancelled()
            if progress:
                progress(0.95 * first / n_frames, "Analizando")
            idx = np.arange(first, min(n_frames, first + self.CHUNK))
            frames = np.stack([padded[i * self.HOP: i * self.HOP + self.FRAME] for i in idx])
            rms = np.sqrt(np.mean(frames ** 2, axis=1))
            spectrum = np.abs(np.fft.rfft(frames * window, axis=1))[:, lo:hi]

            peak = spectrum.argmax(axis=1)
            rows = np.arange(len(idx))
            peak_value = spectrum[rows, peak]
            median = np.median(spectrum, axis=1) + 1e-9

            # interpolación parabólica: afina el pico entre dos bins
            left = spectrum[rows, np.maximum(peak - 1, 0)]
            right = spectrum[rows, np.minimum(peak + 1, spectrum.shape[1] - 1)]
            denominator = left - 2 * peak_value + right
            usable = np.abs(denominator) > 1e-12
            shift = np.where(usable, 0.5 * (left - right) / np.where(usable, denominator, 1.0), 0.0)
            freq = (lo + peak + np.clip(shift, -1, 1)) * (freqs[1] - freqs[0])

            voiced = (rms > self.ENERGY_GATE) & (peak_value > self.PEAKINESS * median) & (freq > 0)
            midi = np.round(69 + 12 * np.log2(np.maximum(freq, 1e-3) / 440.0)).astype(int)
            pitches[idx] = np.where(voiced, np.clip(midi, 0, 127), -1)
            loudness[idx] = rms

        notes = self._group(pitches, loudness, sample_rate)
        if progress:
            progress(1.0, "Listo")
        return Transcription(notes, notes_to_midi_bytes(notes), duration, {"note_count": len(notes), "stem": stem})

    def _group(self, pitches: np.ndarray, loudness: np.ndarray, sample_rate: int) -> list[NoteEvent]:
        """Frames consecutivos con el mismo tono -> una nota."""
        seconds_per_hop = self.HOP / sample_rate
        min_frames = max(1, int(round(self.MIN_NOTE_SECONDS / seconds_per_hop)))
        notes: list[NoteEvent] = []

        i, n = 0, len(pitches)
        while i < n:
            if pitches[i] < 0:
                i += 1
                continue
            j = i
            while j + 1 < n and pitches[j + 1] == pitches[i]:
                j += 1
            if j - i + 1 >= min_frames:
                frame_seconds = self.FRAME / sample_rate
                # si ya suena en la 1ª ventana, la nota empezaba antes de poder verla: se sitúa en 0
                start = 0.0 if i == 0 else i * seconds_per_hop + (1.0 - self.DETECT_FRACTION) * frame_seconds
                end = j * seconds_per_hop + self.DETECT_FRACTION * frame_seconds
                velocity = int(np.clip(30 + 400 * float(loudness[i:j + 1].mean()), 1, 127))
                notes.append(NoteEvent(start, max(end, start + self.MIN_NOTE_SECONDS), int(pitches[i]), velocity))
            i = j + 1
        return notes
