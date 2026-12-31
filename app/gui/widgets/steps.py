from __future__ import annotations

# Navegación por pasos de Procesar y Evaluar. En su .ui hay:
#
#   stepStack (QStackedWidget)   una página por paso
#   stepGroup (Button Group)     los botones de la barra de pasos, EN EL MISMO ORDEN que las páginas
#   backButton / nextButton      Atrás / Siguiente
#   stepHintLabel                «Paso 2 de 3 · …»
#
# Si una pantalla no los tiene, Steps no hace nada: step == -1 y go_to() se ignora.

from typing import Callable, Optional, Sequence

from PySide6.QtCore import QObject


class Steps(QObject):
    def __init__(self, ui, hints: Callable[[], Sequence[str]], last_with_next: int,
                 on_change: Optional[Callable[[int], None]] = None, parent: Optional[QObject] = None) -> None:
        """`hints()` devuelve el texto de cada paso (se pide cada vez, para que se traduzca);
        `last_with_next` = último paso que enseña «Siguiente» (en el siguiente está el botón de acción)."""
        super().__init__(parent)
        self.ui, self._hints, self._last_with_next, self._on_change = ui, hints, last_with_next, on_change
        self.stack = getattr(ui, "stepStack", None)
        if self.stack is None:
            return
        group = getattr(ui, "stepGroup", None)
        if group is not None:
            for index, button in enumerate(group.buttons()):
                group.setId(button, index)
            group.idClicked.connect(self.go_to)
        if hasattr(ui, "nextButton"):
            ui.nextButton.clicked.connect(lambda: self.go_to(self.stack.currentIndex() + 1))
        if hasattr(ui, "backButton"):
            ui.backButton.clicked.connect(lambda: self.go_to(self.stack.currentIndex() - 1))
        self.go_to(0)

    @property
    def enabled(self) -> bool:
        return self.stack is not None

    @property
    def step(self) -> int:
        return self.stack.currentIndex() if self.stack is not None else -1

    def go_to(self, index: int) -> None:
        if self.stack is None:
            return
        ui = self.ui
        index = max(0, min(index, self.stack.count() - 1))
        self.stack.setCurrentIndex(index)
        group = getattr(ui, "stepGroup", None)
        if group is not None and group.button(index) is not None:
            group.button(index).setChecked(True)
        if hasattr(ui, "backButton"):
            ui.backButton.setEnabled(index > 0)
        if hasattr(ui, "nextButton"):
            ui.nextButton.setVisible(index <= self._last_with_next)
        self.refresh()
        if self._on_change:
            self._on_change(index)

    def refresh(self) -> None:
        """Vuelve a poner el texto del paso (p. ej. tras cambiar de idioma)."""
        label = getattr(self.ui, "stepHintLabel", None)
        if label is not None and self.stack is not None:
            hints = list(self._hints())
            index = self.stack.currentIndex()
            label.setText(hints[index] if index < len(hints) else "")
