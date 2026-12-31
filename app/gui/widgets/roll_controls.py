from __future__ import annotations

# Une un PianoRollWidget (del backend, no se toca) con sus botones: «Seguir» y zoom.
#
# El piano roll deja de seguir la canción cuando el usuario mueve la vista (rueda o barra de scroll). El botón
# «Seguir» refleja ese estado en todo momento y, al pulsarlo, la vista vuelve al cabezal y lo sigue otra vez.

from typing import Optional

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QAbstractButton

ZOOM_STEP = 1.25


class RollControls(QObject):
    def __init__(self, roll, follow_button: QAbstractButton, zoom_in: Optional[QAbstractButton] = None,
                 zoom_out: Optional[QAbstractButton] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent or roll)
        self.roll, self.follow_button = roll, follow_button
        follow_button.setCheckable(True)
        follow_button.toggled.connect(self._on_toggled)
        roll.canvas.view_changed.connect(self.sync)       # el usuario ha movido la vista (o el propio seguimiento)
        roll.canvas.installEventFilter(self)              # la rueda en un extremo no mueve la vista, pero sí deja de seguir
        if zoom_in is not None:
            zoom_in.clicked.connect(lambda: self.zoom(ZOOM_STEP))
        if zoom_out is not None:
            zoom_out.clicked.connect(lambda: self.zoom(1 / ZOOM_STEP))
        self.set_follow(True)

    @property
    def following(self) -> bool:
        return bool(self.roll.canvas.follow)

    def set_follow(self, follow: bool) -> None:
        self.roll.set_follow(follow)                      # con True, la vista salta al cabezal
        self.sync()

    def zoom(self, factor: float) -> None:
        follow = self.following
        self.roll.set_zoom(self.roll.canvas.px_per_second * factor)
        self.roll.canvas.follow = follow                  # hacer zoom no cambia si se sigue o no
        self.sync()

    def sync(self) -> None:
        """Pone el botón como está de verdad el piano roll (sin volver a emitir la señal)."""
        if self.follow_button.isChecked() != self.following:
            self.follow_button.blockSignals(True)
            self.follow_button.setChecked(self.following)
            self.follow_button.blockSignals(False)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel:
            QTimer.singleShot(0, self, self.sync)               # después de que el piano roll procese la rueda
        return False

    def _on_toggled(self, checked: bool) -> None:
        self.roll.set_follow(checked)
