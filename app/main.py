from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

from app.config.logging_setup import install_excepthook, setup_logging
from app.config.settings import settings
from app.gui import app_icon
from app.gui.main_window import MainWindow
from app.gui.theme import apply_theme

log = logging.getLogger(__name__)


class _ErrorBridge(QObject):
    """Lleva un aviso de error desde CUALQUIER hilo al hilo de la interfaz (las señales se encolan)."""

    error = Signal(str, str)


def main() -> int:
    log_path = setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(settings.APP_NAME)
    app_icon.install(app)                          # icono de la ventana y de la barra de tareas (app/gui/app_icon.py)
    log.info("%s arrancando (registro en %s)", settings.APP_NAME, log_path)
    log.info("Tema aplicado: %s", apply_theme(app))

    window = MainWindow()

    # Cualquier excepción no capturada (también las de los slots de Qt y las de hilos de trabajo)
    # queda en el log y se avisa al usuario UNA vez a la vez, en lugar de perderse sin consola.
    bridge = _ErrorBridge()
    showing = {"open": False}

    def show_error(title: str, message: str) -> None:
        if showing["open"]:
            return
        showing["open"] = True
        try:
            QMessageBox.critical(window, title, message)
        finally:
            showing["open"] = False

    bridge.error.connect(show_error)
    install_excepthook(bridge.error.emit)

    window.resize(1000, 650)
    window.show()
    code = app.exec()
    log.info("%s cerrado (código %s)", settings.APP_NAME, code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
