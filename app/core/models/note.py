from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NoteEvent:
    # Una nota transcrita. Tiempos en segundos, tono como nota MIDI (60 = do central).

    start: float
    end: float
    pitch: int            # 0-127
    velocity: int         # 1-127

    @property
    def duration(self) -> float:
        return self.end - self.start

    def to_list(self) -> list:
        return [round(self.start, 4), round(self.end, 4), self.pitch, self.velocity]

    @classmethod
    def from_list(cls, values: list) -> "NoteEvent":
        start, end, pitch, velocity = values
        return cls(float(start), float(end), int(pitch), int(velocity))
