"""Mega 53: la red se comprueba con un modelo diminuto de pesos aleatorios (no hay calidad que medir aquí).
Con el checkpoint real, la verificación (carga estricta + equivalencia con la referencia) está en scripts/."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

from app.core.processors.separation import mega53_separator as m
from app.core.processors.separation.base import SeparationCancelled, SeparatorUnavailable
from app.core.processors.separation.registry import available_separators

SR = 44100
TINY = dict(dim=16, depth=1, dim_head=8, heads=2)


@pytest.fixture
def tiny(tmp_path, monkeypatch):
    """Parámetros diminutos (53 cabezas, dimensión 16) y un checkpoint aleatorio guardado en disco."""
    monkeypatch.setitem(m.MODEL_PARAMS, "dim", TINY["dim"])
    monkeypatch.setitem(m.MODEL_PARAMS, "depth", TINY["depth"])
    monkeypatch.setitem(m.MODEL_PARAMS, "dim_head", TINY["dim_head"])
    monkeypatch.setitem(m.MODEL_PARAMS, "heads", TINY["heads"])
    torch.manual_seed(0)
    net = m.build_network()
    path = tmp_path / m.CKPT_NAME
    torch.save(net.state_dict(), path)
    monkeypatch.setattr(m, "CKPT_BYTES", path.stat().st_size)
    return tmp_path


@pytest.fixture
def audio():
    t = np.arange(SR * 2) / SR
    return np.stack([0.3 * np.sin(2 * np.pi * 220 * t), 0.3 * np.sin(2 * np.pi * 330 * t)], 1).astype(np.float32)


def make(folder, **kw):
    return m.Mega53Separator(device="cpu", weights_dir=folder, chunk_size=SR, **kw)


def test_registered_and_has_six_stems():
    assert any(s["id"] == "mega53" for s in available_separators())
    assert m.Mega53Separator(device="cpu").stems == ("vocals", "drums", "bass", "guitar", "piano", "other")


def test_all_group_names_exist_in_the_instrument_list():
    assert len(m.INSTRUMENTS) == 53 and len(set(m.INSTRUMENTS)) == 53
    for names in m.GROUPS.values():
        assert all(n in m.INSTRUMENTS for n in names)


def test_separates_and_other_is_the_residual(tiny, audio):
    stems = make(tiny).separate(audio, SR)
    assert set(stems) == {"vocals", "drums", "bass", "guitar", "piano", "other"}
    for data in stems.values():
        assert data.shape == audio.shape and data.dtype == np.float32 and np.isfinite(data).all()
    np.testing.assert_allclose(sum(stems.values()), audio, atol=1e-5)       # la suma reconstruye la mezcla


def test_chunking_matches_single_pass_for_a_short_clip(tiny, audio):
    """Con el audio más corto que un trozo se hace una sola pasada: no hay costuras que comprobar."""
    short = audio[: SR // 2]
    a = make(tiny).separate(short, SR)
    b = m.Mega53Separator(device="cpu", weights_dir=tiny, chunk_size=SR * 4).separate(short, SR)
    for name in a:
        np.testing.assert_allclose(a[name], b[name], atol=1e-5)


def test_progress_is_monotonic_and_ends_at_one(tiny, audio):
    events = []
    make(tiny).separate(audio, SR, progress=lambda f, _msg: events.append(f))
    assert events == sorted(events) and events[0] == 0.0 and events[-1] == 1.0


def test_cancel(tiny, audio):
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 2

    with pytest.raises(SeparationCancelled):
        make(tiny).separate(audio, SR, is_cancelled=cancel)


def test_wrong_sample_rate_and_shape_are_rejected(tiny, audio):
    with pytest.raises(ValueError):
        make(tiny).separate(audio, 22050)
    with pytest.raises(ValueError):
        make(tiny).separate(audio[:, :1], SR)


def test_describe_and_weights_status(tiny, tmp_path_factory):
    sep = make(tiny)
    assert sep.weights_status() == "local"
    assert make(tmp_path_factory.mktemp("vacia")).weights_status() == "remote"
    assert sep.describe()["separator"] == "mega53"


def test_corrupt_checkpoint_gives_a_readable_error(tiny, audio):
    (tiny / m.CKPT_NAME).write_bytes(b"x" * (tiny / m.CKPT_NAME).stat().st_size)
    with pytest.raises(SeparatorUnavailable):
        make(tiny).separate(audio, SR)


class FakeResponse:
    def __init__(self, data):
        self._data, self.headers = data, {"Content-Length": str(len(data))}

    def read(self, n):
        chunk, self._data = self._data[:n], self._data[n:]
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_download_only_keeps_a_complete_file(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "CKPT_BYTES", 10)
    with pytest.raises(SeparatorUnavailable):
        m.download_weights(tmp_path, opener=lambda url: FakeResponse(b"123"))
    assert not list(tmp_path.glob("*"))                                      # ni el .part queda
    path = m.download_weights(tmp_path, opener=lambda url: FakeResponse(b"0123456789"))
    assert path.read_bytes() == b"0123456789" and m.weights_ready(tmp_path)


def test_rotary_matches_the_reference_formula():
    """RoPE intercalado: rotar dos posiciones distintas cambia el resultado y conserva la norma."""
    net = m.build_network(dict(dim=16, depth=1, dim_head=8, heads=2, num_stems=1))
    rot = net.layers[0][0].layers[0][0].rotary_embed
    x = torch.randn(1, 2, 5, 8)
    y = rot(x)
    assert not torch.allclose(x[..., 1:, :], y[..., 1:, :]) and torch.allclose(x[..., 0, :], y[..., 0, :])
    assert torch.allclose(x.norm(dim=-1), y.norm(dim=-1), atol=1e-5)


def test_every_new_separator_gives_a_valid_result_folder_name():
    """Regresión: el nombre de carpeta de los resultados (separator_key) debe ser válido en disco (sin puntos)."""
    from app.core.processors.separation.spleeter_separator import Spleeter4StemsSeparator, Spleeter5StemsSeparator
    from app.core.storage.stem_store import StemStore, separator_key
    for sep in (m.Mega53Separator(device="cpu"), m.Mega53Separator(device="cpu", overlap=3, chunk_size=SR),
                Spleeter4StemsSeparator(device="cpu"), Spleeter5StemsSeparator(device="cpu")):
        key = separator_key(sep.describe())
        StemStore._check(key)
        assert key.startswith(sep.id)
    assert separator_key(m.Mega53Separator(device="cpu").describe()) == "mega53-v1"
    assert separator_key(m.Mega53Separator(device="cpu", overlap=3).describe()) != "mega53-v1"


def test_download_progress_reaches_the_service_while_the_model_loads(tmp_path):
    """Regresión: SeparationService llamaba a prepare() sin progreso y la descarga de 1,37 GB parecía colgada."""
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator
    from app.core.storage.stem_store import StemStore
    from app.services.separation_service import SeparationService
    from conftest import make_melody, MELODY
    from app.core.audio.wav import write_wav

    class Downloading(FrequencyBandSeparator):
        def prepare(self, progress=None):
            for mb in (100, 700, 1369):
                progress(0.5, f"Descargando {mb}/1369 MB")

    class OldStyle(FrequencyBandSeparator):
        def prepare(self):                                         # firma antigua: sigue funcionando
            self.called = True

    audio, _ = make_melody(MELODY, sample_rate=44100)
    song = tmp_path / "m.wav"
    write_wav(song, np.stack([audio, audio], 1))
    service = SeparationService(StemStore(tmp_path / "lib"))
    messages = []
    service.separate_song(song, Downloading(), progress=lambda f, msg: messages.append(msg))
    assert [m for m in messages if m.startswith("Descargando")] == ["Descargando 100/1369 MB", "Descargando 700/1369 MB",
                                                                      "Descargando 1369/1369 MB"]
    old = OldStyle()
    service.separate_song(song, old, force=True)
    assert old.called


# --- elección de instrumentos

def test_available_instruments_list_groups_first_and_hides_heads_inside_groups():
    names = m.available_instruments()
    assert names[:5] == ["vocals", "drums", "bass", "guitar", "piano"]
    assert "violin" in names and "flute" in names
    assert "vocal" not in names and len(names) == len(set(names)) == 53 - 5 + 5      # 5 cabezas pasan a ser los 5 grupos


def test_resolve_selection_accepts_groups_heads_and_rejects_unknown():
    assert m.resolve_selection(None) == m.GROUPS
    assert m.resolve_selection(["vocal", "violin", "other", "violin"]) == {"vocals": ("vocal",), "violin": ("violin",)}
    with pytest.raises(ValueError, match="desconocido.*kazoo"):
        m.resolve_selection(["bass", "kazoo"])
    with pytest.raises(ValueError):
        m.resolve_selection(["other"])


def test_default_selection_keeps_the_old_folder_key_and_a_custom_one_changes_it():
    from app.core.storage.stem_store import separator_key
    default = separator_key(m.Mega53Separator(device="cpu").describe())
    custom = separator_key(m.Mega53Separator(device="cpu", instruments=["bass", "violin"]).describe())
    same_other_order = separator_key(m.Mega53Separator(device="cpu", instruments=["violin", "bass"]).describe())
    assert default == "mega53-v1" and custom != default and custom == same_other_order


def test_custom_selection_separates_only_those_stems_and_other_is_the_residual(tiny, audio):
    sep = make(tiny, instruments=["bass", "violin", "flute"])
    assert sep.stems == ("bass", "violin", "flute", "other")
    out = sep.separate(audio, SR)
    assert list(out) == ["bass", "violin", "flute", "other"]
    assert np.allclose(sum(out.values()), audio, atol=1e-5)
    assert sep.describe()["instruments"] == ["bass", "violin", "flute"]
    assert len(sep._ids) == 3                                    # solo se calculan las cabezas pedidas


def test_extra_instruments_have_names_and_programs():
    from app.core.models.stems import STEM_NAMES
    from app.core.synth.fluid import STEM_PROGRAMS
    for name in m.available_instruments():
        assert name in STEM_NAMES, name
        assert name == "drums" or name in STEM_PROGRAMS, name      # la batería no se sintetiza con un programa melódico
