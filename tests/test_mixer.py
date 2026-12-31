import numpy as np
import pytest

from app.core.audio.mixer import Mixer, to_int16

SR = 44100


def tone(freq: float, seconds: float = 1.0, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def peak_freq(block: np.ndarray) -> float:
    spectrum = np.abs(np.fft.rfft(block[:, 0]))
    return np.fft.rfftfreq(len(block), 1 / SR)[spectrum.argmax()]


def test_mono_becomes_stereo():
    m = Mixer()
    track = m.add_track("a", "A", tone(440))
    assert track.data.shape == (SR, 2)


def test_tracks_are_summed_and_synchronized():
    m = Mixer()
    a, b = tone(440, amp=0.25), tone(440, amp=0.25)
    m.add_track("a", "A", a)
    m.add_track("b", "B", b)
    out = m.render(1000)
    np.testing.assert_allclose(out[:, 0], a[:1000] + b[:1000], atol=1e-6)


def test_mute_removes_a_track():
    m = Mixer()
    m.add_track("a", "A", tone(440))
    m.add_track("b", "B", tone(880))
    m.set_muted("b", True)
    m.render(4410)                      # deja pasar la rampa
    out = m.render(8192)
    assert abs(peak_freq(out) - 440) < 10


def test_solo_silences_the_rest():
    m = Mixer()
    m.add_track("a", "A", tone(440))
    m.add_track("b", "B", tone(880))
    m.set_solo("b", True)
    m.render(4410)
    out = m.render(8192)
    assert abs(peak_freq(out) - 880) < 10


def test_gain_changes_are_ramped_not_stepped():
    m = Mixer()
    m.add_track("a", "A", np.full(SR, 0.8, dtype=np.float32))
    m.render(100)                       # ganancia = 1
    m.set_muted("a", True)
    out = m.render(1000)
    steps = np.abs(np.diff(out[:, 0]))
    assert steps.max() < 0.01           # sin salto brusco (click)
    assert out[-1, 0] < 0.01            # y termina en silencio


def test_seek_and_end_of_track():
    m = Mixer()
    m.add_track("a", "A", tone(440, 1.0))
    m.seek(SR - 10)
    out = m.render(100)
    assert len(out) == 10
    assert m.at_end


def test_different_lengths_use_longest():
    m = Mixer()
    m.add_track("a", "A", tone(440, 1.0))
    m.add_track("b", "B", tone(440, 2.0))
    assert m.length == 2 * SR


def test_clipping_is_limited():
    m = Mixer()
    for i in range(4):
        m.add_track(str(i), str(i), np.full(1000, 0.9, dtype=np.float32))
    out = m.render(1000)
    assert out.max() <= 1.0
    assert to_int16(out).max() == 32767


def test_duplicate_id_rejected():
    m = Mixer()
    m.add_track("a", "A", tone(440))
    with pytest.raises(ValueError):
        m.add_track("a", "A", tone(440))
