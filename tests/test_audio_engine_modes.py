import threading

import numpy as np

from app.core.audio.audio_engine import BYTES_PER_FRAME, AudioEngine
from app.core.audio.mixer import to_int16


def _engine(qapp, mode="pull", seconds=1.0):
    engine = AudioEngine(mode=mode)
    t = np.arange(int(44100 * seconds)) / 44100
    tone = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    engine.add_track("a", "a", tone)
    return engine, tone


def test_default_mode_is_pull_and_env_can_select_push(qapp, monkeypatch):
    assert AudioEngine()._mode == "pull"
    monkeypatch.setenv("SONGSCANNER_AUDIO_MODE", "push")
    assert AudioEngine()._mode == "push"
    assert AudioEngine(mode="otra-cosa")._mode == "pull"          # valor desconocido -> pull


def test_pull_device_returns_the_mixed_audio_and_advances_the_cursor(qapp):
    engine, tone = _engine(qapp)
    data = engine._device_for_tests().readData(1000 * BYTES_PER_FRAME)
    assert len(data) == 1000 * BYTES_PER_FRAME
    got = np.frombuffer(data, dtype=np.int16).reshape(-1, 2)
    assert np.array_equal(got[:, 0], to_int16(tone[:1000, None])[:, 0])
    assert engine._mixer.position == 1000


def test_pull_device_returns_what_is_left_at_the_end_then_nothing(qapp):
    engine, _ = _engine(qapp, seconds=0.01)                       # 441 frames
    device = engine._device_for_tests()
    assert len(device.readData(10_000 * BYTES_PER_FRAME)) == 441 * BYTES_PER_FRAME
    assert device.readData(1000 * BYTES_PER_FRAME) == b""
    assert device.bytesAvailable() == 0                            # al final no hay más datos


def test_audio_thread_and_main_thread_can_use_the_mixer_at_the_same_time(qapp):
    engine, _ = _engine(qapp, seconds=30.0)
    device = engine._device_for_tests()
    errors, stop = [], threading.Event()

    def audio_thread():
        try:
            while not stop.is_set():
                if len(device.readData(441 * BYTES_PER_FRAME)) == 0:
                    engine._mixer.seek(0)
        except Exception as exc:                                   # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=audio_thread)
    thread.start()
    try:
        silence = np.zeros(44100, dtype=np.float32)
        for i in range(300):                                       # cambios que antes podían romper el render
            engine.add_track(f"x{i}", "x", silence)
            engine.set_volume("a", (i % 10) / 10)
            engine.set_muted("a", i % 2 == 0)
            engine.set_solo("a", i % 3 == 0)
            engine.set_master_volume(1.0)
            engine.remove_track(f"x{i}")
    finally:
        stop.set()
        thread.join(5)
    assert errors == []


def test_position_without_a_sink_is_the_cursor(qapp):
    engine, _ = _engine(qapp)
    engine._device_for_tests().readData(441 * BYTES_PER_FRAME)
    assert engine.position == 0.01         # sin sink no hay buffer que descontar: la posición es el cursor
