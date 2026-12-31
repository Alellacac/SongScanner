from __future__ import annotations

# Separación EN SERIE: cada algoritmo trabaja sobre el «other» del anterior y sus stems se acumulan.
#
#     mezcla ──▶ SCNet ──▶ drums, bass, vocals ┐
#                  └─ other ──▶ Mega 53 ──▶ vocals, drums, bass (se SUMAN a los de SCNet: refinan)
#                                   │       guitar, piano       (stems NUEVOS: se añaden)
#                                   └─ other ──▶ (siguiente algoritmo, si lo hay) ...
#
# El resultado final tiene los stems de todos los pasos (los repetidos sumados) y el «other» del último paso.
# Se comporta como cualquier otro Separator: se guarda en la biblioteca, se escucha y se transcribe igual.

import hashlib
from typing import Callable, Optional, Sequence

import numpy as np
import re

from app.core.processors.separation.base import (CancelCheck, ProgressCallback, SeparationCancelled, Separator)
from app.core.storage.stem_store import separator_key

# on_step(índice, separador, salida del paso, entrada del paso): para guardar los resultados intermedios
StepCallback = Callable[[int, Separator, dict, np.ndarray], None]


class ChainedSeparator(Separator):
    id = "chain"
    display_name = "Encadenado"
    registrable = False                 # se arma con otros separadores (Análisis): no sale en las listas
    description = "Varios algoritmos en serie: cada uno trabaja sobre lo que dejó el anterior."

    def __init__(self, steps: Sequence[Separator], on_step: Optional[StepCallback] = None) -> None:
        if not steps:
            raise ValueError("Un encadenado necesita al menos un algoritmo.")
        self._steps = list(steps)
        self._on_step = on_step
        self.display_name = " → ".join(step.display_name for step in self._steps)
        self.is_placeholder = any(step.is_placeholder for step in self._steps)
        self.cold_start_hint = " ".join(h for h in dict.fromkeys(s.cold_start_hint for s in self._steps) if h)

    @property
    def steps(self) -> list[Separator]:
        return list(self._steps)

    @property
    def stems(self) -> tuple[str, ...]:
        names: list[str] = []
        for step in self._steps:
            for name in step.stems:
                if name != "other" and name not in names:
                    names.append(name)
        return (*names, "other")

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        return True, ""                     # depende de los pasos: se comprueba con check()

    def check(self) -> tuple[bool, str]:
        for step in self._steps:
            ok, reason = type(step).availability()
            if not ok:
                return False, f"{step.display_name}: {reason}"
        return True, ""


    def describe(self) -> dict:
        # Cada paso puede producir claves con caracteres que no son válidos
        # para los nombres de carpeta de StemStore.
        keys = [separator_key(step.describe()) for step in self._steps]
        joined = "_".join(keys)

        # Conservamos las claves antiguas cuando son válidas.
        # Si no lo son, generamos una clave corta, segura y determinista.
        if len(joined) <= 60 and re.fullmatch(r"[A-Za-z0-9_-]+", joined):
            model = joined
        else:
            digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
            model = f"n{len(keys)}-{digest}"

        return {
            "separator": self.id,
            "model": model,
            "steps": [step.describe() for step in self._steps],
        }


    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        pass                                # cada paso carga su modelo cuando le toca (así no hay varios en memoria a la vez)

    def unload(self) -> None:
        for step in self._steps:
            step.unload()

    def separate(self, audio: np.ndarray, sample_rate: int, progress: Optional[ProgressCallback] = None,
                 is_cancelled: Optional[CancelCheck] = None) -> dict[str, np.ndarray]:
        total = len(self._steps)
        accumulated: dict[str, np.ndarray] = {}
        current = audio
        for index, step in enumerate(self._steps):
            if is_cancelled and is_cancelled():
                raise SeparationCancelled()
            low, high = index / total, (index + 1) / total
            label = f"Paso {index + 1}/{total} · {step.display_name}"

            def report(fraction: float, message: str, lo=low, hi=high, lb=label) -> None:
                if progress:
                    progress(lo + (hi - lo) * max(0.0, min(1.0, fraction)), f"{lb}: {message}")

            report(0.0, "cargando modelo")
            step.prepare()
            output = step.separate(current, sample_rate, report, is_cancelled)
            if self._on_step is not None:
                self._on_step(index, step, output, current)
            for name, data in output.items():
                if name == "other":
                    continue
                accumulated[name] = _fit(data, len(audio)) if name not in accumulated \
                    else accumulated[name] + _fit(data, len(audio))
            current = _fit(output.get("other", np.zeros_like(current)), len(audio))
        accumulated["other"] = np.array(current, dtype=np.float32)
        if progress:
            progress(1.0, "Listo")
        return {name: np.asarray(data, dtype=np.float32) for name, data in accumulated.items()}


def _fit(data: np.ndarray, frames: int) -> np.ndarray:
    """Misma longitud que la entrada (los modelos pueden diferir en una muestra)."""
    if len(data) == frames:
        return np.array(data, dtype=np.float32)
    out = np.zeros((frames, data.shape[1]), dtype=np.float32)
    n = min(frames, len(data))
    out[:n] = data[:n]
    return out
