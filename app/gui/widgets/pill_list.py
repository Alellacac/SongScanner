from __future__ import annotations

# Listas con forma de botones (la biblioteca, el índice del manual): cada fila es una «píldora» como los
# botones de pasos. El aspecto está en songscanner.qss (QListView[pillList="true"]); aquí se fija la altura
# de cada fila y el hueco entre filas. Hace falta hacerlo en código: con solo la hoja de estilos, Qt calcula
# la altura sin contar el borde y el relleno, y las filas (sobre todo las que llevan icono) se montan.

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QAbstractItemView, QListView, QStyledItemDelegate


class _FixedHeight(QStyledItemDelegate):
    def __init__(self, height: int, parent=None) -> None:
        super().__init__(parent)
        self.height = height

    def sizeHint(self, option, index) -> QSize:
        size = super().sizeHint(option, index)
        return QSize(size.width(), max(self.height, size.height() + 4))


def make_pill_list(view: QListView, row_height: int = 40, spacing: int = 4) -> None:
    view.setProperty("pillList", True)
    view.setItemDelegate(_FixedHeight(row_height, view))
    view.setSpacing(spacing)
    view.setUniformItemSizes(False)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # textos largos: se cortan con «…»
    view.setTextElideMode(Qt.TextElideMode.ElideRight)
    view.setWordWrap(False)
    view.style().unpolish(view)
    view.style().polish(view)
