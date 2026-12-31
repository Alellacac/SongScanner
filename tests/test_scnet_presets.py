"""SCNet (normal y large), configuraciones recomendadas de Procesar y FFmpeg por sistema en la build."""
from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from app.core.processors.separation import scnet_separator as sc  # noqa: E402


# ============================================================================== SCNet: catálogo y descarga

def test_scnet_is_registered_and_allowed_in_the_release(monkeypatch):
    from app.config import distribution
    from app.core.processors.separation.registry import available_separators
    monkeypatch.setenv("SONGSCANNER_DISTRIBUTION", "release")
    monkeypatch.delenv("SONGSCANNER_DISABLED", raising=False)
    monkeypatch.delenv("SONGSCANNER_ENABLED", raising=False)
    assert distribution.is_enabled("scnet") and distribution.COMPONENTS["scnet"].redistributable
    assert "scnet" in {s["id"] for s in available_separators()}
    assert "#35" in distribution.COMPONENTS["scnet"].weights_license


def test_scnet_models_are_offered(tmp_path, monkeypatch):
    from app.terminal.catalog import model_items
    monkeypatch.setattr(sc, "default_weights_dir", lambda: tmp_path)
    items = model_items("scnet")
    assert [i.id for i in items] == ["scnet", "scnet_large"] and not any(i.installed for i in items)
    path = sc.weights_path("scnet")
    path.write_bytes(b"x" * sc.VARIANTS["scnet"].size)
    assert [i.installed for i in model_items("scnet")] == [True, False]


def test_scnet_variants_point_to_github_releases_with_checksums():
    for v in sc.VARIANTS.values():
        assert v.url.startswith("https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/")
        assert len(v.sha256) == 64 and v.size > 10_000_000
    with pytest.raises(ValueError):
        sc.variant("nope")


class _Response(io.BytesIO):
    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


def test_download_checks_size_and_sha(tmp_path, monkeypatch):
    data = b"pesos de prueba"
    fake = sc.Variant("scnet", "SCNet", "https://example/x.ckpt", len(data), hashlib.sha256(data).hexdigest())
    monkeypatch.setitem(sc.VARIANTS, "scnet", fake)
    path = sc.download_weights("scnet", tmp_path, opener=lambda url: _Response(data))
    assert path.read_bytes() == data and sc.weights_ready("scnet", tmp_path)
    path.unlink()
    with pytest.raises(sc.SeparatorUnavailable):                     # dañada: no se queda a medias
        sc.download_weights("scnet", tmp_path, opener=lambda url: _Response(b"otra cosa!!!!!"))
    assert not any(tmp_path.iterdir())


def test_describe_gives_a_folder_friendly_key():
    from app.core.storage.stem_store import separator_key
    info = sc.SCNetSeparator(model="scnet_large").describe()
    assert info["model"] == "scnet-large"
    assert "scnet" in separator_key(info)


# ============================================================================== SCNet: la red (con torch)

def test_network_shapes_for_both_variants():
    torch = pytest.importorskip("torch")
    for model, params in (("scnet", 10.5e6), ("scnet_large", 42.1e6)):
        net = sc.build_network(model).eval()
        assert sum(p.numel() for p in net.parameters()) == pytest.approx(params, rel=0.01)
        out = net(torch.zeros(1, 2, 44100))
        assert tuple(out.shape) == (1, 4, 2, 44100)


def test_separate_runs_in_chunks_and_returns_four_stems(monkeypatch):
    torch = pytest.importorskip("torch")
    separator = sc.SCNetSeparator(model="scnet", chunk_size=44100, overlap=2)

    class Identity(torch.nn.Module):                                # «red» que reparte la mezcla entre 4
        def forward(self, x):
            return x.unsqueeze(1).repeat(1, 4, 1, 1) / 4

    separator._model, separator._device_used = Identity(), "cpu"
    audio = (np.random.default_rng(0).standard_normal((44100 * 3 + 123, 2)) * 0.1).astype(np.float32)
    seen = []
    out = separator.separate(audio, 44100, progress=lambda f, m: seen.append(f))
    assert set(out) == {"drums", "bass", "other", "vocals"}
    assert np.allclose(sum(out.values()), audio, atol=1e-4)          # trozos + solapes + normalización bien
    assert seen[-1] == 1.0 and all(b >= a for a, b in zip(seen, seen[1:]))


# ============================================================================== configuraciones recomendadas

def test_presets_are_speed_balanced_quality():
    from app.gui.process_presets import PRESETS
    assert [(p.id, p.separator) for p in PRESETS] == [("speed", "spleeter4"), ("balanced", "scnet"),
                                                      ("quality", "mega53")]
    assert dict((p.id, p.model) for p in PRESETS)["balanced"] in sc.VARIANTS


def test_process_page_applies_a_preset(monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    from test_gui_interaction import FakeJobs, app  # noqa: F401
    application = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from app.gui.pages.process_page import ProcessPage
    page = ProcessPage()
    page.setup(FakeJobs())
    chain = page.ui.separatorChain
    chain.add_step()                                                 # una cadena de dos pasos…
    page.apply_preset("balanced")                                    # …se cambia por un solo paso
    picker = chain.steps[0].picker
    assert len(chain.steps) == 1 and picker.separator_id == "scnet" and picker.model_id == "scnet_large"
    assert set(picker.kept_stems()) == {"vocals", "drums", "bass"}
    assert page.ui.balancedPresetButton.isChecked() and page.ui.presetInfoLabel.text()
    page.apply_preset("quality")
    assert picker.separator_id == "mega53"
    assert set(picker.instruments()) == {"vocals", "drums", "bass", "guitar", "piano"}
    page.apply_preset("speed")
    assert picker.separator_id == "spleeter4" and set(picker.kept_stems()) == {"vocals", "drums", "bass"}
    picker.ui.instrumentsList.item(0).setCheckState(
        picker.ui.instrumentsList.item(0).checkState().__class__.Unchecked)          # cambio a mano
    assert not page.ui.speedPresetButton.isChecked()
    page.deleteLater()


# ============================================================================== FFmpeg: solo el del sistema

def test_vendor_keeps_only_this_platform(tmp_path):
    import third_party
    elf = tmp_path / "ffmpeg"
    elf.write_bytes(b"\x7fELF" + b"\0" * 10)
    exe = tmp_path / "ffmpeg.exe"
    exe.write_bytes(b"MZ" + b"\0" * 10)
    note = tmp_path / "LICENSE.txt"
    note.write_text("x")
    assert third_party.other_platform_binary(elf, windows=True)       # build de Windows: fuera el de Linux
    assert not third_party.other_platform_binary(exe, windows=True)
    assert third_party.other_platform_binary(exe, windows=False)      # build de Linux: fuera el .exe
    assert not third_party.other_platform_binary(elf, windows=False)
    assert not third_party.other_platform_binary(note, windows=True)
    assert not third_party.other_platform_binary(note, windows=False)
