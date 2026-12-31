from __future__ import annotations

# «Exportar mezcla»: eliges qué pistas van al WAV, si se aplica el volumen de cada una y dónde se guarda.
# Salen también las pistas duplicadas («Bajo (2)»). Las que están en «Sintetizado» en el reproductor se
# exportan sintetizadas: su texto va en lila (color secundario del tema) y pone «sintetizado» y el instrumento.
# La mezcla la hace app/services/mix_export.py. Aspecto: ui/export_mix_dialog.ui.

from pathlib import Path
from typing import Mapping, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QListWidgetItem, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QWidget)

from app.gui import dialogs
from app.gui.i18n import Retranslatable, stem_name
from app.gui.theme import theme_manager
from app.gui.ui.ui_export_mix_dialog import Ui_ExportMixDialog

STEM_ROLE = Qt.ItemDataRole.UserRole


class _ColoredTextDelegate(QStyledItemDelegate):
    """Pinta en su color el texto de los ítems que tienen ForegroundRole. Hace falta porque la hoja de qt-material
    fija `QListView::item { color: … }` y eso pisa el setForeground del ítem: el estilo dibuja la fila (fondo,
    casilla) sin texto y el texto se dibuja aquí encima."""

    def paint(self, painter, option, index) -> None:
        brush = index.data(Qt.ItemDataRole.ForegroundRole)
        if not isinstance(brush, QBrush):
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text, opt.text = opt.text, ""
        widget = opt.widget
        style = widget.style() if widget is not None else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, widget)
        painter.save()
        painter.setFont(opt.font)
        painter.setPen(brush.color())
        flags = int(opt.displayAlignment) | int(Qt.TextFlag.TextSingleLine)
        painter.drawText(rect, flags, opt.fontMetrics.elidedText(text, opt.textElideMode, rect.width()))
        painter.restore()


class ExportMixDialog(Retranslatable, QDialog):
    def __init__(self, stems: list[str], audible: set[str], default_path: Path,
                 parent: Optional[QWidget] = None, synth: Optional[Mapping[str, str]] = None) -> None:
        """`stems`: ids de pista (copias incluidas); `synth`: {id de pista: nombre del instrumento} de las que
        se exportarán sintetizadas."""
        super().__init__(parent)
        self.ui = Ui_ExportMixDialog()
        self.ui.setupUi(self)
        self._audible = set(audible)
        self._synth = dict(synth or {})
        ui = self.ui
        ui.stemsList.setItemDelegate(_ColoredTextDelegate(ui.stemsList))
        for stem in stems:
            item = QListWidgetItem()
            item.setData(STEM_ROLE, stem)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if stem in self._audible else Qt.CheckState.Unchecked)
            if stem in self._synth:
                item.setForeground(QBrush(QColor(theme_manager().palette().accent)))
            ui.stemsList.addItem(item)
        self._label_items()
        ui.synthNote.setVisible(bool(self._synth))
        ui.fileEdit.setText(str(default_path))
        ui.allButton.clicked.connect(lambda: self._mark(lambda s: True))
        ui.noneButton.clicked.connect(lambda: self._mark(lambda s: False))
        ui.audibleButton.clicked.connect(lambda: self._mark(lambda s: s in self._audible))
        ui.browseButton.clicked.connect(self._browse)
        ui.cancelButton.clicked.connect(self.reject)
        ui.exportButton.clicked.connect(self._accept)
        ui.stemsList.itemChanged.connect(lambda _i: self._update())
        ui.fileEdit.textChanged.connect(lambda _t: self._update())
        self._update()

    # ------------------------------------------------------------------ resultado

    def retranslate(self) -> None:
        self._label_items()
        self._update()

    def item_text(self, stem: str) -> str:
        name = stem_name(stem)
        if stem not in self._synth:
            return name
        instrument = self._synth[stem]
        return (self.tr("{0} — sintetizado ({1})").format(name, instrument) if instrument
                else self.tr("{0} — sintetizado").format(name))

    def is_synth(self, stem: str) -> bool:
        return stem in self._synth

    def chosen_stems(self) -> list[str]:
        items = [self.ui.stemsList.item(i) for i in range(self.ui.stemsList.count())]
        return [i.data(STEM_ROLE) for i in items if i.checkState() == Qt.CheckState.Checked]

    @property
    def use_volumes(self) -> bool:
        return self.ui.volumesCheck.isChecked()

    @property
    def normalize(self) -> bool:
        return self.ui.normalizeCheck.isChecked()

    @property
    def path(self) -> Path:
        path = Path(self.ui.fileEdit.text().strip())
        return path if path.suffix.lower() == ".wav" else path.with_suffix(".wav")

    # ------------------------------------------------------------------ interno

    def _label_items(self) -> None:
        for i in range(self.ui.stemsList.count()):
            item = self.ui.stemsList.item(i)
            stem = item.data(STEM_ROLE)
            item.setText(self.item_text(stem))
            item.setToolTip(self.tr("Se exportará con el instrumento sintetizado") if stem in self._synth else "")

    def _mark(self, rule) -> None:
        for i in range(self.ui.stemsList.count()):
            item = self.ui.stemsList.item(i)
            item.setCheckState(Qt.CheckState.Checked if rule(item.data(STEM_ROLE)) else Qt.CheckState.Unchecked)

    def _browse(self) -> None:
        path, _f = QFileDialog.getSaveFileName(self, self.tr("Guardar mezcla"), self.ui.fileEdit.text(), "WAV (*.wav)")
        if path:
            self.ui.fileEdit.setText(path)

    def _update(self) -> None:
        chosen = self.chosen_stems()
        count = len(chosen)
        synth = sum(1 for stem in chosen if stem in self._synth)
        text = self.tr("{0} pista(s)").format(count)
        if synth:
            text += " · " + self.tr("{0} sintetizada(s)").format(synth)
        self.ui.summaryLabel.setText(text)
        self.ui.exportButton.setEnabled(count > 0 and bool(self.ui.fileEdit.text().strip()))

    def _accept(self) -> None:
        if self.path.exists() and not dialogs.ask(self, self.tr("Ya existe"),
                                                  self.tr("«{0}» ya existe. ¿Reemplazarlo?").format(self.path.name)):
            return
        self.accept()
