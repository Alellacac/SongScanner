"""Opciones → Componentes: descargas bajo demanda (descargar / borrar) y desinstalar SongScanner."""
import dataclasses
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gui_interaction import FakeJobs, app, asked, destroy, isolated_settings  # noqa: E402,F401

from app.config.settings import settings  # noqa: E402
from app.core import downloads, uninstall  # noqa: E402


@pytest.fixture
def data(tmp_path, monkeypatch):
    """Carpetas de datos y de modelos temporales (nada toca data/ del proyecto)."""
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(settings, "MODELS_DIR", tmp_path / "data" / "models")
    monkeypatch.setattr(settings, "LIBRARY_DIR", tmp_path / "data" / "library")
    return tmp_path / "data"


def item(download_id):
    return next(i for i in downloads.catalog() if i.id == download_id)


# ----------------------------------------------------------------------------------------- qué se descarga

def test_catalog_lists_only_what_is_downloaded_on_demand(data, monkeypatch):
    from app.core.synth import provision
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)
    ids = [i.id for i in downloads.catalog()]
    assert {"scnet:scnet", "scnet:scnet_large", "mega53", "spleeter4", "spleeter5", "fluidsynth", "soundfont"} <= set(ids)
    assert not any(i.startswith(("basic_pitch", "torch")) for i in ids)       # van con la aplicación
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: False)   # Linux: FluidSynth es del sistema
    assert "fluidsynth" not in [i.id for i in downloads.catalog()]


def test_every_download_says_how_much_it_weighs(data, monkeypatch):
    from app.core.synth import provision
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)
    for entry in downloads.catalog():
        assert entry.size > 0 or entry.measure is not None, entry.id      # SCNet lo pregunta al servidor


def test_catalog_hides_what_this_version_does_not_include(data, monkeypatch):
    monkeypatch.setenv("SONGSCANNER_DISABLED", "scnet")
    assert not any(i.component == "scnet" for i in downloads.catalog())
    monkeypatch.setenv("SONGSCANNER_DISABLED", "synth")
    assert not any(i.kind == downloads.SYNTH for i in downloads.catalog())


def test_scnet_weights_are_detected_and_removed(data):
    from app.core.processors.separation import scnet_separator as sc
    path = sc.weights_path("scnet")
    path.parent.mkdir(parents=True)
    with open(path, "wb") as f:
        f.truncate(sc.variant("scnet").size)                 # mismo tamaño que el real (fichero disperso)
    path.with_name(path.name + ".part").write_bytes(b"resto")
    scnet = item("scnet:scnet")
    assert scnet.downloaded() and not item("scnet:scnet_large").downloaded()
    scnet.remove()
    assert not scnet.downloaded() and not path.exists() and not path.with_name(path.name + ".part").exists()


def test_spleeter_and_soundfont_are_removed(data):
    from app.core.processors.separation import spleeter_separator as sp
    from app.core.synth import provision
    folder = sp.default_weights_dir() / "4stems"
    folder.mkdir(parents=True)
    for name in sp.FILES:
        (folder / name).write_bytes(b"x")
    provision.soundfont_dir().mkdir(parents=True)
    provision.soundfont_path().write_bytes(b"sf2")
    provision.write_soundfont_notice()
    assert item("spleeter4").downloaded() and item("soundfont").downloaded()
    item("spleeter4").remove()
    item("soundfont").remove()
    assert not folder.exists() and not provision.soundfont_path().exists()
    assert not (provision.soundfont_dir() / "LICENCIA.txt").exists()


# ----------------------------------------------------------------------------------------- desinstalar

def test_export_names_keep_the_title_and_the_id():
    assert uninstall.export_name("Bohemian Rhapsody", "1a2b") == "Bohemian Rhapsody - 1a2b"
    assert uninstall.export_name('AC/DC: "T.N.T"?', "1a2b") == "AC_DC_ _T.N.T_ - 1a2b"
    assert uninstall.export_name("aux.remix", "1a2b") == "_aux.remix - 1a2b"           # nombre reservado en Windows
    assert uninstall.export_name("", "1a2b") == "1a2b"


def test_export_library_copies_every_song_with_its_name(tmp_path):
    from app.core.storage.stem_store import StemStore
    import numpy as np
    store = StemStore(tmp_path / "library")
    store.write_song_meta("abc123", "Mi canción", tmp_path / "x.wav", 1.0)
    store.save("abc123", "demo", {"bass": np.zeros((100, 2), np.float32)}, {"separator": "demo"})
    seen = []
    target = uninstall.export_library(tmp_path / "fuera", tmp_path / "library", progress=lambda f, m: seen.append(m))
    assert (target / "Mi canción - abc123" / "stems" / "demo" / "bass.wav").is_file()
    assert (target / "Mi canción - abc123" / "song.json").is_file() and "Mi canción" in seen


def test_only_an_installed_copy_can_be_uninstalled(tmp_path, monkeypatch):
    assert uninstall.install_root() is None                    # el proyecto (desarrollo) nunca
    root = tmp_path / "Programas" / "SongScanner"
    root.mkdir(parents=True)
    (root / uninstall.INSTALL_MARKER).write_text("")
    monkeypatch.setattr(uninstall, "PROJECT_ROOT", root)
    assert uninstall.install_root() == root
    monkeypatch.setattr(uninstall, "PROJECT_ROOT", Path(root.anchor))
    assert uninstall.install_root() is None                    # ni la raíz del disco


# ----------------------------------------------------------------------------------------- la página

@pytest.fixture
def page(app, data, isolated_settings):
    from app.gui.pages.options_page import OptionsPage
    widget = OptionsPage()
    jobs = FakeJobs()
    widget.setup(jobs)
    yield widget, jobs
    destroy(app, widget)


def test_page_asks_unknown_sizes_in_the_background_once(app, data, isolated_settings, monkeypatch):
    """Una descarga sin tamaño conocido (p. ej. un modelo de SCNet) se mide en segundo plano, una sola vez."""
    from app.core import downloads
    from app.gui.pages.options_page import OptionsPage
    sizes = {"value": 0}
    item = downloads.Download("x:y", "Modelo X", downloads.SEPARATOR, "x", 0, lambda: False, lambda progress=None: None,
                              lambda: None, measure=lambda: 7_000_000)
    monkeypatch.setattr(downloads, "catalog", lambda: [dataclasses.replace(item, size=sizes["value"])])
    widget, jobs = OptionsPage(), FakeJobs()
    widget.setup(jobs)
    light = [c for c in jobs.calls if c[0] == "light"]
    assert len(light) == 1
    _name, work, on_done = light[0]
    assert work() == [7_000_000]
    sizes["value"] = 7_000_000                                    # ahora el catálogo ya lo sabe
    on_done([7_000_000])
    assert [c for c in jobs.calls if c[0] == "light"] == light   # no se vuelve a preguntar
    texts = [label.text() for label in widget.ui.downloadsContents.findChildren(QtWidgets.QLabel)]
    assert any("7 MB" in t for t in texts)
    destroy(app, widget)


def buttons(page):
    return {b.text(): b for b in page.ui.downloadsContents.findChildren(QtWidgets.QPushButton)}


def test_page_downloads_in_the_background_and_removes_after_asking(app, page, asked):
    widget, jobs = page
    texts = [label.text() for label in widget.ui.downloadsContents.findChildren(QtWidgets.QLabel)]
    assert "SCNet" in texts and "MVSep Mega 53" in texts and "Basic Pitch" not in texts
    buttons(widget)["Descargar"].click()
    setups = [c for c in jobs.calls if c[0] == "setup"]           # (las «light» miden tamaños: dependen del entorno)
    assert len(setups) == 1 and setups[0][1].startswith("Descargando")

    setups[0][3](None)                                           # termina la descarga: ya no hay trabajo en marcha
    from app.core.synth import provision
    provision.soundfont_dir().mkdir(parents=True)
    provision.soundfont_path().write_bytes(b"sf2")
    widget._fill_components()
    app.processEvents()
    assert "Eliminar" in buttons(widget)
    buttons(widget)["Eliminar"].click()
    assert asked.questions and not provision.soundfont_path().exists()


def test_page_buttons_are_off_while_a_job_runs(app, page):
    widget, jobs = page
    jobs.is_busy = True
    jobs.busy_changed.emit(True)
    app.processEvents()
    assert buttons(widget) and not any(b.isEnabled() for b in buttons(widget).values())


def test_uninstall_is_off_in_development(page):
    widget, _jobs = page
    assert not widget.ui.uninstallButton.isEnabled() and widget.ui.uninstallButton.toolTip()


def test_uninstall_asks_for_the_word_exports_and_schedules_the_removal(app, page, asked, tmp_path, monkeypatch):
    widget, jobs = page
    root = tmp_path / "instalado" / "SongScanner"
    root.mkdir(parents=True)
    monkeypatch.setattr(uninstall, "install_root", lambda: root)
    removed = []
    monkeypatch.setattr(uninstall, "schedule_removal", lambda root, texts=None: removed.append(root))
    monkeypatch.setattr(QtWidgets.QApplication, "quit", staticmethod(lambda: None))
    from app.gui import dialogs
    answers = iter([None, "songscanner", "SongScanner"])
    monkeypatch.setattr(dialogs, "ask_text", lambda *a, **k: next(answers))

    widget.uninstall()                                          # Cancelar: no hace nada
    assert not asked.warnings and not removed
    widget.uninstall()                                          # mal escrita: no hace nada
    assert asked.warnings and not removed

    monkeypatch.setattr(dialogs, "choose", lambda *a, **k: "yes")
    monkeypatch.setattr(dialogs, "choose_folder", lambda *a: tmp_path / "copia")
    widget.uninstall()
    name, title, work, on_success = jobs.calls[-1]
    assert name == "setup" and not removed                     # primero exporta (en segundo plano)…
    target = work(lambda f, m: None, lambda: False)
    on_success(target)
    assert removed == [root] and target.is_dir()               # …y después se cierra y se borra


# ----------------------------------------------------------------------------------------- cancelar y concurrencia

class FakeResponse:
    """Respuesta HTTP falsa que entrega `data` en bloques; `on_block` se llama antes de cada bloque."""

    def __init__(self, data: bytes, on_block=lambda: None):
        self.headers = {"Content-Length": str(len(data))}
        self._data, self._on_block = data, on_block

    def read(self, n):
        self._on_block()
        block, self._data = self._data[:n], self._data[n:]
        return block

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def cancel_after(blocks):
    """progress(...) que lanza SetupCancelled al pasar `blocks` bloques (como al pulsar Cancelar)."""
    from app.gui.jobs import SetupCancelled
    seen = []

    def progress(*_args):
        seen.append(1)
        if len(seen) >= blocks:
            raise SetupCancelled()
    return progress


def test_cancelling_a_download_leaves_no_files(tmp_path):
    from app.core.processors.separation import mega53_separator as mega
    from app.core.processors.separation import scnet_separator as sc
    from app.core.synth import provision
    data = b"x" * (3 << 20)                                   # 3 bloques de 1 MB
    opener = lambda *_a, **_k: FakeResponse(data)
    for download in (lambda p: sc.download_weights("scnet", tmp_path / "scnet", p, opener),
                     lambda p: mega.download_weights(tmp_path / "mega", p, opener),
                     lambda p: provision._download("u", tmp_path / "sf" / "a.sf2", len(data), "0" * 64, p, "x", opener)):
        with pytest.raises(Exception):
            download(cancel_after(2))
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_a_broken_spleeter_archive_leaves_no_half_weights(tmp_path, monkeypatch):
    import io
    import tarfile
    from app.core.processors.separation import spleeter_separator as sp
    monkeypatch.setattr(sp, "default_weights_dir", lambda: tmp_path)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:   # trae model.index pero no model.data
        info = tarfile.TarInfo("4stems/model.index")
        info.size = 3
        tar.addfile(info, io.BytesIO(b"abc"))
    separator = sp.Spleeter4StemsSeparator()
    with pytest.raises(Exception):
        separator.download_weights(opener=lambda _url: FakeResponse(buffer.getvalue()))
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_a_broken_fluidsynth_zip_leaves_no_half_bin_folder(data, monkeypatch):
    import zipfile
    from app.core.synth import provision
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)

    def fake_download(url, destination, *args, **kwargs):     # zip «bueno» pero sin la DLL principal
        destination.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(destination, "w") as zf:
            zf.writestr("bin/otra.dll", b"x")
        return destination

    monkeypatch.setattr(provision, "_download", fake_download)
    with pytest.raises(provision.ProvisionError):
        provision.download_fluidsynth()
    assert not provision.fluidsynth_downloaded()
    assert [p for p in provision.fluidsynth_dir().rglob("*")] == []


def test_while_downloading_nothing_else_can_start(app, tmp_path):
    import threading
    from types import SimpleNamespace
    from app.core.storage.stem_store import StemStore
    from app.gui.jobs import JobManager
    from test_gui_interaction import wait

    go = threading.Event()
    jobs = JobManager(StemStore(tmp_path / "lib"))
    try:
        assert jobs.run_setup("Descargando", lambda progress, cancelled: go.wait(10))
        separator = SimpleNamespace(display_name="X")
        assert not jobs.transcribe(tmp_path / "a.wav", object(), "demo", "a")     # ni transcribir…
        assert not jobs.benchmark(tmp_path, separator, None, False)            # …ni evaluar…
        assert not jobs.process(tmp_path / "a.wav", separator, None, "a")       # …ni procesar…
        assert not jobs.run_setup("Otra descarga", lambda p, c: None)          # …ni otra descarga
        go.set()
        assert wait(app, lambda: not jobs.is_busy, 10)
    finally:
        go.set()
        jobs.shutdown()


def test_cancel_from_the_progress_window_cleans_up(app, tmp_path):
    import threading
    from app.core.processors.separation import scnet_separator as sc
    from app.core.storage.stem_store import StemStore
    from app.gui import catalog_ui
    from app.gui.jobs import JobManager
    from test_gui_interaction import wait

    started = threading.Event()
    gate = threading.Event()

    def slow_block():
        started.set()
        gate.wait(10)                                         # el usuario pulsa Cancelar mientras tanto

    opener = lambda *_a, **_k: FakeResponse(b"x" * (3 << 20), on_block=slow_block)
    folder = tmp_path / "scnet"
    jobs = JobManager(StemStore(tmp_path / "lib"))
    cancelled = []
    jobs.cancelled.connect(lambda *a: cancelled.append(a))
    try:
        jobs.run_setup("Descargando SCNet", catalog_ui.cancellable_work(
            lambda report: sc.download_weights("scnet", folder, report, opener)))
        assert started.wait(10)
        jobs.cancel()
        gate.set()
        assert wait(app, lambda: bool(cancelled) and not jobs.is_busy, 10)
        assert [p for p in folder.rglob("*") if p.is_file()] == []
    finally:
        gate.set()
        jobs.shutdown()
