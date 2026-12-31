from __future__ import annotations

# Vigilante del ratón.
#
# Al arrastrar un QDockWidget, Qt «captura» el ratón (todos los clics van a ese dock) hasta que se suelta
# el botón. Si ese «soltar» se pierde por el camino —pasa a veces en Windows al sacar o recolocar un dock
# mientras la ventana cambia de padre—, la captura se queda puesta para siempre: el teclado sigue
# funcionando (Espacio pausa la música) pero ningún clic llega a su sitio.
#
# Este módulo lo detecta y lo deshace solo:
#   · cada CHECK_MS mira si algún widget tiene el ratón capturado SIN ningún botón físico pulsado;
#   · si lo ve dos veces seguidas, le entrega el «soltar» que nunca recibió (así el dock termina su
#     arrastre con normalidad) y, si hace falta, libera la captura a la fuerza;
#   · lo anota en gui_crash.log, para saber qué widget fue.
#
# recover() hace lo mismo a mano (lo llama «Restablecer layout», Ctrl+R, que funciona con el teclado).

import logging
import sys
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QMouseEvent
from PySide6.QtWidgets import QApplication, QRubberBand, QWidget

from app.gui import crash_log

log = logging.getLogger("songscanner.gui.input")

CHECK_MS = 400                         # cada cuánto se comprueba
STRIKES = 2                            # comprobaciones seguidas «mal» antes de actuar (≈ 0,8 s)


def buttons_down() -> bool:
    """¿Hay algún botón del ratón pulsado FÍSICAMENTE ahora mismo?"""
    if sys.platform == "win32":
        try:
            import ctypes
            state = ctypes.windll.user32.GetAsyncKeyState
            return any(state(key) & 0x8000 for key in (0x01, 0x02, 0x04))      # izquierdo, derecho, central
        except Exception:                # pragma: no cover - solo si falla ctypes
            pass
    return QGuiApplication.mouseButtons() != Qt.MouseButton.NoButton


def _describe(widget: Optional[QWidget]) -> str:
    if widget is None:
        return "ninguno"
    return f"{type(widget).__name__} «{widget.objectName()}»"


def _stuck_widget() -> Optional[QWidget]:
    """El widget que tiene el ratón capturado sin motivo (None = todo normal)."""
    if QApplication.activePopupWidget() is not None:
        return None                      # un menú o un desplegable abierto captura el ratón: es lo correcto
    return QWidget.mouseGrabber()


def recover(reason: str = "manual") -> bool:
    """Devuelve el ratón a la aplicación. True si había algo atascado."""
    grabber = QWidget.mouseGrabber()
    found = grabber is not None
    if grabber is not None:
        message = f"Ratón atascado ({reason}): lo tenía capturado {_describe(grabber)}. Se libera."
        log.warning(message)
        crash_log.note(message)          # queda en gui_crash.log: así se sabe qué widget fue
        try:
            # 1) El «soltar» que no llegó: el dock cierra su arrastre como si lo hubieras soltado ahí.
            position = QCursor.pos()
            release = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(grabber.mapFromGlobal(position)),
                                  QPointF(position), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton,
                                  Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(grabber, release)
        except RuntimeError:             # el widget ya no existe en C++
            pass
        still = QWidget.mouseGrabber()
        if still is not None:            # 2) sigue capturado: a la fuerza
            try:
                still.releaseMouse()
            except RuntimeError:
                pass
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, QRubberBand) and widget.isVisible():
            widget.hide()                # el recuadro azul de «suelta aquí», si se quedó pintado
            found = True
    if sys.platform == "win32" and not buttons_down() and QApplication.activePopupWidget() is None:
        try:
            import ctypes
            if ctypes.windll.user32.GetCapture():
                ctypes.windll.user32.ReleaseCapture()      # la captura a nivel de Windows
                found = True
        except Exception:                # pragma: no cover
            pass
    return found


class InputGuard(QObject):
    """Comprueba periódicamente que el ratón no se ha quedado capturado. Uno por aplicación."""

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._strikes = 0
        self.recoveries = 0              # cuántas veces ha tenido que actuar (para tests y diagnóstico)
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_MS)
        self._timer.timeout.connect(self.check)
        self._timer.start()

    def check(self) -> bool:
        """Una comprobación. True si ha tenido que recuperar el ratón."""
        if buttons_down() or _stuck_widget() is None:
            self._strikes = 0            # arrastrando de verdad, o nada capturado: todo bien
            return False
        self._strikes += 1
        if self._strikes < STRIKES:
            return False
        self._strikes = 0
        self.recoveries += 1
        recover("automático")
        return True

    def stop(self) -> None:
        self._timer.stop()
