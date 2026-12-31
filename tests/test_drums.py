from __future__ import annotations

import numpy as np
import pytest

from app.core.audio.midi_io import notes_to_midi_bytes, read_midi_notes
from app.core.models.drums import (
    CLOSED_HAT, DRUM_KITS, KICK, SNARE, drum_name, find_kits, is_drum_stem, nearest_kit, resolve_kit)
from app.core.models.note import NoteEvent
from app.core.processors.transcription.drum_transcriber import DrumTranscriber
from app.core.synth.soundfont import find_soundfont
from drum_patterns import rock_pattern

SR = 44100
SF2 = find_soundfont()


def fluid_ok():
    from app.core.synth.fluid import fluidsynth_available
    return fluidsynth_available()[0]


needs_fluid = pytest.mark.skipif(SF2 is None or not fluid_ok(), reason="Hace falta FluidSynth y un SoundFont .sf2")


# --- convenciones de batería (sin dependencias)

def test_kits_resolve_by_number_or_name_and_unknown_is_explicit():
    assert resolve_kit("0") == 0 and resolve_kit("jazz") == 32 and resolve_kit("808") == 25
    assert resolve_kit("Electronic") == 24 and find_kits("") == list(DRUM_KITS)
    assert nearest_kit(9) == 8 and nearest_kit(100) == 48
    with pytest.raises(ValueError, match="No conozco el kit"):
        resolve_kit("timbales")


def test_drum_helpers():
    assert is_drum_stem("drums") and not is_drum_stem("bass")
    assert drum_name(KICK) == "Bombo" and drum_name(38) == "Caja" and "Percusión" in drum_name(99)


# --- MIDI: canal 10

def test_drum_midi_uses_channel_10_and_no_program_change():
    notes = [NoteEvent(0.0, 0.1, KICK, 100), NoteEvent(0.5, 0.6, SNARE, 90)]
    data = notes_to_midi_bytes(notes, drums=True)
    assert b"\x99\x24\x64" in data and b"\x99\x26\x5a" in data and b"\xc0" not in data[22:]
    melodic = notes_to_midi_bytes([NoteEvent(0.0, 0.5, 60, 100)], program=33)
    assert b"\x90\x3c\x64" in melodic and b"\xc0\x21" in melodic            # lo melódico, igual que antes


def test_reading_midi_skips_drums_unless_asked():
    pytest.importorskip("pretty_midi")
    notes = [NoteEvent(0.0, 0.1, KICK, 100), NoteEvent(0.5, 0.6, SNARE, 90)]
    data = notes_to_midi_bytes(notes, drums=True)
    assert read_midi_notes(data) == []
    got = read_midi_notes(data, include_drums=True)
    assert [(n.pitch, n.velocity) for n in got] == [(KICK, 100), (SNARE, 90)]
    assert got[1].start == pytest.approx(0.5, abs=0.01)


# --- transcriptor (audio sintetizado con el kit real del SoundFont: verdad conocida)

def _score(truth, est, pitch, tol=0.05):
    t = [n.start for n in truth if n.pitch == pitch]
    e = [n.start for n in est if n.pitch == pitch]
    used, tp = set(), 0
    for x in e:
        match = min((i for i in range(len(t)) if i not in used and abs(t[i] - x) <= tol), default=None,
                    key=lambda i: abs(t[i] - x)) if t else None
        if match is not None:
            used.add(match)
            tp += 1
    p, r = tp / max(len(e), 1), tp / max(len(t), 1)
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def _render(notes, kit):
    from app.core.synth.fluid import FluidSynthesizer
    with FluidSynthesizer(SF2) as synth:
        return synth.render(notes, kit, drums=True)


@needs_fluid
@pytest.mark.parametrize("kit", [0, 16, 32])
def test_transcribes_a_rock_beat_from_synthesized_drums(kit):
    # Evaluación SINTÉTICA (batería sola, sin mezcla): comprueba el algoritmo, no el rendimiento sobre música real.
    truth = rock_pattern(bpm=115, bars=4, seed=7, crash=False, open_hats=False)
    est = DrumTranscriber().transcribe(_render(truth, kit), SR).notes
    for pitch, name, minimum in ((KICK, "bombo", 0.8), (SNARE, "caja", 0.8), (CLOSED_HAT, "charles", 0.6)):
        precision, recall, f1 = _score(truth, est, pitch)
        assert f1 >= minimum, f"{name}: P={precision:.2f} R={recall:.2f} F1={f1:.2f} (kit {kit})"


@needs_fluid
def test_transcription_is_deterministic_and_midi_matches_the_notes():
    truth = rock_pattern(bpm=100, bars=2, seed=1, crash=False, open_hats=False)
    audio = _render(truth, 0)
    first = DrumTranscriber().transcribe(audio, SR, stem="drums")
    second = DrumTranscriber().transcribe(audio, SR, stem="drums")
    assert first.notes == second.notes and first.midi == second.midi
    assert first.midi.startswith(b"MThd") and b"\x99" in first.midi
    assert first.duration == pytest.approx(len(audio) / SR) and first.info["note_count"] == len(first.notes)
    assert all(30 <= n.velocity <= 127 and n.end > n.start for n in first.notes)


@needs_fluid
def test_each_kind_of_hit_keeps_its_own_dynamics_order():
    # los golpes fuertes (más energía) reciben más velocidad que los suaves
    notes = [NoteEvent(0.2 + i * 0.5, 0.3 + i * 0.5, SNARE, v) for i, v in enumerate((120, 40, 120, 40, 120, 40, 120, 40))]
    notes += [NoteEvent(0.2 + i * 0.5 + 0.25, 0.3 + i * 0.5 + 0.25, KICK, 110) for i in range(8)]
    est = DrumTranscriber().transcribe(_render(notes, 0), SR).notes
    snares = [n for n in est if n.pitch == SNARE]
    assert len(snares) >= 6
    loud = np.mean([n.velocity for n in snares[0::2]])
    soft = np.mean([n.velocity for n in snares[1::2]])
    assert loud > soft


def test_silence_and_short_audio_give_no_hits():
    t = DrumTranscriber()
    assert t.transcribe(np.zeros((SR * 2, 2), np.float32), SR).notes == []
    assert t.transcribe(np.zeros((100, 2), np.float32), SR).notes == []
    result = t.transcribe(np.zeros((SR, 1), np.float32), SR, stem="drums")
    assert result.midi.startswith(b"MThd") and result.info["note_count"] == 0


def test_steady_tone_and_noise_do_not_flood_the_output_with_hits():
    t = np.arange(SR * 4) / SR
    tone = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    assert len(DrumTranscriber().transcribe(tone, SR).notes) <= 3
    noise = (np.random.default_rng(0).standard_normal(SR * 4) * 0.05).astype(np.float32)
    assert len(DrumTranscriber().transcribe(noise, SR).notes) <= 8       # ruido estacionario: casi ningún golpe


def test_cancellation_is_respected():
    from app.core.processors.transcription.base import TranscriptionCancelled
    audio = np.random.default_rng(0).standard_normal((SR * 3, 2)).astype(np.float32) * 0.1
    with pytest.raises(TranscriptionCancelled):
        DrumTranscriber().transcribe(audio, SR, is_cancelled=lambda: True)


def test_describe_and_cache_inputs_are_stable():
    assert DrumTranscriber().describe() == {"transcriber": "drums_dsp", "drum_sensitivity": 1.0}
    assert DrumTranscriber(sensitivity=1.5).describe()["drum_sensitivity"] == 1.5


# --- síntesis de batería

@needs_fluid
def test_live_drums_play_on_the_percussion_channel_and_the_kit_changes_live():
    from app.core.synth.live import LiveSynthSource
    notes = rock_pattern(bpm=120, bars=2, crash=False)
    source = LiveSynthSource(notes, SF2, 0, drums=True)
    audio = np.concatenate([source.read(i, 8192) for i in range(0, SR * 3, 8192)])
    assert np.sqrt((audio ** 2).mean()) > 0.01 and source.drums
    standard = source.read(0, SR)
    source.set_program(24)                       # Electronic
    electronic = source.read(0, SR)
    assert source.program == 24 and not np.allclose(standard, electronic, atol=1e-3)
    source.set_program(9)                        # un kit que no existe: se usa el más cercano, no se queda mudo
    assert np.sqrt((source.read(0, SR) ** 2).mean()) > 0.005
    source.close()


@needs_fluid
def test_a_drum_kit_is_not_a_melodic_instrument():
    # El mismo número de nota suena distinto como batería (bombo) que como piano (nota grave)
    from app.core.synth.fluid import FluidSynthesizer
    note = [NoteEvent(0.1, 0.4, KICK, 100)]
    with FluidSynthesizer(SF2) as synth:
        drum = synth.render(note, 0, drums=True, duration=1.0)
        piano = synth.render(note, 0, duration=1.0)
    assert np.sqrt((drum ** 2).mean()) > 0.003 and not np.allclose(drum, piano, atol=1e-3)


@needs_fluid
def test_seeking_in_drums_does_not_retrigger_a_hit_that_was_midway():
    from app.core.synth.live import LiveSynthSource
    source = LiveSynthSource([NoteEvent(1.0, 2.0, KICK, 110)], SF2, 0, drums=True, total_frames=SR * 4)
    block = source.read(int(1.5 * SR), 2048)
    assert np.abs(block).max() < 1e-3


@needs_fluid
def test_add_live_tracks_gives_the_drum_stem_a_percussion_source(tmp_path):
    from app.core.audio.audio_engine import AudioEngine
    from app.services.synth_playback import add_live_synth_tracks, live_is_drums
    import json

    class FakeEngine:
        tracks: list = []
        duration = 4.0

        def add_track(self, track_id, name, data):
            self.tracks.append(type("T", (), {"id": track_id, "name": name, "data": data})())

        def remove_track(self, track_id):
            self.tracks[:] = [t for t in self.tracks if t.id != track_id]

        def set_muted(self, *_):
            pass

    midi = {}
    for stem, notes in (("drums", rock_pattern(bpm=120, bars=2, crash=False)), ("bass", [NoteEvent(0, 1, 40, 100)])):
        path = tmp_path / f"{stem}.mid"
        path.write_bytes(notes_to_midi_bytes(notes, drums=stem == "drums"))
        path.with_name(f"{stem}.notes.json").write_text(json.dumps({"stem": stem, "notes": [n.to_list() for n in notes]}))
        midi[stem] = path
    engine = FakeEngine()
    engine.tracks = []
    added = add_live_synth_tracks(engine, midi, soundfont=SF2)
    assert added["drums_synth"] == 0 and added["bass_synth"] == 33
    assert live_is_drums(engine, "drums_synth") and not live_is_drums(engine, "bass_synth")
    for t in engine.tracks:
        t.data.close()


# --- análisis y partitura

def test_drums_do_not_distort_the_key_and_do_help_the_tempo():
    from app.core.music.analysis import analyze
    scale = [60, 62, 64, 65, 67, 69, 71, 72]                       # do mayor
    melody = [NoteEvent(i * 0.5, i * 0.5 + 0.4, scale[i % 8], 90) for i in range(32)]
    drums = rock_pattern(bpm=120, bars=8, crash=False)
    with_drums = analyze({"piano": melody, "drums": drums})
    without = analyze({"piano": melody})
    assert with_drums.key.name == without.key.name == "C mayor"
    assert 110 <= with_drums.tempo.bpm <= 130


def test_score_writes_a_percussion_staff():
    pytest.importorskip("music21")
    from app.core.music.analysis import analyze
    from app.core.music.score import build_score
    drums = rock_pattern(bpm=100, bars=2, crash=False)
    bass = [NoteEvent(i * 0.6, i * 0.6 + 0.5, 40 + (i % 4) * 3, 90) for i in range(10)]
    score = build_score({"drums": drums, "bass": bass}, analyze({"drums": drums, "bass": bass}))
    assert len(score.parts) == 2
    percussion = next(p for p in score.parts if p.id == "drums")
    from music21 import clef, note
    assert any(isinstance(c, clef.PercussionClef) for c in percussion.recurse())
    assert all(isinstance(n, note.Unpitched) for n in percussion.recurse().notes)
    assert len(percussion.recurse().notes) >= len(drums) * 0.8
