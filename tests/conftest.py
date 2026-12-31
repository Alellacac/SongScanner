import importlib.util

import numpy as np
import pytest

from app.core.audio.decoder import SAMPLE_RATE, resolve_ffmpeg_path
from app.core.audio.wav import write_wav


def _ffmpeg_ok() -> bool:
    try:
        resolve_ffmpeg_path()
        return True
    except FileNotFoundError:
        return False


needs_ffmpeg = pytest.mark.skipif(not _ffmpeg_ok(), reason="FFmpeg no está instalado")


def make_mix(seconds: float = 3.0) -> np.ndarray:
    """Mezcla sintética con contenido conocido en cada banda."""
    t = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
    bass = 0.30 * np.sin(2 * np.pi * 100 * t)                 # graves, centrado
    vocal = 0.20 * np.sin(2 * np.pi * 1000 * t)               # medios, centrado
    side = 0.20 * np.sin(2 * np.pi * 1500 * t)                # medios, SOLO lateral (L=+, R=-)
    drums = 0.10 * np.sin(2 * np.pi * 8000 * t)               # agudos
    left = bass + vocal + side + drums
    right = bass + vocal - side + drums
    return np.stack([left, right], axis=1).astype(np.float32)


@pytest.fixture
def mix() -> np.ndarray:
    return make_mix()


@pytest.fixture
def song_wav(tmp_path, mix):
    path = tmp_path / "cancion de prueba ñ.wav"
    write_wav(path, mix)
    return path


@pytest.fixture
def store(tmp_path):
    from app.core.storage.stem_store import StemStore
    return StemStore(tmp_path / "library")


@pytest.fixture(scope="session")
def qapp():
    """
    UNA aplicación Qt para toda la sesión. Debe ser QApplication (no QCoreApplication): si un test
    crea antes un QCoreApplication, otro que cree widgets abortaría el proceso entero.
    """
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def make_melody(notes, sample_rate: int = 22050, seconds: float | None = None, amplitude: float = 0.4):
    """
    Audio sintético con notas CONOCIDAS (fundamental + 2º armónico). `notes`: [(nota MIDI, inicio s, duración s)].
    Devuelve (audio mono float32, lista de NoteEvent de la verdad).
    """
    from app.core.models.note import NoteEvent
    end = max(s + d for _, s, d in notes) + 0.3
    audio = np.zeros(int(sample_rate * (seconds or end)), np.float32)
    for midi, start, dur in notes:
        f = 440.0 * 2 ** ((midi - 69) / 12)
        t = np.arange(int(sample_rate * dur)) / sample_rate
        env = np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.05)
        tone = amplitude * np.sin(2 * np.pi * f * t) * env + 0.25 * amplitude * np.sin(2 * np.pi * 2 * f * t) * env
        i = int(start * sample_rate)
        audio[i:i + len(tone)] += tone.astype(np.float32)
    truth = [NoteEvent(s, s + d, m, 90) for m, s, d in notes]
    return audio, truth


MELODY = [(60, 0.0, 0.6), (64, 0.75, 0.6), (67, 1.5, 0.6), (72, 2.25, 0.6), (65, 3.0, 0.6), (62, 3.75, 0.6)]


MELODY = [(60, 0.0, 0.6), (64, 0.75, 0.6), (67, 1.5, 0.6), (72, 2.25, 0.6), (65, 3.0, 0.6), (62, 3.75, 0.6)]


@pytest.fixture(autouse=True)
def _isolated_evaluations(tmp_path, monkeypatch):
    """Las evaluaciones que se guardan en la biblioteca durante los tests van a una carpeta temporal, no a data/."""
    from app.core.storage import evaluation_store
    monkeypatch.setattr(evaluation_store, "default_root", lambda: tmp_path / "evaluations")


@pytest.fixture(autouse=True, scope="session")
def _isolated_preferences(tmp_path_factory):
    """Los tests no tocan tus preferencias reales (data/preferencias.ini): usan un .ini temporal."""
    try:
        from app.gui import preferences
    except ImportError:                       # sin PySide6
        yield
        return
    original = preferences.preferences_file
    path = tmp_path_factory.mktemp("prefs") / preferences.FILE_NAME
    preferences.preferences_file = lambda: path
    yield
    preferences.preferences_file = original
