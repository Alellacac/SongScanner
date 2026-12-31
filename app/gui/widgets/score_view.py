from __future__ import annotations

# Zoom de la partitura. La partitura del backend se dibuja una vez como imagen (score_render.py); aquí solo
# se ESCALA esa imagen, así que acercar y alejar es instantáneo y no vuelve a calcular nada.
#
#   · botones + / − (los mismos de zoom del piano roll), Ctrl + rueda sobre la partitura
#   · el botón «100 %» enseña el tamaño actual; al pulsarlo, la partitura se ajusta al ancho de la pista
#   · al cambiar el zoom se mantiene la zona que estabas mirando
#   · la primera vez que se abre, si la partitura es más ancha que la pista, se ajusta al ancho

from typing import Optional

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QAbstractButton, QLabel, QScrollArea

ZOOM_STEP = 1.25
MIN_ZOOM, MAX_ZOOM = 0.2, 4.0
FIT_MARGIN = 24                        # píxeles que se dejan libres al ajustar al ancho


class ScoreZoom(QObject):
    def __init__(self, scroll: QScrollArea, label: QLabel, fit_button: Optional[QAbstractButton] = None,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent or label)
        self.scroll, self.label, self.fit_button = scroll, label, fit_button
        self._image: Optional[QImage] = None
        self.factor = 1.0
        self._shown_once = False
        scroll.viewport().installEventFilter(self)       # Ctrl + rueda
        label.installEventFilter(self)
        if fit_button is not None:
            fit_button.clicked.connect(self.fit_width)
        self._show_factor()

    # ------------------------------------------------------------------ imagen

    @property
    def has_image(self) -> bool:
        return self._image is not None and not self._image.isNull()

    def set_image(self, image: Optional[QImage]) -> None:
        """Nueva partitura. La primera se ajusta al ancho si no cabe; después se conserva el zoom que tenías."""
        first = not self._shown_once
        self._image = image if image is not None and not image.isNull() else None
        self._apply(keep_view=False)
        if first and self.has_image:
            self._shown_once = True
            self._fit_if_wider()

    def _fit_if_wider(self, tries: int = 20) -> None:
        width = self.scroll.viewport().width()
        if not self.scroll.isVisible() or width < 100:    # aún sin tamaño real (página oculta): se espera
            if tries > 0:
                QTimer.singleShot(50, self, lambda: self._fit_if_wider(tries - 1))
            return
        if self.has_image and self._image.width() > width - FIT_MARGIN:
            self.fit_width()

    def clear(self) -> None:
        self._image = None
        self.label.clear()

    # ------------------------------------------------------------------ zoom

    def zoom(self, factor: float) -> None:
        self.set_factor(self.factor * factor)

    def set_factor(self, factor: float) -> None:
        factor = min(MAX_ZOOM, max(MIN_ZOOM, float(factor)))
        if abs(factor - self.factor) < 1e-6:
            self._show_factor()
            return
        self.factor = factor
        self._apply(keep_view=True)

    def fit_width(self) -> None:
        """Ajusta la partitura al ancho visible."""
        if not self.has_image:
            return
        available = max(50, self.scroll.viewport().width() - FIT_MARGIN)
        self.set_factor(available / self._image.width())

    def _apply(self, keep_view: bool) -> None:
        self._show_factor()
        if not self.has_image:
            return
        bars = (self.scroll.horizontalScrollBar(), self.scroll.verticalScrollBar())
        ratios = [bar.value() / bar.maximum() if bar.maximum() else 0.0 for bar in bars]
        width = max(1, round(self._image.width() * self.factor))
        scaled = self._image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        self.label.setPixmap(QPixmap.fromImage(scaled))
        if keep_view:                                     # la misma zona a la vista (cuando Qt recoloque el scroll)
            QTimer.singleShot(0, self, lambda: [bar.setValue(round(r * bar.maximum())) for bar, r in zip(bars, ratios)])

    def _show_factor(self) -> None:
        if self.fit_button is not None:
            self.fit_button.setText(f"{round(self.factor * 100)} %")

    # ------------------------------------------------------------------ Ctrl + rueda

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            steps = event.angleDelta().y() / 120
            if steps:
                self.zoom(ZOOM_STEP ** steps)
            return True                                    # no desplaza: solo hace zoom
        return False
