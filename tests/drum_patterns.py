from __future__ import annotations

# Patrones de batería con verdad conocida, para evaluar el transcriptor: se SINTETIZAN con FluidSynth (kit real
# del SoundFont) y luego se transcribe el audio resultante. Es una evaluación sintética (sin la mezcla ni los
# restos de otros instrumentos de una canción real), así que sirve para comprobar que el algoritmo funciona y para
# comparar versiones, pero es más fácil que la música real.

import random

from app.core.models.drums import CLOSED_HAT, CRASH, KICK, OPEN_HAT, SNARE
from app.core.models.note import NoteEvent


def rock_pattern(bpm: float = 110.0, bars: int = 4, seed: int = 0, *, hat_div: int = 2, fills: bool = True,
                 open_hats: bool = True, crash: bool = True) -> list[NoteEvent]:
    # Compás 4/4: bombo en 1 y 3 (+ algún síncopa), caja en 2 y 4, charles a corcheas (hat_div=2) o semicorcheas (4).
    rng = random.Random(seed)
    beat = 60.0 / bpm
    notes: list[NoteEvent] = []

    def hit(t: float, pitch: int, vel: int, length: float = 0.08) -> None:
        notes.append(NoteEvent(round(t, 4), round(t + length, 4), pitch, max(1, min(127, vel))))

    for bar in range(bars):
        t0 = bar * 4 * beat
        if crash and bar % 4 == 0:
            hit(t0, CRASH, 112, 0.6)
        for step in range(4 * hat_div):
            t = t0 + step * beat / hat_div
            if open_hats and step == 4 * hat_div - 1 and bar % 2 == 1:
                hit(t, OPEN_HAT, 90, 0.25)
            elif not (crash and bar % 4 == 0 and step == 0):
                hit(t, CLOSED_HAT, 70 + rng.randint(-8, 14), 0.04)
        for b in (0, 2):
            hit(t0 + b * beat, KICK, 110 + rng.randint(-8, 8))
        if rng.random() < 0.6:
            hit(t0 + 2.5 * beat, KICK, 100)
        if rng.random() < 0.4:
            hit(t0 + 3.5 * beat, KICK, 96)
        for b in (1, 3):
            hit(t0 + b * beat, SNARE, 105 + rng.randint(-8, 10))
        if fills and bar % 4 == 3:
            for k in range(4):
                hit(t0 + 3.5 * beat + k * beat / 8, SNARE, 80 + 8 * k, 0.05)
    return sorted(notes, key=lambda n: (n.start, n.pitch))
