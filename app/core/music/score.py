from __future__ import annotations

# Partitura con music21 a partir de las notas cuantizadas. music21 es pesado (~2 s al importar), así
# que se importa solo cuando de verdad se genera una partitura.

import statistics
from collections import defaultdict
from pathlib import Path

from app.core.models.drums import is_drum_stem
from app.core.models.note import NoteEvent
from app.core.models.stems import stem_display_name
from app.core.music.analysis import MusicAnalysis, QuantizedNote, quantize

MONOPHONIC_STEMS = ("vocals", "bass")          # una sola nota a la vez: se recorta el solape (legato)
_MAX_CHORD_SPREAD = 0.0                         # notas con el mismo inicio cuantizado forman un acorde


def _require_music21():
    try:
        import music21
    except ImportError as exc:
        raise ImportError("La partitura requiere music21: pip install music21==10.5.0") from exc
    return music21


def reduce_to_chords(notes: list[QuantizedNote], *, monophonic: bool) -> list[tuple[float, float, list[int], int]]:
    # Pasa de notas sueltas a (offset, duración, [alturas], velocidad) sin solapes, que es lo que sabe
    # escribir un pentagrama de una sola voz. Es una REDUCCIÓN: la duración del acorde es la de su nota más
    # corta y nunca pasa del siguiente inicio. El MIDI exportado sí conserva las duraciones originales.
    groups: dict[float, list[QuantizedNote]] = defaultdict(list)
    for q in notes:
        groups[q.offset].append(q)
    offsets = sorted(groups)
    result = []
    for i, offset in enumerate(offsets):
        group = groups[offset]
        if monophonic:
            group = [max(group, key=lambda q: q.velocity)]
        length = min(q.length for q in group)
        if i + 1 < len(offsets):
            length = min(length, offsets[i + 1] - offset)
        if length <= 0:
            continue
        result.append((offset, length, sorted({q.pitch for q in group}),
                       int(statistics.mean(q.velocity for q in group))))
    return result


def build_score(
        notes_by_stem: dict[str, list[NoteEvent]],
        analysis: MusicAnalysis,
        *,
        title: str = "SongScanner",
):
    # Devuelve un music21.stream.Score con un Part por stem. La batería va en un pentagrama de percusión.
    m21 = _require_music21()
    from music21 import clef, instrument, key as m21key, meter, note, chord, stream, tempo as m21tempo

    score = stream.Score()
    score.insert(0, m21.metadata.Metadata())
    score.metadata.title = title
    score.metadata.composer = "Transcripción automática (SongScanner)"

    for stem, notes in notes_by_stem.items():
        if not notes:
            continue
        quantized = quantize(notes, analysis)
        events = reduce_to_chords(quantized, monophonic=stem in MONOPHONIC_STEMS)
        if not events:
            continue
        if is_drum_stem(stem):
            score.insert(0, _drum_part(stem, events, analysis))
            continue

        part = stream.Part(id=stem)
        part.partName = stem_display_name(stem)
        part.insert(0, _instrument_for(stem, instrument))
        median = statistics.median(p for _, _, pitches, _ in events for p in pitches)
        part.insert(0, clef.BassClef() if median < 55 else clef.TrebleClef())
        part.insert(0, m21key.KeySignature(analysis.key.fifths))
        part.insert(0, meter.TimeSignature(analysis.meter.signature))
        part.insert(0, m21tempo.MetronomeMark(number=round(analysis.tempo.bpm)))

        for offset, length, pitches, velocity in events:
            if len(pitches) == 1:
                element = note.Note(pitches[0])
            else:
                element = chord.Chord(pitches)
            element.quarterLength = length
            element.volume.velocity = velocity
            if analysis.key.uses_flats:
                _respell_flats(element)
            part.insert(offset, element)
        score.insert(0, part)
    if not score.parts:
        raise ValueError("No hay notas que escribir en la partitura")
    return score


# Pieza General MIDI -> (línea del pentagrama, cabeza de nota) en la notación habitual de batería
_DRUM_STAFF = {
    35: ("F4", "normal"), 36: ("F4", "normal"), 37: ("C5", "x"), 38: ("C5", "normal"), 39: ("C5", "x"),
    40: ("C5", "normal"), 41: ("A4", "normal"), 42: ("G5", "x"), 43: ("A4", "normal"), 44: ("D4", "x"),
    45: ("D5", "normal"), 46: ("G5", "circle-x"), 47: ("D5", "normal"), 48: ("E5", "normal"),
    49: ("A5", "x"), 50: ("E5", "normal"), 51: ("F5", "x"), 57: ("A5", "x"), 59: ("F5", "x"),
}


def _drum_part(stem: str, events, analysis: MusicAnalysis):
    # Pentagrama de percusión: una cabeza SIN altura (Unpitched) por golpe; las piezas que suenan a la vez forman un acorde.
    from music21 import clef, instrument, meter, note, stream, tempo as m21tempo

    part = stream.Part(id=stem)
    part.partName = stem_display_name(stem)
    part.insert(0, instrument.Percussion())
    part.insert(0, clef.PercussionClef())
    part.insert(0, meter.TimeSignature(analysis.meter.signature))
    part.insert(0, m21tempo.MetronomeMark(number=round(analysis.tempo.bpm)))
    for offset, length, pitches, velocity in events:
        heads = []
        for pitch in pitches:
            line, shape = _DRUM_STAFF.get(int(pitch), ("C5", "normal"))
            head = note.Unpitched(displayName=line)
            head.notehead = shape
            heads.append(head)
        for head in heads:                      # varias piezas a la vez: cabezas al mismo instante (music21 las pone en voces)
            head.quarterLength = min(length, 1.0)
            head.volume.velocity = velocity
            part.insert(offset, head)
    return part


def _respell_flats(element) -> None:
    # music21 deletrea las alteraciones con sostenidos por defecto; en una tonalidad con bemoles
    # (Fa, Sib...) se escribe Sib y no La#.
    pitches = element.pitches
    for p in pitches:
        if p.accidental is not None and p.accidental.alter > 0:
            p.getEnharmonic(inPlace=True)


def _instrument_for(stem: str, instrument_module):
    table = {
        "vocals": instrument_module.Vocalist,
        "bass": instrument_module.ElectricBass,
        "guitar": instrument_module.AcousticGuitar,
        "piano": instrument_module.Piano,
    }
    return table.get(stem, instrument_module.Instrument)()


def write_musicxml(score, destination: Path) -> Path:
    # Escribe MusicXML (lo abre MuseScore, Finale, Dorico...). `destination` termina en .musicxml o .xml
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    score.write("musicxml", fp=str(destination))
    return destination


def score_summary(analysis: MusicAnalysis) -> str:
    # Una línea legible: '4/4 · 96 BPM · Sol mayor'
    return f"{analysis.meter.signature} · {analysis.tempo.bpm:.0f} BPM · {analysis.key.name}"
