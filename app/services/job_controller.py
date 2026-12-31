from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

log = logging.getLogger(__name__)

# work(progress, is_cancelled) -> resultado
Work = Callable[[Callable[[float, str], None], Callable[[], bool]], Any]


class _Task(QRunnable):
    def __init__(self, controller: "JobController", name: str, work: Work):
        super().__init__()
        self._c, self._name, self._work = controller, name, work

    def run(self) -> None:                                  # se ejecuta en un hilo del pool
        c = self._c
        try:
            result = self._work(lambda fraction, message: c.progress.emit(fraction, message), c._cancel.is_set)
        except c.CANCELLED_EXCEPTIONS:
            c.cancelled.emit()
        except Exception as exc:                            # nunca debe escapar una excepción del hilo
            log.exception("%s falló", self._name)
            c.failed.emit(str(exc) or type(exc).__name__)
        else:
            c.finished.emit(result)


class JobController(QObject):
    # Base comun de los trabajos pesados en segundo plano (separar, transcribir...), para no
    # bloquear la interfaz. Vive en el hilo principal; sus señales llegan al hilo
    # principal aunque se emitan desde el hilo de trabajo (Qt las encola).
    #
    #    controller.progress.connect(...)    # (fracción 0..1, mensaje)
    #    controller.finished.connect(...)    # resultado del trabajo
    #    controller.failed.connect(...)      # str
    #    controller.cancelled.connect(...)
    #
    # Una subclase define CANCELLED_EXCEPTIONS (qué excepción significa "cancelado") y un método
    # `start(...)` que llama a `_submit(nombre, trabajo)`.


    CANCELLED_EXCEPTIONS: tuple[type[BaseException], ...] = ()

    progress = Signal(float, str)
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)             # un trabajo a la vez: PyTorch/ONNX ya usan todos los núcleos
        self._cancel = threading.Event()
        self._running = False
        self._task: Optional[_Task] = None

        # Estas conexiones se hacen primero, así `_running` ya es False cuando
        # se ejecuten los slots del usuario (que pueden lanzar otro trabajo).
        self.finished.connect(self._done)
        self.failed.connect(self._done)
        self.cancelled.connect(self._done)

    @property
    def is_running(self) -> bool:
        return self._running

    def _submit(self, name: str, work: Work) -> bool:
        # False si ya hay un trabajo en curso.
        if self._running:
            return False
        self._running = True
        self._cancel.clear()
        self._task = _Task(self, name, work)
        self._pool.start(self._task)
        return True

    def cancel(self) -> None:
        self._cancel.set()

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        # Cancela y espera (hasta `timeout_ms`) a que el hilo de trabajo termine. Llamar al cerrar la
        # aplicación: si no, el proceso puede quedarse colgado hasta que acabe el trabajo.
        # Devuelve False si el hilo no terminó a tiempo.

        self.cancel()
        finished = self._pool.waitForDone(timeout_ms)
        if finished:                       # `_running` lo limpia una señal encolada que al cerrar ya no se procesa
            self._running = False
            self._task = None
        return finished

    def _done(self, *_args) -> None:
        self._running = False
        self._task = None
