"""Cola de trabajos (procesar y evaluar uno tras otro) y evaluaciones guardadas en la biblioteca."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gui_interaction import (  # noqa: E402,F401  (fixtures compartidas)
    FakeJobs, app, asked, catalog, destroy, make_dataset, make_song, process_page, pump, select,
)
from test_gui_features import Estimate, evaluate  # noqa: E402,F401


# ============================================================================== la cola

def test_queue_starts_now_when_idle_and_waits_when_busy(app):
    from app.gui.jobs import QUEUE_EVALUATE, QUEUE_PROCESS, QueuedTask
    jobs = FakeJobs()
    started = []
    assert jobs.queue.submit(QueuedTask(QUEUE_PROCESS, "a", lambda: started.append("a")))   # libre: empieza ya
    jobs.is_busy = True
    assert not jobs.queue.submit(QueuedTask(QUEUE_PROCESS, "b", lambda: started.append("b")))
    jobs.queue.add(QueuedTask(QUEUE_EVALUATE, "c", lambda: started.append("c")))
    assert started == ["a"] and jobs.queue.pending() == 2 and jobs.queue.pending(QUEUE_EVALUATE) == 1
    jobs.queue.hold("evaluate")                               # un flujo a medias: no se cuela nada
    jobs.is_busy = False
    jobs.busy_changed.emit(False)
    pump(app)
    assert started == ["a"]
    jobs.queue.release("evaluate")
    pump(app)
    assert started == ["a", "b", "c"]                         # en orden; sin trabajos reales, uno tras otro
    assert jobs.queue.pending() == 0


def test_queue_survives_a_failing_task_and_can_be_emptied(app):
    from app.gui.jobs import QUEUE_PROCESS, QueuedTask
    jobs = FakeJobs()
    jobs.is_busy = True
    group = object()
    started = []

    def boom():
        raise RuntimeError("roto")
    jobs.queue.add(QueuedTask(QUEUE_PROCESS, "x", boom))
    jobs.queue.add(QueuedTask(QUEUE_PROCESS, "y", lambda: started.append("y"), group=group))
    jobs.queue.add(QueuedTask(QUEUE_PROCESS, "z", lambda: started.append("z")))
    assert jobs.queue.remove_group(group) == 1               # cancelar una tanda quita solo lo suyo
    jobs.is_busy = False
    jobs.busy_changed.emit(False)
    pump(app)
    assert started == ["z"]                                   # el que falla no para la cola
    jobs.is_busy = True
    jobs.queue.add(QueuedTask(QUEUE_PROCESS, "w", lambda: started.append("w")))
    jobs.queue.clear()
    jobs.is_busy = False
    jobs.busy_changed.emit(False)
    pump(app)
    assert started == ["z"] and not jobs.queue.tasks


def test_job_panel_says_what_is_pending(app):
    from PySide6.QtWidgets import QWidget
    from app.gui.jobs import QUEUE_EVALUATE, QUEUE_PROCESS, JobManager, QueuedTask
    from app.gui.widgets.job_panel import JobPanel
    host = QWidget()
    jobs = JobManager()
    panel = JobPanel(jobs, host)
    jobs._begin("process", "Procesando", "")
    assert panel.queue_text() == "" and panel.ui.queueLabel.isHidden()
    jobs.queue.add(QueuedTask(QUEUE_PROCESS, "a", lambda: None))
    assert panel.queue_text() == "1 canción pendiente"
    for name in "bcdefghi":
        jobs.queue.add(QueuedTask(QUEUE_PROCESS, name, lambda: None))
    assert panel.queue_text() == "9 canciones pendientes" and not panel.ui.queueLabel.isHidden()
    jobs.queue.add(QueuedTask(QUEUE_EVALUATE, "e", lambda: None))
    assert panel.queue_text() == "9 canciones y 1 evaluación pendientes"
    jobs.queue.clear()
    jobs._end()
    destroy(app, host)


# ============================================================================== procesar varias canciones

def test_process_several_songs_asks_to_save_once_and_queues_the_rest(app, process_page, asked, tmp_path):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    folder = tmp_path / "carpeta"
    folder.mkdir()
    songs = [make_song(folder, name=f"{n}.wav") for n in ("b", "a", "c")]
    (folder / "notas.txt").write_text("no es audio")
    page.set_files([folder])                                  # una carpeta → sus canciones, por orden alfabético
    assert [p.name for p in page.paths] == ["a.wav", "b.wav", "c.wav"]
    assert "3 canciones" in page.ui.fileLabel.text()
    page.ui.startButton.click()
    assert jobs.names() == ["process"] and len(asked.saves) == 1          # la primera empieza; UNA pregunta…
    assert "3 canciones" in asked.saves[0][1]
    assert jobs.queue.pending() == 2                          # …y las otras dos esperan su turno
    jobs.is_busy = True
    for done in range(2):                                     # cada vez que acaba una, empieza la siguiente
        jobs.is_busy = False
        jobs.busy_changed.emit(False)
        pump(app)
        jobs.is_busy = True
    assert jobs.names() == ["process"] * 3 and len(asked.saves) == 1
    assert [Path(c[1]).name for c in jobs.calls] == ["a.wav", "b.wav", "c.wav"]
    assert songs


def test_process_cancel_in_the_save_question_drops_the_whole_batch(app, process_page, asked, tmp_path):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    page.set_files([make_song(tmp_path, name="x.wav"), make_song(tmp_path, name="y.wav")])
    asked.save_answer = None
    page.ui.startButton.click()
    pump(app)
    assert not jobs.calls and jobs.queue.pending() == 0


def test_queued_process_keeps_the_settings_it_was_added_with(app, process_page, asked, catalog):
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    jobs.is_busy = True
    page.ui.startButton.click()                               # a la cola con «demo»…
    select(page.ui.separatorChain.steps[0].picker, "spleeter4")   # …y luego se cambia la pantalla
    jobs.is_busy = False
    jobs.busy_changed.emit(False)
    pump(app)
    assert jobs.names() == ["process"] and jobs.calls[0][2].describe()["separator"] == "demo"


# ============================================================================== evaluar en cola y guardar

def _ready_dataset(page, tmp_path):
    page.set_dataset(make_dataset(tmp_path, songs=2))


def test_evaluate_while_busy_goes_to_the_queue_with_its_settings(app, evaluate, asked, tmp_path):
    page, jobs = evaluate
    _ready_dataset(page, tmp_path)
    jobs.is_busy = True
    jobs.busy_changed.emit(True)
    assert page.ui.runTruthButton.isEnabled() and page.ui.runTruthButton.text() == "Añadir a la cola"
    page.ui.runTruthButton.click()
    assert not jobs.calls and jobs.queue.pending() == 1
    other = make_dataset(tmp_path / "otro", songs=1)
    page.set_dataset(other)                                   # cambiar de dataset no afecta a lo que está en cola
    jobs.is_busy = False
    jobs.busy_changed.emit(False)
    pump(app)
    assert jobs.names() == ["estimate"] and jobs.calls[0][1] == tmp_path / "dataset"
    assert not jobs.queue.is_idle                             # la evaluación retiene la cola hasta acabar…
    asked.save_answer = None
    jobs.finished.emit("estimate", Estimate())                # …o hasta que se cancela en la pregunta
    assert jobs.queue.is_idle


def _benchmark_folder(tmp_path: Path, songs=("song0", "song1")) -> Path:
    from app.core.audio.wav import write_wav
    folder = tmp_path / "benchmarks" / "dataset" / "demo"
    for song in songs:
        (folder / song).mkdir(parents=True)
        for stem in ("vocals", "drums"):
            write_wav(folder / song / f"{stem}.wav", np.full((2205, 2), 0.1, np.float32))
        (folder / song / "stems.json").write_text(json.dumps(["vocals", "drums"]))
    return folder


def test_saved_evaluation_appears_in_the_library(app, evaluate, asked, tmp_path):
    from app.core.storage.evaluation_store import EvaluationStore
    from app.services.benchmark_service import BenchmarkReport, TrackResult
    page, jobs = evaluate
    _ready_dataset(page, tmp_path)
    page.ui.runTruthButton.click()
    asked.save_answer = "save"
    jobs.finished.emit("estimate", Estimate())
    folder = _benchmark_folder(tmp_path)
    tracks = [TrackResult(n, 0.05, 0.1, {}) for n in ("song0", "song1")]
    changed = []
    jobs.library_changed.connect(lambda: changed.append(1))
    jobs.finished.emit("benchmark", BenchmarkReport("dataset", "demo", folder, tracks, {"tracks": 2, "stems": {}}))
    assert changed and jobs.queue.is_idle
    evaluations = EvaluationStore().list()
    assert len(evaluations) == 1
    saved = evaluations[0]
    assert saved.dataset == "dataset" and [m.key for m in saved.models] == ["demo"]
    songs = saved.model_songs("demo")
    assert [s.title for s in songs] == ["song0", "song1"] and all(s.store_root == saved.folder for s in songs)
    assert songs[0].source_exists                             # la mezcla del dataset, para la pista «Mezcla»


def test_discarded_evaluation_is_not_added_to_the_library(app, evaluate, asked, tmp_path):
    from app.core.storage.evaluation_store import EvaluationStore
    from app.services.benchmark_service import BenchmarkReport
    page, jobs = evaluate
    _ready_dataset(page, tmp_path)
    page.ui.runTruthButton.click()
    asked.save_answer = "discard"
    jobs.finished.emit("estimate", Estimate())
    jobs.finished.emit("benchmark", BenchmarkReport("dataset", "demo", _benchmark_folder(tmp_path), [], {}))
    assert EvaluationStore().list() == []


# ============================================================================== almacén de evaluaciones

def _report(folder: Path, names, separator="scnet-scnet"):
    return SimpleNamespace(separator=separator, folder=folder,
                           tracks=[SimpleNamespace(name=n, seconds_audio=1.0) for n in names])


def test_evaluations_never_collide(tmp_path):
    from app.core.storage.evaluation_store import EvaluationStore
    store = EvaluationStore(tmp_path / "evaluations")
    folder = _benchmark_folder(tmp_path, songs=("Song A", "song a"))
    first, second = store.create("dataset"), store.create("dataset")          # el mismo segundo
    assert first.eval_id != second.eval_id
    one = store.add_model(first, "SCNet", _report(folder, ["Song A", "song a"]), {})
    two = store.add_model(first, "SCNet otra vez", _report(folder, ["Song A", "song a"]), {})
    assert one.key != two.key                                 # el mismo separador dos veces
    saved = store.load(first.eval_id)
    assert len(set(v.casefold() for v in saved.songs.values())) == 2          # «Song A» y «song a» (Windows)
    assert len(saved.model_songs(one.key)) == 2 and len(saved.model_songs(two.key)) == 2
    assert {e.eval_id for e in store.list()} == {first.eval_id, second.eval_id}


def test_saved_audio_does_not_change_when_the_benchmark_is_redone(tmp_path):
    from app.core.audio.wav import write_wav
    from app.core.storage.evaluation_store import EvaluationStore
    from app.core.storage.stem_store import StemStore
    store = EvaluationStore(tmp_path / "evaluations")
    folder = _benchmark_folder(tmp_path, songs=("song0",))
    evaluation = store.create("dataset")
    model = store.add_model(evaluation, "Demo", _report(folder, ["song0"]), {})
    song = evaluation.model_songs(model.key)[0]
    saved = StemStore(evaluation.folder).load(song.song_id, model.key).stems["vocals"]
    before = saved.read_bytes()
    source = folder / "song0" / "vocals.wav"
    source.unlink()                                           # lo que hace BenchmarkService antes de reescribir
    write_wav(source, np.zeros((10, 2), np.float32))
    assert saved.read_bytes() == before


# ============================================================================== biblioteca

def test_library_shows_evaluations_and_opens_their_songs(app, tmp_path):
    from PySide6.QtCore import QObject, Signal
    from app.core.storage.evaluation_store import EvaluationStore
    from app.core.storage.stem_store import StemStore
    from app.core.storage.transcription_store import TranscriptionStore
    from app.gui.pages.library_page import NODE_SONG, VIEW_EVALUATIONS, VIEW_SONGS, LibraryPage

    store = EvaluationStore()
    evaluation = store.create("musdb")
    store.add_model(evaluation, "SCNet (Voz, Batería)", _report(_benchmark_folder(tmp_path), ["song0", "song1"]), {})

    class Signals(QObject):
        library_changed = Signal()
    signals = Signals()
    jobs = SimpleNamespace(store=StemStore(tmp_path / "library"), transcription_store=TranscriptionStore(tmp_path / "library"),
                           unsaved=None, library_changed=signals.library_changed)
    page = LibraryPage()
    page.setup(jobs)
    assert page.view == VIEW_SONGS and page.ui.deleteEvaluationButton.isHidden()
    page.ui.evaluationsViewButton.click()
    assert page.view == VIEW_EVALUATIONS and not page.ui.separationButtons.isVisibleTo(page)
    tree = page.ui.evaluationTree
    top = tree.topLevelItem(0)
    assert "musdb" in top.text(0) and top.childCount() == 1 and top.child(0).childCount() == 2
    leaf = top.child(0).child(0)
    tree.setCurrentItem(leaf)
    assert page._node(leaf)[0] == NODE_SONG and page.ui.openButton.isEnabled()
    opened = []
    page.open_requested.connect(lambda song, key: opened.append((song.title, key, song.store_root)))
    page.ui.openButton.click()
    assert opened == [("song0", "scnet-scnet", evaluation.folder)]
    page.ui.searchEdit.setText("song1")
    assert leaf.isHidden() and not top.child(0).child(1).isHidden()
    page.ui.searchEdit.setText("")
    signals.library_changed.emit()                            # al refrescar no se pierde dónde estabas
    assert page._node(tree.currentItem())[3].song_id == "song0"
    page.ui.songsViewButton.click()
    assert page.view == VIEW_SONGS
    destroy(app, page)
