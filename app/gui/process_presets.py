from __future__ import annotations

# Configuraciones recomendadas de Procesar (paso 2): Velocidad · Balanceado · Calidad.
#
# Cada una dice qué separador poner, qué modelo (en los que tienen varios, como SCNet) y qué pistas dejar
# marcadas. Lo que no se marca va a «Otros instrumentos». Si un separador no está en esta versión (ver
# app/config/distribution.py), su botón no aparece.

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Preset:
    id: str
    separator: str                       # id del separador (registry.py)
    model: Optional[str]                 # modelo del separador (None si no tiene varios)
    stems: tuple[str, ...]               # pistas que quedan marcadas


PRESETS: tuple[Preset, ...] = (
    Preset("speed", "spleeter4", None, ("vocals", "drums", "bass")),
    # SCNet: "scnet" (normal, 42 MB, rápido) o "scnet_large" (169 MB, algo mejor y unas 4 veces más lento)
    Preset("balanced", "scnet", "scnet_large", ("vocals", "drums", "bass")),
    Preset("quality", "mega53", None, ("vocals", "drums", "bass", "guitar", "piano")),
)


def preset(preset_id: str) -> Preset:
    return next(p for p in PRESETS if p.id == preset_id)
