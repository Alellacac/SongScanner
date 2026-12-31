from __future__ import annotations

# Ventana de pregunta con Cancelar SIEMPRE a la izquierda, separado, y las demás respuestas a la derecha (la principal
# la última, resaltada). La usan todas las preguntas que se pueden cancelar (dialogs.py: ask_save, choose, ask_text,
# ask_item). Aspecto: ui/choice_dialog.ui. Esc o cerrar la ventana = Cancelar.

from typing import Optional, Sequence

from PySide6.QtWidgets import QDialog, QStyle, QWidget

from app.gui.i18n import Retranslatable
from app.gui.ui.ui_choice_dialog import Ui_ChoiceDialog

ICONS = {"question": QStyle.StandardPixmap.SP_MessageBoxQuestion,
         "warning": QStyle.StandardPixmap.SP_MessageBoxWarning}


class ChoiceDialog(Retranslatable, QDialog):
    def __init__(self, parent: Optional[QWidget], title: str, text: str, actions: Sequence[tuple[str, str]],
                 details: str = "", default: Optional[str] = None, icon: str = "question", cancel: bool = True) -> None:
        """`actions` = [(clave, texto)] de los botones de la derecha (1 o 2): el último es el principal.
        cancel=False: sin botón Cancelar (para Sí/No); Esc o cerrar la ventana siguen devolviendo None."""
        super().__init__(parent)
        self.ui = Ui_ChoiceDialog()
        self.ui.setupUi(self)
        ui = self.ui
        self.setWindowTitle(title)
        ui.iconLabel.setPixmap(self.style().standardIcon(ICONS[icon]).pixmap(40, 40))
        ui.textLabel.setText(text)
        ui.detailsLabel.setText(details)
        ui.detailsLabel.setVisible(bool(details))
        ui.textEdit.hide()
        ui.itemCombo.hide()
        self.answer: Optional[str] = None
        buttons = [ui.secondaryButton, ui.primaryButton][-len(actions):]
        ui.secondaryButton.setVisible(len(actions) > 1)
        for button, (key, label) in zip(buttons, actions):
            button.setText(label)
            button.setAutoDefault(False)
            button.setDefault(key == (default or actions[-1][0]))
            if button.isDefault():
                button.setFocus()                    # Intro = la respuesta por defecto (no Cancelar)
            button.clicked.connect(lambda _c=False, k=key: self._answer(k))
        ui.cancelButton.clicked.connect(self.reject)
        ui.cancelButton.setVisible(cancel)

    def _answer(self, key: str) -> None:
        self.answer = key
        self.accept()

    def ask(self) -> Optional[str]:
        """Muestra la ventana (modal) y devuelve la clave pulsada, o None si se canceló."""
        self.adjustSize()
        return self.answer if self.exec() == QDialog.DialogCode.Accepted else None
