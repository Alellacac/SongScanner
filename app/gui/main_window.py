from __future__ import annotations

# Ventana principal: menú lateral + páginas (todo dibujado en ui/main_window.ui) y la ventanita de progreso.
# Aquí solo se CONECTA: cada página tiene su propia lógica en app/gui/pages/.

import logging
from typing import Optional

from PySide6.QtWidgets import QMainWindow

from app.core.audio.audio_engine import AudioEngine
from app.core.processors.separation.registry import release_separators
from app.core.processors.transcription.registry import release_transcribers
from app.core.storage.stem_store import StemStore
from app.gui import dialogs
from app.gui import crash_log, i18n, storage_estimate
from app.gui.input_guard import InputGuard
from app.gui.i18n import Retranslatable
from app.gui.jobs import JobManager
from app.gui.ui.ui_main_window import Ui_MainWindow
from app.gui.widgets.job_panel import JobPanel

log = logging.getLogger(__name__)


class MainWindow(Retranslatable, QMainWindow):
    PAGE_HOME, PAGE_LIBRARY, PAGE_PROCESS, PAGE_EVALUATE, PAGE_PLAYER, PAGE_OPTIONS = range(6)   # orden de contentStack en el .ui

    def __init__(self, engine: Optional[AudioEngine] = None, store: Optional[StemStore] = None) -> None:
        super().__init__()
        crash_log.install()             # si algo falla de verdad, queda escrito en <LOG_DIR>/gui_crash.log
        self.input_guard = InputGuard(self)   # si un arrastre deja el ratón capturado, lo devuelve solo
        i18n.install()                  # idioma del .env (SONGSCANNER_LANGUAGE) ANTES de crear los textos
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.engine = engine or AudioEngine(parent=self)
        self.jobs = JobManager(store, parent=self)
        self.job_panel = JobPanel(self.jobs, self.ui.centralwidget)      # flota encima de todo, abajo a la derecha

        ui = self.ui
        # Las páginas las crea setupUi (están «promocionadas» en el .ui); aquí se les dan sus dependencias
        ui.libraryPage.setup(self.jobs)
        ui.processPage.setup(self.jobs)
        ui.evaluatePage.setup(self.jobs)
        ui.playerPage.setup(self.engine, self.jobs)
        ui.optionsPage.setup(self.jobs)
        ui.contentStack.quiet_pages = {self.PAGE_PLAYER}     # en el reproductor el fondo no se anima
        ui.optionsPage.background_changed.connect(ui.contentStack.set_animated)
        ui.optionsPage.output_device_changed.connect(self.engine.set_output_device)   # salida de audio, al momento
        ui.optionsPage.output_device_changed.connect(ui.homePage.ui.videoPlayer.set_output_device)   # y la del vídeo
        self._wire()
        self.go_to(self.PAGE_HOME)

    def _wire(self) -> None:
        ui = self.ui
        ui.navHomeButton.clicked.connect(lambda: self.go_to(self.PAGE_HOME))
        ui.navLibraryButton.clicked.connect(self.go_to_library)
        ui.navProcessButton.clicked.connect(lambda: self.go_to(self.PAGE_PROCESS))
        ui.navEvaluateButton.clicked.connect(lambda: self.go_to(self.PAGE_EVALUATE))
        ui.navOptionsButton.clicked.connect(lambda: self.go_to(self.PAGE_OPTIONS))
        ui.exitButton.clicked.connect(self.close)

        ui.libraryPage.open_requested.connect(self.open_song)
        ui.playerPage.closed.connect(lambda: self.go_to(self.PAGE_LIBRARY))
        self.jobs.unsaved.changed.connect(ui.libraryPage.refresh)
        ui.processPage.notice.connect(lambda text: self.statusBar().showMessage(text, 6000))
        self.jobs.finished.connect(self._on_job_finished)
        self.jobs.failed.connect(lambda kind, msg: self.statusBar().showMessage(self.tr("Error: {0}").format(msg), 10000))
        self.engine.error.connect(lambda msg: dialogs.warn(self, self.tr("Error de audio"), msg))

    # ------------------------------------------------------------------ navegación

    def go_to(self, page: int) -> None:
        self.ui.contentStack.setCurrentIndex(page)
        buttons = {self.PAGE_HOME: self.ui.navHomeButton, self.PAGE_LIBRARY: self.ui.navLibraryButton,
                   self.PAGE_PLAYER: self.ui.navLibraryButton,          # el reproductor "cuelga" de la biblioteca
                   self.PAGE_PROCESS: self.ui.navProcessButton, self.PAGE_EVALUATE: self.ui.navEvaluateButton,
                   self.PAGE_OPTIONS: self.ui.navOptionsButton}
        buttons[page].setChecked(True)

    def go_to_library(self) -> None:
        """«Biblioteca»: si hay una canción abierta se vuelve a ELLA (sigue sonando); la lista aparece al pulsar
        «Salir de la canción» en el reproductor."""
        self.go_to(self.PAGE_PLAYER if self.ui.playerPage.has_song else self.PAGE_LIBRARY)

    def open_song(self, song, key: str) -> None:
        if self.ui.playerPage.open_song(song, key):
            self.go_to(self.PAGE_PLAYER)

    def _on_job_finished(self, kind: str, result) -> None:
        if kind == "process":
            pending = self.ui.processPage.take_pending()            # ¿se pidió «no guardar»?
            if pending is not None and not pending.keep and not pending.existed:
                self.jobs.unsaved.add(pending.song_id, pending.key, pending.title)
                self.statusBar().showMessage(
                    self.tr("Canción procesada SIN guardar: estará en la Biblioteca hasta que salgas"), 10000)
            else:
                self.statusBar().showMessage(self.tr("Canción procesada: ya está en la Biblioteca"), 8000)
        elif kind == "setup":
            self.statusBar().showMessage(self.tr("{0}: listo").format(result), 6000)

    # ------------------------------------------------------------------ ventana

    def retranslate(self) -> None:
        pass                                            # todos los textos de la ventana vienen del .ui

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.job_panel.reposition()                    # la ventanita sigue en su esquina al cambiar el tamaño

    def _ask_unsaved(self) -> Optional[str]:
        """Al salir con canciones sin guardar: "save", "discard" o None (cancelar la salida)."""
        unsaved = self.jobs.unsaved
        titles = [item.title or item.song_id for item in unsaved.items()]
        listed = "\n".join(f"  • {t}" for t in titles[:8]) + ("\n  …" if len(titles) > 8 else "")
        size = storage_estimate.format_size(unsaved.size())
        return dialogs.ask_save(
            self, self.tr("Tus datos aún no se han guardado"),
            self.tr("Has procesado {0} canción(es) sin guardar. ¿Quieres guardarlas en la biblioteca antes de salir?").format(len(titles)),
            self.tr("{0}\n\nGuardar: se quedan en la biblioteca ({1} en disco).\nNo guardar: se borran ahora y se libera ese espacio.").format(listed, size))

    def closeEvent(self, event) -> None:
        pending = self.job_panel.queue_text()
        if pending and not dialogs.ask(
                self, self.tr("Hay trabajos en la cola"),
                self.tr("{0} en la cola de trabajos. ¿Salir igualmente?").format(pending),
                self.tr("La cola no se guarda: al volver a abrir SongScanner tendrás que pedirlos otra vez.")):
            event.ignore()
            return
        if self.jobs.is_busy and not dialogs.ask(
                self, self.tr("Hay un trabajo en curso"),
                self.tr("«{0}» todavía no ha terminado. ¿Salir igualmente?").format(self.jobs.title),
                self.tr("Se cancelará; lo ya calculado se reutilizará la próxima vez.")):
            event.ignore()
            return
        unsaved = self.jobs.unsaved
        answer = "save"
        if unsaved.items():                            # canciones procesadas con «Guardar» desmarcado
            answer = self._ask_unsaved()
            if answer is None:
                event.ignore()                         # Cancelar: no se sale
                return
        self.jobs.queue.clear()                        # que no empiece nada más mientras se cierra
        self.jobs.shutdown()                           # cancela y espera a los hilos de trabajo
        self.engine.close()
        if answer == "save":
            unsaved.keep_all()
        else:
            unsaved.discard_all()                      # después de cerrar el audio: ya no hay archivos en uso
        release_separators()
        release_transcribers()
        super().closeEvent(event)
