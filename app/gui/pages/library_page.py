from __future__ import annotations

# Biblioteca, con dos vistas (botones de arriba):
#   · Canciones separadas: las que han pasado por «Procesar», con su(s) separación(es).
#   · Evaluaciones: las evaluaciones guardadas (Evaluar con «Guardar»), en árbol: evaluación → modelo → canciones
#     (app/core/storage/evaluation_store.py).
# Al pulsar «Abrir» emite open_requested(LibrarySong, clave_de_separación) y MainWindow abre el reproductor. Una
# canción de una evaluación lleva store_root (la carpeta de su evaluación): el reproductor la lee de ahí.

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QListWidgetItem, QSizePolicy, QToolButton, QTreeWidgetItem, QWidget

from app.core.storage.evaluation_store import EvaluationStore
from app.core.storage.stem_store import LibrarySong
from app.gui import dialogs, icons
from app.gui.i18n import Retranslatable
from app.gui.ui.ui_library_page import Ui_LibraryPage
from app.gui.widgets.pill_list import make_pill_list

SONG_ROLE = Qt.ItemDataRole.UserRole
NODE_ROLE = Qt.ItemDataRole.UserRole + 1          # en el árbol de evaluaciones: (tipo, evaluación, modelo, canción)
VIEW_SONGS, VIEW_EVALUATIONS = 0, 1
NODE_EVALUATION, NODE_MODEL, NODE_SONG = "evaluation", "model", "song"


def fmt_time(seconds: Optional[float]) -> str:
    if not seconds:
        return "--:--"
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


class LibraryPage(Retranslatable, QWidget):
    open_requested = Signal(object, str)          # (LibrarySong, clave de la separación)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_LibraryPage()
        self.ui.setupUi(self)
        self.jobs = None
        ui = self.ui
        ui.refreshButton.clicked.connect(self.refresh)
        ui.searchEdit.textChanged.connect(self._filter)
        ui.songList.currentItemChanged.connect(lambda item, _prev: self._show(item))
        ui.songList.itemDoubleClicked.connect(lambda _item: self._open())
        make_pill_list(ui.songList, row_height=50)              # cada canción, una «píldora» (azul la elegida)
        self._separations = QButtonGroup(self)                   # un botón por separación (se crean al elegir canción)
        self._separations.setExclusive(True)
        self._separations.buttonToggled.connect(lambda _b, on: on and self._show_separation())
        ui.openButton.clicked.connect(self._open)
        ui.librarySplitter.setSizes([420, 380])
        self.evaluations = EvaluationStore()
        ui.songsViewButton.toggled.connect(lambda on: on and self.set_view(VIEW_SONGS))
        ui.evaluationsViewButton.toggled.connect(lambda on: on and self.set_view(VIEW_EVALUATIONS))
        ui.evaluationTree.currentItemChanged.connect(lambda item, _prev: self._show_node(item))
        ui.evaluationTree.itemDoubleClicked.connect(lambda item, _c: self._open() if self._node(item)[0] == NODE_SONG else None)
        ui.deleteEvaluationButton.clicked.connect(self.delete_evaluation)
        self.set_view(VIEW_SONGS)

    def setup(self, jobs) -> None:
        self.jobs = jobs
        jobs.library_changed.connect(self.refresh)       # al terminar un proceso, la lista se actualiza sola
        self.refresh()

    def retranslate(self) -> None:
        # retranslateUi acaba de volver a poner los textos del .ui (p. ej. «Elige una canción de la lista"):
        # se rehacen la lista y el detalle con el idioma nuevo.
        key = self.current_separation()
        self.refresh()
        self.set_view(self.view)                     # título del recuadro y detalle con el idioma nuevo
        if key:
            self.select_separation(key)

    # ------------------------------------------------------------------ lista

    def refresh(self) -> None:
        if self.jobs is None:
            return
        self._refresh_songs()
        self._refresh_evaluations()
        self._filter(self.ui.searchEdit.text())
        if self.view == VIEW_EVALUATIONS:
            self._show_node(self.ui.evaluationTree.currentItem())

    def _refresh_songs(self) -> None:
        ui = self.ui
        current = self._song().song_id if self._song() else None
        ui.songList.clear()
        for song in sorted(self.jobs.store.list_songs(), key=lambda s: s.title.lower()):
            text = self.tr("{0}\n{1} · {2} separación(es)").format(song.title, fmt_time(song.duration), len(song.separations))
            if not song.source_exists:
                text += self.tr(" · original no encontrado")
            unsaved = getattr(self.jobs, "unsaved", None)
            if unsaved is not None and any(unsaved.contains(song.song_id, key) for key in song.separations):
                text += self.tr(" · SIN GUARDAR (se preguntará al salir)")
            item = QListWidgetItem(icons.icon("music"), text)
            item.setData(SONG_ROLE, song)
            ui.songList.addItem(item)
            if song.song_id == current:
                ui.songList.setCurrentItem(item)
        if ui.songList.count() == 0:
            ui.songTitleLabel.setText(self.tr("Todavía no hay canciones procesadas"))
            ui.songInfoLabel.setText(self.tr("Ve a «Procesar» para añadir la primera."))
        elif ui.songList.currentItem() is None:
            ui.songList.setCurrentRow(0)

    def _filter(self, text: str) -> None:
        text = text.strip().lower()
        for i in range(self.ui.songList.count()):
            item = self.ui.songList.item(i)
            item.setHidden(bool(text) and text not in item.data(SONG_ROLE).title.lower())
        tree = self.ui.evaluationTree               # evaluaciones: se ven las canciones que coinciden (y su camino)
        for i in range(tree.topLevelItemCount()):
            evaluation = tree.topLevelItem(i)
            any_model = False
            for j in range(evaluation.childCount()):
                model = evaluation.child(j)
                any_song = False
                for k in range(model.childCount()):
                    song = model.child(k)
                    hidden = bool(text) and text not in song.text(0).lower()
                    song.setHidden(hidden)
                    any_song = any_song or not hidden
                model.setHidden(bool(text) and not any_song)
                any_model = any_model or any_song
            evaluation.setHidden(bool(text) and not any_model)
            if text and any_model:
                evaluation.setExpanded(True)
                for j in range(evaluation.childCount()):
                    evaluation.child(j).setExpanded(not evaluation.child(j).isHidden())

    # ------------------------------------------------------------------ vistas

    @property
    def view(self) -> int:
        return self.ui.listStack.currentIndex()

    def set_view(self, view: int) -> None:
        """Canciones separadas (VIEW_SONGS) o Evaluaciones (VIEW_EVALUATIONS)."""
        ui = self.ui
        evaluations = view == VIEW_EVALUATIONS
        ui.listStack.setCurrentIndex(view)
        button = ui.evaluationsViewButton if evaluations else ui.songsViewButton
        if not button.isChecked():
            button.setChecked(True)
        ui.detailsBox.setTitle(self.tr("Elemento seleccionado") if evaluations else self.tr("Canción seleccionada"))
        for widget in (ui.separationLabel, ui.separationButtons):
            widget.setVisible(not evaluations)
        ui.deleteEvaluationButton.setVisible(evaluations)
        if evaluations:
            self._show_node(ui.evaluationTree.currentItem())
        elif ui.songList.count() == 0:
            ui.openButton.setEnabled(False)
            ui.transcribedLabel.setText("")
            ui.songTitleLabel.setText(self.tr("Todavía no hay canciones procesadas"))
            ui.songInfoLabel.setText(self.tr("Ve a «Procesar» para añadir la primera."))
        else:
            self._show(ui.songList.currentItem())

    # ------------------------------------------------------------------ evaluaciones

    def _refresh_evaluations(self) -> None:
        tree = self.ui.evaluationTree
        current = self._node_key(tree.currentItem())
        expanded = {self._node_key(tree.topLevelItem(i)) for i in range(tree.topLevelItemCount())
                    if tree.topLevelItem(i).isExpanded()}
        first_time = tree.topLevelItemCount() == 0
        tree.blockSignals(True)
        tree.clear()
        select = None
        for index, evaluation in enumerate(self.evaluations.list()):
            top = QTreeWidgetItem([self.tr("{0} · {1} · {2} modelo(s)").format(
                evaluation.dataset or self.tr("Evaluación"), evaluation.created.strftime("%d/%m/%Y %H:%M"),
                len(evaluation.models))])
            top.setIcon(0, icons.icon("folder-open"))
            top.setData(0, NODE_ROLE, (NODE_EVALUATION, evaluation, None, None))
            tree.addTopLevelItem(top)
            for model in evaluation.models:
                songs = evaluation.model_songs(model.key)
                child = QTreeWidgetItem([self.tr("{0} · {1} canción(es)").format(model.name, len(songs))])
                child.setIcon(0, icons.icon("layers"))
                child.setData(0, NODE_ROLE, (NODE_MODEL, evaluation, model, None))
                top.addChild(child)
                for song in songs:
                    leaf = QTreeWidgetItem([f"{song.title}   ·   {fmt_time(song.duration)}"])
                    leaf.setIcon(0, icons.icon("music"))
                    leaf.setData(0, NODE_ROLE, (NODE_SONG, evaluation, model, song))
                    child.addChild(leaf)
                    if self._node_key(leaf) == current:
                        select = leaf
                if self._node_key(child) == current:
                    select = child
            key = self._node_key(top)
            top.setExpanded(key in expanded or (first_time and index == 0))     # la más reciente, abierta
            if key == current:
                select = top
        tree.blockSignals(False)
        if select is not None:
            tree.setCurrentItem(select)
        elif tree.topLevelItemCount():
            tree.setCurrentItem(tree.topLevelItem(0))

    @staticmethod
    def _node(item: Optional[QTreeWidgetItem]) -> tuple:
        data = item.data(0, NODE_ROLE) if item is not None else None
        return data if data else (None, None, None, None)

    def _node_key(self, item: Optional[QTreeWidgetItem]) -> Optional[tuple]:
        """Identifica un nodo entre refrescos (los objetos se vuelven a crear)."""
        kind, evaluation, model, song = self._node(item)
        if kind is None:
            return None
        return (kind, evaluation.eval_id, model.key if model else None, song.song_id if song else None)

    def _show_node(self, item: Optional[QTreeWidgetItem]) -> None:
        if self.view != VIEW_EVALUATIONS:
            return
        ui = self.ui
        kind, evaluation, model, song = self._node(item)
        ui.transcribedLabel.setText("")
        ui.openButton.setEnabled(kind == NODE_SONG)
        ui.deleteEvaluationButton.setEnabled(evaluation is not None)
        if kind is None:
            empty = ui.evaluationTree.topLevelItemCount() == 0
            ui.songTitleLabel.setText(self.tr("Todavía no hay evaluaciones guardadas") if empty
                                      else self.tr("Elige una canción del árbol"))
            ui.songInfoLabel.setText(self.tr("En «Evaluar», pulsa «Guardar» cuando se te pregunte: cada evaluación "
                                             "aparecerá aquí con sus modelos y sus canciones.") if empty else "")
            return
        when = evaluation.created.strftime("%d/%m/%Y %H:%M")
        if kind == NODE_EVALUATION:
            ui.songTitleLabel.setText(evaluation.dataset or self.tr("Evaluación"))
            models = "\n".join(f"  • {m.name}" for m in evaluation.models) or self.tr("  (ningún modelo)")
            ui.songInfoLabel.setText(self.tr("Evaluación del {0} · {1} canción(es)\nModelos:\n{2}").format(
                when, len(evaluation.songs), models))
        elif kind == NODE_MODEL:
            ui.songTitleLabel.setText(model.name)
            ui.songInfoLabel.setText(self.tr("Evaluación «{0}» del {1}\nDespliégalo y elige una canción para "
                                             "escucharla.").format(evaluation.dataset, when))
        else:
            ui.songTitleLabel.setText(song.title)
            ui.songInfoLabel.setText(self.tr("Duración {0}\nEvaluación «{1}» del {2}\nModelo: {3}\n{4}").format(
                fmt_time(song.duration), evaluation.dataset, when, model.name,
                song.source_path if song.source_exists else self.tr("mezcla original no encontrada")))

    def current_evaluation_song(self) -> Optional[tuple[LibrarySong, str]]:
        kind, _evaluation, model, song = self._node(self.ui.evaluationTree.currentItem())
        return (song, model.key) if kind == NODE_SONG else None

    def delete_evaluation(self) -> None:
        _kind, evaluation, _model, _song = self._node(self.ui.evaluationTree.currentItem())
        if evaluation is None:
            return
        if not dialogs.ask(self, self.tr("Borrar evaluación"),
                           self.tr("¿Borrar de la biblioteca la evaluación «{0}» del {1} y todos sus audios?").format(
                               evaluation.dataset, evaluation.created.strftime("%d/%m/%Y %H:%M")),
                           self.tr("Los informes y gráficos siguen en «Evaluar → Evaluaciones anteriores».")):
            return
        self.evaluations.delete(evaluation.eval_id)
        if evaluation.folder.exists():                    # algún audio en uso (abierto en el reproductor)
            dialogs.warn(self, self.tr("No se pudo borrar todo"),
                         self.tr("Alguna canción de esa evaluación está abierta en el reproductor. Pulsa «Salir de "
                                 "la canción» y vuelve a intentarlo."))
        self.refresh()

    def _song(self) -> Optional[LibrarySong]:
        item = self.ui.songList.currentItem()
        return item.data(SONG_ROLE) if item else None

    # ------------------------------------------------------------------ detalle

    def _show(self, item: Optional[QListWidgetItem]) -> None:
        if self.view != VIEW_SONGS:
            return
        ui = self.ui
        song = item.data(SONG_ROLE) if item else None
        for button in self._separations.buttons():
            self._separations.removeButton(button)
            button.deleteLater()
        ui.openButton.setEnabled(song is not None)
        ui.transcribedLabel.setText("")
        if song is None:
            return
        ui.songTitleLabel.setText(song.title)
        ui.songInfoLabel.setText(self.tr("Duración {0}\n{1}").format(
            fmt_time(song.duration), song.source_path or self.tr("sin archivo original")))
        for key in song.separations:
            button = QToolButton(ui.separationButtons)
            button.setText(key)
            button.setCheckable(True)
            button.setProperty("stepButton", True)
            button.setProperty("separationKey", key)
            button.setIcon(icons.icon("layers"))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._separations.addButton(button)
            ui.separationButtonsLayout.addWidget(button)
        if self._separations.buttons():
            self._separations.buttons()[0].setChecked(True)

    def current_separation(self) -> Optional[str]:
        button = self._separations.checkedButton()
        return button.property("separationKey") if button is not None else None

    def select_separation(self, key: str) -> None:
        for button in self._separations.buttons():
            if button.property("separationKey") == key:
                button.setChecked(True)

    def _show_separation(self) -> None:
        song, key = self._song(), self.current_separation()
        label = self.ui.transcribedLabel
        if song is None or key is None or self.jobs is None:
            label.setText("")
            return
        midi = self.jobs.transcription_store.list_transcriptions(song.song_id, key)
        label.setText(self.tr("Esta canción está transcrita a MIDI") if midi else self.tr("Sin transcribir"))
        label.setProperty("role", "accent" if midi else "muted")
        label.style().unpolish(label)
        label.style().polish(label)

    def _open(self) -> None:
        if self.view == VIEW_EVALUATIONS:
            chosen = self.current_evaluation_song()
            if chosen is not None:
                self.open_requested.emit(*chosen)
            return
        song, key = self._song(), self.current_separation()
        if song is not None and key:
            self.open_requested.emit(song, key)
