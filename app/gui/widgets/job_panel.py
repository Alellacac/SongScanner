from __future__ import annotations

# La ventanita de progreso: NO es un pop-up (no bloquea nada). Flota abajo a la derecha de la ventana
# principal y se puede arrastrar con el ratón. Su aspecto está en ui/job_panel.ui.

import time
from typing import Optional

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtWidgets import QFrame, QWidget

from app.gui import icons
from app.gui.i18n import Retranslatable
from app.gui.jobs import JobManager
from app.gui.theme import theme_manager
from app.gui.ui.ui_job_panel import Ui_JobPanel

MARGIN = 16


def clock(seconds: float) -> str:
    """mm:ss (o h:mm:ss si pasa de una hora)."""
    seconds = max(0, int(round(seconds)))
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60:02d}:{rest % 60:02d}"


class JobPanel(Retranslatable, QFrame):
    def __init__(self, jobs: JobManager, parent: QWidget) -> None:
        super().__init__(parent)
        self.ui = Ui_JobPanel()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        theme_manager().changed.connect(self._on_theme_changed)
        self.jobs = jobs
        self._drag_offset: Optional[QPoint] = None
        self._title = self._step = ""
        self._moved_by_user = False
        self._clock = QTimer(self, interval=1000, timeout=self._tick)
        self._hide_timer = QTimer(self, singleShot=True, interval=5000, timeout=self.hide)

        self.ui.cancelButton.clicked.connect(self._cancel)
        self.ui.hideButton.clicked.connect(self.hide)
        jobs.started.connect(self._on_started)
        jobs.progress.connect(self._on_progress)
        jobs.finished.connect(lambda kind, _r: self._on_end(self.tr("Terminado"), "ready"))
        jobs.failed.connect(lambda kind, msg: self._on_end(self.tr("Error: {0}").format(msg), "error"))
        jobs.cancelled.connect(lambda kind: self._on_end(self.tr("Cancelado"), "error"))
        self.ui.queueLabel.linkActivated.connect(lambda _link: self._clear_queue())
        if getattr(jobs, "queue", None) is not None:
            jobs.queue.changed.connect(self._show_queue)
        self._show_queue()
        self.hide()

    # ------------------------------------------------------------- señales del JobManager

    def _on_started(self, title: str) -> None:
        self._hide_timer.stop()
        self._title = title
        self.ui.jobTitle.setText(title)
        self._set_step(self.tr("Empezando…"))
        self.ui.progressBar.setRange(0, 1000)
        self.ui.progressBar.setValue(0)
        self.ui.cancelButton.setEnabled(True)
        self._clock.start()
        self._tick()
        self.reposition()
        self.show()
        self.raise_()

    def _on_progress(self, fraction: float, message: str) -> None:
        if fraction < 0:
            self.ui.progressBar.setRange(0, 0)              # barra "ocupada" sin porcentaje
        else:
            self.ui.progressBar.setRange(0, 1000)
            self.ui.progressBar.setValue(int(fraction * 1000))
        if message:
            self._set_step(message)

    def _on_end(self, text: str, state: str) -> None:
        self._clock.stop()
        self._tick()
        seconds = int(time.monotonic() - self.jobs.started_at)
        self.ui.elapsedLabel.setText(self.tr("Tiempo total: {0}").format(clock(seconds)))
        self.ui.progressBar.setRange(0, 1000)
        self.ui.progressBar.setValue(1000 if state == "ready" else 0)
        self._set_step(text)
        self.ui.cancelButton.setEnabled(False)
        if not self.queue_text():                          # si queda algo en la cola, empieza enseguida
            self._hide_timer.start()

    def _tick(self) -> None:
        seconds = int(time.monotonic() - self.jobs.started_at)
        text = self.tr("Llevas {0}").format(clock(seconds))
        remaining = self.jobs.remaining_seconds()
        total = self.jobs.remaining_total()
        if remaining is not None and total is not None:            # varios modelos: este y todos
            text += self.tr(" · quedan ≈ {0} de este modelo · ≈ {1} en total").format(clock(remaining), clock(total))
        elif remaining is not None and remaining < 1:                # la cuenta atrás llegó a 0: no inventar más
            text += self.tr(" · terminando…")
        elif remaining is not None:
            text += self.tr(" · quedan ≈ {0}").format(clock(remaining))
        elif self.jobs.is_busy:
            text += self.tr(" · calculando el tiempo que falta…")
        self.ui.elapsedLabel.setText(text)

    def queue_text(self) -> str:
        """«9 canciones pendientes», «1 evaluación pendiente», «3 canciones y 1 evaluación pendientes»…"""
        queue = getattr(self.jobs, "queue", None)
        if queue is None:
            return ""
        from app.gui.jobs import QUEUE_EVALUATE, QUEUE_PROCESS
        songs, evaluations = queue.pending(QUEUE_PROCESS), queue.pending(QUEUE_EVALUATE)
        song_text = self.tr("1 canción") if songs == 1 else self.tr("{0} canciones").format(songs)
        eval_text = self.tr("1 evaluación") if evaluations == 1 else self.tr("{0} evaluaciones").format(evaluations)
        if songs and evaluations:
            return self.tr("{0} y {1} pendientes").format(song_text, eval_text)
        if songs or evaluations:
            single = (songs or evaluations) == 1
            what = song_text if songs else eval_text
            return self.tr("{0} pendiente").format(what) if single else self.tr("{0} pendientes").format(what)
        return ""

    def _show_queue(self) -> None:
        text = self.queue_text()
        label = self.ui.queueLabel
        label.setVisible(bool(text))
        link = self.tr("vaciar la cola")
        label.setText(f'{text} · <a href="clear">{link}</a>' if text else "")
        if text:
            self._hide_timer.stop()                       # mientras quede algo, la ventanita no se esconde
        if self.isVisible():
            self.reposition()

    def _clear_queue(self) -> None:
        from app.gui import dialogs
        queue = getattr(self.jobs, "queue", None)
        if queue is None or not queue.tasks:
            return
        if dialogs.ask(self.window(), self.tr("Vaciar la cola"),
                       self.tr("¿Quitar de la cola lo que está pendiente ({0})?").format(self.queue_text()),
                       self.tr("Lo que está en marcha ahora sigue hasta que acabe (o lo canceles).")):
            queue.clear()

    def _cancel(self) -> None:
        self._set_step(self.tr("Cancelando… (termina el paso en curso)"))
        self.jobs.cancel()

    def _set_step(self, text: str) -> None:
        self._step = text
        self.ui.stepLabel.setText(text)

    def retranslate(self) -> None:
        # retranslateUi pisa el título y el paso con los textos del .ui: se restauran los del trabajo actual
        self.ui.jobTitle.setText(self._title)
        self.ui.stepLabel.setText(self._step)
        self._show_queue()

    # ------------------------------------------------------------- posición y arrastre

    def reposition(self) -> None:
        """Abajo a la derecha, salvo que el usuario la haya movido (entonces solo se mantiene dentro)."""
        self.adjustSize()
        area = self.parentWidget().rect()
        if not self._moved_by_user:
            self.move(area.width() - self.width() - MARGIN, area.height() - self.height() - MARGIN)
        else:
            x = min(max(0, self.x()), area.width() - self.width())
            y = min(max(0, self.y()), area.height() - self.height())
            self.move(x, y)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.position().toPoint()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None:
            self._moved_by_user = True
            self.move(self.mapToParent(event.position().toPoint() - self._drag_offset))
            self.reposition()

    def mouseReleaseEvent(self, _event) -> None:
        self._drag_offset = None

    def show_again(self) -> None:
        if self.jobs.is_busy:
            self.show()
            self.raise_()

    def _on_theme_changed(self) -> None:
        icons.apply_label_icons(self)            # los QLabel con «themeIcon» no se actualizan solos
