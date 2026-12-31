"""El SDR de museval es opcional: ningún caso raro de una canción debe tumbar la evaluación entera."""
import shutil
import sys

import numpy as np
import pytest

from app.services import benchmark_service as b

pytest.importorskip("museval")   # sin museval, _add_museval devuelve las métricas tal cual

N = 44100 * 4


def _truth():
    rng = np.random.default_rng(0)
    return {k: rng.standard_normal((N, 2)).astype(np.float32) * 0.1 for k in ("vocals", "drums", "bass", "other")}


@pytest.mark.parametrize("change", [
    lambda t: {**t, "bass": np.zeros((N, 2), np.float32)},      # stem estimado en silencio (o cuantizado a 0 en caché)
    lambda t: {**t, "drums": t["drums"][: N - 500]},            # longitudes distintas entre stems
    lambda t: {"piano": t["vocals"]},                            # ningún stem en común con el ground truth
])
def test_museval_never_breaks_the_track(change):
    truth = _truth()
    scores = b.score_track(change(truth), truth, use_museval=True)
    assert isinstance(scores, dict)


def test_museval_imports_without_ffprobe_in_path(monkeypatch, tmp_path):
    # Como en Windows/Linux con solo vendor/ffmpeg: ffmpeg fuera del PATH y sin ffprobe.
    for name in [m for m in sys.modules if m.split(".")[0] in ("museval", "musdb", "stempeg")]:
        monkeypatch.delitem(sys.modules, name)
    real_which = shutil.which
    monkeypatch.setattr(shutil, "which", lambda cmd, *a, **k: None if cmd in ("ffmpeg", "ffprobe") else real_which(cmd, *a, **k))
    fake = tmp_path / "ffmpeg"
    fake.write_text("")
    monkeypatch.setattr("app.core.audio.decoder.resolve_ffmpeg_path", lambda p=None: str(fake))
    truth = _truth()
    noise = np.random.default_rng(1).standard_normal((N, 2)).astype(np.float32) * 0.05
    scores = b.score_track({k: v + noise for k, v in truth.items()}, truth, use_museval=True)
    assert scores["vocals"]["museval_sdr"] is not None
    assert shutil.which("ffprobe") is None            # el parche se deshace tras el import
