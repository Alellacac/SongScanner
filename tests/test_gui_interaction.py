"""
Pruebas de uso de la interfaz (sin pantalla): lo que hace el usuario con el ratón y lo que NO debe pasar.

  * vistas de cada pista (Ondas / Piano roll / Partitura): solo una marcada
  * «Seguir»: se apaga al mover el piano roll a mano y vuelve a seguir al pulsarlo
  * docks: flotar, apilar, cerrar, restablecer y abrir otra canción sin errores
  * separadores: el estado (instalado / falta descargar / falta instalar) siempre visible y SIEMPRE se pregunta
  * evaluar: pistas del dataset, pistas que se piden a Mega 53, lectura numérica con rangos normales
  * ondas: datos raros (vacío, enteros, mono, tamaño cero) no rompen el dibujo

Nada de esto descarga ni instala: el catálogo y las ventanas de pregunta se sustituyen por dobles.
"""
import os
import random
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MEGA_BYTES = 1_368_919_887


# ------------------------------------------------------------------------------------------- utilidades

@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def pump(app, times: int = 5) -> None:
    for _ in range(times):
        app.processEvents()


def destroy(app, widget) -> None:
    """Cierra y destruye de verdad (deleteLater solo se cumple al procesar DeferredDelete)."""
    from PySide6.QtCore import QEvent
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def wait(app, condition, seconds: float = 30) -> bool:
    end = time.time() + seconds
    while time.time() < end and not condition():
        app.processEvents()
        time.sleep(0.01)
    return bool(condition())


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Ningún test toca el .env ni las preferencias reales."""
    from PySide6.QtCore import QSettings
    from app.gui import dialogs, env_editor, theme
    ini = str(tmp_path / "prefs.ini")
    monkeypatch.setattr(env_editor, "env_target_path", lambda: tmp_path / ".env")
    monkeypatch.setattr(theme, "_settings", lambda: QSettings(ini, QSettings.Format.IniFormat))
    monkeypatch.setattr(dialogs, "prefs", lambda: QSettings(ini, QSettings.Format.IniFormat))
    monkeypatch.setenv("SONGSCANNER_LANGUAGE", "es")


class Catalog:
    """Estado simulado de lo instalado / descargado. Cambia los atributos y llama a picker.refresh()."""

    def __init__(self) -> None:
        self.not_installed: set[str] = set()
        self.weights = {"mega53": False, "spleeter4": True, "spleeter5": True}
        self.models = {"scnet"}


@pytest.fixture
def catalog(monkeypatch):
    from app.gui import catalog_ui
    state = Catalog()
    real_items, real_models = catalog_ui.separator_items, catalog_ui.model_items
    monkeypatch.setattr(catalog_ui, "separator_items",
                        lambda: [replace(i, installed=i.id not in state.not_installed) for i in real_items()])
    monkeypatch.setattr(catalog_ui, "_weights", lambda sid, model=None: (
        (model in state.models, 0) if model else (state.weights.get(sid, True), MEGA_BYTES if sid == "mega53" else 0)))
    monkeypatch.setattr(catalog_ui, "model_items",
                        lambda sid, wd=None: [replace(m, installed=m.id in state.models) for m in real_models(sid, wd)])
    return state


class Asked:
    """Sustituye dialogs.ask / warn / info: apunta lo que se preguntó y contesta `answer`."""

    def __init__(self, answer: bool = True) -> None:
        self.answer, self.questions, self.warnings = answer, [], []
        self.save_answer, self.saves = "save", []           # ask_save: "save" / "discard" / None (cancelar)

    def ask_save(self, parent, title, text, details="", default="save"):
        self.saves.append((title, text, details, default))
        return self.save_answer

    def ask(self, parent, title, text, details=""):
        self.questions.append((title, text, details))
        return self.answer

    def warn(self, parent, title, text):
        self.warnings.append((title, text))

    info = warn


@pytest.fixture
def asked(monkeypatch):
    from app.gui import dialogs
    recorder = Asked()
    monkeypatch.setattr(dialogs, "ask", recorder.ask)
    monkeypatch.setattr(dialogs, "ask_save", recorder.ask_save)
    monkeypatch.setattr(dialogs, "warn", recorder.warn)
    monkeypatch.setattr(dialogs, "info", recorder.info)
    return recorder


class FakeJobs:
    """JobManager de mentira: apunta lo que se le pide y no lanza nada."""

    def __init__(self, accept: bool = True) -> None:
        from PySide6.QtCore import QObject, Signal

        class _Signals(QObject):
            finished = Signal(str, object)
            failed = Signal(str, str)
            cancelled = Signal(str)
            busy_changed = Signal(bool)
            library_changed = Signal()
        self._signals = _Signals()
        for name in ("finished", "failed", "cancelled", "busy_changed", "library_changed"):
            setattr(self, name, getattr(self._signals, name))
        self.accept, self.calls, self.is_busy = accept, [], False
        self.store = type("Store", (), {"list_songs": staticmethod(lambda: []),
                                        "load": staticmethod(lambda song_id, key: None)})()
        calls = self.calls                    # tareas cortas en segundo plano (medir tamaños…): se apuntan, no se lanzan
        self.light = type("Light", (), {"run": lambda _s, work, on_done, on_error=None:
                                        calls.append(("light", work, on_done))})()
        from app.gui.jobs import JobQueue
        self.queue = JobQueue(self)               # la cola de verdad (empieza ya lo que llega si no hay nada en marcha)

    def _call(self, name, *args):
        self.calls.append((name, *args))
        return self.accept

    def run_setup(self, title, work, on_success=None):
        # Mientras «se descarga» hay un trabajo en marcha; al llamar a on_success (fin de la descarga), ya no.
        def done(result, callback=on_success):
            self.is_busy = False
            if callback:
                callback(result)
        accepted = self._call("setup", title, work, done)
        self.is_busy = self.is_busy or accepted
        return accepted

    def process(self, *args):
        return self._call("process", *args)

    def estimate(self, *args):
        return self._call("estimate", *args)

    def benchmark(self, *args, **kwargs):
        self.last_stage = kwargs.get("stage", "")
        return self._call("benchmark", *args)

    def chain(self, *args):
        return self._call("chain", *args)

    def names(self):
        return [c[0] for c in self.calls]


def make_song(folder: Path, seconds: float = 4.0, name: str = "cancion.wav") -> Path:
    from app.core.audio.wav import write_wav
    t = np.linspace(0, seconds, int(seconds * 44100), endpoint=False)
    signal = sum(np.sin(2 * np.pi * f * t) for f in (110, 440, 2000, 6000)) * 0.1
    path = folder / name
    write_wav(path, np.stack([signal] * 2, axis=1).astype(np.float32))
    return path


def make_library(folder: Path, transcribe: bool = True, name: str = "cancion.wav"):
    from app.core.processors.separation.registry import get_separator
    from app.core.processors.transcription.registry import get_transcriber
    from app.core.storage.stem_store import StemStore
    from app.core.storage.transcription_store import TranscriptionStore
    from app.services.separation_service import SeparationService
    from app.services.transcription_service import TranscriptionService
    store = StemStore(folder / "lib")
    song = make_song(folder, name=name)
    report = SeparationService(store).separate_song(song, get_separator("demo"))
    if transcribe:
        TranscriptionService(store, TranscriptionStore(store.root)).transcribe_song(
            song, get_transcriber("demo"), separator_key=report.separator_key)
    return store, song


def make_dataset(folder: Path, stems=("vocals", "drums", "bass", "other", "guitar"), songs: int = 2) -> Path:
    from app.core.audio.wav import write_wav
    audio = (np.random.default_rng(0).normal(0, 0.05, (22050, 2))).astype(np.float32)
    for index in range(songs):
        track = folder / "dataset" / f"song{index}"
        track.mkdir(parents=True)
        for stem in ("mixture", *stems):
            write_wav(track / f"{stem}.wav", audio)
    return folder / "dataset"


@pytest.fixture
def window(app, tmp_path):
    """Ventana principal con una canción separada y transcrita, abierta en el reproductor."""
    from app.gui.main_window import MainWindow
    store, _song = make_library(tmp_path)
    win = MainWindow(store=store)
    win.resize(1280, 820)
    win.show()
    entry = store.list_songs()[0]
    win.open_song(entry, entry.separations[0])
    player = win.ui.playerPage
    assert wait(app, lambda: len(player._docks) == 5 and any(p._notes for p in player._panels.values()))
    pump(app)
    yield win
    win.jobs.unsaved.keep_all()                             # sin preguntas al cerrar
    win.jobs.shutdown()
    win.engine.close()
    destroy(app, win)


def select(picker, separator_id: str) -> None:
    combo = picker.ui.separatorCombo
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i).id == separator_id))


def select_model(picker, model_id: str) -> None:
    combo = picker.ui.modelCombo
    combo.setCurrentIndex(next(i for i in range(combo.count()) if combo.itemData(i).id == model_id))


def wheel(app, widget, delta: int = -120) -> None:
    center = QPointF(widget.width() / 2, widget.height() / 2)
    event = QWheelEvent(center, widget.mapToGlobal(center), QPoint(0, 0), QPoint(0, delta), Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    app.sendEvent(widget, event)
    pump(app)


# ------------------------------------------------------------------------------------------- vistas de la pista

def view_marks(panel) -> list[bool]:
    return [panel.ui.waveButton.isChecked(), panel.ui.rollButton.isChecked(), panel.ui.scoreButton.isChecked()]


def test_view_buttons_are_exclusive(app, window):
    panel = window.ui.playerPage._panels["bass"]
    assert view_marks(panel) == [True, False, False]
    for button, expected in ((panel.ui.rollButton, [False, True, False]), (panel.ui.scoreButton, [False, False, True]),
                             (panel.ui.waveButton, [True, False, False]), (panel.ui.rollButton, [False, True, False])):
        button.click()
        pump(app)
        assert view_marks(panel) == expected


def test_clicking_the_marked_view_keeps_it_marked(app, window):
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.rollButton.click()
    panel.ui.rollButton.click()                             # segundo clic: no se puede quedar sin vista
    assert view_marks(panel) == [False, True, False] and panel.ui.viewStack.currentIndex() == 1


def test_source_buttons_do_not_disturb_view_buttons(app, window):
    """El fallo original: Original/Sintetizado y las tres vistas se pisaban entre sí."""
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.scoreButton.click()
    panel.set_synth_available(True)                        # como si el sintetizador ya estuviera preparado
    panel.ui.synthButton.click()
    assert view_marks(panel) == [False, False, True]
    assert panel.ui.synthButton.isChecked() and not panel.ui.originalButton.isChecked()
    panel.ui.originalButton.click()
    assert view_marks(panel) == [False, False, True]
    assert panel.ui.originalButton.isChecked() and not panel.ui.synthButton.isChecked()


def test_views_are_independent_between_tracks(app, window):
    panels = window.ui.playerPage._panels
    panels["bass"].ui.rollButton.click()
    panels["vocals"].ui.scoreButton.click()
    assert view_marks(panels["bass"]) == [False, True, False]
    assert view_marks(panels["vocals"]) == [False, False, True]
    assert view_marks(panels["other"]) == [True, False, False]


def test_every_panel_always_has_exactly_one_view(app, window):
    rng = random.Random(3)
    panels = list(window.ui.playerPage._panels.values())
    for _ in range(150):
        panel = rng.choice(panels)
        rng.choice([panel.ui.waveButton, panel.ui.rollButton, panel.ui.scoreButton, panel.ui.muteButton,
                    panel.ui.soloButton, panel.ui.originalButton]).click()
        for other in panels:
            assert sum(view_marks(other)) == 1


def test_mix_and_drums_hide_the_views_they_lack(app, window):
    panels = window.ui.playerPage._panels
    assert not panels["mix"].ui.rollButton.isVisibleTo(panels["mix"])
    assert not panels["drums"].ui.scoreButton.isVisibleTo(panels["drums"])
    panels["mix"].show_view(2)                              # pedir una vista que no tiene → ondas
    assert view_marks(panels["mix"])[0] and panels["mix"].ui.viewStack.currentIndex() == 0


def test_view_without_notes_shows_notice_and_recovers(app):
    from app.gui.widgets.track_panel import PAGE_EMPTY, PAGE_ROLL, TrackPanel
    panel = TrackPanel("bass", "Bajo")
    panel.show()
    panel.ui.rollButton.click()
    assert panel.ui.viewStack.currentIndex() == PAGE_EMPTY and panel.ui.rollButton.isChecked()
    assert not panel.ui.followButton.isVisibleTo(panel)
    from app.core.models.note import NoteEvent
    panel.set_notes([NoteEvent(pitch=40, start=0.5, end=1.0, velocity=90)], None, "x")
    assert panel.ui.viewStack.currentIndex() == PAGE_ROLL and panel.ui.followButton.isVisibleTo(panel)
    panel.close()


# ------------------------------------------------------------------------------------------- seguir la canción

def test_follow_button_only_in_piano_roll(app, window):
    panel = window.ui.playerPage._panels["bass"]
    tools = (panel.ui.followButton, panel.ui.zoomInButton, panel.ui.zoomOutButton)
    assert not any(b.isVisibleTo(panel) for b in tools)
    panel.ui.rollButton.click()
    assert all(b.isVisibleTo(panel) for b in tools) and panel.ui.followButton.isChecked()
    panel.ui.waveButton.click()
    assert not any(b.isVisibleTo(panel) for b in tools)


def test_follow_turns_off_on_manual_scroll_and_back_on_click(app, window):
    player = window.ui.playerPage
    panel = player._panels["bass"]
    panel.ui.rollButton.click()
    roll = panel.ui.pianoRoll
    roll.set_zoom(400)                                      # 4 s de canción no caben: hay hacia dónde desplazar
    player._on_position(0.2)
    assert roll.canvas.follow and panel.ui.followButton.isChecked()

    wheel(app, roll.canvas, -240)                           # el usuario mueve la vista
    assert not roll.canvas.follow and not panel.ui.followButton.isChecked()
    moved = roll.canvas.view_start
    player._on_position(0.4)                                # la canción sigue; la vista se queda donde la dejó
    assert roll.canvas.view_start == moved

    panel.ui.followButton.click()                           # volver a seguir
    assert roll.canvas.follow and panel.ui.followButton.isChecked()
    left, right = roll.canvas.view_start, roll.canvas.view_start + roll.canvas.visible_seconds
    assert left <= 0.4 <= right


def test_follow_turns_off_even_if_the_view_cannot_move(app, window):
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.rollButton.click()
    wheel(app, panel.ui.pianoRoll.canvas, 120)              # al principio: rueda hacia atrás, la vista no cambia
    pump(app, 10)
    assert panel.ui.followButton.isChecked() == panel.ui.pianoRoll.canvas.follow


def test_scrollbar_drag_turns_follow_off(app, window):
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.rollButton.click()
    roll = panel.ui.pianoRoll
    roll.set_zoom(400)
    pump(app)
    roll.scrollbar.setValue(roll.scrollbar.maximum())
    pump(app)
    assert panel.ui.followButton.isChecked() == roll.canvas.follow


def test_zoom_buttons_keep_follow_state(app, window):
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.rollButton.click()
    canvas = panel.ui.pianoRoll.canvas
    before = canvas.px_per_second
    panel.ui.zoomInButton.click()
    assert canvas.px_per_second > before and canvas.follow and panel.ui.followButton.isChecked()
    panel.ui.followButton.click()                           # dejar de seguir a propósito
    panel.ui.zoomOutButton.click()
    panel.ui.zoomOutButton.click()
    assert canvas.px_per_second < before * 1.01 and not canvas.follow and not panel.ui.followButton.isChecked()


def test_zoom_limits_do_not_crash(app, window):
    panel = window.ui.playerPage._panels["bass"]
    panel.ui.rollButton.click()
    for button in (panel.ui.zoomInButton, panel.ui.zoomOutButton):
        for _ in range(60):
            button.click()
    assert panel.ui.pianoRoll.canvas.px_per_second > 0


def test_follow_all_and_full_roll(app, window):
    player = window.ui.playerPage
    for panel in player._panels.values():
        panel.roll_controls.set_follow(False)
    player.ui.fullRollFollowButton.click()
    assert not player.ui.fullRoll.canvas.follow
    player.ui.actionFollowAll.trigger()
    assert all(p.ui.pianoRoll.canvas.follow and p.ui.followButton.isChecked() for p in player._panels.values())
    assert player.ui.fullRoll.canvas.follow and player.ui.fullRollFollowButton.isChecked()


# ------------------------------------------------------------------------------------------- docks

def test_position_updates_are_throttled(app, window):
    player = window.ui.playerPage
    calls = []
    original = player._on_position
    player._on_position = lambda seconds: (calls.append(seconds), original(seconds))
    for i in range(200):
        player._queue_position(i / 100)
    assert wait(app, lambda: bool(calls), 2)
    pump(app, 20)
    assert len(calls) <= 3 and calls[-1] == pytest.approx(1.99)


def test_hidden_panels_do_not_repaint_but_remember_position(app, window):
    player = window.ui.playerPage
    window.go_to(0)                                         # otra página: el reproductor no se ve
    pump(app)
    player._on_position(1.5)
    panel = player._panels["bass"]
    assert panel._position == 1.5
    panel.show_view(1)
    assert panel.ui.pianoRoll.canvas.position == 1.5


def test_float_resize_and_redock(app, window):
    player = window.ui.playerPage
    dock = player._docks[2]
    dock.setFloating(True)
    pump(app)
    assert dock.isFloating() and dock.width() >= 420
    dock.resize(60, 40)                                     # el usuario intenta dejarla diminuta
    pump(app)
    player._on_position(1.0)
    dock.setFloating(False)
    pump(app)
    assert not dock.isFloating()


def test_reset_layout_brings_everything_back(app, window):
    player = window.ui.playerPage
    for dock in player._docks:
        dock.setFloating(True)
    player._docks[0].close()
    player.ui.mixerDock.close()
    player.ui.transportDock.setFloating(True)
    pump(app)
    player.ui.actionResetLayout.trigger()
    pump(app)
    for dock in player._docks + [player.ui.mixerDock, player.ui.transportDock]:
        assert not dock.isFloating() and not dock.isHidden()


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_dock_stress_random_operations(app, window, seed):
    """Flotar, apilar, partir, cerrar, cambiar de vista, mover la posición y restablecer, al azar: sin excepciones."""
    player = window.ui.playerPage
    host = player.tracksHost
    rng = random.Random(seed)
    errors = []
    old_hook = sys.excepthook
    sys.excepthook = lambda *info: errors.append(info)      # las excepciones en slots de Qt llegan aquí
    try:
        for step in range(250):
            dock = rng.choice(player._docks)
            other = rng.choice(player._docks)
            panel = dock.widget()
            action = rng.randrange(12)
            if action == 0:
                dock.setFloating(not dock.isFloating())
            elif action == 1 and dock is not other and not dock.isFloating() and not other.isFloating():
                host.tabifyDockWidget(dock, other)
            elif action == 2 and dock is not other and not dock.isFloating() and not other.isFloating():
                host.splitDockWidget(dock, other, rng.choice([Qt.Orientation.Horizontal, Qt.Orientation.Vertical]))
            elif action == 3:
                dock.setVisible(not dock.isVisible())
            elif action == 4:
                panel.show_view(rng.randrange(3))
            elif action == 5:
                player._queue_position(rng.random() * 4)
            elif action == 6:
                dock.resize(rng.randrange(1, 900), rng.randrange(1, 500))
            elif action == 7:
                player.reset_layout()
            elif action == 8:
                panel.ui.muteButton.click()
            elif action == 9:
                panel.ui.followButton.click()
            elif action == 10:
                window.go_to(rng.randrange(6))
            else:
                player._on_position(rng.random() * 4)
            if step % 5 == 0:
                pump(app, 2)
        player.reset_layout()
        pump(app, 10)
    finally:
        sys.excepthook = old_hook
    assert not errors, errors[0]
    assert len(player._docks) == 5 and all(sum(view_marks(d.widget())) == 1 for d in player._docks)


def test_reopening_songs_with_floating_docks(app, window, tmp_path):
    """Abrir otra canción con ventanas flotando: los docks viejos desaparecen y no queda ninguno huérfano."""
    player = window.ui.playerPage
    store = window.store if hasattr(window, "store") else player.jobs.store
    entry = store.list_songs()[0]
    for _round in range(4):
        for dock in player._docks[::2]:
            dock.setFloating(True)
        old = list(player._docks)
        pump(app)
        window.open_song(entry, entry.separations[0])
        assert wait(app, lambda: len(player._docks) == 5 and player._docks[0] not in old)
        pump(app, 10)
    names = [d.objectName() for d in player.tracksHost.findChildren(QtWidgets.QDockWidget)]
    assert sorted(names) == sorted(d.objectName() for d in player._docks)
    assert not any(w.isVisible() and w.objectName().startswith("track_") and w not in player._docks
                   for w in app.topLevelWidgets())


def test_mute_and_solo_stay_in_sync_with_mixer(app, window):
    player = window.ui.playerPage
    panel = player._panels["bass"]
    check, solo = player._mixer_rows["bass"]
    panel.ui.muteButton.click()
    assert not check.isChecked()
    check.setChecked(True)
    assert not panel.ui.muteButton.isChecked()
    solo.click()
    assert panel.ui.soloButton.isChecked()
    player._panels["vocals"].ui.soloButton.click()          # el solo pasa a otra pista
    assert not panel.ui.soloButton.isChecked() and not solo.isChecked()


def test_navigation_buttons_are_exclusive(app, window):
    ui = window.ui
    buttons = [b for b in ui.sideBar.findChildren(QtWidgets.QToolButton) if b.isCheckable()]
    assert len(buttons) >= 5
    for button in buttons:
        button.click()
        pump(app)
        assert [b for b in buttons if b.isChecked()] == [button]


# ------------------------------------------------------------------------------------------- ondas

@pytest.mark.parametrize("data", [
    None,
    np.zeros((0, 2), dtype=np.float32),
    np.zeros((5, 2), dtype=np.float32),
    np.ones(3, dtype=np.float32),
    (np.random.default_rng(0).normal(0, 0.3, (50_000, 2))).astype(np.float32),
    (np.random.default_rng(0).integers(-30000, 30000, (9000, 2))).astype(np.int16),
    np.full((4000, 2), np.nan, dtype=np.float32),
])
def test_waveform_survives_odd_audio(app, data):
    from app.gui.widgets.waveform import WaveformWidget, compute_peaks
    peaks = compute_peaks(data)
    assert peaks.ndim == 1 and np.isfinite(peaks).all() and (peaks >= 0).all() and (peaks <= 1).all()
    widget = WaveformWidget()
    widget.set_audio(data)
    widget.set_duration(3.0)
    for size in ((300, 80), (1, 1), (0, 0), (4000, 30)):
        widget.resize(*size)
        widget.set_position(1.0)
        widget.grab()
    widget.set_duration(0.0)
    widget.set_position(-5.0)
    widget.grab()


def test_waveform_peaks_shape_and_range():
    from app.gui.widgets.waveform import BUCKETS, compute_peaks
    t = np.linspace(0, 1, 44100)
    peaks = compute_peaks(np.stack([np.sin(2 * np.pi * 50 * t) * 0.5] * 2, axis=1).astype(np.float32))
    assert peaks.shape == (BUCKETS,) and peaks.min() >= 0.0
    assert peaks.max() == pytest.approx(0.5, abs=0.02)


def test_waveform_click_seeks(app):
    from PySide6.QtTest import QTest
    from app.gui.widgets.waveform import WaveformWidget
    widget = WaveformWidget()
    widget.set_audio(np.zeros((1000, 2), dtype=np.float32))
    widget.set_duration(10.0)
    widget.resize(200, 60)
    seen = []
    widget.seek_requested.connect(seen.append)
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(100, 30))
    assert seen and seen[0] == pytest.approx(5.0, abs=0.2)


# ------------------------------------------------------------------------------------------- estado de separadores

def test_state_texts_and_sizes():
    from app.gui import catalog_ui as c
    assert c.format_size(0) == "" and c.format_size(80_000_000) == "80 MB" and c.format_size(MEGA_BYTES) == "1.37 GB"
    assert "1.37 GB" in c.state_text(c.Readiness(True, False, MEGA_BYTES))
    assert c.state_text(c.Readiness(True, False)) == "falta descargar"
    assert c.state_text(c.Readiness(False, False)) == "falta instalar"
    assert c.state_text(c.Readiness(True, True)) == "descargado"
    assert c.state_text(c.Readiness(True, True), "package") == "instalado"


def test_fill_keeps_selection_and_is_silent(app, catalog):
    from app.gui import catalog_ui as c
    combo = QtWidgets.QComboBox()
    c.fill_separators(combo)
    index = next(i for i in range(combo.count()) if combo.itemData(i).id == "mega53")
    combo.setCurrentIndex(index)
    emitted = []
    combo.currentIndexChanged.connect(emitted.append)
    catalog.weights["mega53"] = True                        # se ha descargado: cambia el orden y el texto
    c.fill_separators(combo)
    assert combo.currentData(c.ITEM_ROLE).id == "mega53" and not emitted
    assert "instalado" in combo.currentText()


# ------------------------------------------------------------------------------------------- preguntar siempre

@pytest.mark.parametrize("separator_id,model,expected", [
    ("mega53", None, "1.37 GB"), ("scnet", "scnet_large", "scnet_large"), ("spleeter4", None, "Spleeter 4")])
def test_ensure_ready_always_asks_before_downloading(app, catalog, asked, separator_id, model, expected):
    from app.gui import catalog_ui as c
    catalog.weights["spleeter4"] = False
    jobs, resumed = FakeJobs(), []
    for _ in range(3):                                      # cada vez que se intenta, se vuelve a preguntar
        assert not c.ensure_ready(None, jobs, separator_id, model, lambda: resumed.append(1))
    assert len(asked.questions) == 3 and expected in asked.questions[0][1]
    assert jobs.names() == ["setup"] * 3 and not resumed
    jobs.calls[0][3]("ok")                                  # la descarga termina → se reanuda lo pedido
    assert resumed == [1]


def test_ensure_ready_does_nothing_if_the_user_says_no(app, catalog, asked):
    from app.gui import catalog_ui as c
    asked.answer = False
    jobs = FakeJobs()
    assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)
    assert len(asked.questions) == 1 and not jobs.calls


def test_ensure_ready_warns_when_another_job_is_running(app, catalog, asked):
    from app.gui import catalog_ui as c
    jobs = FakeJobs(accept=False)
    assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)
    assert asked.warnings and "trabajo en curso" in asked.warnings[0][0]


def test_ensure_ready_asks_to_install_the_package_first(app, catalog, asked, monkeypatch):
    from app.gui import catalog_ui as c
    from app.terminal.installers import InstallPlan
    catalog.not_installed.add("mega53")
    monkeypatch.setattr(c, "install_plan", lambda cid: InstallPlan("PyTorch", (("pip", "install", "torch"),), "nota"))
    monkeypatch.setattr(c, "can_install", lambda: (True, ""))
    jobs = FakeJobs()
    assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)
    assert "no está instalado" in asked.questions[0][1] and "pip install torch" in asked.questions[0][2]
    assert jobs.names() == ["setup"] and "PyTorch" in jobs.calls[0][1]


def test_ensure_installed_explains_when_it_cannot_install(app, catalog, asked, monkeypatch):
    from app.gui import catalog_ui as c
    catalog.not_installed.add("mega53")
    jobs = FakeJobs()
    monkeypatch.setattr(c, "install_plan", lambda cid: None)
    assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)
    assert asked.warnings and not asked.questions and not jobs.calls
    from app.terminal.installers import InstallPlan
    monkeypatch.setattr(c, "install_plan", lambda cid: InstallPlan("X", (("pip",),), ""))
    monkeypatch.setattr(c, "can_install", lambda: (False, "Aplicación empaquetada"))
    assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)
    assert asked.warnings[-1][1] == "Aplicación empaquetada" and not jobs.calls


def test_download_work_calls_the_backend_and_can_be_cancelled(catalog, monkeypatch):
    from app.core.processors.separation import mega53_separator as mega
    from app.gui import catalog_ui as c
    from app.core.processors.separation.registry import separator_class
    from app.gui.jobs import SetupCancelled
    seen = []

    def fake_download(weights_dir=None, progress=None):
        for step in range(5):
            progress(step / 5, f"bloque {step}")

    monkeypatch.setattr(mega, "download_weights", fake_download)
    assert c._download_work("mega53", None)(lambda f, m: seen.append(f), lambda: False) == "mega53"
    assert seen == [0.0, 0.2, 0.4, 0.6, 0.8]

    scnet = separator_class("scnet")                    
    monkeypatch.setattr(scnet, "fetch_weights", classmethod(lambda cls, model, progress=None, folder=None:
                                                             progress(0.5, model)))
    assert c._download_work("scnet", "scnet_large")(lambda f, m: seen.append(m), lambda: False) == "scnet_large"
    assert seen[-1] == "scnet_large"

    cancelled = iter([False, False, True, True, True, True])
    with pytest.raises(SetupCancelled):
        c._download_work("mega53", None)(lambda f, m: None, lambda: next(cancelled))

    def failing(weights_dir=None, progress=None):
        raise OSError("sin conexión")
    monkeypatch.setattr(mega, "download_weights", failing)
    with pytest.raises(OSError):
        c._download_work("mega53", None)(lambda f, m: None, lambda: False)
    with pytest.raises(SetupCancelled):                     # error del backend tras cancelar = cancelado
        c._download_work("mega53", None)(lambda f, m: None, lambda: True)


def test_real_download_job_runs_in_background_and_resumes(app, catalog, asked, monkeypatch, tmp_path):
    """Con el JobManager de verdad: pregunta → descarga en segundo plano → al terminar reanuda."""
    from app.core.processors.separation import mega53_separator as mega
    from app.core.storage.stem_store import StemStore
    from app.gui import catalog_ui as c
    from app.gui.jobs import JobManager

    import threading
    go = threading.Event()

    def fake_download(weights_dir=None, progress=None):
        go.wait(10)                                         # «descargando» hasta que el test dé paso
        progress(None, "sin porcentaje")                    # algunas descargas no dan porcentaje
        progress(1.0, "hecho")
        catalog.weights["mega53"] = True

    monkeypatch.setattr(mega, "download_weights", fake_download)
    jobs = JobManager(StemStore(tmp_path / "lib"))
    resumed, progress = [], []
    jobs.progress.connect(lambda fraction, message: progress.append(fraction))
    try:
        assert not c.ensure_ready(None, jobs, "mega53", None, lambda: resumed.append(1))
        assert jobs.is_busy
        assert not c.ensure_ready(None, jobs, "mega53", None, lambda: None)    # ocupado: avisa, no lanza otro
        assert asked.warnings
        go.set()
        assert wait(app, lambda: bool(resumed), 10)
        assert not jobs.is_busy and -1.0 in progress and 1.0 in progress
        assert c.ensure_ready(None, jobs, "mega53", None, lambda: None)        # ya descargado: no pregunta más
        assert len(asked.questions) == 2
    finally:
        jobs.shutdown()


def test_failed_download_reports_and_frees_the_queue(app, catalog, asked, monkeypatch, tmp_path):
    from app.core.processors.separation import mega53_separator as mega
    from app.core.storage.stem_store import StemStore
    from app.gui import catalog_ui as c
    from app.gui.jobs import JobManager

    def failing(weights_dir=None, progress=None):
        raise OSError("sin conexión")

    monkeypatch.setattr(mega, "download_weights", failing)
    jobs = JobManager(StemStore(tmp_path / "lib"))
    failures, resumed = [], []
    jobs.failed.connect(lambda kind, message: failures.append((kind, message)))
    try:
        c.ensure_ready(None, jobs, "mega53", None, lambda: resumed.append(1))
        assert wait(app, lambda: bool(failures), 10)
        assert failures[0][0] == "setup" and "sin conexión" in failures[0][1]
        assert not jobs.is_busy and not resumed
    finally:
        jobs.shutdown()


# ------------------------------------------------------------------------------------------- selector de separador

@pytest.fixture
def picker(app, catalog):
    from app.gui.widgets.separator_picker import SeparatorPicker
    widget = SeparatorPicker()
    widget.show()
    pump(app)
    yield widget
    destroy(app, widget)


def test_picker_shows_status_for_every_separator(app, catalog, picker):
    catalog.not_installed.add("spleeter5")
    picker.refresh()
    expected = {"demo": ("ready", "Listo"), "mega53": ("busy", "1.37 GB"), "spleeter5": ("error", "Falta instalar"),
                "spleeter4": ("ready", "Listo")}
    for separator_id, (style, text) in expected.items():
        select(picker, separator_id)
        assert picker.separator_id == separator_id
        assert picker.ui.statusLabel.property("state") == style and text in picker.ui.statusLabel.text()
        assert picker.ui.statusIcon.pixmap() is not None and not picker.ui.statusIcon.pixmap().isNull()


def test_picker_refreshes_when_shown(app, catalog, picker):
    select(picker, "mega53")
    picker.hide()
    catalog.weights["mega53"] = True                        # se descargó mientras estabas en otra página
    picker.show()
    pump(app)
    assert picker.separator_id == "mega53" and picker.readiness().ready
    assert picker.ui.statusLabel.property("state") == "ready"


def test_picker_mega53_instruments(app, catalog, picker):
    from app.core.processors.separation.mega53_separator import DEFAULT_SELECTION, available_instruments
    select(picker, "demo")                                  # con otros separadores: sus propias pistas, todas marcadas
    assert picker.instruments() is None and set(picker.kept_stems()) == {"vocals", "drums", "bass"}
    picker.set_instruments_mode("mega53")                   # modo antiguo: lista solo con Mega 53
    assert not picker.ui.instrumentsBox.isVisibleTo(picker)
    picker.set_instruments_mode("stems")
    select(picker, "mega53")
    assert picker.ui.instrumentsBox.isVisibleTo(picker)
    assert picker.ui.instrumentsList.count() == len(available_instruments())
    assert set(picker.instruments()) == set(DEFAULT_SELECTION)
    item = picker.ui.instrumentsList.item(picker.ui.instrumentsList.count() - 1)
    item.setCheckState(Qt.CheckState.Checked)
    marked = set(picker.instruments())
    assert item.data(Qt.ItemDataRole.UserRole) in marked
    picker.refresh()                                        # refrescar no borra lo que el usuario había marcado
    assert set(picker.instruments()) == marked
    assert picker.make().stems[-1] == "other" and set(picker.make().stems) == marked | {"other"}


def test_picker_instrument_names_are_not_cut(app, catalog, picker):
    select(picker, "mega53")
    listing = picker.ui.instrumentsList
    metrics = listing.fontMetrics()
    for i in range(listing.count()):
        assert listing.item(i).sizeHint().width() >= metrics.horizontalAdvance(listing.item(i).text()) + 60


def test_picker_custom_choices(app, catalog, picker):
    picker.set_instrument_choices(["vocals", "drums", "bass", "other", "guitar"], "Pistas del dataset")
    select(picker, "demo")                                  # el demo no entrega guitarra
    assert picker.ui.instrumentsBox.isVisibleTo(picker) and picker.ui.instrumentsLabel.text() == "Pistas del dataset"
    assert set(picker.checked_stems()) == {"vocals", "drums", "bass", "other"}
    assert picker.instruments() is None
    guitar = next(picker.ui.instrumentsList.item(i) for i in range(5)
                  if picker.ui.instrumentsList.item(i).data(Qt.ItemDataRole.UserRole) == "guitar")
    assert not guitar.flags() & Qt.ItemFlag.ItemIsEnabled and guitar.toolTip()
    select(picker, "mega53")                                # Mega 53 sí: se marca y se le pide
    assert set(picker.checked_stems()) == {"vocals", "drums", "bass", "other", "guitar"}
    assert set(picker.instruments()) == {"vocals", "drums", "bass", "guitar"}
    picker.set_instruments_mode("hidden")
    assert not picker.ui.instrumentsBox.isVisibleTo(picker) and picker.checked_stems() == []


def test_picker_emits_changed(app, catalog, picker):
    seen = []
    picker.changed.connect(lambda: seen.append(1))
    select(picker, "mega53")
    assert seen
    seen.clear()
    picker.ui.instrumentsList.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert seen
    seen.clear()
    picker.refresh()
    assert not seen                                         # refrescar no es un cambio del usuario


def test_picker_survives_language_change(app, catalog, picker):
    from app.gui import i18n
    select(picker, "mega53")
    picker.ui.instrumentsList.item(0).setCheckState(Qt.CheckState.Unchecked)
    marks = set(picker.instruments())
    try:
        i18n.set_language("en", persist=False)
        pump(app)
        assert picker.separator_id == "mega53" and set(picker.instruments()) == marks
        assert "Download" in picker.ui.statusLabel.text() or "download" in picker.ui.statusLabel.text()
        assert picker.ui.instrumentsList.item(1).text() == i18n.stem_name(picker.ui.instrumentsList.item(1).data(Qt.ItemDataRole.UserRole))
    finally:
        i18n.set_language("es", persist=False)
        pump(app)


# ------------------------------------------------------------------------------------------- procesar

@pytest.fixture
def process_page(app, catalog, asked, tmp_path, monkeypatch):
    from app.gui.pages import process_page as module
    page = module.ProcessPage()
    jobs = FakeJobs()
    page.setup(jobs)
    page.show()
    song = make_song(tmp_path)

    class Library:
        def import_song(self, path):
            from types import SimpleNamespace
            return SimpleNamespace(path=Path(path), title=Path(path).stem)
    monkeypatch.setattr(module, "LibraryService", Library)
    page.set_file(song)
    page.ui.transcribeCheck.setChecked(False)
    pump(app)
    yield page, jobs
    destroy(app, page)


def test_process_start_needs_a_file(app, catalog, asked):
    from app.gui.pages.process_page import ProcessPage
    page = ProcessPage()
    page.setup(FakeJobs())
    assert not page.ui.startButton.isEnabled()
    page.start()
    assert not page.jobs.calls


def test_process_with_ready_separator_starts_directly(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    assert page.ui.startButton.isEnabled()
    page.ui.startButton.click()
    assert jobs.names() == ["process"] and not asked.questions
    assert set(jobs.calls[0][2].stems) == {"vocals", "drums", "bass", "other"} and jobs.calls[0][3] is None


def test_process_asks_before_downloading_and_resumes(app, process_page, asked, catalog):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "mega53")
    page.ui.startButton.click()
    assert len(asked.questions) == 1 and "1.37 GB" in asked.questions[0][1]
    assert jobs.names() == ["setup"]                        # se descarga; todavía NO se procesa
    catalog.weights["mega53"] = True
    jobs.calls[0][3]("mega53")                              # termina la descarga
    assert jobs.names() == ["setup", "process"] and len(asked.questions) == 1
    assert "Listo" in page.ui.separatorChain.steps[0].picker.ui.statusLabel.text()


def test_process_declined_download_starts_nothing(app, process_page, asked):
    page, jobs = process_page
    asked.answer = False
    select(page.ui.separatorChain.steps[0].picker, "mega53")
    page.ui.startButton.click()
    page.ui.startButton.click()
    assert len(asked.questions) == 2 and not jobs.calls     # se vuelve a preguntar cada vez


def test_process_mega53_without_instruments_warns(app, process_page, asked):
    page, jobs = process_page
    picker = page.ui.separatorChain.steps[0].picker
    select(picker, "mega53")
    for i in range(picker.ui.instrumentsList.count()):
        picker.ui.instrumentsList.item(i).setCheckState(Qt.CheckState.Unchecked)
    page.ui.startButton.click()
    assert asked.warnings and not jobs.calls and not asked.questions


def test_process_passes_the_chosen_instruments(app, process_page, asked, catalog):
    page, jobs = process_page
    catalog.weights["mega53"] = True
    picker = page.ui.separatorChain.steps[0].picker
    picker.refresh()
    select(picker, "mega53")
    for i in range(picker.ui.instrumentsList.count()):
        item = picker.ui.instrumentsList.item(i)
        item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in ("vocals", "piano")
                           else Qt.CheckState.Unchecked)
    page.ui.startButton.click()
    assert jobs.names() == ["process"] and set(jobs.calls[0][2].stems) == {"vocals", "piano", "other"}


def test_process_transcriber_state_is_shown_and_asked(app, process_page, asked, monkeypatch):
    from app.gui import catalog_ui as c
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    page.ui.transcribeCheck.setChecked(True)
    combo = page.ui.transcriberCombo
    missing = [i for i in range(combo.count()) if not combo.itemData(i).installed]
    if not missing:
        pytest.skip("todos los transcriptores están instalados en este equipo")
    combo.setCurrentIndex(missing[0])
    pump(app)
    assert "falta instalar" in combo.currentText() and page.ui.transcriberInfoLabel.text()
    monkeypatch.setattr(c, "can_install", lambda: (True, ""))
    page.ui.startButton.click()
    assert "process" not in jobs.names()
    assert asked.questions or asked.warnings                # o pregunta si instalarlo, o explica por qué no puede


def test_process_while_busy_adds_to_the_queue(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    jobs.is_busy = True
    jobs.busy_changed.emit(True)
    assert page.ui.startButton.isEnabled() and page.ui.startButton.text() == "Añadir a la cola"
    assert page.ui.startButton.toolTip()
    page.ui.startButton.click()
    assert not jobs.calls and jobs.queue.pending() == 1       # espera su turno
    jobs.is_busy = False
    jobs.busy_changed.emit(False)                            # acaba lo de antes…
    pump(app)
    assert jobs.names() == ["process"] and jobs.queue.pending() == 0      # …y empieza sola
    assert page.ui.startButton.text() == "Procesar"


def test_process_rejects_unsupported_files(app, process_page, asked, tmp_path):
    page, _jobs = process_page
    before = page._path
    bad = tmp_path / "documento.txt"
    bad.write_text("hola")
    page.set_file(bad)
    assert page._path == before and asked.warnings


# ------------------------------------------------------------------------------------------- evaluar

def table_rows(table) -> list[list[str]]:
    return [[table.item(r, c).text() if table.item(r, c) else "" for c in range(table.columnCount())]
            for r in range(table.rowCount())]


def test_plain_resources_rc_import_also_works(app):
    """El error «No module named 'resources_rc'»: un ui_*.py generado sin --from-imports tiene que funcionar igual."""
    import app.gui.ui  # noqa: F401
    import resources_rc  # noqa: F401
    from app.gui.ui import resources_rc as packaged
    assert resources_rc is packaged
    from PySide6.QtCore import QFile
    assert QFile.exists(":/icons/play.svg")


def test_generated_ui_files_use_package_imports():
    for path in (ROOT / "app" / "gui" / "ui").glob("ui_*.py"):
        text = path.read_text(encoding="utf-8")
        assert "\nimport resources_rc" not in text, path.name


def test_build_ui_is_up_to_date():
    import subprocess
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_ui.py"), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_every_ui_file_loads(app):
    """Cada .ui (también si lo has editado en Designer) se puede cargar y tiene los widgets que usa el código."""
    import importlib
    for path in sorted((ROOT / "app" / "gui" / "ui").glob("ui_*.py")):
        module = importlib.import_module(f"app.gui.ui.{path.stem}")
        classes = [getattr(module, name) for name in dir(module) if name.startswith("Ui_")]
        assert classes, path.name


def test_crash_log_records_exceptions(tmp_path, monkeypatch):
    from app.gui import crash_log
    old_hook, old_file, old_path = sys.excepthook, crash_log._file, crash_log._path
    crash_log._file = None                                  # como si la aplicación arrancara ahora
    try:
        path = crash_log.install(tmp_path)
        assert path == tmp_path / "gui_crash.log" and crash_log.crash_log_path() == path
        assert crash_log.install(tmp_path / "otra") == path                 # solo se activa una vez
        try:
            raise ValueError("fallo de prueba")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        text = path.read_text(encoding="utf-8")
        assert "SongScanner iniciado" in text and "fallo de prueba" in text and "ValueError" in text
    finally:
        import faulthandler
        if crash_log._file is not None:
            crash_log._file.close()
        crash_log._file, crash_log._path = old_file, old_path
        sys.excepthook = old_hook
        if old_file is not None:
            faulthandler.enable(file=old_file, all_threads=True)
        else:
            faulthandler.disable()


def test_job_panel_follows_jobs(app, window):
    jobs = window.jobs
    assert jobs._begin("setup", "Descargando el modelo", "x")
    jobs._on_progress(0.37, "506/1368 MB")
    pump(app)
    panel = window.findChild(QtWidgets.QFrame, "JobPanel")
    assert panel is not None and panel.isVisible()
    assert not jobs._begin("setup", "otro", "")             # solo un trabajo pesado a la vez
    jobs._end()
    pump(app)
    assert not jobs.is_busy


def test_all_pages_render_in_both_themes_and_languages(app, window, catalog):
    from app.gui import i18n
    from app.gui.theme import theme_manager
    try:
        for mode in ("light", "dark"):
            theme_manager().set_mode(mode)
            for language in ("en", "es"):
                i18n.set_language(language, persist=False)
                for page in range(6):
                    window.go_to(page)
                    pump(app, 3)
                    assert not window.grab().isNull()
    finally:
        theme_manager().set_mode("dark")
        i18n.set_language("es", persist=False)
        pump(app)


# ------------------------------------------------------------------------------------------- ratón atascado

def test_guard_releases_a_stuck_mouse_grab(app, window, monkeypatch):
    """El fallo real: tras arrastrar un dock, se queda con el ratón capturado y ya no se puede clicar nada."""
    from app.gui import input_guard
    monkeypatch.setattr(input_guard, "buttons_down", lambda: False)        # nadie está pulsando el ratón
    player = window.ui.playerPage
    dock = player.ui.fullRollDock
    dock.show()
    releases = []
    original = type(dock).mouseReleaseEvent
    monkeypatch.setattr(type(dock), "mouseReleaseEvent", lambda self, e: (releases.append(self), original(self, e)))
    dock.grabMouse()                                                        # el arrastre que nunca terminó
    if QtWidgets.QWidget.mouseGrabber() is not dock:
        pytest.skip("esta plataforma no permite capturar el ratón sin pantalla")
    guard = window.input_guard
    before = guard.recoveries
    assert not guard.check()                                                # primera vez: solo sospecha
    assert QtWidgets.QWidget.mouseGrabber() is dock
    assert guard.check()                                                    # segunda: actúa
    assert QtWidgets.QWidget.mouseGrabber() is None and guard.recoveries == before + 1
    assert releases == [dock]                                               # recibió el «soltar» que le faltaba
    panel = player._panels["bass"]
    panel.ui.rollButton.click()                                             # y la interfaz vuelve a responder
    assert view_marks(panel) == [False, True, False]


def test_guard_does_not_interfere_with_real_drags_or_popups(app, window, monkeypatch):
    from app.gui import input_guard
    dock = window.ui.playerPage.ui.mixerDock
    dock.grabMouse()
    if QtWidgets.QWidget.mouseGrabber() is not dock:
        pytest.skip("esta plataforma no permite capturar el ratón sin pantalla")
    guard = window.input_guard
    try:
        monkeypatch.setattr(input_guard, "buttons_down", lambda: True)     # arrastre de verdad: botón pulsado
        assert not any(guard.check() for _ in range(6))
        assert QtWidgets.QWidget.mouseGrabber() is dock
        monkeypatch.setattr(input_guard, "buttons_down", lambda: False)
        monkeypatch.setattr(QtWidgets.QApplication, "activePopupWidget", staticmethod(lambda: dock))   # menú abierto
        assert not any(guard.check() for _ in range(6))
        assert QtWidgets.QWidget.mouseGrabber() is dock
    finally:
        dock.releaseMouse()
    assert not guard.check() and not guard.check()                          # sin nada capturado no hace nada


def test_guard_needs_two_consecutive_strikes(app, window, monkeypatch):
    from app.gui import input_guard
    dock = window.ui.playerPage.ui.mixerDock
    dock.grabMouse()
    if QtWidgets.QWidget.mouseGrabber() is not dock:
        pytest.skip("esta plataforma no permite capturar el ratón sin pantalla")
    guard = window.input_guard
    down = [False, True, False, True, False, False]
    # en Windows recover() vuelve a preguntar por los botones: después de la lista, «no hay ninguno pulsado»
    monkeypatch.setattr(input_guard, "buttons_down", lambda: down.pop(0) if down else False)
    assert [guard.check() for _ in range(6)] == [False, False, False, False, False, True]


def test_reset_layout_shortcut_recovers_the_mouse(app, window, monkeypatch):
    """Ctrl+R (teclado) devuelve el ratón y recoloca todo, aunque no se pueda clicar."""
    from PySide6.QtGui import QKeySequence
    from app.gui import input_guard
    monkeypatch.setattr(input_guard, "buttons_down", lambda: False)
    player = window.ui.playerPage
    action = player.ui.actionResetLayout
    assert action.shortcut() == QKeySequence("Ctrl+R")
    assert action.shortcutContext() == Qt.ShortcutContext.ApplicationShortcut
    player.ui.fullRollDock.setFloating(True)
    player._docks[1].setFloating(True)
    pump(app)
    player._docks[1].grabMouse()
    action.trigger()
    pump(app)
    assert QtWidgets.QWidget.mouseGrabber() is None
    assert not player.ui.fullRollDock.isFloating() and not player._docks[1].isFloating()


def test_recover_survives_a_deleted_grabber_and_hides_rubber_bands(app, monkeypatch):
    from app.gui import input_guard
    monkeypatch.setattr(input_guard, "buttons_down", lambda: False)
    band = QtWidgets.QRubberBand(QtWidgets.QRubberBand.Shape.Rectangle)
    band.setGeometry(0, 0, 50, 50)
    band.show()
    assert input_guard.recover("test")
    assert not band.isVisible()
    assert not input_guard.recover("test")                                  # nada atascado → False
    band.deleteLater()


def test_floating_dock_is_not_resized_during_the_drag(app, window, monkeypatch):
    """Al sacar un dock no se le toca hasta que se suelta el botón (tocarlo a mitad rompía el arrastre)."""
    from app.gui import input_guard
    player = window.ui.playerPage
    dock = player._docks[2]
    resized = []
    monkeypatch.setattr(type(dock), "resize", lambda self, *a: resized.append(a))
    monkeypatch.setattr(input_guard, "buttons_down", lambda: True)          # botón pulsado: arrastrando
    monkeypatch.setattr(player_module(), "TRACK_HEIGHT", 10_000)            # fuerza «es demasiado pequeño»
    dock.setFloating(True)
    wait(app, lambda: False, 0.5)
    assert not resized
    monkeypatch.setattr(input_guard, "buttons_down", lambda: False)         # suelta
    assert wait(app, lambda: bool(resized), 3)


def player_module():
    from app.gui.pages import player_page
    return player_page


# ------------------------------------------------------------------------------------------- espacio en disco

def test_storage_estimates():
    from app.gui import storage_estimate as est
    assert est.BYTES_PER_SECOND == 176_400                  # WAV de 16 bits, estéreo, 44,1 kHz
    assert est.process_bytes(60, 5) == 60 * 176_400 * 5
    assert est.benchmark_bytes(600, 4) == 600 * 176_400 * 4
    assert est.process_bytes(None, 4) == 0 and est.process_bytes(60, 0) == 0
    assert est.describe(0) == "" and est.describe(423_360_000) == "≈ 423 MB"
    assert est.format_size(5000) == "5 KB" and est.format_size(10) == "1 KB" and est.format_size(2_500_000_000) == "2.50 GB"


def test_estimate_matches_what_the_backend_really_writes(tmp_path):
    """La estimación tiene que parecerse a lo que de verdad ocupa una separación guardada."""
    from app.gui import storage_estimate as est
    store, song = make_library(tmp_path, transcribe=False)
    entry = store.list_songs()[0]
    real = store.disk_usage(entry.song_id, entry.separations[0])
    stems = len(store.load(entry.song_id, entry.separations[0]).stems)
    guess = est.process_bytes(est.song_seconds(song), stems)
    assert guess > 0 and abs(guess - real) / real < 0.02


def test_song_seconds_handles_missing_files(tmp_path):
    from app.gui import storage_estimate as est
    assert est.song_seconds(None) is None and est.song_seconds(tmp_path / "no-existe.wav") is None
    assert est.song_seconds(make_song(tmp_path, seconds=2.0)) == pytest.approx(2.0, abs=0.1)


# ------------------------------------------------------------------------------------------- procesar: guardar o no

def test_process_shows_the_estimated_size(app, process_page, catalog):
    page, _jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    assert "≈ 3 MB" in page.ui.saveInfoLabel.text() and "4 pistas" in page.ui.saveInfoLabel.text()     # 4 s × 4 pistas
    assert not hasattr(page.ui, "saveCheck")               # ya no hay casilla: siempre se pregunta al procesar
    catalog.weights["mega53"] = True
    page.ui.separatorChain.steps[0].picker.refresh()
    select(page.ui.separatorChain.steps[0].picker, "mega53")
    before = page.estimated_bytes()
    listing = page.ui.separatorChain.steps[0].picker.ui.instrumentsList
    listing.item(0).setCheckState(Qt.CheckState.Unchecked)  # menos instrumentos → menos disco
    assert page.estimated_bytes() < before


def test_process_always_asks_with_size(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    page.ui.startButton.click()
    assert len(asked.saves) == 1 and "≈ 3 MB" in asked.saves[0][1]
    assert jobs.names() == ["process"]
    pending = page.take_pending()
    assert pending.keep and not pending.existed and pending.key == "demo" and page.take_pending() is None


def test_process_save_dialog_can_cancel_or_discard(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    asked.save_answer = None                                # Cancelar: no se procesa
    page.ui.startButton.click()
    assert not jobs.calls and page.take_pending() is None
    asked.save_answer = "discard"                           # No guardar: se procesa como provisional
    page.ui.startButton.click()
    assert jobs.names() == ["process"] and page.take_pending().keep is False


def test_process_never_marks_existing_results_as_temporary(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    asked.save_answer = "discard"
    jobs.store.load = lambda song_id, key: object()         # esa separación ya estaba guardada
    page.ui.startButton.click()
    assert page.take_pending().existed is True


def test_last_save_answer_is_the_default(app, process_page, asked):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    asked.save_answer = "discard"
    page.ui.startButton.click()
    jobs.calls.clear()
    jobs._busy = False if hasattr(jobs, "_busy") else None
    page.ui.startButton.click()
    assert asked.saves[-1][3] == "discard"                  # botón por defecto = la última respuesta
    asked.save_answer = "save"
    page.ui.startButton.click()
    page.ui.startButton.click()
    assert asked.saves[-1][3] == "save"


# ------------------------------------------------------------------------------------------- canciones de la carpeta

def test_folder_songs_are_listed_sorted(app, process_page, tmp_path):
    from app.gui import dialogs
    from app.gui.pages.process_page import folder_songs
    page, _jobs = process_page
    folder = tmp_path / "album"
    folder.mkdir()
    for name in ("zeta.wav", "Beta.wav", "alfa.wav", "notas.txt"):
        (folder / name).write_bytes(Path(tmp_path / "cancion.wav").read_bytes() if name.endswith(".wav") else b"x")
    assert [p.name for p in folder_songs(folder)] == ["alfa.wav", "Beta.wav", "zeta.wav"]
    assert folder_songs(tmp_path / "no-existe") == []
    dialogs.remember_folder(folder)
    page._fill_folder_songs()
    combo = page.ui.folderSongsCombo
    assert combo.isEnabled() and [combo.itemText(i) for i in range(1, combo.count())] == ["alfa.wav", "Beta.wav", "zeta.wav"]
    assert "album" in combo.itemText(0) and "3" in combo.itemText(0)
    combo.setCurrentIndex(2)
    combo.activated.emit(2)                                 # el usuario elige «Beta.wav»
    assert page._path == folder / "Beta.wav" and "Beta.wav" in page.ui.fileLabel.text()
    assert combo.currentData() == folder / "Beta.wav"       # y se queda señalada para elegir la siguiente
    combo.activated.emit(0)                                 # la primera línea es solo el rótulo
    assert page._path == folder / "Beta.wav"


def test_folder_combo_without_songs(app, process_page, tmp_path):
    from app.gui import dialogs
    page, _jobs = process_page
    empty = tmp_path / "vacia"
    empty.mkdir()
    dialogs.remember_folder(empty)
    page._fill_folder_songs()
    assert not page.ui.folderSongsCombo.isEnabled() and "vacia" in page.ui.folderSongsCombo.itemText(0)


# ------------------------------------------------------------------------------------------- sin guardar

@pytest.fixture
def unsaved_library(tmp_path):
    from app.core.storage.transcription_store import TranscriptionStore
    from app.gui.unsaved import UnsavedResults
    store, _song = make_library(tmp_path)
    entry = store.list_songs()[0]
    tstore = TranscriptionStore(store.root)
    return store, tstore, entry, UnsavedResults(store, tstore)


def test_unsaved_keep_leaves_everything(app, unsaved_library):
    store, tstore, entry, unsaved = unsaved_library
    key = entry.separations[0]
    seen = []
    unsaved.changed.connect(lambda: seen.append(1))
    unsaved.add(entry.song_id, key, entry.title)
    unsaved.add(entry.song_id, key, entry.title)             # dos veces = una
    assert len(unsaved.items()) == 1 and unsaved.contains(entry.song_id, key) and unsaved.size() > 100_000 and seen
    unsaved.keep(entry.song_id, key)
    assert not unsaved.items() and store.load(entry.song_id, key) is not None
    assert tstore.list_transcriptions(entry.song_id, key)


def test_unsaved_discard_deletes_separation_and_transcription(app, unsaved_library):
    store, tstore, entry, unsaved = unsaved_library
    key = entry.separations[0]
    unsaved.add(entry.song_id, key, entry.title)
    unsaved.discard_all()
    assert not unsaved.items() and store.load(entry.song_id, key) is None
    assert not tstore.list_transcriptions(entry.song_id, key)
    assert store.list_songs() == [] and not store.song_dir(entry.song_id).exists()


def test_unsaved_discard_keeps_other_separations_of_the_song(app, unsaved_library):
    import shutil
    store, _tstore, entry, unsaved = unsaved_library
    key = entry.separations[0]
    shutil.copytree(store.separation_dir(entry.song_id, key), store.separation_dir(entry.song_id, "otra"))
    unsaved.add(entry.song_id, "otra", entry.title)
    unsaved.discard(entry.song_id, "otra")
    assert store.load(entry.song_id, key) is not None and store.load(entry.song_id, "otra") is None


def test_unsaved_list_survives_a_restart(app, unsaved_library):
    from app.gui.unsaved import UnsavedResults
    store, tstore, entry, unsaved = unsaved_library
    unsaved.add(entry.song_id, entry.separations[0], entry.title)
    again = UnsavedResults(store, tstore)                   # como si la aplicación se hubiera cerrado de golpe
    assert [i.title for i in again.items()] == [entry.title]
    store.delete(entry.song_id)                             # si ya no existe en disco, deja de estar pendiente
    assert UnsavedResults(store, tstore).items() == []


def test_processing_without_saving_marks_the_song(app, window, asked):
    """Flujo completo con la ventana real: «no guardar» → queda marcada → se avisa en biblioteca y reproductor."""
    from app.gui.pages.process_page import PendingProcess
    entry = window.jobs.store.list_songs()[0]
    key = entry.separations[0]
    window.ui.processPage._pending = PendingProcess(entry.song_id, key, entry.title, keep=False, existed=False)
    window._on_job_finished("process", None)
    assert window.jobs.unsaved.contains(entry.song_id, key)
    assert "SIN GUARDAR" in window.ui.libraryPage.ui.songList.item(0).text()
    player = window.ui.playerPage
    assert player.ui.actionKeep.isVisible()
    player.ui.actionKeep.trigger()                          # «Guardar en la biblioteca»
    assert not window.jobs.unsaved.items() and not player.ui.actionKeep.isVisible()
    assert "SIN GUARDAR" not in window.ui.libraryPage.ui.songList.item(0).text()


def test_processing_with_saving_or_existing_is_not_marked(app, window):
    from app.gui.pages.process_page import PendingProcess
    entry = window.jobs.store.list_songs()[0]
    for pending in (PendingProcess(entry.song_id, "demo", "x", keep=True, existed=False),
                    PendingProcess(entry.song_id, "demo", "x", keep=False, existed=True), None):
        window.ui.processPage._pending = pending
        window._on_job_finished("process", None)
        assert not window.jobs.unsaved.items()


@pytest.mark.parametrize("answer,closes,kept", [("save", True, True), ("discard", True, False), (None, False, True)])
def test_exit_asks_about_unsaved_songs(app, tmp_path, asked, answer, closes, kept):
    from PySide6.QtGui import QCloseEvent
    from app.gui.main_window import MainWindow
    store, _song = make_library(tmp_path)
    win = MainWindow(store=store)
    entry = store.list_songs()[0]
    key = entry.separations[0]
    win.jobs.unsaved.add(entry.song_id, key, entry.title)
    asked.save_answer = answer
    event = QCloseEvent()
    win.closeEvent(event)
    title, text, details, _default = asked.saves[-1]
    assert "aún no se han guardado" in title and entry.title in details and "1" in text
    assert event.isAccepted() == closes
    assert (store.load(entry.song_id, key) is not None) == kept
    if closes:
        assert not win.jobs.unsaved.items()
    else:
        assert win.jobs.unsaved.items()                     # Cancelar: sigue abierta y sigue pendiente
        win.jobs.unsaved.keep_all()
        win.jobs.shutdown()
        win.engine.close()
    destroy(app, win)


def test_exit_without_unsaved_songs_does_not_ask(app, window, asked):
    from PySide6.QtGui import QCloseEvent
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() and not asked.saves


# ------------------------------------------------------------------------------------------- evaluar: guardar o no

def test_clean_folder_removes_only_new_audio(tmp_path):
    from app.gui import unsaved
    folder = tmp_path / "informe"
    (folder / "vieja").mkdir(parents=True)
    (folder / "vieja" / "vocals.wav").write_bytes(b"1" * 100)
    (folder / "antiguo.wav").write_bytes(b"1" * 10)
    before = unsaved.snapshot(folder)
    (folder / "nueva").mkdir()
    (folder / "nueva" / "vocals.wav").write_bytes(b"1" * 300)
    (folder / "residual_A_luego_B.wav").write_bytes(b"1" * 50)
    (folder / "report.json").write_text("{}")
    assert unsaved.clean_folder(folder, before) == 350
    assert sorted(p.name for p in folder.iterdir()) == ["antiguo.wav", "report.json", "vieja"]
    assert unsaved.snapshot(tmp_path / "no-existe") == set() and unsaved.clean_folder(tmp_path / "no-existe", set()) == 0


def test_synthesize_button_is_gone(app, window):
    player = window.ui.playerPage
    assert not hasattr(player.ui, "actionSynthesize")
    texts = [a.text() for a in player.ui.playerToolBar.actions()]
    assert "Preparar sintetizado" not in texts and "Exportar MIDI" in texts and "Salir de la canción" in texts


def test_synth_button_prepares_on_demand(app, window, monkeypatch):
    player = window.ui.playerPage
    panel = player._panels["bass"]
    assert panel.ui.synthButton.isEnabled()                 # con notas ya se puede pulsar
    panel.set_synth_available(False)
    requested = []
    monkeypatch.setattr(player, "prepare_synth", lambda ask=True: requested.append(ask))
    panel.ui.synthButton.click()
    assert requested == [True] and player._wants_synth == {"bass"}
    assert panel.ui.originalButton.isChecked() and not panel.ui.synthButton.isChecked()     # hasta que esté listo
    panel.set_synth_available(True)
    panel.use_synth()
    assert panel.ui.synthButton.isChecked() and not panel.ui.originalButton.isChecked()


def test_transcribe_only_warns_when_already_transcribed(app, window, asked, monkeypatch):
    from app.gui import dialogs
    player = window.ui.playerPage
    chosen = []
    monkeypatch.setattr(dialogs, "ask_item", lambda *a, **k: chosen.append(1))      # Cancelar (None)
    assert player._midi
    asked.answer = False                                    # ya transcrita → avisa; «No» = no hace nada
    player.ui.actionTranscribe.trigger()
    assert len(asked.questions) == 1 and "ya tiene una transcripción" in asked.questions[0][1] and not chosen
    asked.answer = True                                     # «Sí» → sigue (elegir transcriptor)
    player.ui.actionTranscribe.trigger()
    assert len(asked.questions) == 2 and chosen == [1]
    player._midi = {}                                       # sin transcripción → no avisa de nada
    player.ui.actionTranscribe.trigger()
    assert len(asked.questions) == 2 and chosen == [1, 1]


def test_transcription_views_blink_while_the_already_transcribed_warning_is_open(app, window, monkeypatch):
    from app.gui import dialogs
    player = window.ui.playerPage
    panel = player._panels["bass"]
    seen = []

    def ask(*_a, **_k):                                     # mientras el aviso está abierto…
        seen.append((player.is_highlighting, panel.ui.rollButton.styleSheet(), panel.ui.waveButton.styleSheet()))
        return False
    monkeypatch.setattr(dialogs, "ask", ask)
    assert player._midi
    player.transcribe()
    on, roll, wave = seen[0]
    assert on and "color" in roll and "bold" in roll and wave == ""     # negrita y acento; Ondas no parpadea
    assert not player.is_highlighting                       # al cerrarlo, se para…
    assert not any(p.views_highlighted() for p in player._panels.values())   # …y SIEMPRE vuelve a texto normal


def test_transcription_views_blink_for_a_while_after_transcribing(app, window, monkeypatch):
    from app.gui.pages import player_page
    player = window.ui.playerPage
    monkeypatch.setattr(player, "_load_midi", lambda: None)
    report = type("R", (), {"song_id": player._song.song_id, "separator_key": player._key})()
    player._on_job_finished("transcribe", report)
    assert player._blink_after_notes and not player.is_highlighting      # todavía no hay notas
    player._on_notes(player._session, (player._analysis, player._notes, True))
    assert player.is_highlighting and player._blink_stop_timer.isActive()
    assert player._blink_stop_timer.interval() == player_page.BLINK_AFTER_TRANSCRIBE_MS
    player._blink_step()                                    # acaba justo en un destello «encendido»…
    player._blink_stop_timer.timeout.emit()                 # …y se agota el tiempo
    assert not player.is_highlighting
    assert not any(p.views_highlighted() for p in player._panels.values())   # texto normal igualmente


def test_view_highlight_is_bold_keeps_the_width_and_always_resets(app):
    from app.gui.widgets.track_panel import TrackPanel
    panel = TrackPanel("bass", "Bajo")
    button = panel.ui.rollButton
    width = button.minimumWidth()
    for steps in (1, 2, 3):                                  # se apague en fase encendida o apagada
        for i in range(steps):
            panel.set_views_highlighted(i % 2 == 0)
        assert button.minimumWidth() >= width                # ancho reservado: las pestañas no saltan
        panel.reset_view_highlight()
        assert not panel.views_highlighted() and button.styleSheet() == "" and button.minimumWidth() == width
    panel.deleteLater()


def test_export_midi_with_a_chosen_name(app, window, asked, tmp_path, monkeypatch):
    from app.gui import dialogs
    player = window.ui.playerPage
    target = tmp_path / "salida"
    monkeypatch.setattr(dialogs, "ask_text", lambda *a, **k: "Mi tema: versión 2")
    monkeypatch.setattr(dialogs, "choose_folder", lambda parent, title, key: target)
    assert player.ui.actionExportMidi.isEnabled()
    player.ui.actionExportMidi.trigger()
    names = sorted(p.name for p in target.iterdir())
    assert len(names) == len(player._midi) and all(n.startswith("Mi tema_ versión 2 - ") and n.endswith(".mid") for n in names)
    assert asked.warnings and str(len(names)) in asked.warnings[-1][1]      # aviso de «guardados en…»


def test_export_midi_cancel_writes_nothing(app, window, asked, tmp_path, monkeypatch):
    from app.gui import dialogs
    player = window.ui.playerPage
    monkeypatch.setattr(dialogs, "ask_text", lambda *a, **k: None)                 # Cancelar
    monkeypatch.setattr(dialogs, "choose_folder", lambda parent, title, key: tmp_path / "salida")
    player.export_midi()
    monkeypatch.setattr(dialogs, "ask_text", lambda *a, **k: "x")
    monkeypatch.setattr(dialogs, "choose_folder", lambda parent, title, key: None)
    player.export_midi()
    assert not (tmp_path / "salida").exists()


def test_export_piano_rolls_copies_the_saved_images(app, window, asked, tmp_path, monkeypatch):
    from app.gui import dialogs, exports
    player = window.ui.playerPage
    folder = exports.ScoreService().analysis_path(player._midi).parent
    for name in ("piano_roll.jpg", "piano_roll_bass.jpg", "partitura_bass.jpg"):
        (folder / name).write_bytes(b"jpg")
    target = tmp_path / "rolls"
    monkeypatch.setattr(dialogs, "choose_folder", lambda parent, title, key: target)
    player.ui.actionExportRolls.trigger()
    title = player._song.title
    assert sorted(p.name for p in target.iterdir()) == [f"{title} - piano_roll.jpg", f"{title} - piano_roll_bass.jpg"]


def test_export_without_midi_explains(app, window, asked):
    player = window.ui.playerPage
    player._midi = {}
    player._update_actions()
    assert not player.ui.actionExportMidi.isEnabled() and not player.ui.actionExportRolls.isEnabled()
    player.export_midi()
    player.export_rolls()
    assert len(asked.warnings) == 2


def test_safe_names():
    from app.gui.exports import safe_name
    assert safe_name('a/b:c*?"<>|d') == "a_b_c_d" and safe_name("  ..  ") == "cancion" and safe_name("Tema 1") == "Tema 1"


# ------------------------------------------------------------------------------------------- la canción sigue abierta

def test_library_button_returns_to_the_open_song(app, window):
    ui = window.ui
    assert ui.contentStack.currentIndex() == window.PAGE_PLAYER
    for button in (ui.navProcessButton, ui.navEvaluateButton, ui.navOptionsButton, ui.navHomeButton):
        button.click()
        assert ui.playerPage.has_song                       # cambiar de menú no cierra la canción
        ui.navLibraryButton.click()
        assert ui.contentStack.currentIndex() == window.PAGE_PLAYER and ui.navLibraryButton.isChecked()


def test_close_song_goes_back_to_the_list(app, window):
    ui = window.ui
    player = ui.playerPage
    player._docks[0].setFloating(True)
    player.ui.actionCloseSong.trigger()
    pump(app)
    assert not player.has_song and not player._docks and not window.engine.tracks
    assert ui.contentStack.currentIndex() == window.PAGE_LIBRARY
    assert player.ui.songTitleLabel.text() == "Ninguna canción cargada"
    assert not player.ui.actionCloseSong.isEnabled() and not player.ui.actionExportMidi.isEnabled()
    ui.navHomeButton.click()
    ui.navLibraryButton.click()
    assert ui.contentStack.currentIndex() == window.PAGE_LIBRARY           # ya no hay canción: sale la lista
    entry = window.jobs.store.list_songs()[0]
    window.open_song(entry, entry.separations[0])                           # y se puede volver a abrir
    assert wait(app, lambda: len(player._docks) == 5)
    assert player.has_song and ui.contentStack.currentIndex() == window.PAGE_PLAYER


# ------------------------------------------------------------------------------------------- fondo animado

def test_particle_field_stays_inside_and_scales():
    from app.gui.widgets.particles import MAX_POINTS, ParticleField
    field = ParticleField(seed=1)
    field.resize(1200, 700)
    count = len(field.points)
    assert 30 <= count <= MAX_POINTS
    for step in range(600):
        field.step(1 / 30, (600.0, 350.0) if step % 2 else None)
    assert all(0 <= x <= 1200 and 0 <= y <= 700 for x, y, _vx, _vy in field.points)
    assert all(0 < c <= 1 and i < j for i, j, c in field.links())
    field.resize(300, 200)
    assert len(field.points) < count and all(x <= 300 and y <= 200 for x, y, _vx, _vy in field.points)
    field.resize(0, 0)
    field.step(1.0)
    assert field.points == [] and field.links() == []
    field.resize(10_000, 10_000)
    assert len(field.points) == MAX_POINTS                  # tope: nunca se dispara el coste


def test_particles_move_towards_the_mouse():
    import math
    from app.gui.widgets.particles import ParticleField
    field = ParticleField(seed=2)
    field.resize(400, 300)
    field.points[:] = [[150.0, 150.0, 0.0, 0.0]]
    field.step(0.05, (250.0, 150.0))
    assert field.points[0][0] > 150.0 and math.isclose(field.points[0][1], 150.0)


def test_background_is_painted_and_pauses_in_the_player(app, window, monkeypatch):
    stack = window.ui.contentStack
    assert type(stack).__name__ == "ParticleStack" and stack.quiet_pages == {window.PAGE_PLAYER}
    monkeypatch.setattr(type(window), "isActiveWindow", lambda self: True)
    stack.set_animated(True)
    window.go_to(window.PAGE_HOME)
    pump(app)
    assert stack.running
    before = [point[:2] for point in stack.field.points]
    stack._tick()
    assert before != [point[:2] for point in stack.field.points] and not stack.grab().isNull()
    window.go_to(window.PAGE_PLAYER)                        # en el reproductor no se anima
    assert not stack.running
    frozen = [point[:2] for point in stack.field.points]
    stack._tick()
    assert frozen == [point[:2] for point in stack.field.points]
    window.go_to(window.PAGE_HOME)
    monkeypatch.setattr(type(window), "isActiveWindow", lambda self: False)     # ventana en segundo plano
    assert not stack.running


def test_background_option_is_saved_in_env(app, window, tmp_path, monkeypatch):
    from app.gui.widgets import particles
    monkeypatch.setenv(particles.ENV_KEY, "particles")
    check = window.ui.optionsPage.ui.backgroundCheck
    check.setChecked(True)
    check.setChecked(False)
    assert not window.ui.contentStack.animated and particles.background_mode() == particles.NONE
    assert "SONGSCANNER_BACKGROUND=none" in (tmp_path / ".env").read_text(encoding="utf-8")
    assert not window.ui.contentStack.grab().isNull()       # sin animación sigue pintando el fondo liso
    check.setChecked(True)
    assert window.ui.contentStack.animated and "SONGSCANNER_BACKGROUND=particles" in (tmp_path / ".env").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------- zoom de la partitura

def _score_image(width: int = 1000, height: int = 300):
    from PySide6.QtGui import QColor, QImage
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    return image


@pytest.fixture
def score_panel(app):
    from app.core.models.note import NoteEvent
    from app.gui.widgets.track_panel import TrackPanel
    panel = TrackPanel("bass", "Bajo")
    panel.resize(900, 300)
    panel.show()
    panel.set_notes([NoteEvent(pitch=40, start=0.5, end=1.0, velocity=90)], None, "x")
    panel.ui.scoreButton.click()
    panel.score_zoom.set_image(_score_image())             # como si el backend ya la hubiera dibujado
    pump(app)
    panel.score_zoom.set_factor(1.0)                        # (la primera vez se ajusta al ancho: ver otro test)
    pump(app)
    yield panel
    destroy(app, panel)


def test_score_zoom_buttons(app, score_panel):
    panel = score_panel
    ui = panel.ui
    assert ui.zoomInButton.isVisibleTo(panel) and ui.zoomOutButton.isVisibleTo(panel) and ui.zoomFitButton.isVisibleTo(panel)
    assert not ui.followButton.isVisibleTo(panel)            # «Seguir» no tiene sentido en la partitura
    assert ui.zoomFitButton.text() == "100 %" and ui.scoreLabel.pixmap().width() == 1000
    ui.zoomInButton.click()
    assert ui.zoomFitButton.text() == "125 %" and ui.scoreLabel.pixmap().width() == 1250
    ui.zoomOutButton.click()
    ui.zoomOutButton.click()
    assert ui.zoomFitButton.text() == "80 %" and ui.scoreLabel.pixmap().width() == 800


def test_score_zoom_does_not_touch_the_piano_roll(app, score_panel):
    panel = score_panel
    before = panel.ui.pianoRoll.canvas.px_per_second
    panel.ui.zoomInButton.click()
    assert panel.ui.pianoRoll.canvas.px_per_second == before
    panel.ui.rollButton.click()                             # en el piano roll, los mismos botones hacen zoom del roll
    panel.ui.zoomInButton.click()
    assert panel.ui.pianoRoll.canvas.px_per_second > before and panel.score_zoom.factor == pytest.approx(1.25)
    assert not panel.ui.zoomFitButton.isVisibleTo(panel)


def test_score_zoom_limits(app, score_panel):
    from app.gui.widgets.score_view import MAX_ZOOM, MIN_ZOOM
    zoom = score_panel.score_zoom
    for _ in range(40):
        score_panel.ui.zoomInButton.click()
    assert zoom.factor == MAX_ZOOM and score_panel.ui.scoreLabel.pixmap().width() == 4000
    for _ in range(40):
        score_panel.ui.zoomOutButton.click()
    assert zoom.factor == MIN_ZOOM and score_panel.ui.scoreLabel.pixmap().width() == 200


def test_score_fit_width(app, score_panel):
    from app.gui.widgets.score_view import FIT_MARGIN
    panel = score_panel
    panel.ui.zoomFitButton.click()
    width = panel.ui.scoreScroll.viewport().width() - FIT_MARGIN
    assert abs(panel.ui.scoreLabel.pixmap().width() - width) <= 2
    assert panel.ui.zoomFitButton.text() == f"{round(width / 10)} %"


def test_score_ctrl_wheel_zooms_plain_wheel_scrolls(app, score_panel):
    from PySide6.QtGui import QWheelEvent
    viewport = score_panel.ui.scoreScroll.viewport()
    center = QPointF(viewport.width() / 2, viewport.height() / 2)

    def send(delta, modifiers):
        app.sendEvent(viewport, QWheelEvent(center, viewport.mapToGlobal(center), QPoint(0, 0), QPoint(0, delta),
                                            Qt.MouseButton.NoButton, modifiers, Qt.ScrollPhase.NoScrollPhase, False))
    send(120, Qt.KeyboardModifier.ControlModifier)
    assert score_panel.score_zoom.factor == pytest.approx(1.25)
    send(-240, Qt.KeyboardModifier.ControlModifier)
    assert score_panel.score_zoom.factor == pytest.approx(1.25 ** -1)
    send(-120, Qt.KeyboardModifier.NoModifier)               # sin Ctrl: desplaza, no cambia el zoom
    assert score_panel.score_zoom.factor == pytest.approx(1.25 ** -1)


def test_score_zoom_is_kept_when_redrawn(app, score_panel):
    zoom = score_panel.score_zoom
    score_panel.ui.zoomInButton.click()
    zoom.set_image(_score_image(600, 200))                  # p. ej. se vuelve a dibujar al cambiar de idioma
    assert score_panel.ui.scoreLabel.pixmap().width() == 750 and score_panel.ui.zoomFitButton.text() == "125 %"


def test_score_zoom_without_image_is_harmless(app):
    from PySide6.QtWidgets import QLabel, QScrollArea
    from app.gui.widgets.score_view import ScoreZoom
    scroll, label = QScrollArea(), QLabel()
    zoom = ScoreZoom(scroll, label)
    zoom.zoom(2.0)
    zoom.fit_width()
    zoom.set_image(None)
    from PySide6.QtGui import QImage
    zoom.set_image(QImage())
    assert not zoom.has_image and zoom.factor == 2.0
    zoom.clear()


# ------------------------------------------------------------------------------------------- evaluaciones anteriores

def test_score_first_view_fits_the_track_width(app):
    from app.core.models.note import NoteEvent
    from app.gui.widgets.score_view import FIT_MARGIN
    from app.gui.widgets.track_panel import TrackPanel
    panel = TrackPanel("bass", "Bajo")
    panel.resize(900, 300)
    panel.show()
    panel.set_notes([NoteEvent(pitch=40, start=0.5, end=1.0, velocity=90)], None, "x")
    panel.ui.scoreButton.click()
    panel.score_zoom.set_image(_score_image(3000, 400))     # mucho más ancha que la pista
    pump(app, 10)
    width = panel.ui.scoreScroll.viewport().width() - FIT_MARGIN
    assert abs(panel.ui.scoreLabel.pixmap().width() - width) <= 2 and panel.score_zoom.factor < 1
    panel.score_zoom.zoom(2.0)
    panel.score_zoom.set_image(_score_image(3000, 400))     # las siguientes respetan tu zoom
    assert panel.score_zoom.factor > 0.4
    small = TrackPanel("vocals", "Voz")
    small.resize(900, 300)
    small.show()
    small.score_zoom.set_image(_score_image(200, 100))      # si cabe, se queda al 100 %
    pump(app, 5)
    assert small.score_zoom.factor == 1.0
    destroy(app, panel)
    destroy(app, small)


# ------------------------------------------------------------------------------- preguntas con Cancelar

def test_cancel_is_alone_on_the_left_and_the_answers_on_the_right(app):
    from PySide6.QtCore import QTimer
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    dialog = ChoiceDialog(None, "Guardar", "¿Guardarla?", [("discard", "No guardar"), ("save", "Guardar")], "detalle")
    row = dialog.ui.buttonRow
    widgets = [row.itemAt(i).widget() for i in range(row.count())]
    assert widgets[0] is dialog.ui.cancelButton and widgets[1] is None                # Cancelar, hueco elástico…
    assert widgets[2:] == [dialog.ui.secondaryButton, dialog.ui.primaryButton]       # …y las respuestas
    assert dialog.ui.primaryButton.text() == "Guardar" and dialog.ui.primaryButton.isDefault()
    QTimer.singleShot(0, dialog.ui.secondaryButton.click)
    assert dialog.ask() == "discard"

    dialog = ChoiceDialog(None, "t", "x", [("ok", "Aceptar")])
    assert not dialog.ui.secondaryButton.isVisibleTo(dialog)
    QTimer.singleShot(0, dialog.reject)                                                # Esc / cerrar = Cancelar
    assert dialog.ask() is None


def test_ask_text_and_ask_item_return_none_when_cancelled(app, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from app.gui import dialogs
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog

    def answer(self):
        self.ui.textEdit.setText("nuevo")
        self.ui.itemCombo.setCurrentIndex(1)
        self.answer = "ok"
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(ChoiceDialog, "exec", answer)
    assert dialogs.ask_text(None, "t", "nombre", "viejo") == "nuevo"
    assert dialogs.ask_item(None, "t", "elige", ["a", "b"]) == 1
    monkeypatch.setattr(ChoiceDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    assert dialogs.ask_text(None, "t", "nombre") is None and dialogs.ask_item(None, "t", "x", ["a"]) is None
    assert dialogs.ask_save(None, "t", "x") is None and dialogs.choose(None, "t", "x", [("y", "Sí")]) is None


def test_yes_no_question_has_no_on_the_left_and_yes_on_the_right(app, monkeypatch):
    from PySide6.QtCore import QTimer
    from app.gui import dialogs
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    seen, ask = {}, ChoiceDialog.ask

    def click(button):
        def run(self):
            seen["cancel"] = self.ui.cancelButton.isVisibleTo(self)
            seen["texts"] = (self.ui.secondaryButton.text(), self.ui.primaryButton.text())
            QTimer.singleShot(0, getattr(self.ui, button).click)
            return ask(self)
        return run
    monkeypatch.setattr(ChoiceDialog, "ask", click("primaryButton"))
    assert dialogs.ask(None, "Guardar modelo", "¿Guardarlo?") is True
    assert not seen["cancel"] and seen["texts"] == ("No", "Sí")      # No a la izquierda, Sí a la derecha
    monkeypatch.setattr(ChoiceDialog, "ask", click("secondaryButton"))
    assert dialogs.ask(None, "Guardar modelo", "¿Guardarlo?") is False
