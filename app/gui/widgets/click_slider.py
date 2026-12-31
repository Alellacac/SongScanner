from __future__ import annotations

# Un QSlider normal solo avanza «una página» al hacer clic fuera del tirador; hay que arrastrarlo.
# jump_on_click(slider) hace que el clic lleve el tirador JUSTO a ese punto (y desde ahí se puede seguir
# arrastrando). Funciona con cualquier QSlider del .ui, sin promocionarlo: es un filtro de eventos.

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider


class _JumpToClick(QObject):
    def eventFilter(self, slider: QSlider, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            option = QStyleOptionSlider()
            slider.initStyleOption(option)
            style = slider.style()
            handle = style.subControlRect(QStyle.ComplexControl.CC_Slider, option,
                                          QStyle.SubControl.SC_SliderHandle, slider)
            pos = event.position().toPoint()
            if not handle.contains(pos):                  # clic fuera del tirador: salta ahí
                slider.setValue(value_at(slider, pos.x() if slider.orientation() == Qt.Orientation.Horizontal
                                         else pos.y(), handle))
        return False                                      # QSlider sigue con el clic: empieza a arrastrar desde ahí


def value_at(slider: QSlider, pixel: int, handle=None) -> int:
    """Valor del slider en ese píxel (teniendo en cuenta el tamaño del tirador)."""
    horizontal = slider.orientation() == Qt.Orientation.Horizontal
    span = slider.width() if horizontal else slider.height()
    size = (handle.width() if horizontal else handle.height()) if handle is not None else 0
    return QStyle.sliderValueFromPosition(slider.minimum(), slider.maximum(), max(0, pixel - size // 2),
                                          max(1, span - size), slider.invertedAppearance() if horizontal
                                          else not slider.invertedAppearance())


def jump_on_click(slider: QSlider) -> None:
    jumper = _JumpToClick(slider)                         # hijo del slider: se borra con él
    slider.installEventFilter(jumper)
