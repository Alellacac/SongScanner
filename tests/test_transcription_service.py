import importlib.util
import time

import numpy as np
import pytest

from app.core.audio.midi_io import read_midi_notes
from app.core.audio.wav import write_wav
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.core.processors.transcription.base import TranscriptionCancelled
from app.core.processors.transcription.demo_transcriber import SimplePitchTranscriber
from app.core.storage.stem_store import compute_song_id
from app.core.storage.transcription_store import TranscriptionStore
from app.services.library_controller import LibraryController, SongState
from app.services.separation_controller import SeparationController
from app.services.separation_service import SeparationService
from app.services.transcription_controller import TranscriptionController
from app.services.transcription_service import TranscriptionService
from conftest import MELODY, make_melody, needs_ffmpeg

needs_pretty_midi = pytest.mark.skipif(importlib.util.find_spec("pretty_midi") is None, reason="falta pretty_midi")
needs_basic_pitch = pytest.mark.skipif(
    importlib.util.find_spec("basic_pitch") is None
    or not any(importlib.util.find_spec(m) for m in ("onnxruntime", "tensorflow")),
    reason="Basic Pitch no está instalado")
TRUTH = [m for m, _, _ in MELODY]


def wait(app, condition, timeout=30):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    return condition()


@pytest.fixture
def melody_song(tmp_path):
    """Una melodía conocida (44,1 kHz, estéreo, centrada) guardada como canción."""
    audio, _ = make_melody(MELODY, sample_rate=44100)
    path = tmp_path / "melodia.wav"
    write_wav(path, np.stack([audio, audio], 1))
    return path


@pytest.fixture
def separated(melody_song, store):
    """La canción ya separada con el separador demo (la melodía cae en el stem 'vocals')."""
    SeparationService(store).separate_song(melody_song, FrequencyBandSeparator())
    return melody_song


@pytest.fixture
def service(store):
    return TranscriptionService(store, TranscriptionStore(store.root))


# ------------------------------------------------------------------------- servicio

@needs_ffmpeg
def test_transcribes_pitched_stems_and_drums_with_the_drum_transcriber(service, separated):
    events = []
    report = service.transcribe_song(separated, SimplePitchTranscriber(), progress=lambda f, m: events.append(f))
    assert set(report.stems) == {"bass", "other", "vocals", "drums"} and not report.skipped
    assert report.info["drum_transcriber"]["transcriber"] == "drums_dsp" and not report.from_cache
    assert report.stems["drums"].midi_path.is_file() and report.stems["drums"].notes_path.is_file()
    assert events == sorted(events) and events[-1] == 1.0

    vocals = report.stems["vocals"]
    assert vocals.midi_path.is_file() and vocals.notes_path.is_file() and vocals.note_count == len(TRUTH)
    notes = service.store.load_notes(service.store.load(report.song_id, report.separator_key,
                                                         report.transcriber_key).stems["vocals"])
    assert [n.pitch for n in notes] == TRUTH
    assert report.stems["bass"].note_count == 0                                         # la melodía no está en el bajo
    assert report.total_notes - report.stems["drums"].note_count == len(TRUTH)
    assert report.audio_seconds > 0 and report.realtime_factor >= 0 and report.info["system"]["python"]


@needs_ffmpeg
@needs_pretty_midi
def test_exported_midi_is_readable_and_matches(service, separated):
    report = service.transcribe_song(separated, SimplePitchTranscriber())
    from_midi = read_midi_notes(report.stems["vocals"].midi_path)
    assert [n.pitch for n in from_midi] == TRUTH


@needs_ffmpeg
def test_second_run_uses_the_cache_and_force_repeats(service, separated):
    first = service.transcribe_song(separated, SimplePitchTranscriber())
    assert service.transcribe_song(separated, SimplePitchTranscriber()).from_cache
    assert not service.transcribe_song(separated, SimplePitchTranscriber(), force=True).from_cache
    assert first.transcriber_key == "demo"


@needs_ffmpeg
def test_a_different_parameter_is_not_served_from_the_cache(service, separated):
    class Tunable(SimplePitchTranscriber):
        def __init__(self, onset): self.onset = onset
        def describe(self): return {**super().describe(), "onset_threshold": self.onset}

    assert not service.transcribe_song(separated, Tunable(0.5)).from_cache
    assert service.transcribe_song(separated, Tunable(0.5)).from_cache
    other = service.transcribe_song(separated, Tunable(0.7))
    assert not other.from_cache and other.transcriber_key == "demo-on70"


@needs_ffmpeg
def test_only_the_requested_stems_are_transcribed(service, separated):
    report = service.transcribe_song(separated, SimplePitchTranscriber(), stems=["vocals"])
    assert set(report.stems) == {"vocals"}


@needs_ffmpeg
def test_errors_are_explicit(service, melody_song, separated):
    other = melody_song.parent / "otra.wav"
    write_wav(other, np.zeros((44100, 2), np.float32))
    with pytest.raises(ValueError, match="separada"):
        service.transcribe_song(other, SimplePitchTranscriber())                       # nunca se separó
    with pytest.raises(ValueError, match="no está separada con"):
        service.transcribe_song(separated, SimplePitchTranscriber(), separator_key="scnet-scnet")
    with pytest.raises(ValueError, match="No hay pistas"):
        service.transcribe_song(separated, SimplePitchTranscriber(), stems=["violin"])      # ninguna de las pedidas existe
    with pytest.raises(FileNotFoundError):
        service.transcribe_song(melody_song.parent / "no_existe.wav", SimplePitchTranscriber())


@needs_ffmpeg
def test_cancel_saves_nothing(service, separated):
    with pytest.raises(TranscriptionCancelled):
        service.transcribe_song(separated, SimplePitchTranscriber(), is_cancelled=lambda: True)
    song_id = compute_song_id(separated)
    sep_key = service.stem_store.list_separations(song_id)[0]
    assert service.store.list_transcriptions(song_id, sep_key) == []


@needs_ffmpeg
@needs_basic_pitch
def test_basic_pitch_through_the_service(service, separated):
    from app.core.processors.transcription.basic_pitch_transcriber import BasicPitchTranscriber
    report = service.transcribe_song(separated, BasicPitchTranscriber())
    notes = service.store.load_notes(service.store.load(report.song_id, report.separator_key,
                                                         report.transcriber_key).stems["vocals"])
    assert [n.pitch for n in notes] == TRUTH and report.info["backend"] in ("ONNX", "TF", "TFLite", "CoreML")
    assert report.realtime_factor < 0.5                                                  # régimen permanente, sin arranque en frío
    assert report.info["load_seconds"] >= 0 and "load_seconds" in report.info


# -------------------------------------------------------------------------- controlador

@needs_ffmpeg
def test_controller_runs_in_the_background(qapp, service, separated):
    controller = TranscriptionController(service)
    progress, done, errors = [], [], []
    controller.progress.connect(lambda f, m: progress.append(f))
    controller.finished.connect(done.append)
    controller.failed.connect(errors.append)
    assert controller.start(separated, SimplePitchTranscriber())
    assert controller.start(separated, SimplePitchTranscriber()) is False                # ocupado
    assert wait(qapp, lambda: done or errors) and not errors
    assert done[0].total_notes == len(TRUTH) and progress[-1] == 1.0 and not controller.is_running


@needs_ffmpeg
def test_controller_reports_failures(qapp, service, tmp_path):
    controller = TranscriptionController(service)
    errors = []
    controller.failed.connect(errors.append)
    controller.start(tmp_path / "no_existe.wav", SimplePitchTranscriber())
    assert wait(qapp, lambda: errors) and "No existe" in errors[0]


# ---------------------------------------------------------------- biblioteca (estado)

@pytest.fixture
def library(qapp, store):
    lib = LibraryController(store, SeparationController(SeparationService(store)))
    yield lib
    lib.shutdown()


def record(signal):
    items = []
    signal.connect(lambda *args: items.append(args if len(args) > 1 else args[0]))
    return items


@needs_ffmpeg
def test_library_full_pipeline_separate_transcribe_export(qapp, library, melody_song, tmp_path):
    (entry,), _ = library.add_files([melody_song])
    wait(qapp, lambda: not library.is_resolving)
    notices, busy = record(library.notice), record(library.busy_changed)

    library.start_separation(entry.song, FrequencyBandSeparator())
    assert wait(qapp, lambda: entry.state == SongState.READY)
    assert entry.separator_key == "demo" and not entry.midi

    assert library.start_transcription(entry.song, SimplePitchTranscriber())
    assert entry.transcribing and library.is_busy
    assert wait(qapp, lambda: not entry.transcribing)
    assert set(entry.midi) == {"bass", "other", "vocals", "drums"} and entry.note_counts["vocals"] == len(TRUTH)
    assert any("Transcritas" in n for n in notices) and busy == [True, False, True, False]

    exported = library.export_midi(entry.song, tmp_path / "salida")
    assert sorted(p.name for p in exported) == [f"melodia - {s}.mid" for s in ("bass", "drums", "other", "vocals")]
    assert all(p.read_bytes().startswith(b"MThd") for p in exported)


@needs_ffmpeg
def test_library_refuses_to_transcribe_before_separating_or_while_busy(qapp, library, melody_song):
    problems = record(library.problem)
    (entry,), _ = library.add_files([melody_song])
    wait(qapp, lambda: not library.is_resolving)
    assert library.start_transcription(entry.song, SimplePitchTranscriber()) is False
    assert "separar" in problems[-1][0].lower() and not entry.transcribing

    class Slow(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            from app.core.processors.separation.base import SeparationCancelled
            for _ in range(300):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                time.sleep(0.01)

    library.start_separation(entry.song, Slow())
    assert library.start_transcription(entry.song, SimplePitchTranscriber()) is False   # ocupado separando
    library.cancel_job()
    wait(qapp, lambda: not library.is_busy)


@needs_ffmpeg
def test_library_cancel_transcription(qapp, library, melody_song):
    (entry,), _ = library.add_files([melody_song])
    wait(qapp, lambda: not library.is_resolving)
    library.start_separation(entry.song, FrequencyBandSeparator())
    wait(qapp, lambda: entry.state == SongState.READY)

    class Slow(SimplePitchTranscriber):
        def transcribe(self, audio, sample_rate, progress=None, is_cancelled=None, stem=None):
            for _ in range(500):
                if is_cancelled and is_cancelled():
                    raise TranscriptionCancelled()
                time.sleep(0.01)

    library.start_transcription(entry.song, Slow())
    time.sleep(0.3)
    library.cancel_job()
    assert wait(qapp, lambda: not entry.transcribing) and not entry.midi and entry.state == SongState.READY


@needs_ffmpeg
def test_library_recognises_midi_from_a_previous_session(qapp, store, melody_song):
    first = LibraryController(store, SeparationController(SeparationService(store)))
    (e1,), _ = first.add_files([melody_song])
    first.start_separation(e1.song, FrequencyBandSeparator())
    wait(qapp, lambda: e1.state == SongState.READY)
    first.start_transcription(e1.song, SimplePitchTranscriber())
    assert wait(qapp, lambda: e1.midi)
    first.shutdown()

    second = LibraryController(store, SeparationController(SeparationService(store)))
    (e2,), _ = second.add_files([melody_song])
    assert wait(qapp, lambda: e2.state == SongState.READY and e2.midi)
    assert e2.note_counts == e1.note_counts
    second.shutdown()


@needs_ffmpeg
def test_export_without_midi_explains_why(qapp, library, melody_song, tmp_path):
    problems = record(library.problem)
    (entry,), _ = library.add_files([melody_song])
    assert library.export_midi(entry.song, tmp_path / "x") == [] and "MIDI" in problems[-1][0]
