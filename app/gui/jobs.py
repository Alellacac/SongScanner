from __future__ import annotations

# Todo el trabajo pesado de la interfaz pasa por aquí, para que la ventana NUNCA se bloquee:
#
#   * Trabajos PESADOS (separar, transcribir, evaluar, instalar/descargar): uno a la vez. Usan los
#     controladores que ya existen en app/services (SeparationController, TranscriptionController,
#     AnalysisController), que ejecutan en otro hilo y avisan con señales.
#   * Trabajos LIGEROS (preparar el sintetizador, analizar las notas de la canción abierta): van en otra
#     cola, así puedes escuchar/explorar una canción mientras se separa otra.
#
# La ventanita de progreso (widgets/job_panel.py) solo escucha las señales de JobManager.
#
# COLA (JobQueue, jobs.queue): procesar y evaluar se pueden pedir aunque haya algo en marcha; se guardan en orden
# y cada uno empieza solo cuando acaba el anterior, con su flujo normal (lo que falte se pregunta e instala, la
# pregunta de guardar, etc.). Un flujo de varios pasos (Evaluar: medir → preguntar → evaluar modelo a modelo)
# «retiene» la cola (hold/release) para que el siguiente no se cuele en los huecos entre sus trabajos.

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

from app.core.processors.separation.base import Separator
from app.gui.eta import Eta
from app.core.processors.transcription.base import Transcriber
from app.core.storage.stem_store import StemStore
from app.core.storage.transcription_store import TranscriptionStore
from app.gui.unsaved import UnsavedResults
from app.services.analysis_controller import AnalysisController
from app.services.job_controller import JobController
from app.services.separation_controller import SeparationController
from app.services.separation_service import SeparationService
from app.services.transcription_controller import TranscriptionController
from app.services.transcription_service import TranscriptionService

log = logging.getLogger(__name__)


class SetupCancelled(Exception):
    """Se lanza dentro de una instalación/descarga cuando el usuario pulsa Cancelar."""


class SetupController(JobController):
    # Instalaciones y descargas (pip, pesos de los modelos, FluidSynth, SoundFont) en segundo plano.
    # Sigue el patrón documentado en JobController: una subclase con su `start` que llama a `_submit`.
    CANCELLED_EXCEPTIONS = (SetupCancelled,)

    def start(self, name: str, work: Callable[[Callable[[float, str], None], Callable[[], bool]], Any]) -> bool:
        return self._submit(name, work)


# ------------------------------------------------------------------------------------- ligeros

class _LightTask(QRunnable):
    def __init__(self, runner: "LightRunner", token: int, work: Callable[[], Any]):
        super().__init__()
        self._runner, self._token, self._work = runner, token, work

    def run(self) -> None:
        try:
            result = self._work()
        except Exception as exc:                       # nunca dejar escapar una excepción de un hilo
            log.exception("Trabajo ligero falló")
            self._runner._failed.emit(self._token, str(exc) or type(exc).__name__)
        else:
            self._runner._done.emit(self._token, result)


class LightRunner(QObject):
    """Cola de tareas cortas en un hilo aparte. `run(trabajo, al_terminar, al_fallar)`; los callbacks van en el hilo de la UI."""

    _done = Signal(int, object)
    _failed = Signal(int, str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)                # QThreadPool ya hace de cola: van de una en una
        self._callbacks: dict[int, tuple[Callable, Optional[Callable]]] = {}
        self._next = 0
        self._done.connect(self._on_done)
        self._failed.connect(self._on_failed)

    def run(self, work: Callable[[], Any], on_done: Callable[[Any], None],
            on_error: Optional[Callable[[str], None]] = None) -> None:
        self._next += 1
        self._callbacks[self._next] = (on_done, on_error)
        self._pool.start(_LightTask(self, self._next, work))

    def _on_done(self, token: int, result) -> None:
        on_done, _ = self._callbacks.pop(token, (None, None))
        if on_done:
            on_done(result)

    def _on_failed(self, token: int, message: str) -> None:
        _, on_error = self._callbacks.pop(token, (None, None))
        if on_error:
            on_error(message)

    def shutdown(self, timeout_ms: int = 3000) -> None:
        self._pool.waitForDone(timeout_ms)


# ------------------------------------------------------------------------------------- cola

QUEUE_PROCESS, QUEUE_EVALUATE = "process", "evaluate"


@dataclass
class QueuedTask:
    """Algo pedido que espera su turno. `start()` hace TODO su flujo (preguntas, instalar, lanzar el trabajo)."""
    kind: str                                 # QUEUE_PROCESS o QUEUE_EVALUATE
    title: str
    start: Callable[[], None]
    group: object = None                      # p. ej. la tanda de canciones elegidas a la vez (para cancelarla entera)
    payload: object = None                    # lo que trae (p. ej. la ruta de la canción), para quien la consulte


class JobQueue(QObject):
    """Cola de trabajos pesados pedidos mientras había otro en marcha. Empieza el siguiente cuando el JobManager
    queda libre y nadie retiene la cola."""

    changed = Signal()                        # se ha añadido, empezado o quitado algo

    def __init__(self, jobs: "JobManager") -> None:
        super().__init__(jobs if isinstance(jobs, QObject) else None)
        self._jobs = jobs
        self._tasks: list[QueuedTask] = []
        self._holds: set[str] = set()
        self._scheduled = False
        jobs.busy_changed.connect(lambda busy: None if busy else self._schedule())

    @property
    def tasks(self) -> list[QueuedTask]:
        return list(self._tasks)

    def pending(self, kind: Optional[str] = None) -> int:
        return sum(1 for t in self._tasks if kind is None or t.kind == kind)

    @property
    def is_idle(self) -> bool:
        """¿Se puede empezar algo YA? (ningún trabajo en marcha y ningún flujo a medias)."""
        return not self._jobs.is_busy and not self._holds

    def submit(self, task: QueuedTask) -> bool:
        """Lo empieza ya si no hay nada en marcha ni en cola (devuelve True); si no, a la cola (False)."""
        if self.is_idle and not self._tasks:
            task.start()
            self._schedule()                  # por si su flujo acabó sin lanzar nada (Cancelar en una pregunta)
            return True
        self._tasks.append(task)
        self.changed.emit()
        return False

    def submit_many(self, tasks: list[QueuedTask]) -> bool:
        """Varias a la vez (una tanda). Si no hay nada en marcha, las demás entran en la cola ANTES de empezar la
        primera: así su flujo ya las ve (p. ej. la pregunta de guardar cuenta toda la tanda)."""
        if not tasks:
            return False
        if self.is_idle and not self._tasks:
            self._tasks.extend(tasks[1:])
            if len(tasks) > 1:
                self.changed.emit()
            tasks[0].start()
            self._schedule()
            return True
        self._tasks.extend(tasks)
        self.changed.emit()
        return False

    def add(self, task: QueuedTask) -> None:
        """Siempre a la cola (al final), aunque no haya nada en marcha: empieza en cuanto le toque."""
        self._tasks.append(task)
        self.changed.emit()
        self._schedule()

    def remove_group(self, group: object) -> int:
        """Quita de la cola todo lo de una tanda (p. ej. al cancelar la pregunta de guardar). Devuelve cuántos."""
        before = len(self._tasks)
        self._tasks = [t for t in self._tasks if group is None or t.group is not group]
        if len(self._tasks) != before:
            self.changed.emit()
        return before - len(self._tasks)

    def clear(self) -> None:
        if self._tasks:
            self._tasks.clear()
            self.changed.emit()

    def hold(self, owner: str) -> None:
        """Un flujo de varios pasos está en marcha: que no empiece el siguiente entre sus trabajos."""
        self._holds.add(owner)

    def release(self, owner: str) -> None:
        if owner in self._holds:
            self._holds.discard(owner)
            self._schedule()

    def _schedule(self) -> None:
        # Diferido: al acabar un trabajo, primero se ejecutan sus callbacks (p. ej. reanudar tras instalar), que
        # pueden lanzar el trabajo siguiente del MISMO flujo; solo si después sigue todo libre, empieza otro.
        if not self._scheduled:
            self._scheduled = True
            QTimer.singleShot(0, self, self._advance)

    def _advance(self) -> None:
        self._scheduled = False
        if not self._tasks or not self.is_idle:
            return
        task = self._tasks.pop(0)
        self.changed.emit()
        try:
            task.start()
        except Exception:                     # un fallo en un flujo no debe parar la cola
            log.exception("No se pudo empezar «%s» de la cola", task.title)
        self._schedule()                      # si no ha lanzado nada (Cancelar), sigue con el siguiente


# ------------------------------------------------------------------------------------- pesados

SEPARATION_SHARE = 0.8                      # al procesar con transcripción, la separación es ~80 % de la barra


class JobManager(QObject):
    started = Signal(str)                     # título del trabajo
    progress = Signal(float, str)             # fracción 0..1 (negativa = sin porcentaje), mensaje
    finished = Signal(str, object)            # tipo ("process", "transcribe", "estimate", "benchmark", "setup"), resultado
    failed = Signal(str, str)                 # tipo, mensaje
    cancelled = Signal(str)                   # tipo
    busy_changed = Signal(bool)
    library_changed = Signal()                # hay separaciones o transcripciones nuevas en disco

    def __init__(self, store: Optional[StemStore] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.store = store or StemStore()
        self.transcription_store = TranscriptionStore(self.store.root)
        self.separation = SeparationController(SeparationService(self.store), self)
        self.transcription = TranscriptionController(TranscriptionService(self.store, self.transcription_store), self)
        self.analysis = AnalysisController(parent=self)
        self.setup = SetupController(self)
        self.light = LightRunner(self)
        self.unsaved = UnsavedResults(self.store, self.transcription_store, self)    # procesados «sin guardar»
        self.queue = JobQueue(self)                                                  # lo pedido mientras había algo en marcha

        self._kind: Optional[str] = None
        self._title = ""
        self._step = ""
        self._pending: Optional[tuple[Path, Transcriber]] = None      # transcribir tras separar
        self._on_success: Optional[Callable[[Any], None]] = None
        self.started_at = 0.0
        self.expected_seconds: Optional[float] = None    # duración prevista (historial o estimación): la usa la ventanita
        self.after_seconds: Optional[float] = None       # lo previsto para los trabajos que vienen DESPUÉS (otros modelos)
        self.fraction = -1.0                              # progreso global 0..1 del trabajo (negativo = desconocido)
        self._span = (0.0, 1.0)                           # qué parte de la barra ocupa el paso actual
        self._eta = Eta()                                 # tiempo que falta (app/gui/eta.py)

        for controller in (self.separation, self.transcription, self.analysis, self.setup):
            controller.progress.connect(self._on_progress)
            controller.failed.connect(self._on_failed)
            controller.cancelled.connect(self._on_cancelled)
        self.separation.finished.connect(self._on_separated)
        self.transcription.finished.connect(self._on_transcribed)
        self.analysis.finished.connect(self._finish)
        self.setup.finished.connect(self._finish)

    # ------------------------------------------------------------------ estado

    @property
    def is_busy(self) -> bool:
        return self._kind is not None

    @property
    def kind(self) -> Optional[str]:
        return self._kind

    @property
    def title(self) -> str:
        return self._title

    def _begin(self, kind: str, title: str, step: str = "") -> bool:
        if self._kind is not None:
            return False
        self._kind, self._title, self._step = kind, title, step
        self.started_at = time.monotonic()
        self.expected_seconds, self.after_seconds, self.fraction, self._span = None, None, -1.0, (0.0, 1.0)
        self._eta.reset()
        self.started.emit(title)
        self.busy_changed.emit(True)
        return True

    def _end(self) -> None:
        self._kind, self._pending, self._on_success, self._step = None, None, None, ""
        self.busy_changed.emit(False)

    # ------------------------------------------------------------------ lanzar

    def process(self, song_path: Path, separator: Separator, transcriber: Optional[Transcriber], title: str) -> bool:
        """Separa y, si hay transcriptor, transcribe después (dos pasos seguidos, sin intervención)."""
        step = self.tr("Paso 1/2 · Separación") if transcriber else self.tr("Separación")
        if not self._begin("process", self.tr("Procesando «{0}»").format(title), step):
            return False
        self._pending = (song_path, transcriber) if transcriber else None
        self._span = (0.0, SEPARATION_SHARE) if transcriber else (0.0, 1.0)
        if not self.separation.start(song_path, separator):
            self._end()
            return False
        return True

    def transcribe(self, song_path: Path, transcriber: Transcriber, separator_key: str, title: str) -> bool:
        if not self._begin("transcribe", self.tr("Transcribiendo «{0}»").format(title), self.tr("Transcripción")):
            return False
        if not self.transcription.start(song_path, transcriber, separator_key=separator_key):
            self._end()
            return False
        return True

    def estimate(self, dataset: Path, separator: Separator, limit: Optional[int]) -> bool:
        if not self._begin("estimate", self.tr("Midiendo la velocidad del equipo"),
                           self.tr("Estimación (20 s de la primera canción)")):
            return False
        return self.analysis.start_estimate(dataset, separator, limit) or (self._end() or False)

    def benchmark(self, dataset: Path, separator: Separator, limit: Optional[int], use_museval: bool,
                  stage: str = "") -> bool:
        """`stage` = «modelo 2 de 3» cuando se evalúan varios seguidos (sale en el título de la ventanita)."""
        title = self.tr("Evaluando {0}").format(separator.display_name)
        if stage:
            title = f"{title} · {stage}"
        if not self._begin("benchmark", title, self.tr("Evaluación contra ground truth")):
            return False
        return self.analysis.start_benchmark(dataset, separator, limit, use_museval) or (self._end() or False)

    def run_setup(self, title: str, work, on_success: Optional[Callable[[Any], None]] = None) -> bool:
        """Instalación o descarga. `work(progress, is_cancelled)`. `on_success(resultado)` p. ej. reanuda lo que se pidió."""
        if not self._begin("setup", title, self.tr("Preparando")):
            return False
        self._on_success = on_success
        # algunas descargas informan progress(None, ...) (sin porcentaje): la señal necesita un float
        safe = lambda progress, cancelled: work(lambda f, m: progress(-1.0 if f is None else float(f), m), cancelled)
        if not self.setup.start(title, safe):
            self._end()
            return False
        return True

    def cancel(self) -> None:
        for controller in (self.separation, self.transcription, self.analysis, self.setup):
            controller.cancel()

    def shutdown(self) -> None:
        for controller in (self.separation, self.transcription, self.analysis, self.setup):
            controller.shutdown()
        self.light.shutdown()

    # ------------------------------------------------------------------ señales de los controladores

    def _on_progress(self, fraction: float, message: str) -> None:
        text = f"{self._step} · {message}" if self._step and message else (message or self._step)
        if fraction is None or fraction < 0:
            self.progress.emit(-1.0, text)
            return
        start, width = self._span                        # con dos pasos, la barra va de 0 a 1 una sola vez
        self.fraction = start + width * max(0.0, min(1.0, float(fraction)))
        self._eta.update(self.fraction)
        self.progress.emit(self.fraction, text)

    def remaining_total(self) -> Optional[float]:
        """Lo que falta de este trabajo + lo previsto para los siguientes (None si no hay siguientes)."""
        if self.after_seconds is None:
            return None
        current = self.remaining_seconds()
        return (current or 0.0) + self.after_seconds

    def remaining_seconds(self) -> Optional[float]:
        """Tiempo que falta, estimado (ver app/gui/eta.py): cuenta atrás entre avisos de progreso, con el ritmo real
        medido desde el primer aviso y la previsión (historial / estimación) mientras no hay ritmo propio."""
        if self._kind is None:
            return None
        return self._eta.remaining(self.expected_seconds)

    def _on_separated(self, report) -> None:
        if self._pending is None:
            self.library_changed.emit()
            self._finish(report)
            return
        song_path, transcriber = self._pending
        self._pending = None
        self._step = self.tr("Paso 2/2 · Transcripción")
        self._span = (SEPARATION_SHARE, 1.0 - SEPARATION_SHARE)
        self.library_changed.emit()
        if not self.transcription.start(song_path, transcriber, separator_key=report.separator_key):
            self._finish(report)

    def _on_transcribed(self, report) -> None:
        self.library_changed.emit()
        self._finish(report)

    def _finish(self, result) -> None:
        kind, callback = self._kind or "", self._on_success
        self._end()
        self.finished.emit(kind, result)
        if callback:
            callback(result)

    def _on_failed(self, message: str) -> None:
        kind = self._kind or ""
        self._end()
        self.failed.emit(kind, message)

    def _on_cancelled(self) -> None:
        kind = self._kind or ""
        self._end()
        self.cancelled.emit(kind)
