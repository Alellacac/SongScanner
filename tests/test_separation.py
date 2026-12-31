import os
import threading
import time

import numpy as np
import pytest

from app.core.audio.decoder import SAMPLE_RATE, decode_audio
from app.core.processors.separation.base import SeparationCancelled
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.core.processors.separation.registry import available_separators, create_separator
from app.core.storage.stem_store import compute_song_id, separator_key
from app.services.separation_service import SeparationService
from conftest import needs_ffmpeg


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


# ----------------------------------------------------------------- separador demo

def test_demo_stems_sum_to_the_mix(mix):
    stems = FrequencyBandSeparator().separate(mix, SAMPLE_RATE)
    np.testing.assert_allclose(sum(stems.values()), mix, atol=1e-4)


def test_demo_energy_lands_in_the_expected_stems(mix):
    s = FrequencyBandSeparator().separate(mix, SAMPLE_RATE)
    # amplitud RMS esperada de cada componente: A / sqrt(2)
    assert rms(s["bass"]) == pytest.approx(0.30 / 2 ** 0.5, rel=0.05)
    assert rms(s["drums"]) == pytest.approx(0.10 / 2 ** 0.5, rel=0.05)
    assert rms(s["vocals"]) == pytest.approx(0.20 / 2 ** 0.5, rel=0.05)
    assert rms(s["other"]) == pytest.approx(0.20 / 2 ** 0.5, rel=0.05)


def test_demo_progress_is_monotonic_and_ends_at_one(mix):
    events = []
    FrequencyBandSeparator().separate(mix, SAMPLE_RATE, progress=lambda f, m: events.append(f))
    assert events == sorted(events) and events[-1] == 1.0


def test_demo_can_be_cancelled(mix):
    calls = {"n": 0}

    def cancel_after_two():
        calls["n"] += 1
        return calls["n"] > 2

    with pytest.raises(SeparationCancelled):
        FrequencyBandSeparator().separate(mix, SAMPLE_RATE, is_cancelled=cancel_after_two)


def test_demo_rejects_bad_input():
    with pytest.raises(ValueError):
        FrequencyBandSeparator().separate(np.zeros((100, 1), np.float32), SAMPLE_RATE)


# ----------------------------------------------------------------------- almacén

def test_song_id_depends_on_content_not_name(tmp_path):
    a, b, c = tmp_path / "a.bin", tmp_path / "otro_nombre.bin", tmp_path / "c.bin"
    a.write_bytes(b"x" * 5000); b.write_bytes(b"x" * 5000); c.write_bytes(b"y" * 5000)
    assert compute_song_id(a) == compute_song_id(b) != compute_song_id(c)


def test_store_roundtrip(store, mix):
    stems = {"bass": mix * 0.5, "vocals": mix * 0.1}
    store.save("abc123", "demo", stems, {"separator": "demo"})
    loaded = store.load("abc123", "demo")
    assert set(loaded.stems) == {"bass", "vocals"}
    assert all(p.is_file() for p in loaded.stems.values())
    assert store.list_separations("abc123") == ["demo"]


def test_store_save_is_atomic(store, mix):
    bad = {"bass": mix, "vocals": np.zeros((10, 5), np.float32)}     # el segundo falla al escribir
    with pytest.raises(ValueError):
        store.save("abc123", "demo", bad, {})
    assert store.load("abc123", "demo") is None
    leftovers = [p for p in (store.root / "abc123" / "stems").glob("*")] if (store.root / "abc123" / "stems").exists() else []
    assert leftovers == []                                            # ni carpeta final ni temporal


def test_store_rejects_path_traversal(store, mix):
    with pytest.raises(ValueError):
        store.save("abc123", "demo", {"../../escape": mix}, {})
    with pytest.raises(ValueError):
        store.separation_dir("../x", "demo")


def test_store_ignores_damaged_results(store, mix):
    saved = store.save("abc123", "demo", {"bass": mix}, {})
    next(iter(saved.stems.values())).unlink()
    assert store.load("abc123", "demo") is None


def test_separator_key():
    assert separator_key({"separator": "scnet", "model": "scnet"}) == "scnet-scnet"
    assert separator_key({"separator": "demo"}) == "demo"


# ---------------------------------------------------------------------- servicio

@needs_ffmpeg
def test_service_separates_saves_and_reuses_cache(song_wav, store, mix):
    service = SeparationService(store)
    sep = FrequencyBandSeparator()
    events = []

    first = service.separate_song(song_wav, sep, progress=lambda f, m: events.append(f))
    assert not first.from_cache
    assert set(first.stems) == {"drums", "bass", "other", "vocals"}
    assert events == sorted(events) and events[-1] == 1.0
    assert first.audio_seconds == pytest.approx(3.0, abs=0.01)
    assert first.realtime_factor >= 0 and first.info["system"]["python"]

    # los stems guardados, decodificados otra vez, siguen sumando la mezcla (tolerancia: WAV de 16 bits)
    total = sum(decode_audio(p) for p in first.stems.values())
    np.testing.assert_allclose(total, mix, atol=5e-3)

    second = service.separate_song(song_wav, sep)
    assert second.from_cache and second.stems == first.stems

    forced = service.separate_song(song_wav, sep, force=True)
    assert not forced.from_cache


@needs_ffmpeg
def test_service_cancel_leaves_nothing_behind(song_wav, store):
    service = SeparationService(store)
    with pytest.raises(SeparationCancelled):
        service.separate_song(song_wav, FrequencyBandSeparator(), is_cancelled=lambda: True)
    assert store.list_separations(compute_song_id(song_wav)) == []


def test_service_missing_file(store, tmp_path):
    with pytest.raises(FileNotFoundError):
        SeparationService(store).separate_song(tmp_path / "no_existe.wav", FrequencyBandSeparator())


@needs_ffmpeg
def test_service_rejects_a_separator_that_returns_garbage(song_wav, store):
    class Broken(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            out = super().separate(audio, sample_rate)
            out["bass"][0, 0] = np.nan
            return out

    with pytest.raises(RuntimeError, match="no válidos"):
        SeparationService(store).separate_song(song_wav, Broken())
    assert store.list_separations(compute_song_id(song_wav)) == []


# ------------------------------------------------------------- controlador (Qt)

def _wait(app, condition, timeout=20):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    return condition()



@needs_ffmpeg
def test_controller_runs_in_background_and_reports(qapp, song_wav, store):
    from app.services.separation_controller import SeparationController
    controller = SeparationController(SeparationService(store))
    progress, done, errors = [], [], []
    controller.progress.connect(lambda f, m: progress.append(f))
    controller.finished.connect(done.append)
    controller.failed.connect(errors.append)

    main_thread = threading.get_ident()
    assert controller.start(song_wav, FrequencyBandSeparator()) is True
    assert controller.is_running
    assert controller.start(song_wav, FrequencyBandSeparator()) is False        # ocupado

    assert _wait(qapp, lambda: done or errors), "la separación no terminó"
    assert not errors and done[0].stems
    assert progress and progress[-1] == 1.0
    assert not controller.is_running
    assert threading.get_ident() == main_thread


@needs_ffmpeg
def test_controller_cancel_and_restart(qapp, song_wav, store):
    from app.services.separation_controller import SeparationController

    class Slow(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            for i in range(200):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                time.sleep(0.01)
            return super().separate(audio, sample_rate)

    controller = SeparationController(SeparationService(store))
    cancelled, done = [], []
    controller.cancelled.connect(lambda: cancelled.append(1))
    controller.finished.connect(done.append)

    controller.start(song_wav, Slow())
    time.sleep(0.2)
    controller.cancel()
    assert _wait(qapp, lambda: cancelled), "no se canceló"
    assert not controller.is_running and not done

    # tras cancelar se puede volver a lanzar
    controller.start(song_wav, FrequencyBandSeparator())
    assert _wait(qapp, lambda: done)


@needs_ffmpeg
def test_controller_reports_failures_as_a_signal(qapp, tmp_path, store):
    from app.services.separation_controller import SeparationController
    controller = SeparationController(SeparationService(store))
    errors = []
    controller.failed.connect(errors.append)
    controller.start(tmp_path / "no_existe.wav", FrequencyBandSeparator())
    assert _wait(qapp, lambda: errors)
    assert "No existe" in errors[0]


# ----------------------------------------------- mejoras del almacén (revisión de código)

def test_separator_key_includes_parameters_that_change_the_result():
    base = {"separator": "scnet", "model": "scnet", "shifts": 1, "overlap": 0.25, "segment": None}
    assert separator_key(base) == "scnet-scnet"                       # por defecto: sin sufijo (clave de siempre)
    assert separator_key({**base, "shifts": 0}) == "scnet-scnet"       # shifts=0 equivale a 1 en SCNet
    assert separator_key({**base, "shifts": 2}) == "scnet-scnet-s2"
    assert separator_key({**base, "overlap": 0.5}) == "scnet-scnet-o50"
    assert separator_key({**base, "segment": 7.5}) == "scnet-scnet-g7_5"
    assert separator_key({**base, "device": "cuda", "weights": "local"}) == "scnet-scnet"   # no afectan al resultado
    keys = {separator_key({**base, "shifts": s, "overlap": o}) for s in (1, 2) for o in (0.25, 0.5)}
    assert len(keys) == 4 and all(k.replace("-", "").replace("_", "").isalnum() for k in keys)


@needs_ffmpeg
def test_a_different_parameter_is_not_served_from_the_cache(song_wav, store):
    class Tunable(FrequencyBandSeparator):
        def __init__(self, shifts): self.shifts = shifts
        def describe(self): return {**super().describe(), "model": "x", "shifts": self.shifts}

    service = SeparationService(store)
    assert not service.separate_song(song_wav, Tunable(1)).from_cache
    assert service.separate_song(song_wav, Tunable(1)).from_cache
    assert not service.separate_song(song_wav, Tunable(2)).from_cache     # antes devolvía lo de shifts=1


def test_song_id_is_cached_by_stat_and_recomputed_when_the_file_changes(tmp_path, monkeypatch):
    f = tmp_path / "a.bin"; f.write_bytes(b"x" * 5000)
    first = compute_song_id(f)
    monkeypatch.setattr("builtins.open", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no debe releer el archivo")))
    assert compute_song_id(f) == first                                    # sin abrir el archivo
    monkeypatch.undo()
    f.write_bytes(b"y" * 5000)                                            # cambia el contenido (y la fecha)
    assert compute_song_id(f) != first
    with pytest.raises(FileNotFoundError):
        compute_song_id(tmp_path / "no_existe.bin")


def test_replacing_results_keeps_the_old_ones_if_the_swap_fails(store, mix, monkeypatch):
    store.save("abc123", "demo", {"bass": mix * 0.5}, {"version": 1})
    real_replace = os.replace
    calls = {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:                                               # falla al colocar el nuevo
            raise OSError("disco lleno")
        return real_replace(src, dst)

    monkeypatch.setattr("os.replace", flaky)
    with pytest.raises(OSError):
        store.save("abc123", "demo", {"bass": mix, "vocals": mix}, {"version": 2})
    monkeypatch.undo()

    kept = store.load("abc123", "demo")
    assert kept is not None and kept.info["version"] == 1 and set(kept.stems) == {"bass"}
    leftovers = [p.name for p in (store.root / "abc123" / "stems").iterdir()]
    assert leftovers == ["demo"]                                          # sin carpetas temporales ni .old


def test_replacing_results_succeeds_and_cleans_up(store, mix):
    store.save("abc123", "demo", {"bass": mix}, {"version": 1})
    store.save("abc123", "demo", {"bass": mix, "vocals": mix}, {"version": 2})
    assert store.load("abc123", "demo").info["version"] == 2
    assert [p.name for p in (store.root / "abc123" / "stems").iterdir()] == ["demo"]


def test_disk_usage(store, mix):
    assert store.disk_usage() == 0
    store.save("abc123", "demo", {"bass": mix}, {})
    store.save("def456", "demo", {"bass": mix, "vocals": mix}, {})
    one, two = store.disk_usage("abc123"), store.disk_usage("def456")
    assert one > 0 and two > one and store.disk_usage() == one + two
    assert store.disk_usage("abc123", "demo") <= one


# ------------------------------------------------------------------ listado de la biblioteca

def test_list_songs_returns_processed_songs_sorted_and_skips_damaged(store, mix, tmp_path):
    src = tmp_path / "Zeta.wav"
    store.write_song_meta("bbbb", "Zeta", src, 12.5)
    store.save("bbbb", "demo", {"bass": mix}, {})
    store.save("bbbb", "scnet-scnet", {"bass": mix}, {})
    store.write_song_meta("aaaa", "alfa", tmp_path / "alfa.wav", None)
    store.save("aaaa", "demo", {"bass": mix}, {})
    store.write_song_meta("cccc", "sin resultados", tmp_path / "x.wav", 1.0)          # sin stems: no aparece
    (store.root / "dddd").mkdir()                                                    # carpeta vacía: se ignora
    (store.root / "no valido!").mkdir()                                              # nombre no seguro: se ignora

    songs = store.list_songs()
    assert [s.title for s in songs] == ["alfa", "Zeta"]                              # por título, sin distinguir mayúsculas
    zeta = songs[1]
    assert zeta.song_id == "bbbb" and zeta.duration == 12.5
    assert zeta.separations == ["scnet-scnet", "demo"]                           # las reales primero
    assert zeta.source_path == src and not zeta.source_exists
    src.write_bytes(b"x")
    assert store.list_songs()[1].source_exists


def test_list_songs_on_an_empty_or_missing_library(store, tmp_path):
    assert store.list_songs() == []
    from app.core.storage.stem_store import StemStore
    assert StemStore(tmp_path / "no_existe").list_songs() == []
