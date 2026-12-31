from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable, Optional

from app.config.settings import settings

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"
_OURS = "_songscanner_handler"
log = logging.getLogger(__name__)


def setup_logging(
        level: str | int | None = None,
        log_dir: Optional[Path] = None,
        console: bool = False,
) -> Optional[Path]:
    """
    Configura el registro de la aplicación (todos los módulos usan logging.getLogger(__name__),
    es decir, cuelgan de "app"): archivo rotativo (1 MB x 4) y, opcionalmente, la consola.
    Devuelve la ruta del archivo, o None si no se pudo crear (nunca impide arrancar la app).
    Se puede llamar varias veces: no duplica los manejadores.

    Por qué importa: la app empaquetada de la GUI no tiene consola; sin archivo de log,
    un error de un usuario es imposible de diagnosticar.
    """
    logger = logging.getLogger("app")
    resolved = level if level is not None else settings.LOG_LEVEL
    logger.setLevel(resolved.upper() if isinstance(resolved, str) else resolved)

    for handler in list(logger.handlers):                    # quita los de una llamada anterior
        if getattr(handler, _OURS, False):
            logger.removeHandler(handler)
            handler.close()

    formatter = logging.Formatter(LOG_FORMAT)
    path: Optional[Path] = None

    directory = Path(log_dir) if log_dir else settings.LOG_DIR
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "songscanner.log"
        file_handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        file_handler.setFormatter(formatter)
        setattr(file_handler, _OURS, True)
        logger.addHandler(file_handler)
    except OSError as exc:
        path = None
        print(f"AVISO: no se puede escribir el log en {directory}: {exc}", file=sys.stderr)

    if console:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(formatter)
        setattr(stream, _OURS, True)
        logger.addHandler(stream)

    return path


def install_excepthook(on_error: Optional[Callable[[str, str], None]] = None) -> None:
    """
    Registra TODA excepción no capturada (hilo principal, hilos de trabajo y slots de Qt) en el log.
    `on_error(título, mensaje)` permite además avisar al usuario (en la GUI, con un diálogo).
    """
    previous = sys.excepthook

    def hook(exc_type, exc, tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            previous(exc_type, exc, tb)
            return
        log.critical("Excepción no capturada", exc_info=(exc_type, exc, tb))
        if on_error is None:
            previous(exc_type, exc, tb)
            return
        try:
            on_error("Error inesperado", f"{exc_type.__name__}: {exc}\n\nDetalles en el archivo de registro.")
        except Exception:                                    # el aviso nunca debe causar otro error
            pass

    sys.excepthook = hook
    threading.excepthook = lambda args: hook(args.exc_type, args.exc_value, args.exc_traceback)
