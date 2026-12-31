"""
Pruebas de las funciones nuevas: encadenar separadores con selección de pistas, evaluar varios modelos y
compararlos (tabla, frases y gráficos), museval, evaluaciones anteriores, exportar mezcla, «Seguir» alineado,
manual en diapositivas, preguntas frecuentes, perfil de distribución y estilos.

Igual que test_gui_interaction.py: sin pantalla, sin descargar ni instalar nada.
"""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gui_interaction import (  # noqa: E402,F401  (fixtures compartidas)
    Asked, FakeJobs, app, asked, catalog, destroy, isolated_settings, make_dataset, make_library, make_song, pump,
    select, table_rows, wait, window,
)

ROOT = Path(__file__).resolve().parents[1]

SUMMARY_A = {"tracks": 2, "rtf": 0.40, "stems": {
    "vocals": {"sdr": {"median": 8.5, "mean": 8.4}, "sir": {"median": 17.0, "mean": 17.0},
               "sar": {"median": 9.0, "mean": 9.0}, "captured_db": {"median": -0.4, "mean": -0.4}},
    "drums": {"sdr": {"median": 7.0, "mean": 7.0}, "sir": {"median": 14.0, "mean": 14.0},
              "sar": {"median": 7.5, "mean": 7.5}, "captured_db": {"median": -0.9, "mean": -0.9}},
    "bass": {"sdr": {"median": 3.0, "mean": 3.0}, "sir": {"median": 6.0, "mean": 6.0},
             "sar": {"median": 4.0, "mean": 4.0}, "captured_db": {"median": -4.0, "mean": -4.0}}}}
SUMMARY_B = {"tracks": 2, "rtf": 1.60, "stems": {
    "vocals": {"sdr": {"median": 6.0, "mean": 6.0}, "museval_sdr": {"median": 7.1, "mean": 7.1}},
    "drums": {"sdr": {"median": 7.8, "mean": 7.8}, "museval_sdr": {"median": 8.0, "mean": 8.0}},
    "bass": {"sdr": {"median": 6.5, "mean": 6.5}, "museval_sdr": {"median": 6.0, "mean": 6.0}}}}


def report(name: str, summary: dict, folder=None, dataset="musdb18"):
    from app.services.benchmark_service import BenchmarkReport
    return BenchmarkReport(dataset, name, Path(folder or "."), [], summary, title=name)


# ============================================================================== separar: elegir pistas

def _audio(seconds=1.0):
    t = np.linspace(0, seconds, int(seconds * 44100), endpoint=False)
    signal = sum(np.sin(2 * np.pi * f * t) for f in (60, 440, 3000, 9000)) * 0.1
    return np.stack([signal, signal], axis=1).astype(np.float32)


def test_selected_stems_merges_the_rest_into_other():
    from app.core.processors.separation.registry import create_separator
    from app.core.processors.separation.stem_selection import SelectedStemsSeparator
    demo = create_separator("demo")
    audio = _audio()
    full = demo.separate(audio, 44100)
    only_drums = SelectedStemsSeparator(demo, ["drums"])
    assert only_drums.stems == ("drums", "other") and only_drums.keep == ("drums",)
    out = only_drums.separate(audio, 44100)
    assert set(out) == {"drums", "other"}
    np.testing.assert_allclose(out["drums"], full["drums"], atol=1e-6)
    np.testing.assert_allclose(out["other"], full["bass"] + full["vocals"] + full["other"], atol=1e-5)
    np.testing.assert_allclose(out["drums"] + out["other"], sum(full.values()), atol=1e-5)    # no se pierde nada


def test_selection_has_its_own_library_key():
    from app.core.processors.separation.registry import create_separator
    from app.core.processors.separation.stem_selection import SelectedStemsSeparator
    from app.core.storage.stem_store import separator_key
    demo = create_separator("demo")
    keys = {separator_key(demo.describe()), separator_key(SelectedStemsSeparator(demo, ["drums"]).describe()),
            separator_key(SelectedStemsSeparator(demo, ["drums", "bass"]).describe())}
    assert len(keys) == 3 and "kdrums" in separator_key(SelectedStemsSeparator(demo, ["drums"]).describe())


def test_select_stems_helper_and_errors():
    from app.core.processors.separation.registry import create_separator
    from app.core.processors.separation.stem_selection import SelectedStemsSeparator, select_stems
    demo = create_separator("demo")
    assert select_stems(demo, None) is demo
    assert select_stems(demo, ["drums", "bass", "vocals"]) is demo        # todas = sin envolver
    assert isinstance(select_stems(demo, ["drums"]), SelectedStemsSeparator)
    with pytest.raises(ValueError):
        SelectedStemsSeparator(demo, ["guitar"])                          # el demo no da guitarra
    with pytest.raises(ValueError):
        SelectedStemsSeparator(demo, [])


def test_chain_of_selections_like_the_user_example():
    """Paso 1: me quedo la batería; paso 2 (sobre «otros»): el bajo. Resultado: batería, bajo y otros."""
    from app.core.processors.separation.chained_separator import ChainedSeparator
    from app.core.processors.separation.registry import create_separator
    from app.core.processors.separation.stem_selection import SelectedStemsSeparator
    demo = create_separator("demo")
    chain = ChainedSeparator([SelectedStemsSeparator(demo, ["drums"]), SelectedStemsSeparator(demo, ["bass"])])
    assert chain.stems == ("drums", "bass", "other")
    audio = _audio()
    out = chain.separate(audio, 44100)
    assert set(out) == {"drums", "bass", "other"}
    np.testing.assert_allclose(sum(out.values()), sum(demo.separate(audio, 44100).values()), atol=1e-4)


def test_chained_selection_is_stored_in_the_library(tmp_path):
    from app.core.processors.separation.chained_separator import ChainedSeparator
    from app.core.processors.separation.registry import create_separator
    from app.core.processors.separation.stem_selection import SelectedStemsSeparator
    from app.core.storage.stem_store import StemStore
    from app.services.separation_service import SeparationService
    store = StemStore(tmp_path / "lib")
    demo = create_separator("demo")
    chain = ChainedSeparator([SelectedStemsSeparator(demo, ["vocals"]), SelectedStemsSeparator(demo, ["drums"])])
    result = SeparationService(store).separate_song(make_song(tmp_path), chain)
    stored = store.load(store.list_songs()[0].song_id, result.separator_key)
    assert set(stored.stems) == {"vocals", "drums", "other"} and all(p.is_file() for p in stored.stems.values())


# ============================================================================== editor de cadenas

@pytest.fixture
def chain(app, catalog):
    from app.gui.widgets.chain_editor import ChainEditor
    editor = ChainEditor()
    editor.show()
    pump(app)
    yield editor
    destroy(app, editor)


def _keep(picker, wanted):
    listing = picker.ui.instrumentsList
    for i in range(listing.count()):
        item = listing.item(i)
        item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in wanted
                           else Qt.CheckState.Unchecked)


def test_chain_editor_one_step_is_a_plain_separator(app, chain):
    select(chain.steps[0].picker, "demo")
    assert len(chain.steps) == 1 and not chain.steps[0].ui.removeStepButton.isVisibleTo(chain)
    assert chain.make().id == "demo" and chain.output_stems()[-1] == "other"
    _keep(chain.steps[0].picker, {"drums"})
    separator = chain.make()
    assert separator.id == "select" and separator.stems == ("drums", "other")
    assert "Batería" in chain.describe()


def test_chain_editor_builds_a_chain(app, chain):
    from app.core.processors.separation.chained_separator import ChainedSeparator
    select(chain.steps[0].picker, "demo")
    _keep(chain.steps[0].picker, {"drums"})
    step = chain.add_step("demo")
    _keep(step.picker, {"vocals"})
    assert [s.ui.stepTitleLabel.text() for s in chain.steps] == ["Paso 1", "Paso 2"]
    assert "paso 1" in chain.steps[1].ui.stepHintLabel.text()
    separator = chain.make()
    assert isinstance(separator, ChainedSeparator) and separator.stems == ("drums", "vocals", "other")
    assert chain.output_stems() == ["drums", "vocals", "other"]
    assert " → " in chain.describe()


def test_chain_editor_move_and_remove_steps(app, chain):
    select(chain.steps[0].picker, "demo")
    _keep(chain.steps[0].picker, {"drums"})
    second = chain.add_step("demo")
    _keep(second.picker, {"bass"})
    chain.move_step(second, -1)
    assert chain.steps[0] is second and chain.make().stems == ("bass", "drums", "other")
    assert not chain.steps[0].ui.moveUpButton.isEnabled() and not chain.steps[1].ui.moveDownButton.isEnabled()
    chain.remove_step(second)
    pump(app)
    assert len(chain.steps) == 1 and chain.make().stems == ("drums", "other")
    chain.remove_step(chain.steps[0])                       # el último paso no se puede quitar
    assert len(chain.steps) == 1


def test_chain_editor_limits_and_empty_step(app, chain):
    from app.gui.widgets.chain_editor import MAX_STEPS
    for _ in range(MAX_STEPS + 3):
        chain.add_step("demo")
    assert len(chain.steps) == MAX_STEPS and not chain.ui.addStepButton.isEnabled()
    _keep(chain.steps[2].picker, set())
    with pytest.raises(ValueError, match="Paso 3"):
        chain.make()


def test_chain_editor_asks_for_every_step(app, chain, asked):
    jobs = FakeJobs()
    select(chain.steps[0].picker, "demo")
    assert chain.ensure_ready(jobs, lambda: None) and not asked.questions
    step = chain.add_step("mega53")                          # Mega 53 falta descargar
    assert not chain.ensure_ready(jobs, lambda: None)
    assert len(asked.questions) == 1 and jobs.names() == ["setup"] and step.picker.separator_id == "mega53"


def test_chain_editor_preferred_stems_for_mega53(app, chain, catalog):
    chain.set_preferred({"vocals", "guitar", "other"})
    select(chain.steps[0].picker, "mega53")
    assert set(chain.steps[0].picker.instruments()) == {"vocals", "guitar"}


def test_process_page_sends_the_chain(app, catalog, asked, tmp_path, monkeypatch):
    from app.core.processors.separation.chained_separator import ChainedSeparator
    from app.gui.pages import process_page as module
    page = module.ProcessPage()
    jobs = FakeJobs()
    page.setup(jobs)
    page.show()
    monkeypatch.setattr(module, "LibraryService", lambda: SimpleNamespace(
        import_song=lambda path: SimpleNamespace(path=Path(path), title=Path(path).stem)))
    page.set_file(make_song(tmp_path))
    page.ui.transcribeCheck.setChecked(False)
    asked.save_answer = "discard"
    chain = page.ui.separatorChain
    select(chain.steps[0].picker, "demo")
    _keep(chain.steps[0].picker, {"drums"})
    _keep(chain.add_step("demo").picker, {"vocals"})
    assert "3 pistas" in page.ui.saveInfoLabel.text() or "≈" in page.ui.saveInfoLabel.text()
    page.ui.startButton.click()
    separator = jobs.calls[0][2]
    assert jobs.names() == ["process"] and isinstance(separator, ChainedSeparator)
    assert separator.stems == ("drums", "vocals", "other")
    _keep(chain.steps[1].picker, set())
    page.ui.startButton.click()
    assert asked.warnings and "Paso 2" in asked.warnings[-1][1] and len(jobs.calls) == 1
    destroy(app, page)


# ============================================================================== «Seguir» alineado

def test_follow_keeps_the_playhead_at_the_same_screen_position(app, window):
    from app.gui.widgets.piano_roll import FOLLOW_AT, KEYBOARD_WIDTH
    player = window.ui.playerPage
    panels = [p for s, p in player._panels.items() if s != "mix" and p.isVisible() and p._notes]   # con notas y a la vista
    assert len(panels) >= 2
    zooms = [40, 120, 300, 80]
    for panel, zoom in zip(panels, zooms):
        panel.ui.rollButton.click()
        panel.ui.pianoRoll.set_zoom(zoom)                   # cada pista con un zoom distinto
        panel.roll_controls.set_follow(True)
    pump(app)
    for seconds in (0.05, 1.3, 2.9, 3.95):                  # al principio, en medio y al final
        player._on_position(seconds)
        fractions = []
        for panel in panels:
            canvas = panel.ui.pianoRoll.canvas
            fractions.append((canvas.time_to_x(seconds) - KEYBOARD_WIDTH) / canvas.roll_width)
        assert all(abs(f - FOLLOW_AT) < 1e-6 for f in fractions), (seconds, fractions)


def test_follow_paints_before_the_start_and_after_the_end(app):
    from app.core.models.note import NoteEvent
    from app.gui.widgets.piano_roll import PianoRollWidget
    roll = PianoRollWidget()
    roll.resize(800, 200)
    roll.show()
    roll.set_notes({"bass": [NoteEvent(pitch=40, start=0.2, end=0.6, velocity=90)]})
    roll.set_duration(1.0)
    for position in (0.0, 0.5, 1.0):
        roll.set_position(position)
        assert not roll.grab().isNull()
    assert roll.canvas.view_start < 0                       # al final ya se ve más allá del final
    roll.set_position(0.0)
    assert roll.canvas.view_start < 0
    assert roll.scrollbar.value() == 0                      # la barra no se sale de su rango


# ============================================================================== comparar modelos

def test_compare_rows_winners_and_ties():
    from app.gui import evaluation_feedback as fb
    pairs = [("SCNet", SUMMARY_A), ("Mega 53", SUMMARY_B)]
    headers, rows, winners = fb.compare_rows(pairs, "sdr")
    assert headers == ["Pista", "SCNet", "Mega 53", "Mejor"]
    by_stem = {r[0]: (r, w) for r, w in zip(rows, winners)}
    assert by_stem["Voz"][0][1:] == ["8.5 dB", "6.0 dB", "SCNet"] and by_stem["Voz"][1] == 0
    assert by_stem["Batería"][0][3] == "≈" and by_stem["Batería"][1] is None       # 0.8 dB = empate
    assert by_stem["Bajo"][0][3] == "Mega 53" and by_stem["Bajo"][1] == 1
    assert rows[-1][0] == "Media"
    assert fb.wins(pairs, "sdr") == [("SCNet", 1), ("Mega 53", 1), ("Empate", 1)]


def test_compare_with_filter_and_single_model():
    from app.gui import evaluation_feedback as fb
    headers, rows, winners = fb.compare_rows([("SCNet", SUMMARY_A)], "sdr", ["vocals"])
    assert headers[-1] == "Mejor" and [r[0] for r in rows] == ["Voz", "Media"] and rows[0][-1] == ""
    assert fb.verdicts([("SCNet", SUMMARY_A)], "sdr") == []


def test_verdicts_say_who_is_better():
    from app.gui import evaluation_feedback as fb
    texts = fb.verdicts([("SCNet", SUMMARY_A), ("Mega 53", SUMMARY_B)], "sdr")
    assert "SCNet es mejor que Mega 53 en Voz (+2.5 dB de SDR)" in texts
    assert "Mega 53 es mejor que SCNet en Bajo (+3.5 dB de SDR)" in texts
    assert any(t.startswith("Batería: ") and "parecidos" in t for t in texts)
    assert any(t.startswith("En conjunto (SDR medio): Mega 53") for t in texts)
    assert "SCNet es 4.0× más rápido que Mega 53" in texts


def test_metrics_available_and_museval_columns():
    from app.gui import evaluation_feedback as fb
    assert fb.available_metrics([SUMMARY_A]) == ["sdr", "sir", "sar", "captured_db"]
    assert "museval_sdr" in fb.available_metrics([SUMMARY_A, SUMMARY_B])
    assert not fb.has_museval(SUMMARY_A) and fb.has_museval(SUMMARY_B)
    headers, rows = fb.benchmark_rows(SUMMARY_B)
    assert "SDR museval" in headers and rows[0][headers.index("SDR museval")] == "7.1 dB"
    labels = {r.label: r for r in fb.benchmark_readings(SUMMARY_B)}
    assert labels["Voz · SDR museval"].value == "7.1 dB" and labels["Voz · SDR museval"].normal == "6 – 9 dB"


def test_level_counts_for_the_pie():
    from app.gui import evaluation_feedback as fb
    counts = dict(fb.level_counts(SUMMARY_A))
    assert set(counts) == {"normal o mejor", "algo por debajo", "claramente por debajo"}
    assert sum(counts.values()) == len([r for r in fb.benchmark_readings(SUMMARY_A) if r.level != fb.INFO])


# ============================================================================== gráficos

def test_charts_render_bars_pie_and_empty(app, tmp_path):
    from app.gui.widgets.charts import ChartWidget
    chart = ChartWidget()
    chart.resize(700, 400)
    chart.show()
    chart.clear("nada")
    assert chart.kind == "empty" and not chart.grab().isNull()
    chart.set_bars("SDR", ["Voz", "Bajo"], [("A", [8.0, -2.5]), ("B", [None, 4.0])], "dB", bands=[(6, 9), None])
    assert chart.kind == "bars" and not chart.grab().isNull()
    chart.set_pie("Victorias", [("A", 2), ("B", 1), ("cero", 0)])
    assert chart.kind == "pie" and not chart.render_image().isNull()
    saved = chart.save_png(tmp_path / "grafico")
    assert saved.suffix == ".png" and saved.stat().st_size > 1000
    chart.set_bars("vacío", [], [])
    assert chart.kind == "empty"
    chart.set_pie("vacío", [("a", 0)])
    assert chart.kind == "empty"
    chart.resize(10, 10)                                    # demasiado pequeño: no dibuja, no falla
    chart.set_bars("x", ["a"], [("s", [1.0])])
    chart.grab()
    destroy(app, chart)


def test_series_colors_follow_the_theme():
    from app.gui.theme import theme_manager
    from app.gui.widgets.charts import series_colors
    colors = series_colors(12)
    assert len(colors) == 12 and colors[0].name().lower() == theme_manager().palette().primary.lower()


# ============================================================================== página Evaluar

@pytest.fixture
def evaluate(app, catalog, asked, tmp_path):
    from app.gui.pages.evaluate_page import EvaluatePage
    page = EvaluatePage()
    jobs = FakeJobs()
    page.setup(jobs)
    page.resize(1200, 900)
    page.show()
    pump(app)
    yield page, jobs
    destroy(app, page)


class Estimate:
    def __init__(self, tracks=2, audio_seconds=300.0, rtf=0.5):
        self.tracks, self.audio_seconds, self.rtf = tracks, audio_seconds, rtf
        self.seconds = audio_seconds * rtf

    def describe(self):
        return "x"


def test_evaluate_has_one_mode_and_a_history_button(app, evaluate):
    page, _jobs = evaluate
    assert not hasattr(page.ui, "modeTabs") and not hasattr(page.ui, "chainTab")
    assert page.ui.historyButton.isVisibleTo(page) and len(page.cards) == 1
    assert page.ui.resultTabs.property("pills") is True


def test_evaluate_dataset_stems_list(app, evaluate, tmp_path):
    page, _jobs = evaluate
    page.set_dataset(make_dataset(tmp_path, songs=3))
    names = [page.ui.stemsList.item(i).data(Qt.ItemDataRole.UserRole) for i in range(page.ui.stemsList.count())]
    assert set(names) == {"vocals", "drums", "bass", "guitar", "other"} and names[-1] == "other"
    assert page.ui.limitSpin.maximum() == 3
    page.ui.limitSpin.setValue(50)
    assert page.ui.limitSpin.value() == 3                   # no se puede pedir más de las que hay
    select(page.cards[0].steps[0].picker, "mega53")
    assert set(page.cards[0].steps[0].picker.instruments()) == {"vocals", "drums", "bass", "guitar"}


def test_evaluate_add_and_remove_models(app, evaluate):
    from app.gui.pages.evaluate_page import MAX_MODELS
    page, _jobs = evaluate
    page.add_model("demo")
    assert len(page.cards) == 2 and page.cards[1].ui.chainTitleLabel.text() == "Modelo 2"
    assert not page.cards[0].ui.removeChainButton.isHidden()
    for _ in range(MAX_MODELS + 2):
        page.add_model("demo")
    assert len(page.cards) == MAX_MODELS and not page.ui.addModelButton.isEnabled()
    while len(page.cards) > 1:
        page.cards[-1].remove_requested.emit()
    pump(app)
    assert len(page.cards) == 1 and not page.cards[0].ui.removeChainButton.isVisibleTo(page)


def _two_models(page):
    select(page.cards[0].steps[0].picker, "demo")
    second = page.add_model("demo")
    _keep(second.steps[0].picker, {"drums"})
    return second


def _bench_folder(page, monkeypatch, tmp_path):
    folders = {}

    def folder_for(dataset, separator):
        from app.core.storage.stem_store import separator_key
        return folders.setdefault(separator_key(separator.describe()), tmp_path / "bench" / separator_key(separator.describe()))
    monkeypatch.setattr(type(page), "_benchmark_folder", staticmethod(folder_for))
    return folders


def _write_audio(folder: Path):
    (folder / "song0").mkdir(parents=True, exist_ok=True)
    (folder / "song0" / "drums.wav").write_bytes(b"1" * 1000)
    (folder / "report.json").write_text("{}")


@pytest.mark.parametrize("answer,kept", [("save", True), ("discard", False)])
def test_evaluate_several_models_end_to_end(app, evaluate, tmp_path, asked, monkeypatch, answer, kept):
    page, jobs = evaluate
    folders = _bench_folder(page, monkeypatch, tmp_path)
    page.set_dataset(make_dataset(tmp_path))
    _two_models(page)
    page.ui.runTruthButton.click()
    assert jobs.names() == ["estimate"]                      # primero se mide la velocidad del modelo 1…
    jobs.finished.emit("estimate", Estimate(rtf=0.5))
    assert jobs.names() == ["estimate", "estimate"]          # …y la del modelo 2
    asked.save_answer = answer
    jobs.finished.emit("estimate", Estimate(rtf=2.0))
    title, text, details, _default = asked.saves[-1]         # UNA ventana con todo
    assert "2 modelo(s)" in text and "≈ 318 MB" in text      # 300 s × (4 + 2) pistas × 176 400 B/s
    assert details.count("•") == 2
    assert jobs.names() == ["estimate", "estimate", "benchmark"]
    first_sep = jobs.calls[2][2]
    for folder in folders.values():
        _write_audio(folder)
    jobs.finished.emit("benchmark", report("demo", SUMMARY_A, folders[next(iter(folders))]))
    assert jobs.names()[-1] == "benchmark" and len(jobs.calls) == 4 and jobs.calls[3][2] is not first_sep
    assert len(page.results) == 1                            # el primer resultado ya se ve
    for folder in folders.values():                          # el segundo modelo también escribe sus audios
        _write_audio(folder)
    jobs.finished.emit("benchmark", report("demo-kdrums", SUMMARY_B))
    assert len(page.results) == 2 and page._run is None
    assert all((folder / "song0").exists() == kept for folder in folders.values())
    assert all((folder / "report.json").exists() for folder in folders.values())
    rows = table_rows(page.ui.compareTable)
    assert rows[0][0] == "Voz" and len(rows[0]) == 4 and page.ui.verdictList.count() >= 3


def test_evaluate_cancelled_or_failed_run_cleans_up(app, evaluate, tmp_path, asked, monkeypatch):
    page, jobs = evaluate
    folders = _bench_folder(page, monkeypatch, tmp_path)
    page.set_dataset(make_dataset(tmp_path))
    _two_models(page)
    page.ui.runTruthButton.click()
    asked.save_answer = "discard"
    jobs.finished.emit("estimate", Estimate())
    jobs.finished.emit("estimate", Estimate())
    folder = next(iter(folders.values()))
    _write_audio(folder)
    jobs.cancelled.emit("benchmark")
    assert not (folder / "song0").exists() and page._run is None
    page.ui.runTruthButton.click()
    jobs.finished.emit("estimate", Estimate())
    jobs.finished.emit("estimate", Estimate())
    jobs.failed.emit("benchmark", "sin memoria")
    assert asked.warnings and "sin memoria" in asked.warnings[-1][1] and page._run is None


def test_evaluate_requires_dataset_and_stems(app, evaluate, tmp_path, asked):
    page, jobs = evaluate
    page.ui.runTruthButton.click()
    assert asked.warnings and not jobs.calls
    page.set_dataset(make_dataset(tmp_path))
    for i in range(page.ui.stemsList.count()):
        page.ui.stemsList.item(i).setCheckState(Qt.CheckState.Unchecked)
    page.ui.runTruthButton.click()
    assert len(asked.warnings) == 2 and not jobs.calls


def test_evaluate_downloads_before_running(app, evaluate, tmp_path, asked):
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "mega53")
    page.ui.runTruthButton.click()
    assert "1.37 GB" in asked.questions[0][1] and jobs.names() == ["setup"]


def test_museval_checkbox_asks_to_install_then_is_used(app, evaluate, tmp_path, asked, monkeypatch):
    from app.gui import catalog_ui
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    page.ui.musevalCheck.setChecked(True)
    monkeypatch.setattr(catalog_ui, "museval_installed", lambda: False)
    monkeypatch.setattr(catalog_ui, "can_install", lambda: (True, ""))
    page.ui.runTruthButton.click()
    assert "museval" in asked.questions[-1][1] and jobs.names() == ["setup"]
    assert "museval==0.4.1" in asked.questions[-1][2]
    monkeypatch.setattr(catalog_ui, "museval_installed", lambda: True)
    jobs.calls[0][3](None)                                  # la instalación termina → se reanuda
    assert jobs.names() == ["setup", "estimate"]
    asked.save_answer = "discard"
    jobs.finished.emit("estimate", Estimate())
    assert jobs.calls[-1][0] == "benchmark" and jobs.calls[-1][4] is True          # use_museval
    assert "museval" in asked.saves[-1][2]


def test_museval_not_asked_when_unchecked(app, evaluate, tmp_path, asked):
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    page.ui.musevalCheck.setChecked(False)
    page.ui.runTruthButton.click()
    jobs.finished.emit("estimate", Estimate())
    assert jobs.calls[-1][4] is False and not asked.questions


def test_results_views_and_charts(app, evaluate, tmp_path):
    from app.gui.pages.evaluate_page import (CHART_BARS_MEAN, CHART_BARS_SPEED, CHART_BARS_STEMS, CHART_PIE_LEVELS,
                                             CHART_PIE_WINS, Result)
    page, _jobs = evaluate
    page.show_results([Result("SCNet", report("d", SUMMARY_A), tmp_path), Result("Mega 53", report("m", SUMMARY_B))])
    ui = page.ui
    assert ui.resultTabs.currentIndex() == 0
    assert [ui.compareMetricCombo.itemData(i) for i in range(ui.compareMetricCombo.count())][:1] == ["sdr"]
    combo = ui.chartTypeCombo
    for kind in (CHART_BARS_STEMS, CHART_BARS_MEAN, CHART_BARS_SPEED, CHART_PIE_WINS, CHART_PIE_LEVELS):
        combo.setCurrentIndex(combo.findData(kind))
        pump(app)
        assert ui.chartView.kind in ("bars", "pie"), kind
        assert not ui.chartView.grab().isNull()
    assert not ui.chartModelCombo.isHidden() and ui.chartModelCombo.count() == 2
    ui.compareMetricCombo.setCurrentIndex(ui.compareMetricCombo.findData("museval_sdr"))
    assert table_rows(ui.compareTable)[0][1:3] == ["sin museval", "7.1 dB"]          # sin museval: se dice, no «--»
    ui.modelResultCombo.setCurrentIndex(1)
    assert "Mega 53" in ui.resultTitleLabel.text()
    for index in (1, 2, 0):                                   # Lectura rápida / Tabla / Informe completo
        page.set_detail(index)
        assert ui.detailStack.currentIndex() == index
    assert not ui.openFolderButton.isEnabled()
    ui.modelResultCombo.setCurrentIndex(0)
    assert ui.openFolderButton.isEnabled() and ui.rawOutput.toPlainText()


def test_pie_of_wins_needs_two_models(app, evaluate):
    from app.gui.pages.evaluate_page import CHART_PIE_WINS, Result
    page, _jobs = evaluate
    page.show_results([Result("Solo", report("s", SUMMARY_A))])
    combo = page.ui.chartTypeCombo
    combo.setCurrentIndex(combo.findData(CHART_PIE_WINS))
    assert page.ui.chartView.kind == "empty"
    assert page.ui.resultTabs.currentIndex() == 0 and page.ui.detailStack.currentIndex() == 0


def test_save_chart(app, evaluate, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from app.gui.pages.evaluate_page import Result
    page, _jobs = evaluate
    page.show_results([Result("A", report("a", SUMMARY_A))])
    target = tmp_path / "chart.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), "")))
    assert page.save_chart() == target and target.stat().st_size > 1000
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", "")))
    assert page.save_chart() is None


def test_results_survive_language_change(app, evaluate):
    from app.gui import i18n
    from app.gui.pages.evaluate_page import Result
    page, _jobs = evaluate
    page.show_results([Result("A", report("a", SUMMARY_A)), Result("B", report("b", SUMMARY_B))])
    try:
        i18n.set_language("en", persist=False)
        pump(app)
        assert table_rows(page.ui.compareTable)[0][0] == "Vocals"
        assert page.ui.compareTable.horizontalHeaderItem(3).text() == "Best"
        assert page.cards[0].ui.chainTitleLabel.text() == "Model 1"
    finally:
        i18n.set_language("es", persist=False)
        pump(app)


# ============================================================================== evaluaciones anteriores

def _write_past(tmp_path):
    import os as _os
    from app.services.benchmark_service import BenchmarkReport
    root = tmp_path / "benchmarks"
    paths = []
    for index, (key, title, summary) in enumerate((("scnet-scnet", "SCNet", SUMMARY_A),
                                                    ("chain-x", "SCNet (Batería) → Mega 53 (Guitarra)", SUMMARY_B))):
        folder = root / "musdb18" / key
        folder.mkdir(parents=True)
        data = BenchmarkReport("musdb18", key, folder, [], summary, title=title).to_dict()
        (folder / "report.json").write_text(json.dumps(data), encoding="utf-8")
        _os.utime(folder / "report.json", (1_700_000_000 + index, 1_700_000_000 + index))
        paths.append(folder / "report.json")
    (root / "otro" / "roto").mkdir(parents=True)
    (root / "otro" / "roto" / "report.json").write_text("{ roto", encoding="utf-8")
    return root, paths


@pytest.fixture
def past_root(tmp_path, monkeypatch):
    from app.gui import past_evaluations as past
    root, paths = _write_past(tmp_path)
    monkeypatch.setattr(past, "benchmark_root", lambda: root)
    return root, paths


def test_past_list_and_load_use_the_readable_title(past_root):
    from app.gui import past_evaluations as past
    entries = past.list_past()
    assert [e.models for e in entries] == ["SCNet (Batería) → Mega 53 (Guitarra)", "SCNet"]
    loaded = past.load(entries[0])
    assert loaded.title == entries[0].models and loaded.summary["rtf"] == 1.6


def test_history_dialog_lists_filters_and_selects(app, past_root):
    from app.gui.dialogs_ui.history_dialog import HistoryDialog
    root, paths = past_root
    dialog = HistoryDialog()
    assert dialog.ui.historyTable.rowCount() == 2 and "2 de 2" in dialog.ui.historyCountLabel.text()
    assert not dialog.ui.loadHistoryButton.isEnabled()
    dialog.ui.historySearchEdit.setText("mega")
    assert dialog.ui.historyTable.rowCount() == 1
    dialog.ui.historySearchEdit.clear()
    dialog.select_paths(paths)
    assert len(dialog.selected()) == 2 and dialog.ui.loadHistoryButton.text() == "Comparar (2)"
    assert not dialog.ui.historyFolderButton.isEnabled()
    dialog.select_paths(paths[:1])
    assert dialog.ui.loadHistoryButton.text() == "Cargar" and dialog.ui.historyFolderButton.isEnabled()
    destroy(app, dialog)


def test_history_button_loads_and_compares(app, evaluate, past_root, monkeypatch):
    from app.gui.dialogs_ui import history_dialog
    page, jobs = evaluate
    root, paths = past_root

    def fake_exec(dialog):
        dialog.select_paths(paths)
        return True
    monkeypatch.setattr(history_dialog.HistoryDialog, "exec", fake_exec)
    page.ui.historyButton.click()
    assert [r.name for r in page.results] == ["SCNet (Batería) → Mega 53 (Guitarra)", "SCNet"]
    assert table_rows(page.ui.compareTable)[0][0] == "Voz" and not jobs.calls
    monkeypatch.setattr(history_dialog.HistoryDialog, "exec", lambda dialog: False)
    page.ui.historyButton.click()                            # Cerrar: no cambia nada
    assert len(page.results) == 2


def test_loading_damaged_past_warns(app, evaluate, past_root, asked):
    from app.gui import past_evaluations as past
    page, _jobs = evaluate
    entry = past.list_past()[0]
    entry.path.write_text("roto")
    assert not page.load_past([entry]) and asked.warnings


def test_past_from_different_datasets_are_labelled(app, evaluate, past_root):
    from app.gui import past_evaluations as past
    page, _jobs = evaluate
    a, b = past.list_past()
    b.name = "slakh"
    assert page.load_past([a, b])
    assert page.results[1].name.endswith("· slakh")


# ============================================================================== exportar mezcla

def test_mix_export_service(tmp_path):
    from app.core.audio.wav import write_wav
    from app.services.mix_export import HEADROOM, export_mix, mix_stems
    one = np.full((1000, 2), 0.6, dtype=np.float32)
    two = np.full((800, 2), 0.6, dtype=np.float32)
    write_wav(tmp_path / "a.wav", one)
    write_wav(tmp_path / "b.wav", two)
    paths = {"drums": tmp_path / "a.wav", "guitar": tmp_path / "b.wav"}
    mixed = mix_stems(paths, normalize=False)
    assert mixed.shape == (1000, 2) and mixed.max() <= 1.0                       # sin normalizar, se recorta
    normal = mix_stems(paths)
    assert abs(float(np.abs(normal).max()) - HEADROOM) < 1e-3                    # normalizado: sin saturar
    quiet = mix_stems(paths, {"drums": 0.5, "guitar": 0.0}, normalize=False)
    assert abs(float(quiet.max()) - 0.3) < 1e-3
    saved = export_mix(paths, tmp_path / "out" / "mezcla")
    assert saved.suffix == ".wav" and saved.is_file()
    with pytest.raises(ValueError):
        mix_stems({})


def test_export_mix_dialog(app, tmp_path, monkeypatch):
    from app.gui.dialogs_ui.export_mix_dialog import ExportMixDialog
    dialog = ExportMixDialog(["vocals", "drums", "guitar"], {"drums"}, tmp_path / "mezcla.wav")
    assert dialog.chosen_stems() == ["drums"] and dialog.ui.exportButton.isEnabled()
    dialog.ui.allButton.click()
    assert dialog.chosen_stems() == ["vocals", "drums", "guitar"]
    dialog.ui.noneButton.click()
    assert not dialog.ui.exportButton.isEnabled()
    dialog.ui.audibleButton.click()
    dialog.ui.fileEdit.setText(str(tmp_path / "otra"))
    assert dialog.path.suffix == ".wav" and dialog.use_volumes and dialog.normalize
    destroy(app, dialog)


def test_player_exports_the_chosen_tracks(app, window, asked, tmp_path, monkeypatch):
    from app.core.audio.wav import open_wav_int16
    from app.gui.dialogs_ui import export_mix_dialog
    player = window.ui.playerPage
    target = tmp_path / "exportado.wav"
    assert player.ui.actionExportMix.isEnabled()
    player._panels["bass"].ui.muteButton.click()
    assert "bass" not in player.audible_stems() and "drums" in player.audible_stems()

    def fake_exec(dialog):
        dialog._mark(lambda stem: stem in ("drums", "vocals"))
        dialog.ui.fileEdit.setText(str(target))
        return True
    monkeypatch.setattr(export_mix_dialog.ExportMixDialog, "exec", fake_exec)
    player.ui.actionExportMix.trigger()
    assert wait(app, lambda: target.is_file() and bool(asked.warnings), 10)
    assert open_wav_int16(target) is not None and "exportado.wav" in asked.warnings[-1][1]


def test_mix_export_duplicates_and_synth(tmp_path, monkeypatch):
    from app.core.audio.wav import write_wav
    from app.services import mix_export
    write_wav(tmp_path / "bass.wav", np.full((1000, 2), 0.2, dtype=np.float32))
    paths = {"bass": tmp_path / "bass.wav", "bass~2": tmp_path / "bass.wav"}     # copia: el mismo WAV
    twice = mix_export.mix_stems(paths, normalize=False)
    assert abs(float(twice.max()) - 0.4) < 1e-3                                   # el bajo suena dos veces
    rendered = []

    def fake_render(part, frames, soundfont=None):
        rendered.append((part.program, frames))
        return np.full((frames, 2), 0.1, dtype=np.float32)
    monkeypatch.setattr(mix_export, "render_synth", fake_render)
    part = mix_export.SynthPart(tmp_path / "bass.mid", 33)
    mixed = mix_export.mix_stems(paths, normalize=False, synth={"bass~2": part})
    assert rendered == [(33, 1000)] and abs(float(mixed.max()) - 0.3) < 1e-3     # original + sintetizada


def test_export_mix_dialog_marks_synth_tracks(app, tmp_path):
    from PySide6.QtGui import QColor
    from app.gui.dialogs_ui.export_mix_dialog import ExportMixDialog
    from app.gui.theme import theme_manager
    dialog = ExportMixDialog(["bass", "bass~2", "drums"], {"bass", "bass~2"}, tmp_path / "m.wav",
                             synth={"bass~2": "Contrabajo"})
    items = [dialog.ui.stemsList.item(i) for i in range(dialog.ui.stemsList.count())]
    assert dialog.chosen_stems() == ["bass", "bass~2"]
    assert "sintetizado" in items[1].text() and "Contrabajo" in items[1].text() and "(2)" in items[1].text()
    assert "sintetizado" not in items[0].text()
    assert items[1].foreground().color() == QColor(theme_manager().palette().accent)
    assert not dialog.ui.synthNote.isHidden() and "1 sintetizada" in dialog.ui.summaryLabel.text()
    plain = ExportMixDialog(["bass"], {"bass"}, tmp_path / "m.wav")
    assert plain.ui.synthNote.isHidden()
    destroy(app, dialog)
    destroy(app, plain)


def test_export_mix_synth_tracks_are_really_painted_in_accent(app, tmp_path):
    # qt-material fija `QListView::item { color }` y pisa setForeground: comprobamos los píxeles, no el ítem
    from PySide6.QtGui import QColor
    from app.gui.dialogs_ui.export_mix_dialog import ExportMixDialog
    from app.gui.theme import theme_manager
    theme_manager().apply(app)
    accent = QColor(theme_manager().palette().accent)
    dialog = ExportMixDialog(["bass", "bass~2"], {"bass", "bass~2"}, tmp_path / "m.wav", synth={"bass~2": "Bajo"})
    dialog.resize(600, 500)
    dialog.show()
    pump(app)
    view = dialog.ui.stemsList
    image = view.viewport().grab().toImage()

    def accent_pixels(row):
        rect = view.visualItemRect(view.item(row))
        return sum(1 for x in range(rect.left(), rect.right()) for y in range(rect.top(), rect.bottom())
                   if sum(abs(a - b) for a, b in zip(QColor(image.pixel(x, y)).getRgb()[:3],
                                                      accent.getRgb()[:3])) < 60)
    assert accent_pixels(1) > 20 and accent_pixels(0) == 0
    destroy(app, dialog)


def test_player_exports_copies_and_synth(app, window, asked, tmp_path, monkeypatch):
    from app.gui.dialogs_ui import export_mix_dialog
    from app.services import mix_export
    player = window.ui.playerPage
    copy = player.duplicate_track("bass")
    pump(app)
    assert list(player._export_tracks()).index(copy) == list(player._export_tracks()).index("bass") + 1
    assert player._export_tracks()[copy] == player._export_tracks()["bass"] and copy in player.audible_stems()
    real_active = player._active_id
    monkeypatch.setattr(player, "_active_id", lambda t: t + "_synth" if t == copy else real_active(t))
    seen, rendered = {}, []

    def fake_exec(dialog):
        seen.update(stems=[dialog.ui.stemsList.item(i).data(export_mix_dialog.STEM_ROLE)
                           for i in range(dialog.ui.stemsList.count())], synth=dict(dialog._synth))
        dialog._mark(lambda stem: stem in ("bass", copy))
        dialog.ui.fileEdit.setText(str(tmp_path / "copias.wav"))
        return True
    monkeypatch.setattr(export_mix_dialog.ExportMixDialog, "exec", fake_exec)
    monkeypatch.setattr(mix_export, "render_synth",
                        lambda part, frames, soundfont=None: (rendered.append(part.program),
                                                              np.zeros((frames, 2), np.float32))[1])
    player.ui.actionExportMix.trigger()
    assert wait(app, lambda: (tmp_path / "copias.wav").is_file() and bool(asked.warnings), 10)
    assert copy in seen["stems"] and list(seen["synth"]) == [copy]
    assert rendered == [player._panels[copy].program]
    player.remove_copy(copy)


def test_export_mix_disabled_without_song(app, window):
    player = window.ui.playerPage
    player.close_song()
    assert not player.ui.actionExportMix.isEnabled()


# ============================================================================== manual y preguntas frecuentes

def test_split_slides_and_headings():
    from app.gui import docs_content
    slides = docs_content.split_slides("# Uno\ntexto\n\n---\n\n## Dos\n\n---\n\nsin título")
    assert [s.title for s in slides] == ["Uno", "Dos", "sin título"]
    heads = docs_content.headings("# T\n## A\n### p1\n```\n## no\n```\n### p2\n#### hondo")
    assert [(h.level, h.text) for h in heads] == [(1, "T"), (2, "A"), (3, "p1"), (3, "p2")]


def test_manual_files_exist_for_both_languages():
    from app.gui import docs_content
    for language in ("es", "en"):
        manual, faq = docs_content.manual_file(language), docs_content.content_file("faq.md", language)
        assert manual is not None and manual.parent.name == language and faq is not None
        assert len(docs_content.split_slides(manual.read_text(encoding="utf-8"))) >= 10
    assert docs_content.manual_file("fr").parent.name == "es"                    # sin traducción: español


def test_slide_viewer_navigation(app, tmp_path):
    from PySide6.QtTest import QTest
    from app.gui.widgets.slide_viewer import SlideViewer
    path = tmp_path / "manual.md"
    path.write_text("# Uno\n\nhola\n\n---\n\n# Dos\n\n---\n\n# Tres\n", encoding="utf-8")
    viewer = SlideViewer()
    viewer.show()
    assert viewer.load_file(path) and viewer.count == 3
    assert viewer.titles() == ["1. Uno", "2. Dos", "3. Tres"] and viewer.ui.counterLabel.text() == "1 / 3"
    assert not viewer.ui.prevButton.isEnabled()
    viewer.ui.nextButton.click()
    assert viewer.index == 1 and "Dos" in viewer.ui.slideBrowser.toPlainText()
    viewer.ui.indexList.setCurrentRow(2)                    # clic en el índice
    assert viewer.index == 2 and not viewer.ui.nextButton.isEnabled()
    viewer.next()
    assert viewer.index == 2
    viewer.setFocus()
    QTest.keyClick(viewer.ui.slideBrowser, Qt.Key.Key_Home)
    assert viewer.index == 0
    QTest.keyClick(viewer.ui.slideBrowser, Qt.Key.Key_Right)
    assert viewer.index == 1
    assert not viewer.load_file(tmp_path / "no-existe.md") and viewer.count == 1
    destroy(app, viewer)


def test_slide_viewer_shows_a_pdf_exported_from_powerpoint(app, tmp_path):
    from PySide6.QtCore import QMarginsF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
    from app.gui.widgets.slide_viewer import PAGE_PDF, SlideViewer
    path = tmp_path / "manual.pdf"
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A5), QPageLayout.Orientation.Landscape, QMarginsF()))
    painter = QPainter(writer)
    for number in range(3):
        if number:
            writer.newPage()
        painter.drawText(200, 400, f"Diapositiva de prueba {number + 1}")
    painter.end()
    viewer = SlideViewer()
    viewer.resize(900, 600)
    viewer.show()
    assert viewer.load_file(path) and viewer.count == 3
    assert viewer.ui.slideStack.currentIndex() == PAGE_PDF
    assert viewer.ui.pdfLabel.pixmap() is not None and not viewer.ui.pdfLabel.pixmap().isNull()
    viewer.go_to(2)
    assert viewer.ui.counterLabel.text() == "3 / 3"
    destroy(app, viewer)


def test_slide_viewer_fullscreen_keeps_the_slide(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from app.gui.widgets.slide_viewer import SlideViewer
    path = tmp_path / "manual.md"
    path.write_text("# A\n---\n# B\n---\n# C\n", encoding="utf-8")
    viewer = SlideViewer()
    viewer.load_file(path)
    viewer.go_to(1)
    seen = []

    def fake_exec(dialog):
        inner = dialog.findChild(SlideViewer)
        seen.append(inner.index)
        inner.next()                                        # avanza en pantalla completa
        return 0
    monkeypatch.setattr(QDialog, "exec", fake_exec)
    monkeypatch.setattr(QDialog, "showFullScreen", lambda dialog: None)
    viewer.present()
    assert seen == [1] and viewer.index == 2
    destroy(app, viewer)


def test_doc_viewer_toc_filter_and_jump(app, tmp_path):
    from app.gui.widgets.doc_viewer import DocViewer
    text = "# FAQ\n\n## Empezar\n\n### ¿Internet?\nSolo la primera vez.\n\n" + "\n\nrelleno" * 80 + \
           "\n\n## Evaluar\n\n### ¿Qué es museval?\nUna métrica.\n" + "\n\nrelleno" * 80
    path = tmp_path / "faq.md"
    path.write_text(text, encoding="utf-8")
    viewer = DocViewer()
    viewer.resize(800, 400)
    viewer.show()
    assert viewer.load_file(path)
    assert viewer.entries() == ["Empezar", "¿Internet?", "Evaluar", "¿Qué es museval?"]
    item = viewer.find("museval")
    viewer.ui.tocTree.itemClicked.emit(item, 0)
    pump(app)
    assert viewer.ui.docBrowser.verticalScrollBar().value() > 0
    assert viewer.ui.docBrowser.textCursor().block().text() == "¿Qué es museval?"
    viewer.ui.tocSearchEdit.setText("internet")
    top = viewer.ui.tocTree.topLevelItem(1)
    assert top.isHidden() and not viewer.ui.tocTree.topLevelItem(0).isHidden()
    viewer.ui.tocSearchEdit.clear()
    assert not top.isHidden()
    assert not viewer.load_file(tmp_path / "no.md")
    destroy(app, viewer)


def test_home_page_loads_manual_and_faq_per_language(app):
    from app.gui import i18n
    from app.gui.pages.home_page import HomePage
    page = HomePage()
    page.show()
    manual, faq = page.ui.manualViewer, page.ui.faqViewer
    assert manual.count >= 10 and manual.titles()[0].startswith("1. Bienvenido a SongScanner")
    assert "¿Hace falta Internet?" in faq.entries()
    manual.go_to(3)
    try:
        i18n.set_language("en", persist=False)
        pump(app)
        assert manual.titles()[0].startswith("1. Welcome to SongScanner") and manual.index == 3
        assert "Do I need the Internet?" in faq.entries()
    finally:
        i18n.set_language("es", persist=False)
        pump(app)
    assert page.ui.homeTabs.property("pills") is True
    destroy(app, page)


# ============================================================================== estilos

def test_selectors_look_like_view_buttons_and_accent_label(app, window):
    from app.gui import theme
    ui = window.ui
    for tabs in (ui.homePage.ui.homeTabs, ui.evaluatePage.ui.resultTabs):
        assert tabs.property("pills") is True
    assert ui.playerPage.ui.songInfoLabel.property("role") == "accent"
    qss = (ROOT / "app/gui/resources/style/songscanner.qss").read_text(encoding="utf-8")
    assert '*[role="accent"]' in qss and 'QTabWidget[pills="true"] > QTabBar::tab:selected' in qss
    rendered = theme.render_qss(theme.theme_manager().palette())
    assert theme.theme_manager().palette().accent in rendered


# ============================================================================== distribución

@pytest.fixture
def release(monkeypatch):
    monkeypatch.setenv("SONGSCANNER_DISTRIBUTION", "release")
    monkeypatch.delenv("SONGSCANNER_DISABLED", raising=False)
    monkeypatch.delenv("SONGSCANNER_ENABLED", raising=False)


def test_disabled_score_and_synth_hide_their_buttons(app, monkeypatch):
    from app.core.models.note import NoteEvent
    from app.gui.widgets.track_panel import TrackPanel
    notes = [NoteEvent(pitch=40, start=0.0, end=0.5, velocity=90)]
    monkeypatch.setenv("SONGSCANNER_DISABLED", "score,synth")
    panel = TrackPanel("bass", "Bajo")
    panel.set_notes(notes, None, "x")
    assert not panel.ui.scoreButton.isVisibleTo(panel) and not panel.ui.synthButton.isVisibleTo(panel)
    assert panel.ui.rollButton.isVisibleTo(panel)
    panel.show_view(2)                                      # pedir la partitura apagada → ondas
    assert panel.ui.waveButton.isChecked()
    destroy(app, panel)
    monkeypatch.delenv("SONGSCANNER_DISABLED")
    panel = TrackPanel("bass", "Bajo")
    assert panel.ui.scoreButton.isVisibleTo(panel) and panel.ui.synthButton.isVisibleTo(panel)
    destroy(app, panel)


def test_release_app_starts_and_processes_with_allowed_separators(app, tmp_path, asked, release):
    """Con el perfil release la ventana arranca, Procesar solo ofrece lo incluido y el demo funciona."""
    from app.gui.main_window import MainWindow
    store, _song = make_library(tmp_path)
    win = MainWindow(store=store)
    win.show()
    picker = win.ui.processPage.ui.separatorChain.steps[0].picker
    assert picker.separator_id == "scnet"
    for page in range(6):
        win.go_to(page)
        pump(app, 2)
    win.jobs.unsaved.keep_all()
    win.jobs.shutdown()
    win.engine.close()
    destroy(app, win)


def test_spec_excludes_gpl_soundfont_and_qtcharts():
    spec = (ROOT / "songscanner.spec").read_text(encoding="utf-8")
    assert '"**/*.sf2"' in spec and "PySide6.QtCharts" in spec and "excluded_packages" in spec


def test_licence_document_exists():
    """Las licencias van en THIRD_PARTY_LICENSES.md (raíz); la versión que se reparte, en distribution.py y build.py."""
    text = (ROOT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
    for word in ("Spleeter", "music21", "FluidSynth", "museval", "Qt Charts", "SCNet"):
        assert word in text
    assert "SONGSCANNER_DISTRIBUTION" in (ROOT / "app/config/distribution.py").read_text(encoding="utf-8")
    assert "--release" in (ROOT / "scripts/build.py").read_text(encoding="utf-8")
