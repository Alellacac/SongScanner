from __future__ import annotations

# QSpinBox con texto especial (p. ej. «Todas» para el 0): Qt no deja borrar ese texto ni escribir encima,
# porque «Toda» o «Todas5» no son números válidos, y obliga a usar primero las flechas.
# editable_special_value(spin) lo arregla: si se ve el texto especial, escribir un número lo sustituye y
# Retroceso / Supr lo vacían. Es un filtro de eventos: sirve para cualquier QSpinBox del .ui.

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QSpinBox


class _SpecialValueEditor(QObject):
    def __init__(self, spin: QSpinBox) -> None:
        super().__init__(spin)
        self.spin = spin

    def _showing_special(self) -> bool:
        spin = self.spin
        return bool(spin.specialValueText()) and spin.value() == spin.minimum() \
            and spin.lineEdit().text() == spin.specialValueText()

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.KeyPress and self._showing_special():
            key, text = event.key(), event.text()
            if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
                self.spin.lineEdit().clear()            # se vacía y se puede escribir
                return True
            if text.isdigit():
                self.spin.lineEdit().clear()            # el número sustituye a «Todas»
        elif event.type() == QEvent.Type.FocusIn and self._showing_special():
            self.spin.lineEdit().selectAll()
        return False


def editable_special_value(spin: QSpinBox) -> None:
    editor = _SpecialValueEditor(spin)
    spin.installEventFilter(editor)
    spin.lineEdit().installEventFilter(editor)
