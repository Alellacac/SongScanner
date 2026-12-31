from __future__ import annotations

# Evaluar separadores contra ground truth (un dataset con los stems reales), con UNO O VARIOS modelos a la vez.
# Cada modelo es una cadena de separadores (ChainEditor): un separador solo, o varios encadenados, y en cada paso
# las pistas con las que te quedas. Los cálculos los hace el backend (BenchmarkService, vía JobManager).
#
# Flujo al pulsar «Evaluar»:
#   1. ¿Falta instalar o descargar algo en algún modelo (o museval)? Se pregunta y se lanza; al acabar se reanuda.
#   2. Se mide la velocidad de cada modelo (estimate), uno tras otro.
#   3. Ventana emergente con el tiempo total y el espacio que ocuparían los audios: Guardar / No guardar / Cancelar.
#   4. Se evalúa cada modelo (benchmark), uno tras otro. Cada resultado aparece en cuanto termina.
#   5. Con «Guardar», cada modelo evaluado se añade a la Biblioteca → Evaluaciones (una carpeta por evaluación,
#      dentro sus modelos y en cada modelo sus canciones, para escucharlas en el reproductor).
#
# Si ya hay algo en marcha, «Evaluar» se guarda en la COLA (jobs.queue) con lo elegido ahora (dataset, modelos,
# canciones, museval) y empieza sola cuando le toca, con este mismo flujo (las preguntas se hacen entonces).
#
# Resultados (abajo): «Comparativa» (tabla por pista y frases «X es mejor que Y en…»), «Gráficos» (barras y
# pastel, ChartWidget), «Por modelo» (la tabla de siempre de un modelo) e «Informe completo» (el texto del
# backend). A la derecha, la lectura rápida del modelo elegido. Las evaluaciones guardadas se abren (y se
# comparan) desde el botón «Evaluaciones anteriores».

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QFileDialog, QHeaderView, QListWidgetItem, QTableWidget, QTableWidgetItem, QWidget

from app.config import distribution
from app.gui import catalog_ui, dialogs, icons, past_evaluations, storage_estimate, unsaved
from app.gui import evaluation_feedback as fb
from app.gui.catalog_ui import ITEM_ROLE
from app.gui.i18n import Retranslatable, stem_name
from app.gui.theme import align_forms, theme_manager
from app.gui.ui.ui_evaluate_page import Ui_EvaluatePage
from app.gui.jobs import QUEUE_EVALUATE, QueuedTask
from app.gui.widgets.chain_editor import ChainEditor, ChainSpec, ensure_chain_ready
from app.gui.widgets.charts import series_colors
from app.gui.widgets.spin_box import editable_special_value
from app.gui.widgets.steps import Steps

log = logging.getLogger(__name__)

# Color de cada nivel = un color de la paleta (theme_config.py)
LEVEL_ROLES = {fb.GOOD: "success", fb.OK: "warning", fb.BAD: "danger", fb.INFO: "primary"}
MAX_MODELS = 6

# Pasos de la pantalla (stepStack): 1 · Dataset → 2 · Modelos → 3 · Evaluar → Resultados
STEP_DATASET, STEP_MODELS, STEP_RUN, STEP_RESULTS = range(4)

# Gráficos que se pueden pedir (clave, texto)
CHART_BARS_STEMS, CHART_BARS_MEAN, CHART_BARS_SPEED, CHART_PIE_WINS, CHART_PIE_LEVELS = (
    "bars_stems", "bars_mean", "bars_speed", "pie_wins", "pie_levels")


def _dot(color: str) -> QIcon:
    pix = QPixmap(14, 14)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(2, 2, 10, 10)
    p.end()
    return QIcon(pix)


def dataset_stems(tracks: list) -> list[str]:
    """Stems reales del dataset (unión de todas las canciones), «other» al final."""
    names: list[str] = []
    for track in tracks:
        for stem in track.stems:
            if stem not in names:
                names.append(stem)
    return [n for n in names if n != "other"] + (["other"] if "other" in names else [])


@dataclass
class Result:
    """Un modelo evaluado (recién calculado o cargado de una evaluación anterior)."""
    name: str
    report: object                                       # BenchmarkReport
    folder: Optional[Path] = None


@dataclass(eq=False)
class EvaluateRequest:
    """Lo elegido al pulsar «Evaluar» (se guarda así en la cola: cambiar la pantalla después no le afecta)."""
    dataset: Path
    limit: Optional[int]
    museval: bool
    models: list[tuple[str, ChainSpec]]                  # (nombre, cadena)


@dataclass
class Run:
    """Lo que se está evaluando ahora: modelos pendientes, estimaciones y qué borrar al terminar."""
    dataset: Path
    limit: Optional[int]
    museval: bool
    models: list[tuple[str, object]]                     # (nombre, separador)
    estimates: list = field(default_factory=list)
    keep_audio: bool = False
    index: int = 0                                       # modelo que toca
    cleanup: list[tuple[Path, set]] = field(default_factory=list)
    library: object = None                               # StoredEvaluation en la biblioteca (al guardar)


class EvaluatePage(Retranslatable, QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_EvaluatePage()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        align_forms(self)
        self.jobs = None
        self._dataset: Optional[Path] = None
        self._tracks: list = []
        self._cards: list[ChainEditor] = []
        self._run: Optional[Run] = None
        self._results: list[Result] = []
        self._report_folder: Optional[Path] = None
        ui = self.ui
        ui.browseDatasetButton.clicked.connect(self._choose_dataset)
        ui.addModelButton.clicked.connect(lambda: self.add_model())
        ui.runTruthButton.clicked.connect(self.run_truth)
        ui.historyButton.clicked.connect(self.open_history)
        ui.openFolderButton.clicked.connect(self._open_folder)
        ui.saveChartButton.clicked.connect(self.save_chart)
        ui.stemsList.itemChanged.connect(lambda _i: (self._render(), self._show_summary()))
        editable_special_value(ui.limitSpin)                  # «Todas» se puede borrar y escribir encima
        ui.limitSpin.valueChanged.connect(lambda _v: self._show_summary())
        ui.compareMetricCombo.currentIndexChanged.connect(lambda _i: self._render_compare())
        for combo in (ui.chartTypeCombo, ui.chartMetricCombo, ui.chartModelCombo):
            combo.currentIndexChanged.connect(lambda _i: self._render_chart())
        ui.modelResultCombo.currentIndexChanged.connect(lambda _i: self._render_model())
        prefs = dialogs.prefs()
        ui.detailGroup.idToggled.connect(lambda _id, on: on and self._show_detail())
        ui.musevalCheck.setChecked(str(prefs.value("evaluate_museval", "false")).lower() == "true")
        ui.musevalCheck.toggled.connect(lambda on: dialogs.prefs().setValue("evaluate_museval", "true" if on else "false"))
        if not distribution.is_enabled("museval"):          # no incluido en esta versión: ni se menciona
            ui.musevalCheck.setChecked(False)
            for widget in (ui.musevalLabel, ui.musevalCheck):
                widget.hide()
        theme_manager().changed.connect(self._render)
        theme_manager().changed.connect(lambda: icons.apply_label_icons(self))
        self._setup_tables()
        self._fill_chart_types()
        self.add_model()
        main, results = getattr(ui, "mainSplitter", None), getattr(ui, "resultsSplitter", None)
        if main is not None:
            main.setStretchFactor(0, 3)
            main.setStretchFactor(1, 2)
        if results is not None:
            results.setStretchFactor(0, 3)
            results.setStretchFactor(1, 2)
            results.setSizes([620, 400])
        self._setup_steps()
        self._show_legend()
        self._show_dataset()                                  # sin dataset: la lista de pistas, oculta
        self._render()

    def setup(self, jobs) -> None:
        self.jobs = jobs
        jobs.finished.connect(self._on_finished)
        jobs.failed.connect(self._on_failed)
        jobs.cancelled.connect(self._on_cancelled)
        jobs.busy_changed.connect(lambda _busy: self._update_run_button())
        if getattr(jobs, "queue", None) is not None:
            jobs.queue.changed.connect(self._update_run_button)
        self._update_run_button()

    # ================================================================== modelos

    @property
    def cards(self) -> list[ChainEditor]:
        return list(self._cards)

    def add_model(self, separator_id: Optional[str] = None) -> Optional[ChainEditor]:
        if len(self._cards) >= MAX_MODELS:
            return None
        card = ChainEditor(self.ui.modelsBox)
        card.setFrameShape(ChainEditor.Shape.StyledPanel)
        card.setProperty("card", True)
        if separator_id is not None:
            first = card.steps[0].picker
            combo = first.ui.separatorCombo
            for i in range(combo.count()):
                if combo.itemData(i).id == separator_id:
                    combo.setCurrentIndex(i)
                    break
        card.set_preferred(set(self._checked_stems()) or None)
        card.changed.connect(self._show_summary)
        card.remove_requested.connect(lambda c=card: self.remove_model(c))
        self._cards.append(card)
        self.ui.modelsLayout.addWidget(card)
        self._renumber()
        return card

    def remove_model(self, card: ChainEditor) -> None:
        if card not in self._cards or len(self._cards) == 1:
            return
        self._cards.remove(card)
        self.ui.modelsLayout.removeWidget(card)
        card.hide()
        card.deleteLater()
        self._renumber()

    def _renumber(self) -> None:
        for index, card in enumerate(self._cards):
            card.set_header(self.tr("Modelo {0}").format(index + 1), removable=len(self._cards) > 1)
        self.ui.addModelButton.setEnabled(len(self._cards) < MAX_MODELS)
        self._show_summary()

    def _show_summary(self) -> None:
        count = len(self._cards)
        songs = self.ui.limitSpin.value() or len(self._tracks)
        if not self._tracks:
            text = self.tr("{0} modelo(s). Elige un dataset para empezar.").format(count)
        else:
            text = self.tr("{0} modelo(s) × {1} canción(es)").format(count, songs)
        self.ui.runSummaryLabel.setText(text)
        self._show_size()

    # ================================================================== tamaño previsto (siempre a la vista)

    def _audio_seconds(self) -> Optional[float]:
        """Duración total de las canciones que se van a evaluar (lee solo las cabeceras; se guarda en caché)."""
        songs = self.ui.limitSpin.value() or len(self._tracks)
        total = 0.0
        for track in self._tracks[:songs]:
            seconds = storage_estimate.song_seconds(track.mixture)
            if not seconds:
                return None
            total += seconds
        return total or None

    def estimated_bytes(self) -> int:
        seconds = self._audio_seconds()
        return sum(storage_estimate.benchmark_bytes(seconds, len(card.output_stems()) or 4) for card in self._cards)

    def _show_size(self) -> None:
        label = getattr(self.ui, "saveInfoLabel", None)
        if label is None:
            return
        if not self._tracks:
            label.setText(self.tr("Elige un dataset para saber cuánto ocupará"))
            return
        size = self.estimated_bytes()
        label.setText(self.tr("Audios: {0} si los guardas").format(storage_estimate.describe(size)) if size
                      else self.tr("Tamaño desconocido"))

    # ================================================================== dataset y pistas

    def _choose_dataset(self) -> None:
        folder = dialogs.choose_folder(self, self.tr("Carpeta del dataset"), "last_dataset_folder")
        if folder:
            self.set_dataset(folder)

    def set_dataset(self, folder: Path) -> bool:
        from app.core.evaluation.datasets import discover_dataset
        try:
            tracks = discover_dataset(folder)
        except FileNotFoundError as exc:
            dialogs.warn(self, self.tr("Dataset"), str(exc))
            return False
        if not tracks:
            dialogs.warn(self, self.tr("Dataset"), self.tr("No he encontrado canciones con stems reales en esa carpeta."))
            return False
        self._dataset, self._tracks = Path(folder), tracks
        self.ui.limitSpin.setMaximum(len(tracks))             # no se puede pedir más canciones de las que hay
        self._show_dataset()
        return True

    def _show_dataset(self) -> None:
        ui = self.ui
        if not self._tracks:
            ui.stemsList.clear()
            ui.stemsList.setVisible(False)
            ui.stemsLabel.setVisible(False)
            return
        stems = dataset_stems(self._tracks)
        ui.datasetEdit.setText(str(self._dataset))
        ui.datasetInfoLabel.setText(self.tr("{0} canciones ({1}) · pistas reales: {2}").format(
            len(self._tracks), self._tracks[0].kind, ", ".join(stem_name(s) for s in stems)))
        marks = set(self._checked_stems()) or set(stems)
        catalog_ui.fill_instruments(ui.stemsList, stems, marks & set(stems) or set(stems))
        ui.stemsList.setVisible(True)
        ui.stemsLabel.setVisible(True)
        catalog_ui.fit_list_height(ui.stemsList)
        for card in self._cards:                             # Mega 53 y compañía: por defecto, las del dataset
            card.set_preferred(set(stems))
        self._show_summary()
        self._render()

    def _checked_stems(self) -> list[str]:
        return catalog_ui.checked_instruments(self.ui.stemsList) if self.ui.stemsList.count() else []

    # ================================================================== evaluar

    def _queue_busy(self) -> bool:
        queue = getattr(self.jobs, "queue", None)
        if queue is None:
            return self.jobs is not None and self.jobs.is_busy
        return not queue.is_idle or bool(queue.tasks)

    def _update_run_button(self) -> None:
        queued = self._queue_busy()
        button = self.ui.runTruthButton
        button.setEnabled(True)
        button.setText(self.tr("Añadir a la cola") if queued else self.tr("Evaluar"))
        button.setToolTip(self.tr("Hay un trabajo en curso: esta evaluación empezará cuando acabe lo que hay antes "
                                  "en la cola") if queued else "")

    def run_truth(self) -> None:
        """«Evaluar»: comprueba lo elegido y lo manda a la cola (empieza ya si no hay nada en marcha)."""
        if self.jobs is None:
            return
        if self._dataset is None:
            dialogs.warn(self, self.tr("Falta el dataset"), self.tr("Elige primero la carpeta del dataset."))
            return
        if not self._checked_stems():
            dialogs.warn(self, self.tr("Elige pistas"), self.tr("Marca al menos una pista del dataset para evaluar."))
            return
        models = []
        for index, card in enumerate(self._cards):
            try:
                models.append((card.describe() or self.tr("Modelo {0}").format(index + 1), card.spec()))
            except ValueError as exc:
                dialogs.warn(self, self.tr("Modelo {0}").format(index + 1), str(exc))
                return
        limit = min(self.ui.limitSpin.value(), len(self._tracks)) or None     # nunca más canciones de las que hay
        request = EvaluateRequest(self._dataset, limit, self.ui.musevalCheck.isChecked(), models)
        title = self.tr("Evaluar {0} modelo(s) en «{1}»").format(len(models), self._dataset.name)
        task = QueuedTask(QUEUE_EVALUATE, title, lambda r=request: self.start_request(r), payload=request)
        queue = getattr(self.jobs, "queue", None)
        if queue is None:
            task.start()
        else:
            queue.submit(task)

    def start_request(self, request: EvaluateRequest) -> None:
        """Le toca a una evaluación: instalar/descargar lo que falte (preguntando), medir velocidades, preguntar y
        evaluar. Retiene la cola hasta que acaba (o se cancela), para que nada se cuele entre sus pasos."""
        if self.jobs is None:
            return
        queue = getattr(self.jobs, "queue", None)
        if queue is not None:
            queue.hold("evaluate")
        resume = lambda r=request: self.start_request(r)
        for _name, spec in request.models:               # lo que falte se pregunta y se instala/descarga
            if not ensure_chain_ready(self, self.jobs, spec, resume):
                self._release()                          # o se instala (y luego se reanuda) o se ha dicho que no
                return
        if request.museval and not catalog_ui.ensure_museval(self, self.jobs, resume):
            self._release()
            return
        try:
            models = [(name, spec.make()) for name, spec in request.models]
        except (ValueError, RuntimeError) as exc:
            dialogs.warn(self, self.tr("No se pudo evaluar"), str(exc))
            self._release()
            return
        if self._dataset != request.dataset:             # en la cola desde antes: se enseña lo que se evalúa
            self.set_dataset(request.dataset)
        self._run = Run(request.dataset, request.limit, request.museval, models)
        self._next_estimate()

    def _release(self) -> None:
        queue = getattr(self.jobs, "queue", None)
        if queue is not None:
            queue.release("evaluate")

    def _next_estimate(self) -> None:
        run = self._run
        name, separator = run.models[len(run.estimates)]
        if not self.jobs.estimate(run.dataset, separator, run.limit):
            self._run = None
            self._release()
            self._busy()

    def _ask_and_start(self) -> None:
        """Todas las velocidades medidas: ventana emergente con tiempo y disco; luego se evalúa modelo a modelo."""
        run = self._run
        seconds = sum(e.seconds for e in run.estimates)
        songs = run.estimates[0].tracks if run.estimates else 0
        size = sum(storage_estimate.benchmark_bytes(getattr(e, "audio_seconds", 0), len(sep.stems))
                   for e, (_n, sep) in zip(run.estimates, run.models))
        from app.services.benchmark_service import format_duration
        lines = [f"• {name}: ≈ {format_duration(e.seconds)} ({e.rtf:.2f}× la duración)"
                 for e, (name, _s) in zip(run.estimates, run.models)]
        extra = self.tr("\nCon museval tardará bastante más (varios minutos por canción).") if run.museval else ""
        answer = dialogs.ask_save(
            self, self.tr("Evaluar: tiempo y espacio en disco"),
            self.tr("{0} modelo(s) × {1} canción(es): ≈ {2} en total. Guardar los audios separados ocupará {3}. "
                    "¿Quieres guardarlos?").format(len(run.models), songs, format_duration(seconds),
                                                   storage_estimate.describe(size) or self.tr("un tamaño que no se ha podido calcular")),
            self.tr("{0}{1}\n\nGuardar o No guardar: la evaluación empieza. Los informes se guardan siempre.\n"
                    "Cancelar: no se evalúa.").format("\n".join(lines), extra),
            default="save" if str(dialogs.prefs().value("evaluate_save_truth", "false")).lower() == "true" else "discard")
        if answer is None:
            self._run = None
            self._release()
            return
        run.keep_audio = answer == "save"
        dialogs.prefs().setValue("evaluate_save_truth", "true" if run.keep_audio else "false")   # por defecto, la próxima vez
        self._results = []
        self._render()
        self._next_benchmark()

    def _next_benchmark(self) -> None:
        run = self._run
        name, separator = run.models[run.index]
        folder = self._benchmark_folder(run.dataset, separator)
        before = unsaved.snapshot(folder) if folder is not None else set()
        total = len(run.models)
        stage = self.tr("modelo {0} de {1}").format(run.index + 1, total) if total > 1 else ""
        if not self.jobs.benchmark(run.dataset, separator, run.limit, run.museval, stage=stage):
            self._run = None
            self._release()
            self._busy()
            return
        if run.index < len(run.estimates):                   # la ventanita enseña cuánto falta (este y el total)
            self.jobs.expected_seconds = run.estimates[run.index].seconds
            later = [e.seconds for e in run.estimates[run.index + 1:] if getattr(e, "seconds", None)]
            self.jobs.after_seconds = sum(later) if later else None
        if not run.keep_audio and folder is not None:
            run.cleanup.append((folder, before))

    def _on_finished(self, kind: str, result) -> None:
        run = self._run
        if run is None:
            return
        if kind == "estimate":
            run.estimates.append(result)
            if len(run.estimates) < len(run.models):
                self._next_estimate()
            else:
                self._ask_and_start()
        elif kind == "benchmark":
            name, _separator = run.models[run.index]
            self._results.append(Result(name, result, getattr(result, "folder", None)))
            if run.keep_audio:
                self._add_to_library(run, name, result)
            run.index += 1
            self._render()
            if run.index < len(run.models):
                self._next_benchmark()
            else:
                self._finish_run()
                if len(self._results) > 1:                   # varios modelos: la comparación también se guarda
                    past_evaluations.save_comparison([(r.name, r.report, r.folder) for r in self._results])

    def _finish_run(self) -> int:
        """Fin (bien, cancelado o con error): borra los audios que no había que guardar y deja seguir a la cola."""
        run, self._run = self._run, None
        self._release()
        if run is None:
            return 0
        return sum(unsaved.clean_folder(folder, before) for folder, before in run.cleanup)

    def _add_to_library(self, run: Run, name: str, report) -> None:
        """«Guardar»: el modelo recién evaluado, a la Biblioteca → Evaluaciones (la carpeta de la evaluación se crea
        con el primer modelo; si un modelo posterior falla, los anteriores ya están)."""
        from app.core.evaluation.datasets import discover_dataset
        from app.core.storage.evaluation_store import EvaluationStore
        try:
            store = EvaluationStore()
            if run.library is None:
                run.library = store.create(Path(run.dataset).name)
            mixtures = {t.name: t.mixture for t in discover_dataset(run.dataset, run.limit)}
            store.add_model(run.library, name, report, mixtures)
        except Exception as exc:                          # la evaluación vale igual: solo no queda en la biblioteca
            log.exception("No se pudo añadir la evaluación a la biblioteca")
            dialogs.warn(self, self.tr("Biblioteca"),
                         self.tr("La evaluación de {0} ha terminado, pero no se ha podido añadir a la biblioteca:\n{1}")
                         .format(name, exc))
            return
        if hasattr(self.jobs, "library_changed"):
            self.jobs.library_changed.emit()

    def _on_failed(self, kind: str, message: str) -> None:
        if kind in ("estimate", "benchmark") and self._run is not None:
            self._finish_run()
            dialogs.warn(self, self.tr("No se pudo evaluar"), message)

    def _on_cancelled(self, kind: str) -> None:
        if kind in ("estimate", "benchmark"):
            self._finish_run()                               # lo que dio tiempo a escribir tampoco se guarda

    @staticmethod
    def _benchmark_folder(dataset: Path, separator) -> Optional[Path]:
        from app.services.benchmark_service import BenchmarkService
        try:
            return BenchmarkService().folder_for(dataset, separator)
        except Exception:
            return None

    def _busy(self) -> None:
        dialogs.warn(self, self.tr("Hay un trabajo en curso"), self.tr("Espera a que termine el trabajo actual."))

    # ================================================================== evaluaciones anteriores

    def open_history(self) -> None:
        from app.gui.dialogs_ui.history_dialog import HistoryDialog
        dialog = HistoryDialog(self)
        if dialog.exec():
            self.load_past(dialog.selected())

    def load_past(self, entries: list) -> bool:
        """Enseña una o varias evaluaciones guardadas (varias = comparativa). Sin calcular nada."""
        results = []
        mixed = len({e.name for e in entries}) > 1            # datasets distintos: se dice en el nombre
        for entry in entries:
            try:
                loaded = past_evaluations.load_results(entry)  # una evaluación → 1; una comparación → varios
            except ValueError as exc:
                dialogs.warn(self, self.tr("No se pudo cargar"), str(exc))
                continue
            for title, report, folder in loaded:
                results.append(Result(f"{title} · {entry.name}" if mixed else title, report, folder))
        if not results:
            return False
        self.show_results(results)
        return True

    def show_results(self, results: list[Result]) -> None:
        self._results = list(results)
        self.ui.resultTabs.setCurrentIndex(0)
        self._render()
        self.go_to_step(STEP_RESULTS)

    # ================================================================== resultados

    @property
    def results(self) -> list[Result]:
        return list(self._results)

    def _pairs(self) -> list[tuple[str, dict]]:
        return [(r.name, r.report.summary or {}) for r in self._results]

    def _only(self) -> Optional[list[str]]:
        """Pistas a enseñar: las marcadas del dataset (si hay dataset), si no todas."""
        return self._checked_stems() or None

    def _setup_tables(self) -> None:
        ui = self.ui
        for table in (ui.compareTable, ui.resultsTable):
            table.verticalHeader().setVisible(False)
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            table.horizontalHeader().setMinimumSectionSize(80)
        table = ui.feedbackTable
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels([self.tr("Medida"), self.tr("Valor"), self.tr("Normal")])
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        # «Valor» y «Normal» (cortas) siempre enteras; «Medida» ocupa el resto y parte en líneas si no cabe.
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setWordWrap(True)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

    def _fill_chart_types(self) -> None:
        combo = self.ui.chartTypeCombo
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(icons.icon("chart-bar"), self.tr("Barras · medida por pista"), CHART_BARS_STEMS)
        combo.addItem(icons.icon("chart-bar"), self.tr("Barras · media de cada modelo"), CHART_BARS_MEAN)
        combo.addItem(icons.icon("chart-bar"), self.tr("Barras · velocidad de cada modelo"), CHART_BARS_SPEED)
        combo.addItem(icons.icon("chart-pie"), self.tr("Pastel · pistas que gana cada modelo"), CHART_PIE_WINS)
        combo.addItem(icons.icon("chart-pie"), self.tr("Pastel · lectura rápida de un modelo"), CHART_PIE_LEVELS)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.blockSignals(False)

    def _fill_metric_combos(self) -> None:
        metrics = fb.available_metrics([s for _n, s in self._pairs()]) or ["sdr"]
        for combo in (self.ui.compareMetricCombo, self.ui.chartMetricCombo):
            current = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for key in metrics:
                combo.addItem(fb.metric_label(key), key)
            combo.setCurrentIndex(max(0, combo.findData(current)))
            combo.blockSignals(False)

    def _fill_model_combos(self) -> None:
        for combo in (self.ui.modelResultCombo, self.ui.chartModelCombo):
            current = combo.currentIndex()
            combo.blockSignals(True)
            combo.clear()
            for result, color in zip(self._results, series_colors(len(self._results))):
                combo.addItem(_dot(color.name()), result.name)
            combo.setCurrentIndex(min(max(0, current), combo.count() - 1))
            combo.blockSignals(False)

    def _render(self) -> None:
        self._fill_metric_combos()
        self._fill_model_combos()
        self._render_compare()
        self._render_chart()
        self._render_model()

    def _render_compare(self) -> None:
        ui = self.ui
        pairs = self._pairs()
        key = ui.compareMetricCombo.currentData() or "sdr"
        ui.verdictList.clear()
        if not pairs:
            ui.compareTitleLabel.setText(self.tr("Todavía no hay resultados."))
            self._fill_table(ui.compareTable, [], [])
            return
        headers, rows, winners = fb.compare_rows(pairs, key, self._only())
        datasets = sorted({getattr(r.report, "dataset", "") for r in self._results})
        songs = max((s.get("tracks", 0) for _n, s in pairs), default=0)
        ui.compareTitleLabel.setText(self.tr("{0} modelo(s) · «{1}» · {2} canciones · medianas entre canciones").format(
            len(pairs), ", ".join(datasets), songs))
        self._fill_table(ui.compareTable, headers, rows)
        colors = series_colors(len(pairs))
        bold = QFont(ui.compareTable.font())
        bold.setBold(True)
        for r, winner in enumerate(winners):
            if winner is not None and len(pairs) > 1:
                item = ui.compareTable.item(r, winner + 1)
                item.setFont(bold)
                item.setIcon(_dot(colors[winner].name()))
        for text in fb.verdicts(pairs, key, self._only()) or [self.tr("Añade otro modelo para ver quién gana en cada pista.")]:
            ui.verdictList.addItem(QListWidgetItem(icons.icon("info"), text))

    def _render_chart(self) -> None:
        ui = self.ui
        chart = ui.chartView
        pairs = self._pairs()
        kind = ui.chartTypeCombo.currentData()
        key = ui.chartMetricCombo.currentData() or "sdr"
        ui.chartMetricCombo.setVisible(kind in (CHART_BARS_STEMS, CHART_BARS_MEAN, CHART_PIE_WINS))
        ui.chartModelCombo.setVisible(kind == CHART_PIE_LEVELS)
        ui.saveChartButton.setEnabled(bool(pairs))
        chart.set_message(self.tr("Evalúa o carga una evaluación para ver gráficos."))
        if not pairs:
            chart.clear(self.tr("Evalúa o carga una evaluación para ver gráficos."))
            return
        label, only = fb.metric_label(key), self._only()
        all_names = [name for name, _s in pairs]                # el color de cada modelo va por su posición
        if kind in (CHART_BARS_STEMS, CHART_BARS_MEAN, CHART_PIE_WINS) and fb.is_museval(key):
            missing = fb.without_metric(pairs, key)
            if len(missing) == len(pairs):
                chart.clear(self.tr("Ningún modelo cargado tiene evaluación de museval."))
                return
            if missing:                                         # se dice en el título; no se dibujan como 0
                label = self.tr("{0} (sin evaluación de museval: {1})").format(label, ", ".join(missing))
                if kind == CHART_PIE_WINS:
                    pairs = [(n, s) for n, s in pairs if n not in missing]
        if kind == CHART_BARS_STEMS:
            stems = fb.common_stems([s for _n, s in pairs], only)
            chart.set_bars(self.tr("{0} por pista (mediana entre canciones)").format(label),
                           [stem_name(s) for s in stems],
                           [(name, [fb.metric_value(summary, s, key) for s in stems]) for name, summary in pairs], "dB",
                           bands=[fb.normal_band(s, key) for s in stems])
        elif kind == CHART_BARS_MEAN:
            band = fb.mean_band(fb.common_stems([s for _n, s in pairs], only), key)
            chart.set_bars(self.tr("{0} medio de cada modelo").format(label), [name for name, _s in pairs],
                           [(label, [fb.mean_metric(summary, key, only) for _n, summary in pairs])], "dB",
                           bands=[band] * len(pairs))
        elif kind == CHART_BARS_SPEED:
            chart.set_bars(self.tr("Tiempo de separación / duración de la canción (menos es más rápido)"),
                           [name for name, _s in pairs], [(self.tr("velocidad"), [s.get("rtf") for _n, s in pairs])], "×")
        elif kind == CHART_PIE_WINS:
            if len(pairs) < 2:
                chart.clear(self.tr("Este gráfico compara modelos: añade o carga al menos dos.") if not fb.is_museval(key)
                            else self.tr("Para ver quién gana con {0} hacen falta al menos dos modelos con evaluación "
                                         "de museval.").format(fb.metric_label(key)))
                return
            slices = fb.wins(pairs, key, only)
            palette_all = series_colors(len(all_names))             # cada modelo, su color de siempre
            colors = [palette_all[all_names.index(name)] for name, _s in pairs]
            tie = len(slices) > len(pairs)                          # el último trozo es «Empate»
            if tie:
                colors.append(QColor(theme_manager().palette().text))   # empate: gris rayado, no el color de un modelo
            chart.set_pie(self.tr("Pistas que gana cada modelo ({0}, ±{1:g} dB = empate)").format(label, fb.EQUIVALENT_DB),
                          slices, colors, hatched=[False] * len(pairs) + ([True] if tie else []))
        else:
            index = max(0, ui.chartModelCombo.currentIndex())
            name, summary = pairs[min(index, len(pairs) - 1)]
            palette = theme_manager().palette()
            chart.set_pie(self.tr("Lectura rápida de {0}").format(name), fb.level_counts(summary, only),
                          [QColor(palette.success), QColor(palette.warning), QColor(palette.danger)])

    def _render_model(self) -> None:
        ui = self.ui
        if not self._results:
            ui.resultTitleLabel.setText(self.tr("Todavía no hay resultados."))
            self._fill_table(ui.resultsTable, [], [])
            ui.rawOutput.clear()
            self._fill_feedback([], "")
            self._report_folder = None
            ui.openFolderButton.setEnabled(False)
            return
        index = min(max(0, ui.modelResultCombo.currentIndex()), len(self._results) - 1)
        result = self._results[index]
        report = result.report
        summary = report.summary or {}
        only = self._only()
        ui.resultTitleLabel.setText(self.tr("{0} sobre «{1}» · {2} canciones · medianas entre canciones").format(
            result.name, getattr(report, "dataset", ""), summary.get("tracks", 0)))
        self._fill_table(ui.resultsTable, *fb.benchmark_rows(summary, only))
        from app.services.benchmark_service import format_benchmark_report
        try:
            raw = format_benchmark_report(report)
        except (KeyError, TypeError, ValueError) as exc:     # p. ej. un informe antiguo o incompleto
            raw = [self.tr("No se pudo generar el informe completo: {0}").format(exc)]
        ui.rawOutput.setPlainText("\n".join(raw))
        self._fill_feedback(fb.benchmark_readings(summary, only), result.name)
        self._report_folder = result.folder
        ui.openFolderButton.setEnabled(result.folder is not None)

    def _show_detail(self) -> None:
        """Lectura rápida / Tabla / Informe completo: los tres hablan del modelo elegido arriba."""
        ui = self.ui
        buttons = (ui.detailQuickButton, ui.detailTableButton, ui.detailRawButton)
        index = next((i for i, b in enumerate(buttons) if b.isChecked()), 0)
        ui.detailStack.setCurrentIndex(index)

    def set_detail(self, index: int) -> None:
        (self.ui.detailQuickButton, self.ui.detailTableButton, self.ui.detailRawButton)[index].setChecked(True)

    def _fill_feedback(self, readings: list, name: str) -> None:
        ui = self.ui
        table = ui.feedbackTable
        table.setRowCount(len(readings))
        colors = theme_manager().palette()
        for row, reading in enumerate(readings):
            normal = reading.normal.replace(" ", "\u00a0")       # «6 – 9 dB» nunca se parte
            for col, text in enumerate((reading.label, reading.value.replace(" ", "\u00a0"), normal)):
                item = QTableWidgetItem(text)
                if col:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(row, col, item)
            table.item(row, 0).setIcon(_dot(getattr(colors, LEVEL_ROLES[reading.level])))
            table.item(row, 0).setToolTip(f"{reading.label}: {reading.value}  ({reading.normal})")   # si no cabe

    @staticmethod
    def _fill_table(table: QTableWidget, headers: list[str], rows: list[list[str]]) -> None:
        table.clear()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        if headers:
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                item = QTableWidgetItem(text)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(r, c, item)

    def _show_legend(self) -> None:
        colors = theme_manager().palette()
        parts = [(colors.success, self.tr("normal o mejor")), (colors.warning, self.tr("algo por debajo")),
                 (colors.danger, self.tr("claramente por debajo")), (colors.primary, self.tr("informativo"))]
        self.ui.legendLabel.setText("   ".join(f'<span style="color:{c}">●</span> {t}' for c, t in parts))

    def save_chart(self) -> Optional[Path]:
        path, _filter = QFileDialog.getSaveFileName(self, self.tr("Guardar gráfico"),
                                                    str(Path(dialogs.last_folder()) / "grafico.png"), "PNG (*.png)")
        if not path:
            return None
        try:
            saved = self.ui.chartView.save_png(Path(path))
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo guardar"), str(exc))
            return None
        return saved

    def _open_folder(self) -> None:
        if self._report_folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._report_folder)))

    # ================================================================== pasos

    def _setup_steps(self) -> None:
        self._steps = Steps(self.ui, lambda: (
            self.tr("Paso 1 de 3 · Elige la carpeta con las canciones y sus pistas reales"),
            self.tr("Paso 2 de 3 · Elige uno o varios modelos para compararlos"),
            self.tr("Paso 3 de 3 · Revisa y pulsa «Evaluar»"),
            self.tr("Resultados")), last_with_next=STEP_MODELS, parent=self)

    def go_to_step(self, index: int) -> None:
        self._steps.go_to(index)

    @property
    def step(self) -> int:
        return self._steps.step

    # ================================================================== idioma y tema

    def retranslate(self) -> None:
        self._steps.refresh()
        self._update_run_button()                             # retranslateUi acaba de volver a poner «Evaluar»
        self._setup_tables()
        self._fill_chart_types()
        self._renumber()
        self._show_dataset() if self._tracks else None
        self._show_legend()
        self._render()
