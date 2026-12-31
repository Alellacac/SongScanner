from __future__ import annotations

import inspect
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

from app.core.audio.decoder import SAMPLE_RATE, decode_audio
from app.core.processors.separation.base import (
    CancelCheck,
    ProgressCallback,
    SeparationCancelled,
    Separator,
)
from app.core.storage.stem_store import StemStore, compute_song_id, separator_key
from app.core.utils.system_info import describe_system, peak_memory_mb


log = logging.getLogger(__name__)


@dataclass
class SeparationReport:
    song_id: str
    title: str
    separator_key: str
    stems: dict[str, Path]
    from_cache: bool
    audio_seconds: float
    elapsed_seconds: float          # solo el separador (sin decodificar ni guardar)
    total_seconds: float            # todo el proceso
    realtime_factor: float          # elapsed / audio: < 1 = más rápido que el tiempo real
    peak_memory_mb: Optional[float]
    info: dict = field(default_factory=dict)


class SeparationService:
    """
    Orquesta una separación completa: decodificar -> separar -> validar -> guardar.
    No depende de Qt: se usa igual desde la CLI, la GUI y los scripts de evaluación.
    """

    DECODE_END = 0.05
    SEPARATE_END = 0.93

    def __init__(self, store: Optional[StemStore] = None, ffmpeg_path: str | Path | None = None) -> None:
        self.store = store or StemStore()
        self._ffmpeg_path = ffmpeg_path

    def separate_song(
            self,
            song_path: str | Path,
            separator: Separator,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
            force: bool = False,
            title: Optional[str] = None,
    ) -> SeparationReport:
        song_path = Path(song_path).expanduser().resolve()
        if not song_path.is_file():
            raise FileNotFoundError(f"No existe el archivo: {song_path}")

        def report_progress(fraction: float, message: str) -> None:
            if progress:
                progress(max(0.0, min(1.0, fraction)), message)

        def check_cancel() -> None:
            if is_cancelled is not None and is_cancelled():
                raise SeparationCancelled()

        started = time.perf_counter()
        title = title or song_path.stem
        song_id = compute_song_id(song_path)
        key = separator_key(separator.describe())

        # --- ¿ya está hecha? -------------------------------------------------
        if not force:
            cached = self.store.load(song_id, key)
            if cached:
                report_progress(1.0, "Ya estaba separada (caché)")
                info = cached.info
                return SeparationReport(
                    song_id=song_id, title=title, separator_key=key, stems=cached.stems,
                    from_cache=True,
                    audio_seconds=info.get("audio_seconds", 0.0),
                    elapsed_seconds=info.get("elapsed_seconds", 0.0),
                    total_seconds=time.perf_counter() - started,
                    realtime_factor=info.get("realtime_factor", 0.0),
                    peak_memory_mb=info.get("peak_memory_mb"),
                    info=info,
                )

        log.info("Separando '%s' (id %s) con %s", song_path.name, song_id, key)

        # --- decodificar -----------------------------------------------------
        report_progress(0.0, "Decodificando")
        audio = decode_audio(song_path, self._ffmpeg_path)
        audio_seconds = len(audio) / SAMPLE_RATE
        check_cancel()
        report_progress(self.DECODE_END, "Decodificada")

        # --- separar ---------------------------------------------------------
        span = self.SEPARATE_END - self.DECODE_END

        def scaled(fraction: float, message: str) -> None:
            report_progress(self.DECODE_END + span * fraction, message)

        report_progress(self.DECODE_END, "Cargando modelo")
        t_load = time.perf_counter()
        def preparing(_fraction: float, message: str) -> None:
            report_progress(self.DECODE_END, message)         # p. ej. «Descargando 120/1369 MB»: la barra no avanza, el texto sí

        if "progress" in inspect.signature(separator.prepare).parameters:
            separator.prepare(progress=preparing)
        else:
            separator.prepare()                              # el arranque en frío no cuenta como tiempo de separación
        load_seconds = time.perf_counter() - t_load
        check_cancel()

        t0 = time.perf_counter()
        stems = separator.separate(audio, SAMPLE_RATE, scaled, is_cancelled)
        elapsed = time.perf_counter() - t0
        del audio
        check_cancel()

        self._validate(stems, expected_frames=int(audio_seconds * SAMPLE_RATE))
        peak_before, clip_gain = self._prevent_clipping(stems)

        # --- guardar ---------------------------------------------------------
        report_progress(self.SEPARATE_END, "Guardando pistas")
        info = separator.describe()
        peak = peak_memory_mb()
        info.update({
            "song_id": song_id,
            "title": title,
            "sample_rate": SAMPLE_RATE,
            "audio_seconds": round(audio_seconds, 3),
            "load_seconds": round(load_seconds, 3),
            "elapsed_seconds": round(elapsed, 3),
            "realtime_factor": round(elapsed / audio_seconds, 4) if audio_seconds else 0.0,
            "peak_memory_mb": round(peak, 1) if peak else None,
            "stem_peak": round(peak_before, 4),                     # pico de los stems tal como salieron del modelo
            "clip_gain": round(clip_gain, 4) if clip_gain < 1.0 else None,   # reducción aplicada para no recortar
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "system": describe_system(),
        })

        self.store.write_song_meta(song_id, title, song_path, audio_seconds)
        stored = self.store.save(song_id, key, stems, info)
        report_progress(1.0, "Listo")
        log.info("'%s' separada en %.1f s (RTF %.2f, memoria pico %s MB)", song_path.name, elapsed,
                 info["realtime_factor"], info["peak_memory_mb"])

        return SeparationReport(
            song_id=song_id, title=title, separator_key=key, stems=stored.stems,
            from_cache=False, audio_seconds=audio_seconds, elapsed_seconds=elapsed,
            total_seconds=time.perf_counter() - started,
            realtime_factor=info["realtime_factor"], peak_memory_mb=info["peak_memory_mb"],
            info=stored.info,
        )

    # Pico máximo que se deja en los WAV de 16 bits (≈ -0,09 dBFS). Es la misma idea que el modo
    # "rescale" de otros separadores.
    CLIP_CEILING = 0.99

    @classmethod
    def _prevent_clipping(cls, stems: dict[str, np.ndarray]) -> tuple[float, float]:
        """
        Los stems de una canción masterizada fuerte pueden pasar de ±1.0 (su suma se parece a la mezcla,
        pero cada uno por separado o con el ruido del modelo puede sobrepasar). Un WAV de 16 bits los
        RECORTARÍA en silencio y se oiría distorsión. Si pasa, se multiplican TODOS los stems por el
        mismo factor (así se conserva su balance relativo). Devuelve (pico antes, factor aplicado).
        """
        peak = max((float(np.abs(data).max()) for data in stems.values()), default=0.0)
        if peak <= cls.CLIP_CEILING:
            return peak, 1.0
        gain = cls.CLIP_CEILING / peak
        for data in stems.values():
            data *= np.float32(gain)                         # en el sitio: sin copias
        log.warning("Los stems llegaban a %.2f (>1): se reducen %.1f dB para no recortar.", peak, -20 * np.log10(gain))
        return peak, gain

    @staticmethod
    def _validate(stems: dict[str, np.ndarray], expected_frames: int) -> None:
        if not stems:
            raise RuntimeError("El separador no devolvió ningún stem.")
        for name, data in stems.items():
            if data.ndim != 2 or data.shape[1] != 2:
                raise RuntimeError(f"El stem '{name}' tiene una forma inesperada: {data.shape}")
            if abs(len(data) - expected_frames) > 1:
                raise RuntimeError(
                    f"El stem '{name}' dura {len(data)} frames y el audio original {expected_frames}."
                )
            if not np.isfinite(data).all():
                raise RuntimeError(f"El stem '{name}' contiene valores no válidos (NaN/inf).")
