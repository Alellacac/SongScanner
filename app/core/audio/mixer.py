from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.core.audio.decoder import CHANNELS, SAMPLE_RATE

# Velocidad máxima de cambio de la ganancia: de 0 a 1 en 10 ms, da igual cuánto dure cada bloque.
GAIN_RAMP_FRAMES = 441
# Tras un seek, los primeros frames entran con un fade-in (3 ms) para no oír un chasquido.
SEEK_FADE_FRAMES = 128

_INT16_SCALE = np.float32(1.0 / 32768.0)


@dataclass
class Track:
    """
    Una pista (la mezcla original o un stem).

    `data` es (frames, 2) y puede ser:
      - int16  → ocupa la mitad de RAM; si es un np.memmap (WAV en disco) casi nada
      - float32 → en [-1, 1]
    """

    id: str
    name: str
    data: np.ndarray
    volume: float = 1.0                   # 0.0 - 1.0
    muted: bool = False
    solo: bool = False
    _applied_gain: float | None = field(default=None, repr=False)

    @property
    def frames(self) -> int:
        return len(self.data)

    @property
    def duration(self) -> float:
        return self.frames / SAMPLE_RATE


def _normalize(data: np.ndarray) -> np.ndarray:
    """
    Deja el audio como (frames, 2): int16 estéreo se conserva TAL CUAL (sin copiar, puede ser un
    memmap); cualquier otra cosa (mono, float, otros enteros) pasa a float32.
    """
    if getattr(data, "is_live_source", False):
        return data                                  # fuente que genera el audio al vuelo (síntesis en vivo): se lee por trozos

    if isinstance(data, np.ndarray) and data.dtype == np.int16 and data.ndim == 2 and data.shape[1] == CHANNELS:
        return data

    if isinstance(data, np.ndarray) and data.dtype == np.int16:
        data = data.astype(np.float32) * _INT16_SCALE
    data = np.asarray(data, dtype=np.float32)

    if data.ndim == 1:
        data = data[:, None]

    if data.ndim != 2 or data.shape[1] not in (1, CHANNELS):
        raise ValueError(f"Forma de audio no soportada: {data.shape}")

    if data.shape[1] == 1:
        data = np.repeat(data, CHANNELS, axis=1)

    return np.ascontiguousarray(data)


def _gain_curve(applied: float, target: float, n: int) -> tuple[np.ndarray | None, float]:
    """
    Curva de ganancia de n frames que va de `applied` a `target` con velocidad constante
    (GAIN_RAMP_FRAMES frames para recorrer de 0 a 1). Devuelve (None, target) si no hay cambio,
    y la ganancia con la que termina el bloque para continuar en el siguiente.
    """
    delta = target - applied
    if delta == 0.0:
        return None, target

    needed = int(np.ceil(abs(delta) * GAIN_RAMP_FRAMES))
    k = min(n, needed)
    ramp = applied + np.sign(delta) * np.arange(1, k + 1, dtype=np.float32) / GAIN_RAMP_FRAMES
    ramp = np.minimum(ramp, target) if delta > 0 else np.maximum(ramp, target)

    curve = np.empty(n, dtype=np.float32)
    curve[:k] = ramp
    curve[k:] = target
    return curve, float(curve[-1])


class Mixer:
    """
    Mezcla N pistas con UN SOLO cursor de reproducción compartido.

    Como todas las pistas leen del mismo frame en cada llamada a render(),
    la sincronización entre ellas es perfecta por construcción: no hay
    N reproductores que puedan desviarse entre sí.

    No depende de Qt ni de ningún dispositivo de audio, así que se puede
    testear sin tarjeta de sonido.

    Nota: la suma de pistas se recorta a [-1, 1] (clipping duro). Si reproduces a la vez la
    mezcla original y sus stems, el nivel se duplica y se distorsiona: silencia una de las dos.
    """

    def __init__(self) -> None:
        self._tracks: dict[str, Track] = {}
        self._position = 0
        self._master_volume = 1.0
        self._master_applied: float | None = None
        self._fade_pos = SEEK_FADE_FRAMES            # frames del fade-in ya aplicados (== SEEK_FADE_FRAMES: sin fade)
        self._reset_stats()

    # ---------------------------------------------------------- pistas

    def add_track(self, track_id: str, name: str, data: np.ndarray) -> Track:
        if track_id in self._tracks:
            raise ValueError(f"Ya existe una pista con id '{track_id}'")

        track = Track(id=track_id, name=name, data=_normalize(data))
        self._tracks[track_id] = track
        return track

    @staticmethod
    def _release(track: Track) -> None:
        close = getattr(track.data, "close", None)
        if getattr(track.data, "is_live_source", False) and callable(close):
            close()                                  # libera el sintetizador de una pista en vivo

    def remove_track(self, track_id: str) -> None:
        self._release(self._tracks.pop(track_id))
        self._position = min(self._position, self.length)

    def clear(self) -> None:
        for track in self._tracks.values():
            self._release(track)
        self._tracks.clear()
        self._position = 0

    def get_track(self, track_id: str) -> Track:
        try:
            return self._tracks[track_id]
        except KeyError:
            raise KeyError(f"No existe la pista '{track_id}'") from None

    @property
    def tracks(self) -> list[Track]:
        return list(self._tracks.values())

    # ------------------------------------------------ volumen / mute / solo

    def set_volume(self, track_id: str, volume: float) -> None:
        self.get_track(track_id).volume = max(0.0, float(volume))

    def set_muted(self, track_id: str, muted: bool) -> None:
        self.get_track(track_id).muted = bool(muted)

    def set_solo(self, track_id: str, solo: bool) -> None:
        track = self.get_track(track_id)
        solo = bool(solo)

        if solo:
            for other_track in self._tracks.values():
                other_track.solo = (other_track.id == track_id)
        else:
            track.solo = False

    @property
    def master_volume(self) -> float:
        return self._master_volume

    @master_volume.setter
    def master_volume(self, value: float) -> None:
        self._master_volume = max(0.0, float(value))

    # --------------------------------------------------------- posición

    @property
    def length(self) -> int:
        """Duración en frames de la pista más larga."""
        return max((t.frames for t in self._tracks.values()), default=0)

    @property
    def position(self) -> int:
        return self._position

    @property
    def at_end(self) -> bool:
        return self._position >= self.length

    def seek(self, frame: int, fade: bool = True) -> None:
        """`fade=False` solo para correcciones internas del cursor (no es un salto audible)."""
        self._position = max(0, min(int(frame), self.length))
        if fade:
            self._fade_pos = 0

    # ----------------------------------------------------------- render

    def _target_gain(self, track: Track, any_solo: bool) -> float:
        if track.muted:
            return 0.0
        if any_solo and not track.solo:
            return 0.0
        return track.volume

    def _reset_stats(self) -> None:
        self._stat_peak = 0.0
        self._stat_clipped = 0
        self._stat_frames = 0

    def take_level_stats(self) -> dict:
        """Nivel de lo renderizado desde la última llamada: pico (antes de recortar) y % de frames recortados."""
        frames = self._stat_frames
        stats = {
            "peak": self._stat_peak,
            "clipped_percent": 100.0 * self._stat_clipped / frames if frames else 0.0,
            "seconds": frames / SAMPLE_RATE,
        }
        self._reset_stats()
        return stats

    def render(self, n_frames: int) -> np.ndarray:
        """
        Devuelve hasta n_frames de audio float32 (n, 2) ya mezclado y
        avanza el cursor. Devuelve menos frames si se llega al final.

        Los cambios de ganancia (volumen/mute/solo) se aplican con una rampa de
        velocidad fija para evitar "clicks".
        """
        n = max(0, min(int(n_frames), self.length - self._position))
        out = np.zeros((n, CHANNELS), dtype=np.float32)

        if n == 0:
            return out

        start, end = self._position, self._position + n
        any_solo = any(t.solo for t in self._tracks.values())

        for track in self._tracks.values():
            target = self._target_gain(track, any_solo)
            applied = target if track._applied_gain is None else track._applied_gain

            if applied == 0.0 and target == 0.0:
                track._applied_gain = 0.0
                continue                                  # no se lee ni un byte de esta pista (memmap)

            segment = track.data[start:end]
            m = len(segment)
            if m == 0:
                track._applied_gain = target
                continue

            if segment.dtype == np.int16:
                segment = segment.astype(np.float32) * _INT16_SCALE

            curve, track._applied_gain = _gain_curve(applied, target, n)
            if curve is None:
                out[:m] += segment * np.float32(target)
            else:
                out[:m] += segment * curve[:m, None]

        # fade-in tras un seek
        if self._fade_pos < SEEK_FADE_FRAMES:
            k = min(n, SEEK_FADE_FRAMES - self._fade_pos)
            out[:k] *= (np.arange(self._fade_pos, self._fade_pos + k, dtype=np.float32) / SEEK_FADE_FRAMES)[:, None]
            self._fade_pos += k

        # volumen general, con la misma rampa
        applied_master = self._master_volume if self._master_applied is None else self._master_applied
        curve, self._master_applied = _gain_curve(applied_master, self._master_volume, n)
        if curve is None:
            if self._master_volume != 1.0:
                out *= np.float32(self._master_volume)
        else:
            out *= curve[:, None]

        peak = float(np.abs(out).max())                   # ANTES de recortar: dice cuánto se pasa la mezcla
        self._stat_peak = max(self._stat_peak, peak)
        if peak > 1.0:
            self._stat_clipped += int((np.abs(out) > 1.0).any(axis=1).sum())
        self._stat_frames += n
        np.clip(out, -1.0, 1.0, out=out)

        self._position = end
        return out


def to_int16(block: np.ndarray) -> np.ndarray:
    """float32 [-1, 1] -> int16, el formato que entregamos a la tarjeta de sonido."""
    return np.rint(block * 32767.0).astype(np.int16)
