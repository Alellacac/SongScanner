import importlib.util

import numpy as np
import pytest

from app.core.audio.midi_io import notes_to_midi_bytes, read_midi_notes
from app.core.evaluation.note_metrics import note_scores
from app.core.models.note import NoteEvent
from app.core.processors.transcription.base import TranscriptionCancelled
from app.core.processors.transcription.demo_transcriber import SimplePitchTranscriber
from app.core.processors.transcription.registry import (
    available_transcribers, create_transcriber, get_transcriber, release_transcribers,
)
from app.core.storage.transcription_store import TranscriptionStore, transcriber_key
from app.core.processors.transcription.base import Transcription
from conftest import MELODY, make_melody

needs_pretty_midi = pytest.mark.skipif(importlib.util.find_spec("pretty_midi") is None, reason="falta pretty_midi")
needs_mir_eval = pytest.mark.skipif(importlib.util.find_spec("mir_eval") is None, reason="falta mir_eval")
needs_basic_pitch = pytest.mark.skipif(
    importlib.util.find_spec("basic_pitch") is None
    or not any(importlib.util.find_spec(m) for m in ("onnxruntime", "tensorflow")),
    reason="Basic Pitch no está instalado")

TRUTH_PITCHES = [m for m, _, _ in MELODY]


# --------------------------------------------------------------------- NoteEvent / MIDI

def test_note_event_list_roundtrip():
    note = NoteEvent(1.23456, 2.5, 64, 100)
    assert NoteEvent.from_list(note.to_list()) == NoteEvent(1.2346, 2.5, 64, 100)
    assert note.duration == pytest.approx(1.26544)


def test_midi_bytes_are_a_valid_smf_header():
    data = notes_to_midi_bytes([NoteEvent(0, 1, 60, 90)])
    assert data[:4] == b"MThd" and data[14:18] == b"MTrk" and data.endswith(b"\xff\x2f\x00")


@needs_pretty_midi
def test_midi_roundtrip_with_an_independent_reader():
    notes = [NoteEvent(0.0, 0.5, 60, 90), NoteEvent(0.25, 0.75, 67, 80), NoteEvent(0.5, 1.0, 64, 100)]
    back = read_midi_notes(notes_to_midi_bytes(notes))
    assert [(round(n.start, 3), round(n.end, 3), n.pitch, n.velocity) for n in back] == \
           [(0.0, 0.5, 60, 90), (0.25, 0.75, 67, 80), (0.5, 1.0, 64, 100)]


@needs_pretty_midi
def test_midi_writer_handles_edge_cases():
    assert read_midi_notes(notes_to_midi_bytes([])) == []
    weird = [NoteEvent(1.0, 1.0, 200, 500), NoteEvent(0.0, 0.1, -5, 0)]          # fin = inicio, valores fuera de rango
    back = read_midi_notes(notes_to_midi_bytes(weird))
    assert len(back) == 2 and all(0 <= n.pitch <= 127 and 1 <= n.velocity <= 127 and n.end > n.start for n in back)
    same_tick = [NoteEvent(0.0, 0.5, 60, 90), NoteEvent(0.5, 1.0, 60, 90)]        # mismo tono pegado: no se pisan
    assert len(read_midi_notes(notes_to_midi_bytes(same_tick))) == 2


# ---------------------------------------------------------------------- métricas

@needs_mir_eval
def test_note_scores_perfect_and_degraded():
    truth = [NoteEvent(s, s + d, m, 90) for m, s, d in MELODY]
    assert note_scores(truth, truth)["f1"] == 1.0
    wrong_pitch = [NoteEvent(n.start, n.end, n.pitch + 1, 90) for n in truth]
    assert note_scores(truth, wrong_pitch)["f1"] == 0.0
    late = [NoteEvent(n.start + 0.2, n.end + 0.2, n.pitch, 90) for n in truth]
    assert note_scores(truth, late)["f1"] == 0.0 and note_scores(truth, late, onset_tolerance=0.3)["f1"] == 1.0
    half = truth[:3]
    scores = note_scores(truth, half)
    assert scores["precision"] == 1.0 and scores["recall"] == 0.5
    assert note_scores(truth, [])["f1"] == 0.0 and note_scores([], truth)["f1"] == 0.0


@needs_mir_eval
def test_note_scores_offsets_are_optional():
    truth = [NoteEvent(0, 1, 60, 90)]
    short = [NoteEvent(0, 0.3, 60, 90)]
    assert note_scores(truth, short)["f1"] == 1.0                                  # solo tono e inicio
    assert note_scores(truth, short, offset_ratio=0.2)["f1"] == 0.0                # con fin: no coincide


# --------------------------------------------------------------------- demo

@needs_mir_eval
@pytest.mark.parametrize("sr", [22050, 44100])
def test_demo_transcriber_finds_the_notes(sr):
    audio, truth = make_melody(MELODY, sample_rate=sr)
    result = SimplePitchTranscriber().transcribe(np.stack([audio, audio], 1), sr)
    assert [n.pitch for n in result.notes] == TRUTH_PITCHES
    assert note_scores(truth, result.notes, onset_tolerance=0.06)["f1"] == 1.0
    assert result.duration == pytest.approx(len(audio) / sr)


def test_demo_transcriber_progress_cancel_and_silence():
    audio, _ = make_melody(MELODY, sample_rate=22050)
    events = []
    SimplePitchTranscriber().transcribe(audio, 22050, progress=lambda f, m: events.append(f))
    assert events == sorted(events) and events[-1] == 1.0

    with pytest.raises(TranscriptionCancelled):
        SimplePitchTranscriber().transcribe(audio, 22050, is_cancelled=lambda: True)

    silence = SimplePitchTranscriber().transcribe(np.zeros(22050, np.float32), 22050)
    assert silence.notes == []
    with pytest.raises(ValueError):
        SimplePitchTranscriber().transcribe(np.zeros(0, np.float32), 22050)


def test_demo_transcriber_respects_the_stem_frequency_range():
    audio, _ = make_melody(MELODY, sample_rate=22050)
    as_bass = SimplePitchTranscriber().transcribe(audio, 22050, stem="bass")
    assert 72 not in [n.pitch for n in as_bass.notes]                              # 523 Hz queda fuera del rango del bajo
    assert {60, 62, 64, 65, 67} <= {n.pitch for n in as_bass.notes}


def test_demo_audio_that_starts_mid_note_begins_at_zero():
    audio, _ = make_melody([(60, 0.0, 1.0)], sample_rate=22050)
    assert SimplePitchTranscriber().transcribe(audio, 22050).notes[0].start == 0.0


def test_registry():
    ids = {t["id"]: t for t in available_transcribers()}
    assert ids["demo"]["available"] and ids["demo"]["placeholder"] and "basic_pitch" in ids
    with pytest.raises(ValueError):
        create_transcriber("no-existe")
    release_transcribers()
    assert get_transcriber("demo") is get_transcriber("demo")
    release_transcribers()


# ----------------------------------------------------------------- Basic Pitch REAL

@needs_basic_pitch
@needs_mir_eval
@pytest.mark.parametrize("sr", [22050, 44100])
def test_basic_pitch_transcribes_a_known_melody(sr):
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    audio, truth = make_melody(MELODY, sample_rate=sr)
    result = BasicPitchTranscriber().transcribe(np.stack([audio, audio * 0.8], 1), sr)     # estéreo, a 22,05 o 44,1 kHz
    assert [n.pitch for n in result.notes] == TRUTH_PITCHES
    assert note_scores(truth, result.notes)["f1"] >= 0.99                                   # tono + inicio (±50 ms)
    assert note_scores(truth, result.notes, offset_ratio=0.2)["f1"] >= 0.8                  # también el fin
    assert all(1 <= n.velocity <= 127 for n in result.notes)


@needs_basic_pitch
@needs_pretty_midi
def test_basic_pitch_midi_matches_its_notes():
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    audio, _ = make_melody(MELODY, sample_rate=22050)
    result = BasicPitchTranscriber().transcribe(audio, 22050)
    from_midi = read_midi_notes(result.midi)
    assert [n.pitch for n in from_midi] == [n.pitch for n in result.notes]
    assert all(abs(a.start - b.start) < 0.01 for a, b in zip(from_midi, result.notes))


@needs_basic_pitch
def test_basic_pitch_progress_cancel_silence_and_short_audio():
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    t = BasicPitchTranscriber()
    audio, _ = make_melody(MELODY, sample_rate=22050)
    events = []
    t.transcribe(audio, 22050, progress=lambda f, m: events.append(f))
    assert events == sorted(events) and events[0] == 0.0 and events[-1] == 1.0

    calls = {"n": 0}
    def cancel_on_second_check():
        calls["n"] += 1
        return calls["n"] > 2
    with pytest.raises(TranscriptionCancelled):
        t.transcribe(audio, 22050, is_cancelled=cancel_on_second_check)

    assert t.transcribe(np.zeros(22050 * 2, np.float32), 22050).notes == []                # silencio: sin notas
    tiny = t.transcribe(np.zeros(100, np.float32), 22050)                                   # más corto que una ventana
    assert tiny.notes == [] and tiny.midi.startswith(b"MThd")
    with pytest.raises(ValueError):
        t.transcribe(np.zeros(0, np.float32), 22050)


@needs_basic_pitch
def test_basic_pitch_stem_presets_limit_the_frequency_range():
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    audio, _ = make_melody(MELODY, sample_rate=22050)
    free = BasicPitchTranscriber().transcribe(audio, 22050)
    as_bass = BasicPitchTranscriber().transcribe(audio, 22050, stem="bass")                # máx. 450 Hz
    no_presets = BasicPitchTranscriber(use_stem_presets=False).transcribe(audio, 22050, stem="bass")
    assert 72 in [n.pitch for n in free.notes] and 72 not in [n.pitch for n in as_bass.notes]
    assert 72 in [n.pitch for n in no_presets.notes]                                        # sin presets: no se filtra
    assert as_bass.info["maximum_frequency"] == 450.0


@needs_basic_pitch
def test_basic_pitch_describe_and_backend():
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    t = BasicPitchTranscriber(onset_threshold=0.6)
    audio, _ = make_melody(MELODY, sample_rate=22050)
    t.transcribe(audio, 22050)
    info = t.describe()
    assert info["onset_threshold"] == 0.6 and info["backend"] in ("ONNX", "TF", "TFLite", "CoreML")
    assert transcriber_key(info) == "basic_pitch-on60"
    t.unload()
    assert t._model is None


# ---------------------------------------------------------------------- almacén

def result(n=2, midi=b"MThd-fake"):
    notes = [NoteEvent(i * 0.5, i * 0.5 + 0.4, 60 + i, 90) for i in range(n)]
    return Transcription(notes, midi, duration=3.0, info={})


def test_transcriber_key_includes_parameters_that_change_the_result():
    base = {"transcriber": "basic_pitch", "onset_threshold": 0.5, "frame_threshold": 0.3, "min_note_ms": 127.7,
            "melodia_trick": True, "stem_presets": True, "backend": "ONNX"}
    assert transcriber_key(base) == "basic_pitch"                                           # por defecto: sin sufijo
    assert transcriber_key({**base, "onset_threshold": 0.7}) == "basic_pitch-on70"
    assert transcriber_key({**base, "frame_threshold": 0.2, "min_note_ms": 80}) == "basic_pitch-fr20-mn80"
    assert transcriber_key({**base, "melodia_trick": False, "stem_presets": False}) == "basic_pitch-nm-np"
    assert transcriber_key({"transcriber": "demo", "placeholder": True}) == "demo"
    assert transcriber_key({**base, "backend": "TF"}) == "basic_pitch"                      # el motor no cambia la clave


def test_store_roundtrip(tmp_path):
    store = TranscriptionStore(tmp_path)
    saved = store.save("song1", "demo", "demo", {"bass": result(3), "vocals": result(2)}, {"transcriber": "demo"})
    loaded = store.load("song1", "demo", "demo")
    assert {s: v.note_count for s, v in loaded.stems.items()} == {"bass": 3, "vocals": 2}
    assert loaded.stems["bass"].midi_path.read_bytes() == b"MThd-fake"
    notes = store.load_notes(loaded.stems["bass"])
    assert [n.pitch for n in notes] == [60, 61, 62] and notes[1].start == 0.5
    assert store.list_transcriptions("song1", "demo") == ["demo"] and saved.info["stems"] == {"bass": 3, "vocals": 2}


def test_store_replacement_is_atomic(tmp_path, monkeypatch):
    import os
    store = TranscriptionStore(tmp_path)
    store.save("song1", "demo", "demo", {"bass": result(1)}, {"version": 1})
    real, calls = os.replace, {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("disco lleno")
        return real(src, dst)

    monkeypatch.setattr("os.replace", flaky)
    with pytest.raises(OSError):
        store.save("song1", "demo", "demo", {"bass": result(5)}, {"version": 2})
    monkeypatch.undo()
    kept = store.load("song1", "demo", "demo")
    assert kept.info["version"] == 1 and kept.stems["bass"].note_count == 1
    assert [p.name for p in (tmp_path / "song1" / "transcriptions" / "demo").iterdir()] == ["demo"]


def test_store_rejects_unsafe_names_and_ignores_damage(tmp_path):
    store = TranscriptionStore(tmp_path)
    with pytest.raises(ValueError):
        store.save("song1", "demo", "demo", {"../escape": result()}, {})
    with pytest.raises(ValueError):
        store.transcription_dir("../x", "demo", "demo")
    with pytest.raises(ValueError):
        store.save("song1", "demo", "demo", {}, {})
    saved = store.save("song1", "demo", "demo", {"bass": result()}, {})
    saved.stems["bass"].midi_path.unlink()
    assert store.load("song1", "demo", "demo") is None                                      # incompleta = inexistente
