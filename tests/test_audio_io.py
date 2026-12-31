import os
import subprocess
import sys
import wave

import numpy as np
import pytest

from app.core.audio.decoder import SAMPLE_RATE, decode_audio, probe_duration
from app.core.audio.mixer import Mixer
from app.core.audio.wav import open_wav_int16, write_wav
from conftest import make_mix, needs_ffmpeg


@pytest.fixture
def wav_path(tmp_path):
    path = tmp_path / "a.wav"
    write_wav(path, make_mix(2.0))
    return path


# ------------------------------------------------------------------- memmap de WAV

def test_open_wav_int16_is_a_memmap_with_the_same_samples(wav_path):
    data = open_wav_int16(wav_path)
    assert isinstance(data, np.memmap) and data.dtype == np.int16 and data.shape == (2 * SAMPLE_RATE, 2)
    expected = np.rint(np.clip(make_mix(2.0), -1, 1) * 32767).astype(np.int16)
    np.testing.assert_array_equal(np.asarray(data), expected)


def test_open_wav_int16_rejects_other_formats(tmp_path):
    mono = tmp_path / "mono.wav"
    with wave.open(str(mono), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SAMPLE_RATE); w.writeframes(b"\0\0" * 1000)
    rate = tmp_path / "48k.wav"
    with wave.open(str(rate), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b"\0\0\0\0" * 1000)
    junk = tmp_path / "x.wav"; junk.write_bytes(b"esto no es un wav")
    empty = tmp_path / "e.wav"; empty.write_bytes(b"")
    for path in (mono, rate, junk, empty, tmp_path / "no_existe.wav"):
        assert open_wav_int16(path) is None


def test_open_wav_int16_survives_a_truncated_file(wav_path):
    size = wav_path.stat().st_size
    with open(wav_path, "r+b") as f:
        f.truncate(size - 1001)                                   # corta a mitad de un frame
    data = open_wav_int16(wav_path)
    assert data is not None and len(data) < 2 * SAMPLE_RATE


# ---------------------------------------------------------- mezclador con int16/memmap

def test_mixer_int16_matches_float32(wav_path):
    f32 = make_mix(2.0)
    a, b = Mixer(), Mixer()
    a.add_track("t", "t", f32)
    b.add_track("t", "t", open_wav_int16(wav_path))
    out_a, out_b = a.render(30000), b.render(30000)
    np.testing.assert_allclose(out_a, out_b, atol=2e-4)           # solo difiere la cuantización a 16 bits


def test_mixer_keeps_int16_without_copying(wav_path):
    memmap = open_wav_int16(wav_path)
    track = Mixer().add_track("t", "t", memmap)
    assert track.data is memmap and track.data.dtype == np.int16


def test_mixer_does_not_touch_muted_tracks(wav_path):
    class Spy(np.ndarray):
        reads = 0
        def __getitem__(self, item):
            Spy.reads += 1
            return super().__getitem__(item)
    spy = np.asarray(open_wav_int16(wav_path)).view(Spy)
    m = Mixer(); m.add_track("t", "t", spy); m.set_muted("t", True)
    m.render(10); Spy.reads = 0
    m.render(1000)
    assert Spy.reads == 0                                         # ni una lectura: con memmap, ni una página de disco


def test_mixer_mono_int16_is_converted():
    mono = (np.sin(np.linspace(0, 50, 5000)) * 20000).astype(np.int16)
    t = Mixer().add_track("m", "m", mono)
    assert t.data.shape == (5000, 2) and t.data.dtype == np.float32 and abs(t.data).max() <= 1.0


# --------------------------------------------------------------- rampa y fade-in

def test_gain_ramp_speed_does_not_depend_on_block_size():
    def render_in_blocks(block):
        m = Mixer(); m.add_track("a", "a", np.full(20000, 0.5, np.float32))
        m.render(10); m.set_muted("a", True)
        out = np.concatenate([m.render(block) for _ in range(2000 // block)])
        return out[:, 0]
    small, large = render_in_blocks(50), render_in_blocks(1000)
    np.testing.assert_allclose(small, large, atol=1e-6)           # misma curva con bloques de 50 o de 1000
    assert small[-1] == 0.0 and np.abs(np.diff(small)).max() < 0.5 / 400


def test_seek_fades_in_to_avoid_a_click():
    m = Mixer(); m.add_track("a", "a", np.full(10000, 0.8, np.float32))
    m.seek(5000)
    out = m.render(400)[:, 0]
    assert out[0] == 0.0 and out[60] < out[120] <= 0.8 and out[300] == pytest.approx(0.8)
    assert m.render(10)[0, 0] == pytest.approx(0.8)               # el fade solo ocurre una vez


def test_internal_cursor_correction_has_no_fade():
    m = Mixer(); m.add_track("a", "a", np.full(10000, 0.8, np.float32))
    m.render(1000)
    m.seek(900, fade=False)
    assert m.render(10)[0, 0] == pytest.approx(0.8)


# ------------------------------------------------------------------- decodificador

@needs_ffmpeg
def test_decode_int16_and_float32_agree(wav_path):
    f = decode_audio(wav_path)
    i = decode_audio(wav_path, dtype=np.int16)
    assert f.dtype == np.float32 and i.dtype == np.int16 and f.shape == i.shape
    np.testing.assert_allclose(f, i.astype(np.float32) / 32768, atol=2e-4)


@needs_ffmpeg
def test_decode_rejects_bad_dtype_and_missing_file(wav_path, tmp_path):
    with pytest.raises(ValueError):
        decode_audio(wav_path, dtype=np.float64)
    with pytest.raises(FileNotFoundError):
        decode_audio(tmp_path / "no.wav")


@needs_ffmpeg
def test_decode_reports_ffmpeg_errors(tmp_path):
    broken = tmp_path / "roto.mp3"
    broken.write_bytes(b"\x00" * 4096)
    with pytest.raises(RuntimeError, match="FFmpeg"):
        decode_audio(broken)


@needs_ffmpeg
def test_probe_duration(wav_path, tmp_path):
    assert probe_duration(wav_path) == pytest.approx(2.0, abs=0.05)
    assert probe_duration(tmp_path / "no_existe.wav") is None
    (tmp_path / "x.wav").write_bytes(b"basura")
    assert probe_duration(tmp_path / "x.wav") is None


@needs_ffmpeg
def test_decode_memory_peak_is_close_to_the_audio_size(tmp_path):
    """
    Regresión: la versión anterior necesitaba ~2x el tamaño del audio. Se mide con tracemalloc en un
    proceso nuevo (ru_maxrss no sirve: un proceso hijo hereda el pico de memoria de su padre).
    """
    big = tmp_path / "grande.wav"
    t = np.arange(SAMPLE_RATE * 120) / SAMPLE_RATE
    x = (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    write_wav(big, np.stack([x, x], 1))
    code = (
        "import tracemalloc\nfrom app.core.audio.decoder import decode_audio\n"
        "tracemalloc.start()\n"
        f"d = decode_audio(r'{big}')\n"
        "print(d.nbytes, tracemalloc.get_traced_memory()[1])\n"
    )
    root = os.path.dirname(os.path.dirname(__file__))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=root,
                         env={**os.environ, "PYTHONPATH": root})
    nbytes, peak = map(int, out.stdout.split())
    assert peak < 1.25 * nbytes, f"pico {peak / 1e6:.0f} MB para {nbytes / 1e6:.0f} MB de audio"
