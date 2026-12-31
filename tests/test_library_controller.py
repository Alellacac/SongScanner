"""El estado de la biblioteca vive en LibraryController, no en los widgets: se prueba sin interfaz."""
import time

import pytest

from app.core.audio.wav import write_wav
from app.core.processors.separation.base import SeparationCancelled
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.services.library_controller import LibraryController, SongState
from app.services.separation_controller import SeparationController
from app.services.separation_service import SeparationService
from conftest import make_mix, needs_ffmpeg


def wait(app, condition, timeout=20):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    return condition()


@pytest.fixture
def library(qapp, store):
    lib = LibraryController(store, SeparationController(SeparationService(store)))
    yield lib
    lib.shutdown()


def record(signal):
    """Guarda lo emitido: un valor si la señal tiene un argumento, una tupla si tiene varios."""
    items = []
    signal.connect(lambda *args: items.append(args if len(args) > 1 else args[0]))
    return items


def test_add_files_reports_errors_and_duplicates(qapp, library, song_wav, tmp_path):
    bad = tmp_path / "notas.txt"; bad.write_text("no es audio")
    added, errors = library.add_files([song_wav, bad, tmp_path / "no_existe.wav"])
    assert [e.song.title for e in added] == [song_wav.stem] and len(errors) == 2
    assert added[0].state == SongState.IDLE

    again, errors2 = library.add_files([song_wav])
    assert again == [] and "Ya estaba" in errors2[0]
    assert wait(qapp, lambda: not library.is_resolving)


@needs_ffmpeg
def test_id_and_duration_are_resolved_in_the_background(qapp, library, song_wav):
    changed = record(library.entry_changed)
    (entry,), _ = library.add_files([song_wav])
    assert entry.song_id is None and entry.audio_seconds is None        # al importar no se ha leído nada aún
    assert wait(qapp, lambda: not library.is_resolving)
    assert entry.song_id and len(entry.song_id) == 16
    assert entry.audio_seconds == pytest.approx(3.0, abs=0.05) and entry.song.duration == entry.audio_seconds
    assert changed and changed[-1] is entry


@needs_ffmpeg
def test_separation_lifecycle_states(qapp, library, song_wav):
    (entry,), _ = library.add_files([song_wav])
    wait(qapp, lambda: not library.is_resolving)
    states, busy, notices = [], record(library.busy_changed), record(library.notice)
    library.entry_changed.connect(lambda e: states.append((e.state, round(e.progress, 1))))

    assert library.start_separation(entry.song, FrequencyBandSeparator())
    assert entry.state == SongState.SEPARATING and library.is_separating
    assert wait(qapp, lambda: entry.state == SongState.READY)

    assert [s for s, _ in states][0] == SongState.SEPARATING and states[-1][0] == SongState.READY
    progress = [p for s, p in states if s == SongState.SEPARATING]
    assert progress == sorted(progress)
    assert set(entry.stems) == {"drums", "bass", "other", "vocals"} and entry.placeholder
    assert busy == [True, False] and notices and "Separada" in notices[0]


@needs_ffmpeg
def test_cancel_returns_to_the_previous_state(qapp, library, song_wav):
    class Slow(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            for _ in range(500):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                time.sleep(0.01)

    (entry,), _ = library.add_files([song_wav])
    library.start_separation(entry.song, Slow())
    time.sleep(0.3)
    library.cancel_separation()
    assert wait(qapp, lambda: entry.state == SongState.IDLE)            # sin stems previos: vuelve a "sin separar"
    assert not library.is_separating


@needs_ffmpeg
def test_failures_are_reported_and_leave_the_song_in_error(qapp, library, song_wav):
    class Broken(FrequencyBandSeparator):
        def separate(self, *a, **k):
            raise RuntimeError("el modelo se rompió")

    problems = record(library.problem)
    (entry,), _ = library.add_files([song_wav])
    library.start_separation(entry.song, Broken())
    assert wait(qapp, lambda: entry.state == SongState.ERROR)
    assert entry.error == "el modelo se rompió" and "No se pudo separar" in problems[0][0]


@needs_ffmpeg
def test_cannot_start_two_separations_at_once(qapp, library, tmp_path, song_wav):
    class Slow(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            for _ in range(300):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                time.sleep(0.01)

    other = tmp_path / "otra.wav"; write_wav(other, make_mix(1.0))
    (a, b), _ = library.add_files([song_wav, other])
    problems = record(library.problem)
    assert library.start_separation(a.song, Slow())
    assert library.start_separation(b.song, FrequencyBandSeparator()) is False
    assert problems and "en curso" in problems[0][0]
    assert b.state == SongState.IDLE                                    # la segunda no cambió de estado
    library.cancel_separation()
    wait(qapp, lambda: not library.is_separating)


def test_a_deleted_file_is_marked_missing_and_reported(qapp, library, song_wav):
    problems = record(library.problem)
    (entry,), _ = library.add_files([song_wav])
    wait(qapp, lambda: not library.is_resolving)
    song_wav.unlink()

    assert library.start_separation(entry.song, FrequencyBandSeparator()) is False
    assert entry.state == SongState.MISSING and "ya no está" in problems[0][1]
    assert library.playback_sources(entry.song) is None


@needs_ffmpeg
def test_results_of_a_previous_session_are_recognised(qapp, store, song_wav):
    first = LibraryController(store, SeparationController(SeparationService(store)))
    (e1,), _ = first.add_files([song_wav])
    first.start_separation(e1.song, FrequencyBandSeparator())
    assert wait(qapp, lambda: e1.state == SongState.READY)
    first.shutdown()

    second = LibraryController(store, SeparationController(SeparationService(store)))   # "reabrir la app"
    (e2,), _ = second.add_files([song_wav])
    assert wait(qapp, lambda: e2.state == SongState.READY)
    assert set(e2.stems) == set(e1.stems) and e2.audio_seconds == pytest.approx(3.0, abs=0.05)
    second.shutdown()


@needs_ffmpeg
def test_playback_sources_are_the_original_plus_the_stems(qapp, library, song_wav):
    (entry,), _ = library.add_files([song_wav])
    assert list(library.playback_sources(entry.song)) == ["mix"]         # aún sin separar: solo la original
    library.start_separation(entry.song, FrequencyBandSeparator())
    assert wait(qapp, lambda: entry.state == SongState.READY)
    sources = library.playback_sources(entry.song)
    assert list(sources) == ["mix", "drums", "bass", "other", "vocals"] and sources["mix"] == song_wav.resolve()
