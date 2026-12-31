from __future__ import annotations

# QApplication para dibujar imágenes (piano roll, partituras) fuera de la ventana: terminal y tests.
# Los widgets de Qt necesitan una QApplication; una QCoreApplication (la que usaba la terminal) no sirve.

import os
import sys


def ensure_qt_app():
    """Devuelve la aplicación Qt existente o crea una QApplication. Sin pantalla (Linux sin DISPLAY) usa 'offscreen'."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY") and not sys.platform.startswith(("win", "darwin")):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        return QApplication(sys.argv[:1])
    if not isinstance(app, QApplication):
        raise RuntimeError("Ya hay una QCoreApplication sin soporte de widgets; no se pueden dibujar imágenes.")
    return app
