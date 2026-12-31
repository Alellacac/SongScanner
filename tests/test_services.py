import subprocess
import time

import numpy as np

from app.core.audio.audio_engine import AudioEngine
from app.core.audio.wav import write_wav
from app.core.processors.separation.base import SeparationCancelled
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.core.processors.separation.registry import get_separator, release_separators
from app.services.separation_controller import SeparationController
from app.services.separation_service import SeparationService
from app.services.track_loader import TrackLoader
from conftest import make_mix, needs_ffmpeg


def wait(app, condition, timeout=20):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    return condition()


# ------------------------------------------------------------ separadores reutilizados

def test_get_separator_returns_the_same_instance_for_the_same_options():
    release_separators()
    a, b = get_separator("demo"), get_separator("demo")
    assert a is b
    release_separators()
    assert get_separator("demo") is not a                           # tras liberar, se crea uno nuevo


def test_release_separators_unloads_them():
    class Spy(FrequencyBandSeparator):
        unloaded = 0
        def unload(self): Spy.unloaded += 1
    import app.core.processors.separation.registry as reg
    release_separators()
    reg._REGISTRY["spy"] = Spy
    try:
        get_separator("spy"); release_separators()
        assert Spy.unloaded == 1
    finally:
        reg._REGISTRY.pop("spy")


# ---------------------------------------------------------------- cierre ordenado

@needs_ffmpeg
def test_shutdown_cancels_and_waits_for_the_worker(qapp, tmp_path, store, song_wav):
    class Slow(FrequencyBandSeparator):
        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            for _ in range(1000):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                time.sleep(0.01)
            return super().separate(audio, sample_rate)

    controller = SeparationController(SeparationService(store))
    controller.start(song_wav, Slow())
    time.sleep(0.2)
    started = time.monotonic()
    assert controller.shutdown(5000) is True
    assert time.monotonic() - started < 2.0                          # no espera a que acabe el trabajo entero


# ------------------------------------------------------------------ cargador de pistas

@needs_ffmpeg
def test_loader_uses_memmap_for_wav_and_int16_for_the_rest(qapp, tmp_path):
    wav = tmp_path / "stem.wav"
    write_wav(wav, make_mix(2.0))
    flac = tmp_path / "original.flac"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), str(flac)], check=True)

    engine = AudioEngine()
    loader = TrackLoader(engine)
    done = []
    loader.batch_finished.connect(done.append)
    loader.load_batch([("mix", "Original", flac), ("bass", "Bajo", wav)])
    assert wait(qapp, lambda: done)

    tracks = {t.id: t for t in engine.tracks}
    assert [t.id for t in engine.tracks] == ["mix", "bass"]          # el orden pedido, no el de llegada
    assert isinstance(tracks["bass"].data, np.memmap) and tracks["bass"].data.dtype == np.int16
    assert tracks["mix"].data.dtype == np.int16 and not isinstance(tracks["mix"].data, np.memmap)
    # ambas suenan igual que el original (salvo la cuantización)
    np.testing.assert_allclose(tracks["mix"].data.astype(np.float32), tracks["bass"].data.astype(np.float32), atol=2)


@needs_ffmpeg
def test_loader_reports_failures_but_still_loads_the_rest(qapp, tmp_path):
    wav = tmp_path / "ok.wav"; write_wav(wav, make_mix(1.0))
    bad = tmp_path / "roto.mp3"; bad.write_bytes(b"\0" * 2048)
    engine = AudioEngine()
    loader = TrackLoader(engine)
    failed, done = [], []
    loader.failed.connect(lambda tid, msg: failed.append(tid))
    loader.batch_finished.connect(done.append)
    loader.load_batch([("good", "Bien", wav), ("bad", "Mal", bad)])
    assert wait(qapp, lambda: done)
    assert done == [1] and failed == ["bad"] and [t.id for t in engine.tracks] == ["good"]
