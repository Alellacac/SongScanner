from __future__ import annotations

# Ventana «Evaluaciones anteriores» (botón arriba a la derecha en Evaluar). Lista los informes guardados y
# devuelve los elegidos: uno para verlo, varios para compararlos. Aspecto: ui/history_dialog.ui.

from typing import Optional

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHeaderView, QTableWidgetItem, QWidget

from app.gui import icons, past_evaluations, storage_estimate
from app.gui.i18n import Retranslatable
from app.gui.ui.ui_history_dialog import Ui_HistoryDialog

ENTRY_ROLE = Qt.ItemDataRole.UserRole + 1


class HistoryDialog(Retranslatable, QDialog):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_HistoryDialog()
        self.ui.setupUi(self)
        self._entries: list = []
        ui = self.ui
        ui.refreshHistoryButton.clicked.connect(self.refresh)
        ui.loadHistoryButton.clicked.connect(self.accept)
        ui.closeHistoryButton.clicked.connect(self.reject)
        ui.historyFolderButton.clicked.connect(self._open_folder)
        ui.historyTable.cellDoubleClicked.connect(lambda _r, _c: self.accept())
        ui.historyTable.itemSelectionChanged.connect(self._update_buttons)
        ui.historySearchEdit.textChanged.connect(lambda _t: self._fill())
        self._setup_table()
        self.refresh()

    # ------------------------------------------------------------------ datos

    def refresh(self) -> None:
        try:
            self._entries = past_evaluations.list_past()
        except OSError:
            self._entries = []
        self._fill()

    def selected(self) -> list:
        """Las evaluaciones elegidas (en el orden de la tabla)."""
        rows = sorted({item.row() for item in self.ui.historyTable.selectedItems()})
        return [self.ui.historyTable.item(r, 0).data(ENTRY_ROLE) for r in rows]

    def select_paths(self, paths) -> None:
        """Marca las filas de esas evaluaciones (para tests y para recordar la última selección)."""
        from PySide6.QtWidgets import QTableWidgetSelectionRange
        wanted = {str(p) for p in paths}
        table = self.ui.historyTable
        table.clearSelection()
        for r in range(table.rowCount()):
            if str(table.item(r, 0).data(ENTRY_ROLE).path) in wanted:
                table.setRangeSelected(QTableWidgetSelectionRange(r, 0, r, table.columnCount() - 1), True)

    # ------------------------------------------------------------------ tabla

    def _setup_table(self) -> None:
        table = self.ui.historyTable
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels([self.tr("Dataset"), self.tr("Modelo"), self.tr("Canciones"), self.tr("Fecha"),
                                         self.tr("Audios")])
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

    def _fill(self) -> None:
        ui = self.ui
        table = ui.historyTable
        words = ui.historySearchEdit.text().casefold().split()
        rows = [e for e in self._entries if all(w in f"{e.name} {e.models}".casefold() for w in words)]
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for r, entry in enumerate(rows):
            audio = storage_estimate.format_size(entry.audio_bytes) if entry.audio_bytes else self.tr("no guardados")
            models = self.tr("Comparación: {0}").format(entry.models) if entry.is_comparison else entry.models
            if entry.is_comparison:
                audio = "—"
            cells = (entry.name, models, str(entry.songs), entry.modified.strftime("%Y-%m-%d %H:%M"), audio)
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setData(ENTRY_ROLE, entry)
                if c == 0:
                    item.setIcon(icons.icon("layers" if entry.is_comparison else "chart-column"))
                if c == 1 and entry.is_comparison:
                    item.setToolTip(self.tr("Comparación de varios modelos, guardada tal como salió"))
                if c == 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                table.setItem(r, c, item)
        table.setSortingEnabled(True)
        total = len(self._entries)
        ui.historyCountLabel.setText(self.tr("{0} de {1} evaluaciones").format(len(rows), total) if total
                                     else self.tr("Todavía no hay evaluaciones guardadas."))
        self._update_buttons()

    def _update_buttons(self) -> None:
        chosen = self.selected()
        count = len(chosen)
        models = sum(len(e.models.split(" · ")) if e.is_comparison else 1 for e in chosen)
        ui = self.ui
        ui.loadHistoryButton.setEnabled(count > 0)
        ui.loadHistoryButton.setText(self.tr("Comparar ({0})").format(models) if count > 1 else self.tr("Cargar"))
        ui.historyFolderButton.setEnabled(count == 1)

    def _open_folder(self) -> None:
        chosen = self.selected()
        if len(chosen) == 1:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(chosen[0].folder)))

    def retranslate(self) -> None:
        self._setup_table()
        self._fill()
