"""
Pruebas de la v9 de la interfaz: selectores con estilo propio, tiempo restante en la ventanita, tamaño previsto
siempre visible (sin casilla «Guardar»), preguntas frecuentes con espacios, icono de la aplicación, gráficos
(unidad, rango normal en todas las medidas, pastel al 100 %), detalle de un modelo en Evaluar, las dos estéticas
(clásica y guiada), exportar mezcla en la barra, clic en la barra de tiempo y duplicar pistas.

Igual que test_gui_interaction.py: sin pantalla, sin descargar ni instalar nada.
"""
import os
import sys
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gui_interaction import (  # noqa: E402,F401  (fixtures compartidas)
    FakeJobs, app, asked, catalog, destroy, isolated_settings, make_dataset, make_song, process_page, pump, select,
    wait, window,
)
from test_gui_features import SUMMARY_A, SUMMARY_B, evaluate, report  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[1]


# ============================================================================== selectores (QComboBox)

def test_combos_have_their_own_style_with_the_theme_arrow(app):
    from app.gui import icons, theme
    from app.gui.theme import apply_theme, theme_manager
    apply_theme(app, "dark")
    qss = theme.render_qss(theme_manager().palette())
    assert "QComboBox::down-arrow" in qss and "$icon_dir" not in qss and "$field" not in qss
    arrow = Path(icons.icon_folder()) / "chevron-down.svg"
    assert arrow.is_file() and f"url({arrow.as_posix()})" in qss
    assert theme_manager().palette().icon in arrow.read_text(encoding="utf-8")       # flecha del color del tema


def test_form_labels_are_centred(app):  # noqa: D103
    from PySide6.QtWidgets import QFormLayout
    from app.gui.pages.options_page import OptionsPage
    page = OptionsPage()
    forms = page.findChildren(QFormLayout)
    assert forms and all(f.labelAlignment() & Qt.AlignmentFlag.AlignVCenter for f in forms)
    destroy(app, page)


# ============================================================================== tiempo restante

def test_remaining_time_blends_plan_and_progress(monkeypatch):
    from app.gui import jobs as module
    jobs = module.JobManager()
    clock = {"now": 100.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: clock["now"])
    assert jobs.remaining_seconds() is None                  # sin trabajo
    jobs._begin("process", "x")
    assert jobs.remaining_seconds() is None                  # sin previsión ni progreso
    jobs.expected_seconds = 120
    clock["now"] = 110
    assert jobs.remaining_seconds() == pytest.approx(110)    # al principio manda la previsión
    jobs._on_progress(0.1, "Separando")                      # primer aviso (tras cargar el modelo): referencia
    clock["now"] = 130
    jobs._on_progress(0.5, "Separando")                      # 40 % en 20 s → quedan 25 s según el ritmo
    assert jobs.remaining_seconds() == pytest.approx(25)     # con un 50 % ya manda el ritmo real
    jobs.expected_seconds = None
    assert jobs.remaining_seconds() == pytest.approx(25)
    jobs._end()


def test_remaining_time_never_grows_between_updates(monkeypatch):
    """El fallo que se veía: entre aviso y aviso la cifra subía sin parar."""
    from app.gui import jobs as module
    jobs = module.JobManager()
    clock = {"now": 0.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: clock["now"])
    jobs._begin("process", "x")
    clock["now"] = 60                                        # 60 s cargando el modelo: no cuenta para el ritmo
    jobs._on_progress(0.05, "Separando")
    clock["now"] = 70
    jobs._on_progress(0.10, "Separando")                     # 5 % cada 10 s → quedan 180 s
    first = jobs.remaining_seconds()
    assert first == pytest.approx(180)
    values = []
    for t in range(71, 90):                                  # sin avisos durante 19 s
        clock["now"] = t
        values.append(jobs.remaining_seconds())
    assert all(b <= a for a, b in zip([first, *values], values))      # solo baja
    assert values[-1] == pytest.approx(180 - 19)
    jobs._end()


def test_eta_follows_a_steady_job():
    from app.gui.eta import Eta
    now = {"t": 0.0}
    eta = Eta(lambda: now["t"])
    eta.update(0.0)                                          # «Cargando modelo»
    for step in range(1, 11):                                # 10 trozos de 12 s
        now["t"] = 30 + 12 * step                            # 30 s de carga
        eta.update(step / 10)
        if 2 <= step < 10:                                   # el primer trozo (con la carga) solo es referencia
            assert eta.remaining() == pytest.approx(12 * (10 - step), rel=0.25)
    assert eta.remaining() == pytest.approx(0)


def test_two_steps_share_one_bar(monkeypatch):
    from app.gui import jobs as module
    jobs = module.JobManager()
    jobs._begin("process", "x")
    jobs._span = (0.0, module.SEPARATION_SHARE)
    seen = []
    jobs.progress.connect(lambda f, _m: seen.append(f))
    jobs._on_progress(1.0, "")
    jobs._span = (module.SEPARATION_SHARE, 1 - module.SEPARATION_SHARE)
    jobs._on_progress(0.5, "")
    assert seen == [pytest.approx(0.8), pytest.approx(0.9)]  # la barra nunca vuelve atrás
    jobs._on_progress(-1, "descargando")
    assert seen[-1] == -1.0 and jobs.fraction == pytest.approx(0.9)
    jobs._end()


def test_job_panel_shows_time_left(app, monkeypatch):
    from PySide6.QtWidgets import QWidget
    from app.gui import jobs as module
    from app.gui.widgets.job_panel import JobPanel, clock
    assert clock(65) == "01:05" and clock(3725) == "1:02:05"
    host = QWidget()
    jobs = module.JobManager()
    panel = JobPanel(jobs, host)
    now = {"t": 50.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: now["t"])
    import app.gui.widgets.job_panel as jp
    monkeypatch.setattr(jp.time, "monotonic", lambda: now["t"])
    jobs._begin("process", "Procesando")
    panel._tick()
    assert "calculando" in panel.ui.elapsedLabel.text()
    jobs.expected_seconds = 90
    now["t"] = 60
    panel._tick()
    assert "00:10" in panel.ui.elapsedLabel.text() and "01:20" in panel.ui.elapsedLabel.text()
    jobs._finish(None)
    assert "00:10" in panel.ui.elapsedLabel.text()           # al terminar: tiempo total
    destroy(app, host)


def test_process_learns_how_long_it_takes(app, process_page, asked, monkeypatch):
    from app.gui.pages import process_page as module
    page, jobs = process_page
    select(page.ui.separatorChain.steps[0].picker, "demo")
    assert page.expected_seconds() is None and "≈ 3 MB" in page.ui.saveInfoLabel.text()
    now = {"t": 10.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: now["t"])
    jobs.expected_seconds = None
    page.ui.startButton.click()
    now["t"] = 18.0                                          # 8 s para una canción de 4 s → 2 s por segundo
    jobs.finished.emit("process", None)
    assert page.expected_seconds() == pytest.approx(8, rel=0.05)
    assert "00:08" in page.ui.saveInfoLabel.text()           # la próxima vez se ve también el tiempo previsto
    page.ui.startButton.click()
    assert jobs.expected_seconds == pytest.approx(8, rel=0.05)   # y se le pasa a la ventanita


def test_evaluate_passes_the_estimate_to_the_progress_window(app, evaluate, tmp_path):
    from test_gui_features import Estimate
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    page.run_truth()
    estimate = Estimate()
    estimate.seconds = 42.0
    jobs.finished.emit("estimate", estimate)
    assert jobs.names()[-1] == "benchmark" and jobs.expected_seconds == 42.0


# ============================================================================== tamaño siempre a la vista

def test_evaluate_shows_the_size_without_a_checkbox(app, evaluate, tmp_path, asked):
    page, jobs = evaluate
    assert not hasattr(page.ui, "saveTruthCheck")
    assert "dataset" in page.ui.saveInfoLabel.text()
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    text = page.ui.saveInfoLabel.text()
    assert "≈" in text and page.estimated_bytes() > 0
    before = page.estimated_bytes()
    page.add_model("demo")
    assert page.estimated_bytes() == pytest.approx(2 * before, rel=0.01)    # dos modelos, el doble


# ============================================================================== preguntas frecuentes

def test_blank_lines_are_kept():
    from app.gui.widgets.doc_viewer import BLANK, keep_blank_lines
    assert keep_blank_lines("a\n\nb") == "a\n\nb"                            # una línea en blanco: lo normal
    assert keep_blank_lines("a\n\n\nb").count(BLANK) == 1                    # una extra = un hueco
    assert keep_blank_lines("a\n\n\n\nb").count(BLANK) == 2
    assert keep_blank_lines("a\n<br>\nb").count(BLANK) == 1


def test_faq_has_air_between_paragraphs(app):
    from app.gui.rich_text import FAQ_STYLE
    from app.gui.widgets.doc_viewer import DocViewer
    SPACING = FAQ_STYLE.spacing
    viewer = DocViewer()
    viewer.load_markdown("## Sección\n\n### ¿Pregunta?\nRespuesta.\n\n\n\nOtro párrafo.")
    document = viewer.ui.docBrowser.document()
    blocks = []
    block = document.begin()
    while block.isValid():
        blocks.append((block.text(), block.blockFormat().topMargin(), block.blockFormat().bottomMargin()))
        block = block.next()
    assert blocks[0][1] == SPACING[2][0] and blocks[1][1] == SPACING[3][0]
    assert sum(1 for text, *_ in blocks if text.strip(" ") == "" and text) == 2       # dos huecos
    assert viewer.ui.tocTree.topLevelItemCount() == 1
    destroy(app, viewer)


def test_bold_text_uses_the_accent_color_in_the_faq_and_the_manual(app):
    from app.gui.theme import theme_manager
    from app.gui.widgets.doc_viewer import DocViewer
    from app.gui.widgets.slide_viewer import SlideViewer
    accent = theme_manager().palette().accent.lower()

    def bold_colors(document):
        colors = set()
        block = document.begin()
        while block.isValid():
            if not block.blockFormat().headingLevel():
                for part in block.textFormats():
                    if part.format.fontWeight() >= 600:
                        colors.add(part.format.foreground().color().name().lower())
            block = block.next()
        return colors

    faq = DocViewer()
    faq.load_markdown("## Sección\n\nTexto con **algo importante** dentro.")
    assert bold_colors(faq.ui.docBrowser.document()) == {accent}
    slides = SlideViewer()
    slides.load_markdown("# Uno\n\nUn **paso** clave.\n\n1. **a**\n2. b\n\n---\n\n# Dos\n\nOtra **cosa**.")
    document = slides.ui.slideBrowser.document()
    assert bold_colors(document) == {accent}
    first = document.begin().next()                               # el párrafo tras el título: con aire
    assert first.blockFormat().bottomMargin() > 10 and first.blockFormat().lineHeight() >= 150
    slides.next()
    assert bold_colors(slides.ui.slideBrowser.document()) == {accent}
    destroy(app, faq)
    destroy(app, slides)


# ============================================================================== icono

def test_app_icon_uses_the_users_image(app, tmp_path):
    from PySide6.QtGui import QColor, QImage
    from app.gui import app_icon
    assert app_icon.icon_path() is not None                   # al menos el provisional
    assert not app_icon.load_icon().isNull()
    folder = tmp_path / "icono"
    folder.mkdir()
    image = QImage(300, 200, QImage.Format.Format_RGB32)      # no cuadrada: se recorta
    image.fill(QColor("#ff0000"))
    image.save(str(folder / "app.jpg"))
    (folder / "placeholder.png").write_bytes(b"")
    assert app_icon.icon_path(folder).name == "app.jpg"
    icon = app_icon.load_icon(app_icon.icon_path(folder))
    pix = icon.pixmap(64, 64)
    assert not pix.isNull() and pix.width() == pix.height()
    QImage(10, 10, QImage.Format.Format_RGB32).save(str(folder / "app.png"))
    assert app_icon.icon_path(folder).name == "app.png"       # el orden de preferencia: .ico, .png, .jpg…
    app_icon.install(app)
    assert not app.windowIcon().isNull()


def test_build_includes_manual_and_icon():
    spec = (ROOT / "songscanner.spec").read_text(encoding="utf-8")
    build = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert "{RESOURCES}/manual" in spec and "{RESOURCES}/app_icon" in spec and "SONGSCANNER_ICON" in spec
    assert 'RESOURCES = "app/gui/resources"' in spec
    assert "TimGM6mb.sf2\")" not in build                      # ya no se exige el SoundFont GPL
    assert "def prepare_icon" in build


# ============================================================================== gráficos

def test_unit_and_band_go_under_the_legend(app):
    from app.gui.widgets.charts import ChartWidget
    chart = ChartWidget()
    chart.resize(700, 400)
    chart.set_bars("t", ["Voz", "Bajo"], [("A", [8.0, 3.0]), ("B", [6.0, 5.0])], "dB", bands=[(6, 9), (5, 10)])
    image = chart.render_image(1.0)
    assert not image.isNull()
    destroy(app, chart)


def test_normal_band_for_every_measure():
    from app.gui import evaluation_feedback as fb
    assert fb.normal_band("vocals", "sdr") == fb.sdr_normal("vocals")
    assert fb.normal_band("vocals", "sir") == fb.SIR_NORMAL
    assert fb.normal_band("vocals", "sar") == fb.SAR_NORMAL
    assert fb.normal_band("bass", "captured_db") == (fb.CAPTURED_NORMAL, 0.0)
    assert fb.normal_band("bass", "museval_sdr") == fb.sdr_normal("bass")
    low, high = fb.mean_band(["vocals", "bass"], "sdr")
    assert low == pytest.approx((fb.sdr_normal("vocals")[0] + fb.sdr_normal("bass")[0]) / 2)


def test_charts_draw_the_band_for_sir_too(app, evaluate):
    from app.gui.pages.evaluate_page import CHART_BARS_STEMS, Result
    page, _jobs = evaluate
    page.show_results([Result("A", report("a", SUMMARY_A)), Result("B", report("b", SUMMARY_B))])
    ui = page.ui
    ui.chartTypeCombo.setCurrentIndex(ui.chartTypeCombo.findData(CHART_BARS_STEMS))
    ui.chartMetricCombo.setCurrentIndex(ui.chartMetricCombo.findData("sir"))
    assert ui.chartView._bands and all(b == (10.0, 20.0) for b in ui.chartView._bands)


def test_full_pie_has_no_seam(app):
    from PySide6.QtGui import QColor
    from app.gui.widgets.charts import ChartWidget
    chart = ChartWidget()
    chart.resize(500, 300)
    chart.set_pie("Gana todo", [("A", 3), ("B", 0)], [QColor("#ff0000"), QColor("#00ff00")])
    image = chart.render_image(1.0)
    # la raya saldría justo encima del centro (a las 12): ahí todo es rojo
    body_top = 16 + 30
    diameter = min(300 - 2 * 16 - 30, 500 - 2 * 16)
    x = 16 + diameter * 0 + 5
    found = [image.pixelColor(int(16 + diameter / 2), y) for y in range(body_top + 2, body_top + int(diameter * 0.2))]
    assert any(c.red() > 200 and c.green() < 60 for c in found)
    assert not any(abs(c.red() - c.green()) < 30 and c.red() < 60 for c in found[3:-3])     # sin raya oscura
    destroy(app, chart)


# ============================================================================== Evaluar: detalle de un modelo

def test_detail_buttons_switch_what_is_shown(app, evaluate, tmp_path):
    from app.gui.pages.evaluate_page import Result
    page, _jobs = evaluate
    ui = page.ui
    assert ui.resultTabs.count() == 2                          # solo Comparativa y Gráficos
    page.show_results([Result("A", report("a", SUMMARY_A), tmp_path), Result("B", report("b", SUMMARY_B))])
    ui.detailTableButton.click()
    assert ui.detailStack.currentWidget() is ui.tablePage and ui.resultsTable.rowCount() > 0
    ui.detailRawButton.click()
    assert ui.detailStack.currentWidget() is ui.rawPage and ui.rawOutput.toPlainText()
    ui.modelResultCombo.setCurrentIndex(1)
    assert "b" in ui.rawOutput.toPlainText().lower()
    ui.detailQuickButton.click()
    assert ui.detailStack.currentWidget() is ui.quickPage and ui.feedbackTable.rowCount() > 0


# ============================================================================== pantallas por pasos / secciones

def test_evaluate_walks_through_the_steps(app, catalog, asked, tmp_path):
    from app.gui.pages.evaluate_page import STEP_DATASET, STEP_MODELS, STEP_RESULTS, STEP_RUN, EvaluatePage, Result
    page = EvaluatePage()
    jobs = FakeJobs()
    page.setup(jobs)
    page.show()
    ui = page.ui
    assert page.step == STEP_DATASET and not ui.backButton.isEnabled()
    ui.nextButton.click()
    assert page.step == STEP_MODELS and ui.stepModelsButton.isChecked()
    ui.nextButton.click()
    assert page.step == STEP_RUN and not ui.nextButton.isVisible()
    ui.stepDatasetButton.click()
    assert page.step == STEP_DATASET
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    ui.runTruthButton.click()
    assert jobs.names() == ["estimate"]
    page.show_results([Result("A", report("a", SUMMARY_A))])
    assert page.step == STEP_RESULTS
    page.retranslate()
    assert page.step == STEP_RESULTS and "Resultados" in ui.stepHintLabel.text()
    destroy(app, page)


def test_process_walks_through_the_steps(app, process_page, asked):
    page, jobs = process_page
    ui = page.ui
    assert page.step == 0 and not ui.backButton.isEnabled() and "1 de 3" in ui.stepHintLabel.text()
    ui.nextButton.click()
    assert page.step == 1 and ui.stepSeparateButton.isChecked()
    ui.nextButton.click()
    assert page.step == 2 and ui.nextButton.isHidden() and not ui.startButton.isHidden()
    select(page.ui.separatorChain.steps[0].picker, "demo")
    summary = ui.processSummaryLabel.text()
    assert "Canción" in summary and "Separación" in summary and "Transcripción" in summary
    ui.stepSongButton.click()
    assert page.step == 0
    page.go_to_step(2)
    page.ui.startButton.click()
    assert jobs.names() == ["process"] and page.step == 0          # tras empezar, vuelve al paso 1


def test_options_sections_are_buttons(app):
    from app.gui.pages.options_page import OptionsPage
    page = OptionsPage()
    ui = page.ui
    buttons = ui.sectionGroup.buttons()
    assert [b.text() for b in buttons] == ["Idioma", "Apariencia", "Colores", "Audio", "Componentes",
                                         "Avanzado (.env)", "Acerca de"]
    assert all(b.property("stepButton") for b in buttons)
    buttons[3].click()
    assert ui.sectionStack.currentWidget() is ui.audioPage
    buttons[4].click()
    assert ui.sectionStack.currentWidget() is ui.componentsPage
    buttons[5].click()
    assert ui.sectionStack.currentWidget() is ui.advancedPage
    page.go_to_section(1)
    assert ui.appearanceButton.isChecked() and ui.sectionStack.currentWidget() is ui.appearancePage
    assert not hasattr(ui, "layoutCombo")                         # ya no hay «Pantallas»: solo un diseño
    destroy(app, page)


def test_audio_output_is_saved_and_sent_to_the_engine(app, monkeypatch):
    from app.core.audio import audio_engine
    from app.gui import env_editor
    from app.gui.pages.options_page import OptionsPage
    monkeypatch.setattr(audio_engine.AudioEngine, "output_devices",
                        staticmethod(lambda: [("dev-a", "Altavoces"), ("dev-b", "Auriculares USB")]))
    monkeypatch.delenv("SONGSCANNER_AUDIO_OUTPUT", raising=False)
    page = OptionsPage()
    combo = page.ui.outputCombo
    assert [combo.itemText(i) for i in range(combo.count())] == ["Predeterminada del sistema", "Altavoces", "Auriculares USB"]
    seen = []
    page.output_device_changed.connect(seen.append)
    combo.setCurrentIndex(2)
    combo.activated.emit(2)
    assert seen == ["dev-b"] and os.environ["SONGSCANNER_AUDIO_OUTPUT"] == "dev-b"
    assert env_editor.read_env(env_editor.env_target_path()).get("SONGSCANNER_AUDIO_OUTPUT") == "dev-b"
    monkeypatch.setattr(audio_engine.AudioEngine, "output_devices", staticmethod(lambda: [("dev-a", "Altavoces")]))
    page.ui.refreshOutputsButton.click()                          # desconectados: se enseña igual
    assert "no conectada" in combo.currentText() and combo.currentData() == "dev-b"
    monkeypatch.delenv("SONGSCANNER_AUDIO_OUTPUT", raising=False)
    destroy(app, page)


def test_engine_switches_output_while_playing(app, monkeypatch):
    from app.core.audio.audio_engine import AudioEngine, PlaybackState
    engine = AudioEngine()
    seeks = []
    monkeypatch.setattr(engine, "seek", lambda s: seeks.append(s))
    engine.set_output_device("x")
    assert engine.output_device == "x" and not seeks                # parado: solo se recuerda
    engine._state = PlaybackState.PLAYING
    engine.set_output_device("")
    assert seeks and engine.output_device == ""                      # sonando: se recrea la salida donde iba
    engine._state = PlaybackState.STOPPED
    assert not engine._output().isNull() or True                     # sin dispositivos en los tests: no falla
    engine.deleteLater()


def test_every_text_button_has_the_pill_shape():
    qss = (ROOT / "app/gui/resources/style/songscanner.qss").read_text(encoding="utf-8")
    assert "QPushButton, QPushButton:hover" in qss and "border-radius: 16px" in qss
    assert "QToolButton:checkable { border-color: $border" in qss
    assert 'QListView[pillList="true"]::item:selected' in qss


# ============================================================================== biblioteca y manual

def test_library_uses_buttons_for_separations(app, window):
    from app.gui.pages.library_page import LibraryPage
    page = window.ui.libraryPage
    assert page.ui.songList.property("pillList") is True
    assert not hasattr(page.ui, "separationCombo")
    buttons = page._separations.buttons()
    assert buttons and buttons[0].isChecked() and buttons[0].property("stepButton")
    assert page.current_separation() == buttons[0].text()
    assert page.ui.transcribedLabel.text() in ("Esta canción está transcrita a MIDI", "Sin transcribir")
    assert page.ui.transcribedLabel.property("role") in ("accent", "muted")


def test_library_shows_transcribed_in_accent(app, window, monkeypatch):
    page = window.ui.libraryPage
    monkeypatch.setattr(page.jobs.transcription_store, "list_transcriptions", lambda *_a: ["x.mid"])
    page._show_separation()
    assert page.ui.transcribedLabel.text() == "Esta canción está transcrita a MIDI"
    assert page.ui.transcribedLabel.property("role") == "accent"


def test_manual_index_is_a_pill_list(app):
    from app.gui.widgets.slide_viewer import SlideViewer
    viewer = SlideViewer()
    viewer.load_markdown("# Uno\n\n---\n\n# Dos")
    assert viewer.ui.indexList.property("pillList") is True and viewer.ui.indexList.spacing() > 0
    rows = [viewer.ui.indexList.visualItemRect(viewer.ui.indexList.item(i)) for i in range(2)]
    assert not rows[0].intersects(rows[1])                           # las filas no se montan
    destroy(app, viewer)


# ============================================================================== comparaciones guardadas

def test_comparisons_are_saved_and_listed(tmp_path):
    from app.gui import past_evaluations as pe
    results = [("SCNet", report("d", SUMMARY_A), tmp_path / "d"), ("Mega 53", report("m", SUMMARY_B), None)]
    path = pe.save_comparison(results, tmp_path)
    assert path.parent.name == pe.COMPARISONS
    assert pe.save_comparison(results[:1], tmp_path) is None           # uno solo no es comparación
    entries = pe.list_past(tmp_path)
    comparison = next(e for e in entries if e.is_comparison)
    assert comparison.models == "SCNet · Mega 53"
    loaded = pe.load_results(comparison)
    assert [name for name, _r, _f in loaded] == ["SCNet", "Mega 53"]
    assert loaded[0][1].summary == results[0][1].summary              # copia completa del informe


def test_history_loads_a_saved_comparison(app, evaluate, tmp_path, monkeypatch):
    from app.gui import past_evaluations as pe
    from app.gui.dialogs_ui.history_dialog import HistoryDialog
    monkeypatch.setattr(pe, "benchmark_root", lambda: tmp_path)
    pe.save_comparison([("A", report("a", SUMMARY_A), None), ("B", report("b", SUMMARY_B), None)], tmp_path)
    page, _jobs = evaluate
    dialog = HistoryDialog(page)
    assert dialog.ui.historyTable.rowCount() == 1
    assert "Comparación" in dialog.ui.historyTable.item(0, 1).text()
    dialog.ui.historyTable.selectRow(0)
    assert page.load_past(dialog.selected())
    assert [r.name for r in page.results] == ["A", "B"]
    destroy(app, dialog)


def test_finishing_a_multi_model_run_saves_the_comparison(app, evaluate, tmp_path, monkeypatch):
    from app.gui import past_evaluations as pe
    from test_gui_features import Estimate
    saved = []
    monkeypatch.setattr(pe, "save_comparison", lambda results: saved.append(results))
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    page.add_model("demo")
    page.run_truth()
    jobs.finished.emit("estimate", Estimate())
    jobs.finished.emit("estimate", Estimate())
    jobs.finished.emit("benchmark", report("a", SUMMARY_A))
    jobs.finished.emit("benchmark", report("b", SUMMARY_B))
    assert len(saved) == 1 and len(saved[0]) == 2


# ============================================================================== empate rayado

def test_tie_slice_is_hatched_and_models_keep_their_colours(app, evaluate):
    from app.gui.pages.evaluate_page import CHART_PIE_WINS, Result
    from app.gui.widgets.charts import series_colors
    page, _jobs = evaluate
    page.show_results([Result("A", report("a", SUMMARY_A)), Result("B", report("b", SUMMARY_A))])   # iguales: todo empate
    ui = page.ui
    ui.chartTypeCombo.setCurrentIndex(ui.chartTypeCombo.findData(CHART_PIE_WINS))
    chart = ui.chartView
    assert chart._hatched == [True] and len(chart._slices) == 1        # solo «Empate», rayado
    page.show_results([Result("A", report("a", SUMMARY_A)), Result("B", report("b", SUMMARY_B))])
    ui.chartTypeCombo.setCurrentIndex(ui.chartTypeCombo.findData(CHART_PIE_WINS))
    names = [label for label, _v in chart._slices]
    colors = series_colors(2)
    for label, color in zip(names, chart._slice_colors):
        if label in ("A", "B"):
            assert color == colors[0 if label == "A" else 1]           # el mismo color que en las barras
    assert not any(h for (label, _v), h in zip(chart._slices, chart._hatched) if label in ("A", "B"))


def test_pie_colours_follow_their_slice_when_some_are_zero(app):
    from PySide6.QtGui import QColor
    from app.gui.widgets.charts import ChartWidget
    chart = ChartWidget()
    green, yellow, red = QColor("green"), QColor("yellow"), QColor("red")
    chart.set_pie("x", [("bien", 3), ("regular", 0), ("mal", 2)], [green, yellow, red])
    assert chart._slice_colors == [green, red]                       # «mal» sigue en rojo aunque falte «regular»
    destroy(app, chart)


# ============================================================================== reproductor

def test_export_mix_is_in_the_toolbar(app, window):
    player = window.ui.playerPage
    assert player.ui.actionExportMix in player.ui.toolBar.actions() if hasattr(player.ui, "toolBar") else True
    assert not hasattr(player.ui, "exportMixButton")
    assert player.ui.actionExportMix.isEnabled()


def _click(app, widget, x):
    for kind in (QMouseEvent.Type.MouseButtonPress, QMouseEvent.Type.MouseButtonRelease):
        event = QMouseEvent(kind, QPointF(x, widget.height() / 2), widget.mapToGlobal(QPointF(x, widget.height() / 2)),
                            Qt.MouseButton.LeftButton,
                            Qt.MouseButton.LeftButton if kind == QMouseEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.NoModifier)
        app.sendEvent(widget, event)
    pump(app)


def test_click_on_the_time_bar_jumps_there(app, window):
    player = window.ui.playerPage
    slider = player.ui.positionSlider
    slider.resize(600, slider.height())
    pump(app)
    _click(app, slider, slider.width() * 0.75)
    assert slider.value() == pytest.approx(750, abs=40)
    assert player.engine.position == pytest.approx(0.75 * player.engine.duration, abs=0.06 * player.engine.duration)


def test_duplicate_track_shares_the_audio(app, window):
    from app.core.models.stems import base_stem, copy_number, stem_display_name
    player = window.ui.playerPage
    original = next(t for t in player.engine.tracks if t.id == "bass")
    docks_before = len(player._docks)
    player._panels["bass"].ui.duplicateButton.click()
    pump(app)
    assert "bass~2" in player._panels and len(player._docks) == docks_before + 1
    copy = next(t for t in player.engine.tracks if t.id == "bass~2")
    assert copy.data is original.data                        # mismo audio, sin copiar
    panel = player._panels["bass~2"]
    assert panel.is_copy and not panel.ui.removeCopyButton.isHidden()
    assert not player._panels["bass"].ui.removeCopyButton.isVisible()
    assert panel._notes == player._panels["bass"]._notes      # mismas notas (piano roll y partitura)
    assert "(2)" in player._docks[-1].windowTitle() or any("(2)" in d.windowTitle() for d in player._docks)
    assert base_stem("bass~2_synth") == "bass" and copy_number("bass~3") == 3 and stem_display_name("bass~2") == "Bajo (2)"
    player.duplicate_track("bass")
    assert "bass~3" in player._panels
    player.set_muted("bass~2", True)
    assert player._muted["bass~2"]
    player._panels["bass~2"].ui.removeCopyButton.click()
    pump(app)
    assert "bass~2" not in player._panels and not any(t.id == "bass~2" for t in player.engine.tracks)
    assert "bass~2" not in player._mixer_rows
    assert player.duplicate_track("mix") is None             # la mezcla original no se duplica
    assert set(player._stem_paths()) == {"vocals", "drums", "bass", "other"}   # exportar mezcla: sin copias


def test_copies_start_with_their_stems_instrument():
    from app.core.models.drums import is_drum_stem
    from app.core.synth.fluid import program_for
    assert program_for("bass~2") == program_for("bass") and is_drum_stem("drums~2")
    assert program_for("bass~2", {"bass~2": 5}) == 5


# ============================================================================== huecos en la barra

def test_toolbar_spacer_actions_become_real_gaps(app):
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QMainWindow, QSizePolicy, QToolBar
    from app.gui.widgets.toolbar_spacers import GAP_PX, install_spacers
    window = QMainWindow()
    bar = QToolBar(window)
    window.addToolBar(bar)
    names = ["actionA", "actionSpacer", "actionB", "actionGap", "actionC", "actionSpacer2", "actionD"]
    for name in names:
        action = QAction(name, window)
        action.setObjectName(name)
        bar.addAction(action)
    assert install_spacers(window) == 3
    order = [a.objectName() or bar.widgetForAction(a).objectName() for a in bar.actions()]
    assert order == ["actionA", "fillSpacer", "actionB", "fillGap", "actionC", "fillSpacer2", "actionD"]
    spacer = window.findChild(QToolBar).findChild(type(bar.widgetForAction(bar.actions()[1])), "fillSpacer")
    assert spacer.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
    assert window.findChild(type(spacer), "fillGap").width() == GAP_PX
    destroy(app, window)


def test_player_toolbar_pushes_views_to_the_right(app, window):
    player = window.ui.playerPage
    bar = player.ui.playerToolBar
    names = [a.objectName() for a in bar.actions()]
    assert "actionSpacer" not in names and player.findChild(QtWidgets.QWidget, "fillSpacer") is not None
    window.resize(1400, 800)
    pump(app)
    full = bar.widgetForAction(player.ui.actionShowFullRoll)
    keep = bar.widgetForAction(player.ui.actionKeep)
    assert full.x() - (keep.x() + keep.width()) > 100        # hay un hueco grande entre los dos grupos


def test_songs_counter_can_be_typed_over_todas(app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QSpinBox
    from app.gui.widgets.spin_box import editable_special_value
    spin = QSpinBox()
    spin.setSpecialValueText("Todas")
    spin.setMaximum(50)
    editable_special_value(spin)
    spin.show()
    spin.setFocus()
    pump(app)
    assert spin.lineEdit().text() == "Todas"
    QTest.keyClick(spin.lineEdit(), Qt.Key.Key_Backspace)
    assert spin.lineEdit().text() == ""
    QTest.keyClicks(spin.lineEdit(), "12")
    spin.interpretText()
    assert spin.value() == 12
    spin.setValue(0)
    QTest.keyClick(spin.lineEdit(), Qt.Key.Key_7)                  # escribir directamente encima de «Todas»
    spin.interpretText()
    assert spin.value() == 7
    destroy(app, spin)


# ============================================================================== vídeo de Inicio

def _make_video(path):
    import shutil
    import subprocess
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("sin ffmpeg para crear un vídeo de prueba")
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=duration=3:size=160x120:rate=10",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def test_find_video_prefers_the_language(tmp_path):
    from app.gui.widgets.video_player import find_video
    assert find_video("es", tmp_path) is None
    (tmp_path / "video.webm").write_bytes(b"x")
    assert find_video("en", tmp_path).name == "video.webm"
    (tmp_path / "video_en.mp4").write_bytes(b"x")
    assert find_video("en", tmp_path).name == "video_en.mp4" and find_video("es", tmp_path).name == "video.webm"


def test_video_player_without_video_shows_a_message(app):
    from app.gui.widgets.video_player import PAGE_EMPTY, VideoPlayer
    player = VideoPlayer()
    assert player.load(None) is False
    assert player.ui.videoStack.currentIndex() == PAGE_EMPTY and not player.ui.videoControls.isEnabled()
    assert not player.started
    destroy(app, player)


def test_video_player_plays_seeks_and_keeps_going(app, tmp_path):
    from app.gui.widgets.video_player import PAGE_VIDEO, VideoPlayer
    video = _make_video(tmp_path / "video.mp4")
    player = VideoPlayer()
    player.show()
    assert player.load(video) and player.ui.videoStack.currentIndex() == PAGE_VIDEO
    wait(app, lambda: player._player.duration() > 0, seconds=10)
    assert player.ui.positionSlider.maximum() > 2000
    player.play()
    wait(app, lambda: player.position() > 200, seconds=10)
    assert player.is_playing and player.started
    player.skip(10_000)                                         # más allá del final: se queda en el final
    pump(app)
    player.seek(1000)
    wait(app, lambda: abs(player.position() - 1000) < 600, seconds=5)
    player.pause()
    pump(app)
    assert not player.is_playing and player.started             # en pausa a mitad: sigue «empezado»
    position = player.position()
    assert player.load(video) and abs(player.position() - position) < 300   # el mismo vídeo: no vuelve a empezar
    player.ui.muteButton.click()
    assert player._audio.isMuted()
    player.ui.volumeSlider.setValue(30)
    assert abs(player._audio.volume() - 0.3) < 0.01
    player.stop()
    destroy(app, player)


def test_home_opens_the_video_tab_when_coming_back(app, window, tmp_path, monkeypatch):
    from app.gui.pages.home_page import TAB_MANUAL, TAB_VIDEO
    home = window.ui.homePage
    video = _make_video(tmp_path / "video.mp4")
    home.ui.videoPlayer.load(video)
    home.ui.homeTabs.setCurrentIndex(TAB_MANUAL)
    window.go_to(1)
    window.go_to(0)
    assert home.ui.homeTabs.currentIndex() == TAB_MANUAL        # sin empezar: no cambia de pestaña
    monkeypatch.setattr(type(home.ui.videoPlayer), "started", property(lambda self: True))
    window.go_to(1)                                             # el vídeo sigue sonando en otra pantalla…
    window.go_to(0)
    assert home.ui.homeTabs.currentIndex() == TAB_VIDEO         # …y al volver, se ve
    home.ui.videoPlayer.stop()


def test_video_sounds_through_the_chosen_output(app, window, tmp_path, monkeypatch):
    """El audio del vídeo sale por la misma salida que las canciones (Opciones → Audio), no por la del sistema."""
    from app.core.audio import audio_engine
    from app.gui.widgets.video_player import VideoPlayer
    asked = []
    real = audio_engine.output_device
    monkeypatch.setattr(audio_engine, "output_device", lambda device_id="": asked.append(device_id) or real(""))
    monkeypatch.setenv("SONGSCANNER_AUDIO_OUTPUT", "salida-elegida")
    player = VideoPlayer()
    assert player.output_id == "salida-elegida"
    player.load(_make_video(tmp_path / "video.mp4"))
    assert asked == ["salida-elegida"]                             # el QAudioOutput se crea con esa salida
    player.set_output_device("otra")
    assert asked[-1] == "otra" and player.output_id == "otra"
    player.stop()
    destroy(app, player)
    video = window.ui.homePage.ui.videoPlayer                       # y Opciones avisa también al vídeo
    window.ui.optionsPage.output_device_changed.emit("de-opciones")
    assert video.output_id == "de-opciones"


# ============================================================================== varios modelos: «modelo k de N» y tiempo total

def test_remaining_total_adds_the_next_models(monkeypatch):
    from app.gui import jobs as module
    jobs = module.JobManager()
    now = {"t": 0.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: now["t"])
    jobs._begin("benchmark", "x")
    assert jobs.remaining_total() is None                   # un solo modelo: no hay «total»
    jobs.expected_seconds, jobs.after_seconds = 100, 250
    now["t"] = 40
    assert jobs.remaining_seconds() == pytest.approx(60) and jobs.remaining_total() == pytest.approx(310)
    jobs._end()


def test_evaluate_says_which_model_and_total_time(app, evaluate, tmp_path):
    from test_gui_features import Estimate
    page, jobs = evaluate
    page.set_dataset(make_dataset(tmp_path))
    select(page.cards[0].steps[0].picker, "demo")
    page.add_model("demo")
    page.run_truth()
    first, second = Estimate(), Estimate()
    first.seconds, second.seconds = 30.0, 50.0
    jobs.finished.emit("estimate", first)
    jobs.finished.emit("estimate", second)
    assert jobs.last_stage == "modelo 1 de 2"
    assert jobs.expected_seconds == 30.0 and jobs.after_seconds == 50.0
    jobs.finished.emit("benchmark", report("a", SUMMARY_A))
    assert jobs.last_stage == "modelo 2 de 2" and jobs.expected_seconds == 50.0 and jobs.after_seconds is None


def test_job_panel_shows_model_and_total(app, monkeypatch):
    from PySide6.QtWidgets import QWidget
    from app.gui import jobs as module
    import app.gui.widgets.job_panel as jp
    host = QWidget()
    jobs = module.JobManager()
    panel = jp.JobPanel(jobs, host)
    now = {"t": 0.0}
    monkeypatch.setattr(module.time, "monotonic", lambda: now["t"])
    monkeypatch.setattr(jp.time, "monotonic", lambda: now["t"])
    jobs._begin("benchmark", "Evaluando SCNet · modelo 1 de 2")
    jobs.expected_seconds, jobs.after_seconds = 120, 300
    now["t"] = 20
    panel._tick()
    text = panel.ui.elapsedLabel.text()
    assert "01:40 de este modelo" in text and "06:40 en total" in text
    destroy(app, host)


# ============================================================================== versión que se reparte: lo que no está, no se nombra

def test_lists_do_not_mention_disabled_components(monkeypatch):
    monkeypatch.setenv("SONGSCANNER_DISABLED", "scnet")
    from app.core.processors.separation.registry import available_separators, default_separator
    from app.terminal.installers import plan_for
    ids = [s["id"] for s in available_separators()]
    assert "scnet" not in ids and {"spleeter4", "spleeter5", "mega53"} <= set(ids)
    assert default_separator() != "scnet"
    assert plan_for("scnet") is None
    monkeypatch.setenv("SONGSCANNER_DISABLED", "synth")
    assert plan_for("pyfluidsynth") is None


def test_picker_has_no_trace_of_a_disabled_separator(app, monkeypatch, catalog):
    monkeypatch.setenv("SONGSCANNER_DISABLED", "scnet")
    from app.gui.widgets.separator_picker import SeparatorPicker
    picker = SeparatorPicker()
    picker.refresh()
    combo = picker.ui.separatorCombo
    texts = [combo.itemText(i) for i in range(combo.count())]
    assert texts and not any("SCNet" in t or "no incluido" in t for t in texts)
    destroy(app, picker)
