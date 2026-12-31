from __future__ import annotations

# Registro de fallos de la interfaz, para poder diagnosticar un cierre inesperado:
#   <LOG_DIR>/gui_crash.log
#     * fallos graves del intérprete (segmentation fault, bloqueo de Qt…): los escribe `faulthandler` con la
#       pila de todos los hilos en el momento del fallo;
#     * excepciones de Python que nadie capturó (se registran y la aplicación SIGUE abierta);
#     * avisos y errores que emite Qt.
# Si la aplicación se cierra sola, ese archivo dice dónde estaba.

import faulthandler
import logging
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

log = logging.getLogger("songscanner.gui")
_file = None                      # se mantiene abierto: faulthandler escribe en él en el momento del fallo
_path: Optional[Path] = None


def crash_log_path() -> Optional[Path]:
    return _path


def _write(text: str) -> None:
    if _file is not None:
        try:
            _file.write(text.rstrip() + "\n")
            _file.flush()
        except OSError:
            pass


def note(text: str) -> None:
    """Apunta una línea de diagnóstico (p. ej. «ratón atascado: lo tenía el dock X»)."""
    _write(f"[aviso] {text}")


def _excepthook(kind, value, trace) -> None:
    text = "".join(traceback.format_exception(kind, value, trace))
    _write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Excepción no capturada:\n{text}")
    log.error("Excepción no capturada en la interfaz:\n%s", text)


def _qt_message(kind, context, message) -> None:
    if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
        _write(f"[{time.strftime('%H:%M:%S')}] Qt: {message}")
    if kind in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
        log.error("Qt: %s", message)


def install(folder: Optional[Path] = None) -> Optional[Path]:
    """Activa el registro (una sola vez). Devuelve la ruta del archivo, o None si no se pudo crear."""
    global _file, _path
    if _file is not None:
        return _path
    try:
        if folder is None:
            from app.config.settings import settings
            folder = settings.LOG_DIR
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        _path = folder / "gui_crash.log"
        if _path.is_file() and _path.stat().st_size > 2_000_000:       # que no crezca sin límite
            _path.unlink()
        _file = open(_path, "a", encoding="utf-8")
    except OSError:
        _file, _path = None, None
        return None
    _write(f"\n===== SongScanner iniciado {time.strftime('%Y-%m-%d %H:%M:%S')} =====")
    faulthandler.enable(file=_file, all_threads=True)
    sys.excepthook = _excepthook
    threading.excepthook = lambda args: _excepthook(args.exc_type, args.exc_value, args.exc_traceback)
    qInstallMessageHandler(_qt_message)
    return _path
