from __future__ import annotations

# «Quédate solo con estas pistas»: envuelve un separador y junta en «other» todo lo que no se ha pedido.
#
#     SCNet (voz, batería, bajo, otros)  +  quedarse con {batería}   →   batería, otros (= voz + bajo + otros)
#
# Sirve para elegir qué instrumentos se sacan de cada modelo y, sobre todo, para ENCADENAR: el siguiente
# separador trabaja sobre ese «other» (ver chained_separator.py). Con Mega 53 no hace falta envolver: el propio
# modelo recibe la lista de instrumentos y calcula solo esos (instruments=...).
#
# Se comporta como cualquier otro Separator: describe() incluye las pistas elegidas, así que cada selección
# se guarda en su propia carpeta de la biblioteca y nunca se confunde con la separación completa.

import hashlib
from typing import Iterable, Optional

import numpy as np

from app.core.processors.separation.base import CancelCheck, ProgressCallback, Separator

OTHER = "other"


class SelectedStemsSeparator(Separator):
    id = "select"
    display_name = "Selección de pistas"
    description = "Solo las pistas elegidas de un separador; el resto va a «otros»."

    def __init__(self, inner: Separator, keep: Iterable[str]) -> None:
        wanted = [s for s in dict.fromkeys(keep) if s != OTHER]
        unknown = [s for s in wanted if s not in inner.stems]
        if unknown:
            raise ValueError(f"{inner.display_name} no separa: {', '.join(unknown)}")
        if not wanted:
            raise ValueError("Elige al menos una pista (además de «otros»).")
        self._inner = inner
        self._keep = tuple(s for s in inner.stems if s in wanted)          # en el orden del separador
        self.display_name = f"{inner.display_name} ({', '.join(self._keep)})"
        self.is_placeholder = inner.is_placeholder
        self.cold_start_hint = inner.cold_start_hint

    @property
    def inner(self) -> Separator:
        return self._inner

    @property
    def keep(self) -> tuple[str, ...]:
        return self._keep

    @property
    def stems(self) -> tuple[str, ...]:
        return (*self._keep, OTHER)

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        return True, ""                                     # depende del separador envuelto

    def check(self) -> tuple[bool, str]:
        return type(self._inner).availability()

    def describe(self) -> dict:
        info = dict(self._inner.describe())
        chosen = "+".join(self._keep)
        if len(chosen) > 40:                                # nombre de carpeta corto y estable
            chosen = "h" + hashlib.sha1(chosen.encode()).hexdigest()[:10]
        model = info.get("model")
        info["model"] = f"{model}-k{chosen}" if model else f"k{chosen}"
        info["keep"] = list(self._keep)
        return info

    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        self._inner.prepare(progress)

    def unload(self) -> None:
        self._inner.unload()

    def separate(self, audio: np.ndarray, sample_rate: int, progress: Optional[ProgressCallback] = None,
                 is_cancelled: Optional[CancelCheck] = None) -> dict[str, np.ndarray]:
        output = self._inner.separate(audio, sample_rate, progress, is_cancelled)
        return merge_into_other(output, self._keep, len(audio))


def merge_into_other(output: dict[str, np.ndarray], keep: Iterable[str], frames: int) -> dict[str, np.ndarray]:
    """Deja las pistas de `keep` y suma todas las demás (incluido el «other» original) en «other»."""
    keep = set(keep) - {OTHER}
    result: dict[str, np.ndarray] = {}
    other: Optional[np.ndarray] = None
    for name, data in output.items():
        data = _fit(np.asarray(data, dtype=np.float32), frames)
        if name in keep:
            result[name] = data
        else:
            other = data.copy() if other is None else other + data
    if other is None:
        channels = next(iter(output.values())).shape[1] if output else 2
        other = np.zeros((frames, channels), dtype=np.float32)
    result[OTHER] = other.astype(np.float32)
    return result


def select_stems(separator: Separator, keep: Optional[Iterable[str]]) -> Separator:
    """El separador tal cual si se piden todas sus pistas (o ninguna lista); si no, envuelto."""
    if keep is None:
        return separator
    wanted = {s for s in keep if s != OTHER}
    if wanted >= (set(separator.stems) - {OTHER}):
        return separator
    return SelectedStemsSeparator(separator, wanted)


def _fit(data: np.ndarray, frames: int) -> np.ndarray:
    if len(data) == frames:
        return data
    out = np.zeros((frames, data.shape[1]), dtype=np.float32)
    n = min(frames, len(data))
    out[:n] = data[:n]
    return out
