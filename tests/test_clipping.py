import numpy as np
import pytest

from app.core.audio.mixer import Mixer
from app.core.processors.separation.base import Separator
from app.core.storage.stem_store import StemStore
from app.services.separation_service import SeparationService
from app.core.audio.wav import write_wav
from conftest import make_mix, needs_ffmpeg


class LoudSeparator(Separator):
    """Devuelve stems que SOBREPASAN 1.0, como pasa con canciones masterizadas muy fuertes."""

    id = "loud"
    display_name = "loud"
    description = "test"

    @property
    def stems(self):
        return ("drums", "bass")

    @classmethod
    def availability(cls):
        return True, ""

    def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
        return {"drums": audio * 1.8, "bass": audio * 0.9}


@needs_ffmpeg
def test_stems_above_full_scale_are_rescaled_together_not_clipped(tmp_path):
    song = tmp_path / "loud.wav"
    write_wav(song, make_mix(1.0) * 0.8)
    store = StemStore(tmp_path / "lib")
    report = SeparationService(store).separate_song(song, LoudSeparator())

    assert report.info["clip_gain"] is not None and report.info["stem_peak"] > 1.0
    import wave
    peaks = {}
    for name, path in report.stems.items():
        with wave.open(str(path)) as w:
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        peaks[name] = np.abs(pcm).max()
        assert (np.abs(pcm) >= 32767).mean() < 0.001            # ya no hay muestras pegadas al techo
    assert peaks["drums"] == pytest.approx(0.99 * 32768, rel=0.01)
    assert peaks["bass"] / peaks["drums"] == pytest.approx(0.5, rel=0.02)   # el balance entre stems se conserva


@needs_ffmpeg
def test_quiet_stems_are_left_untouched(tmp_path):
    song = tmp_path / "quiet.wav"
    write_wav(song, make_mix(1.0) * 0.3)
    report = SeparationService(StemStore(tmp_path / "lib")).separate_song(song, LoudSeparator())
    assert report.info["clip_gain"] is None


def test_mixer_reports_peak_and_clipped_percentage():
    mixer = Mixer()
    loud = np.full((44100, 2), 0.8, dtype=np.float32)
    mixer.add_track("a", "a", loud)
    mixer.add_track("b", "b", loud)                     # 0.8 + 0.8 = 1.6 -> se recorta
    mixer.render(22050)
    stats = mixer.take_level_stats()
    assert stats["peak"] == pytest.approx(1.6, rel=1e-3)
    assert stats["clipped_percent"] == pytest.approx(100.0)
    assert stats["seconds"] == pytest.approx(0.5)
    assert mixer.take_level_stats()["seconds"] == 0.0   # se reinicia al leer
