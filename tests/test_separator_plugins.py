"""Añadir un separador = un solo archivo «<nombre>_separator.py»: sale en todas partes; borrarlo lo quita."""
import os
import textwrap

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app.config import distribution  # noqa: E402
from app.config.settings import settings  # noqa: E402
from app.core.processors.separation import registry  # noqa: E402

PLUGIN = textwrap.dedent('''
    from pathlib import Path
    import numpy as np
    from app.core.processors.separation.base import ModelInfo, Separator

    FOLDER = Path(__file__).parent / "pesos"

    class MineSeparator(Separator):
        id = "mine"
        display_name = "Mío (IA)"
        order = 1
        code_license = "MIT"
        weights_license = "CC BY 4.0"
        redistributable = False
        has_weights = True
        default_model = "a"

        @classmethod
        def models(cls):
            return (ModelInfo("a", "Mío A"), ModelInfo("b", "Mío B"))

        @classmethod
        def weights_downloaded(cls, model=None, folder=None):
            return (FOLDER / f"{model}.bin").is_file()

        @classmethod
        def weights_size(cls, model=None, online=False):
            return 5_000_000

        @classmethod
        def fetch_weights(cls, model=None, progress=None, folder=None):
            FOLDER.mkdir(exist_ok=True)
            progress(0.5, "medio")
            (FOLDER / f"{model}.bin").write_bytes(b"x")

        @classmethod
        def delete_weights(cls, model=None):
            (FOLDER / f"{model}.bin").unlink(missing_ok=True)

        def __init__(self, model="a", device="auto"):
            self.model, self.device = model, device

        @property
        def stems(self):
            return ("vocals", "other")

        @classmethod
        def availability(cls):
            return True, ""

        def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
            return {"vocals": audio * 0, "other": audio}
''')


@pytest.fixture
def plugin(tmp_path, monkeypatch):
    """Un separador de un usuario en data/plugins/separators/, cargado como lo hace la aplicación al arrancar."""
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(settings, "MODELS_DIR", tmp_path / "data" / "models")
    folder = registry.plugins_dir()
    folder.mkdir(parents=True)
    (folder / "mine_separator.py").write_text(PLUGIN, encoding="utf-8")
    (folder / "broken_separator.py").write_text("import paquete_que_no_existe\n", encoding="utf-8")
    monkeypatch.setattr(distribution, "COMPONENTS", dict(distribution.COMPONENTS))
    reload_registry(monkeypatch)
    return folder


def reload_registry(monkeypatch):
    found = registry.discover()
    monkeypatch.setattr(registry, "_REGISTRY", found)
    distribution.register_separators(found.values())
    registry.release_separators()


def test_the_plugin_appears_everywhere_and_a_broken_one_is_skipped(plugin):
    from app.core import downloads
    from app.gui import catalog_ui
    from app.terminal.catalog import model_items, separator_items

    assert "mine" in registry._REGISTRY and "broken" not in registry._REGISTRY
    assert registry.default_separator() == "mine"
    assert any(i.id == "mine" for i in separator_items())                                 # terminal
    assert [m.id for m in model_items("mine")] == ["a", "b"]
    component = distribution.components()["mine"]                                       # Acerca de
    assert component.kind == "separator" and component.code_license == "MIT"
    ids = {d.id: d for d in downloads.catalog()}                                       # Opciones → Componentes
    assert {"mine:a", "mine:b"} <= set(ids) and ids["mine:a"].name == "Mío A" and ids["mine:a"].size == 5_000_000
    readiness = catalog_ui.separator_readiness("mine", "b")                            # Procesar: falta descargar
    assert readiness.state == catalog_ui.NEEDS_DOWNLOAD and "5 MB" in catalog_ui.state_text(readiness)

    seen = []
    catalog_ui._download_work("mine", "b")(lambda f, m: seen.append(m), lambda: False)
    assert seen == ["medio"] and catalog_ui.separator_readiness("mine", "b").state != catalog_ui.NEEDS_DOWNLOAD
    ids["mine:b"].delete()
    assert not ids["mine:b"].downloaded()

    separator = registry.make_separator("mine", "b")
    assert separator.model == "b"
    out = separator.separate(np.ones((10, 2), np.float32), 44100)
    assert set(out) == {"vocals", "other"}
    assert registry.options_for("mine", "b", device="cpu", shifts=3) == {"model": "b", "device": "cpu"}


def test_the_release_leaves_out_what_is_not_redistributable(plugin, monkeypatch):
    monkeypatch.setenv(distribution.ENV_PROFILE, distribution.RELEASE)
    assert not distribution.is_enabled("mine")
    assert all(cls.id != "mine" for cls in registry.separator_classes())


def test_deleting_the_file_removes_it(plugin, monkeypatch):
    from app.core import downloads
    (plugin / "mine_separator.py").unlink()
    reload_registry(monkeypatch)
    assert registry.separator_class("mine") is None
    assert not any(d.component == "mine" for d in downloads.catalog())
    with pytest.raises(ValueError):
        registry.create_separator("mine")


def test_the_template_is_not_listed():
    assert registry.separator_class("example") is None
