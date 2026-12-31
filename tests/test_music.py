from __future__ import annotations

import json
import random

import pytest

from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.note import NoteEvent
from app.core.music.analysis import KeyEstimate, analyze, estimate_key, estimate_tempo, pitch_name, quantize
from app.core.music.score import build_score, reduce_to_chords, write_musicxml
from app.services.score_service import ScoreService, parse_key, parse_score_args


def melody(bpm=96.0, bars=8, start=0.3, jitter=0.01, seed=1, scale=(67, 69, 71, 72, 74, 76, 78, 79)):
    rng = random.Random(seed)
    spb = 60.0 / bpm
    notes, t = [], start
    for bar in range(bars):
        for beat in range(4):
            pitch = scale[(bar * 3 + beat * 2) % 8]
            notes.append(NoteEvent(t + rng.gauss(0, jitter), t + spb * 0.9, pitch, 100 if beat == 0 else 70))
            t += spb
    return notes


def test_pitch_names():
    assert pitch_name(60) == "C4"
    assert pitch_name(70, flats=True) == "Bb4"


@pytest.mark.parametrize("bpm", [72, 96, 120, 140])
def test_tempo_is_recovered(bpm):
    est = estimate_tempo(melody(bpm=bpm))
    assert est.bpm == pytest.approx(bpm, abs=1.5)
    assert est.confidence > 0.3


def test_tempo_with_too_few_notes_does_not_crash():
    assert estimate_tempo([]).bpm == 120.0
    assert estimate_tempo(melody(bars=0)).confidence == 0.0


@pytest.mark.parametrize("tonic,mode,fifths,flats", [(7, "major", 1, False), (5, "major", -1, True),
                                                      (9, "minor", 0, False), (2, "minor", -1, True)])
def test_key_signature_and_spelling(tonic, mode, fifths, flats):
    key = KeyEstimate(tonic, mode, 1.0)
    assert key.fifths == fifths and key.uses_flats == flats


def test_key_is_detected_for_major_and_minor():
    g_major = [NoteEvent(i * 0.3, i * 0.3 + 0.25, p, 90) for i, p in enumerate([67, 71, 74, 72, 69, 66, 67, 74, 71, 67] * 3)]
    assert (estimate_key(g_major).tonic, estimate_key(g_major).mode) == (7, "major")
    a_minor = [NoteEvent(i * 0.3, i * 0.3 + 0.25, p, 90) for i, p in enumerate([69, 72, 76, 71, 68, 64, 69, 76, 72, 69] * 3)]
    k = estimate_key(a_minor)
    assert (k.tonic, k.mode) == (9, "minor")
    assert estimate_key([]).confidence == 0.0


def test_analyze_full_and_forced_values():
    a = analyze({"vocals": melody()})
    assert a.tempo.bpm == pytest.approx(96, abs=1.5)
    assert a.meter.signature == "4/4" and a.key.name == "G mayor"
    forced = analyze({"vocals": melody()}, bpm=96, beats_per_bar=3, key=(0, "minor"))
    assert forced.forced == ["bpm", "meter", "key"]
    assert forced.meter.beats_per_bar == 3 and forced.key.name.endswith("menor")


def test_three_four_time_is_detected():
    spb = 0.5
    notes = [NoteEvent(i * spb, i * spb + spb * 0.9, 60 + (i % 3) * 4, 110 if i % 3 == 0 else 55) for i in range(48)]
    notes += [NoteEvent(i * 3 * spb, i * 3 * spb + 3 * spb * 0.95, 48, 100) for i in range(16)]
    assert analyze({"piano": notes}).meter.beats_per_bar == 3


def test_analysis_round_trips_through_dict():
    a = analyze({"vocals": melody()})
    b = type(a).from_dict(json.loads(json.dumps(a.to_dict())))
    assert b.tempo.bpm == a.tempo.bpm and (b.key.tonic, b.key.mode) == (a.key.tonic, a.key.mode) and b.meter.signature == a.meter.signature


def test_quantize_snaps_to_the_grid_and_keeps_minimum_length():
    a = analyze({"vocals": melody(jitter=0.0)}, bpm=96)
    q = quantize(melody(jitter=0.02), a)
    assert all(abs(n.offset * 4 - round(n.offset * 4)) < 1e-9 for n in q)
    assert all(n.length >= 0.25 for n in q)
    assert q[0].offset == 0 and q[1].offset == 1


def test_pickup_notes_are_shifted_by_whole_bars():
    a = analyze({"v": melody(jitter=0.0)}, bpm=96, beats_per_bar=4)
    early = NoteEvent(a.bar_origin - 0.4 * a.seconds_per_beat * 4, a.bar_origin - 0.1, 60, 80)
    q = quantize([early] + melody(jitter=0.0), a)
    assert min(n.offset for n in q) >= 0


def test_reduce_to_chords_makes_chords_and_cuts_overlaps():
    from app.core.music.analysis import QuantizedNote as Q
    notes = [Q(0, 4, 60, 80), Q(0, 2, 64, 90), Q(1, 1, 72, 70)]
    events = reduce_to_chords(notes, monophonic=False)
    assert events[0] == (0, 1, [60, 64], 85)            # el acorde acaba donde empieza la siguiente nota
    mono = reduce_to_chords(notes, monophonic=True)
    assert mono[0][2] == [64]                            # en monofónico gana la nota más fuerte


def test_score_is_valid_musicxml_with_one_part_per_stem(tmp_path):
    bass = [NoteEvent(0.3 + i * 1.25, 0.3 + i * 1.25 + 1.1, 43, 90) for i in range(16)]
    notes = {"vocals": melody(), "bass": bass, "piano": []}
    a = analyze(notes)
    score = build_score(notes, a, title="Prueba")
    assert [p.id for p in score.parts] == ["vocals", "bass"]
    path = write_musicxml(score, tmp_path / "s.musicxml")
    from music21 import converter
    parsed = converter.parse(str(path))
    assert [len(p.flatten().notes) > 0 for p in parsed.parts] == [True, True]
    assert parsed.parts[0].flatten().getElementsByClass("KeySignature")[0].sharps == 1


def test_polyphonic_stem_with_overlaps_can_be_written(tmp_path):
    spb = 60 / 96
    poly = [NoteEvent(i * spb, i * spb + spb * 3, 60 + i % 5, 80) for i in range(12)]
    poly += [NoteEvent(i * spb + 0.03, i * spb + spb / 2, 72, 80) for i in range(12)]
    score = build_score({"piano": poly}, analyze({"piano": poly}))
    assert write_musicxml(score, tmp_path / "p.musicxml").stat().st_size > 500


def test_score_needs_notes():
    with pytest.raises(ValueError):
        build_score({"vocals": []}, analyze({"vocals": melody()}))


# ---------------------------------------------------------------- servicio


def _midi_files(tmp_path, notes_by_stem, with_json=True):
    out = {}
    for stem, notes in notes_by_stem.items():
        mid = tmp_path / f"{stem}.mid"
        mid.write_bytes(notes_to_midi_bytes(notes))
        if with_json:
            (tmp_path / f"{stem}.notes.json").write_text(json.dumps({"notes": [n.to_list() for n in notes]}))
        out[stem] = mid
    return out


@pytest.mark.parametrize("with_json", [True, False])
def test_service_writes_analysis_and_score_and_reuses_them(tmp_path, with_json):
    midi = _midi_files(tmp_path, {"vocals": melody()}, with_json)
    service = ScoreService()
    first = service.build(midi, "Mi canción")
    assert not first.from_cache and first.musicxml_path.is_file() and first.analysis_path.is_file()
    assert first.summary.startswith("4/4 · 96 BPM")
    second = service.build(midi, "Mi canción")
    assert second.from_cache
    forced = service.build(midi, "Mi canción", bpm=100)
    assert not forced.from_cache and forced.analysis.tempo.bpm == 100


def test_service_export_and_errors(tmp_path):
    midi = _midi_files(tmp_path, {"vocals": melody()})
    out = ScoreService().export_musicxml(midi, "A/B: x", tmp_path / "salida")
    assert out.name == "A_B_ x.musicxml" and out.is_file()
    with pytest.raises(ValueError):
        ScoreService().build({}, "x")


def test_parse_key_and_args():
    assert parse_key("Sol mayor") == (7, "major")
    assert parse_key("re menor") == (2, "minor")
    assert parse_key("F# minor") == (6, "minor")
    assert parse_key("Bb") == (10, "major")
    with pytest.raises(ValueError):
        parse_key("xyz")
    assert parse_score_args(["bpm", "120", "compas", "3/4", "tono", "La", "menor", "force"]) == {
        "bpm": 120.0, "beats_per_bar": 3, "key": (9, "minor"), "force": True}
    with pytest.raises(ValueError):
        parse_score_args(["bpm", "5"])
    with pytest.raises(ValueError):
        parse_score_args(["compas", "5"])
    with pytest.raises(ValueError):
        parse_score_args(["nada"])
