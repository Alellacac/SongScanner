from __future__ import annotations

from typing import Optional

import numpy as np

from app.core.processors.separation.base import (
    CancelCheck,
    ProgressCallback,
    SeparationCancelled,
    Separator,
)

def _smoothstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


class FrequencyBandSeparator(Separator):
    # PLACEHOLDER: reparte el audio por bandas de frecuencia. No es separación de
    # instrumentos real, solo imita la forma de la salida para poder desarrollar y probar
    # el workflow sin descargar modelos
    #
    # bass      -> graves (< 200 Hz)
    # drums     -> agudos (> 4 kHz)
    # vocals    -> parte CENTRAL (L+R) de los medios
    # other     -> parte LATERAL (L-R) de los medios
    #
    # Las cuatro pistas suman exactamente la mezcla original

    id = "demo"
    display_name = "Demo (reparto por frecuencias, no separación real)"
    description = "Solo para pruebas y desarrollo"
    is_placeholder = True
    order = 900                         # siempre el último
    code_license = "Propio"

    BASS_HZ = 200.0
    HIGH_HZ = 4000.0
    TRANSITION_OCTAVES = 0.5

    @property
    def stems(self) -> tuple[str, ...]:
        return ("drums", "bass", "other", "vocals")

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        return True, ""

    #

    def _masks(self, n: int, sample_rate: int) -> tuple[np.ndarray, np.ndarray]:
        freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
        log_f = np.log2(np.maximum(freqs, 1e-3))
        w = self.TRANSITION_OCTAVES

        # 1 por debajo de BASS_HZ, 0 por encima (trans suave)
        low = 1.0 - _smoothstep((log_f - np.log2(self.BASS_HZ)) / w + 0.5)

        # 0 por debajo de HIGH_HZ, 1 por encima
        high = _smoothstep((log_f - np.log2(self.HIGH_HZ)) / w + 0.5)

        return low, high

    def separate(
            self,
            audio: np.ndarray,
            sample_rate: int,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
    ) -> dict[str, np.ndarray]:
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim != 2 or audio.shape[1] != 2 or len(audio) == 0:
            raise ValueError(f"Se esperaba audio (frames, 2) no vacio, llegó {audio.shape}")

        def step(fraction: float, message: str) -> None:
            if is_cancelled is not None and is_cancelled():
                raise SeparationCancelled()
            if progress is not None:
                progress(fraction, message)

        n = len(audio)
        step(0.0, "Preparando filtros")
        low_mask, high_mask = self._masks(n, sample_rate)

        low = np.empty_like(audio)
        high = np.empty_like(audio)
        mid = np.empty_like(audio)

        for ch in range(2):
            step(0.1 + 0.4 * ch, f"Analizando canal {ch + 1}/2")
            x = audio[:, ch].astype(np.float64)
            spectrum = np.fft.rfft(x)
            low[:, ch] = np.fft.irfft(spectrum * low_mask, n)
            high[:, ch] = np.fft.irfft(spectrum * high_mask, n)
            mid[:, ch] = x - low[:, ch] - high[:, ch]

        step(0.9, "Montando pistas")
        center = mid.mean(axis=1, keepdims=True)
        vocals = np.repeat(center, 2, axis=1)
        other = mid - vocals

        step(1.0, "Listo")
        return {
            "drums": high.astype(np.float32),
            "bass": low.astype(np.float32),
            "other": other.astype(np.float32),
            "vocals": vocals.astype(np.float32),
        }

    def describe(self) -> dict:
        return {
            "separator": self.id,
            "placeholder": True,
            "bass_hz": self.BASS_HZ,
            "high_hz": self.HIGH_HZ,
        }