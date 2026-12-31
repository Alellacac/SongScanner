from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Iterable

from app.core.models.note import NoteEvent

TICKS_PER_BEAT = 480


def _vlq(value: int) -> bytes:
    """Cantidad de longitud variable de MIDI (7 bits por byte)."""
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def notes_to_midi_bytes(notes: Iterable[NoteEvent], tempo_bpm: float = 120.0, program: int = 0, drums: bool = False) -> bytes:
    """
    Serializa notas a un archivo MIDI estándar (formato 0, una pista). Sin dependencias, así que
    sirve para el transcriptor demo y para exportar aunque pretty_midi no esté instalado.
    El tempo solo fija la escala de ticks: los tiempos en segundos se conservan.
    Con `drums=True` las notas van por el canal 10 (índice 9), el de percusión de General MIDI: cada número
    de nota es una pieza (36 bombo, 38 caja, 42 charles...) y no se escribe cambio de instrumento.
    """
    ticks_per_second = TICKS_PER_BEAT * tempo_bpm / 60.0
    events: list[tuple[int, int, int, int]] = []             # (tick, orden, nota, velocidad)
    for note in notes:
        on = round(note.start * ticks_per_second)
        off = max(on + 1, round(note.end * ticks_per_second))
        pitch = max(0, min(127, int(note.pitch)))
        events.append((on, 1, pitch, max(1, min(127, int(note.velocity)))))
        events.append((off, 0, pitch, 0))                    # el note-off va ANTES del note-on del mismo tick
    events.sort()

    track = bytearray()
    track += b"\x00\xff\x51\x03" + int(60_000_000 / tempo_bpm).to_bytes(3, "big")   # tempo
    channel = 9 if drums else 0
    if not drums:
        track += b"\x00" + bytes([0xC0, program & 0x7F])                             # instrumento

    last = 0
    for tick, order, pitch, velocity in events:
        track += _vlq(tick - last)
        track += bytes([0x90 | channel, pitch, velocity]) if order == 1 else bytes([0x80 | channel, pitch, 0])
        last = tick
    track += b"\x00\xff\x2f\x00"                                                      # fin de pista

    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS_PER_BEAT)
    return header + b"MTrk" + struct.pack(">I", len(track)) + bytes(track)


def read_midi_notes(source: str | Path | bytes, include_drums: bool = False) -> list[NoteEvent]:
    """
    Lee las notas de un MIDI (todas las pistas salvo batería, que solo se incluye con include_drums), ordenadas. Usa pretty_midi, que se
    instala con Basic Pitch; si no está instalado lanza ImportError con instrucciones.
    """
    try:
        import pretty_midi
    except ImportError as exc:
        raise ImportError("Leer MIDI requiere pretty_midi: pip install pretty_midi") from exc

    stream = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else str(source)
    midi = pretty_midi.PrettyMIDI(stream)
    notes = [
        NoteEvent(float(n.start), float(n.end), int(n.pitch), int(n.velocity))
        for instrument in midi.instruments if include_drums or not instrument.is_drum
        for n in instrument.notes
    ]
    return sorted(notes, key=lambda n: (n.start, n.pitch))
