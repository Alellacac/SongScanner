from __future__ import annotations

# Procesar: 1) canción(es)  2) separador (+ modelo de SCNet o instrumentos de Mega 53)  3) transcriptor.
#
# Se pueden elegir VARIAS canciones (o una carpeta entera): cada una va a la cola de trabajos (jobs.queue) con
# la configuración elegida al pulsar «Procesar» (una «tanda»), y se procesan una tras otra. Si ya hay algo en
# marcha, el botón dice «Añadir a la cola». Cuando a una canción le toca su turno pasa por el flujo de siempre:
# si falta algo (paquete, pesos) se pregunta, se instala en segundo plano y se reanuda sola; y se pregunta si
# guardar (UNA vez por tanda, con lo que ocupan todas las que quedan de ella).

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QObject, Signal
from PySide6.QtWidgets import QWidget

from app.core.storage.stem_store import compute_song_id, separator_key
from app.config import distribution
from app.gui import catalog_ui, dialogs, icons, storage_estimate
from app.gui.process_presets import PRESETS, preset
from app.gui.i18n import Retranslatable
from app.gui.theme import align_forms, repolish, theme_manager
from app.gui.ui.ui_process_page import Ui_ProcessPage
from app.gui.jobs import QUEUE_PROCESS, QueuedTask
from app.gui.widgets.chain_editor import ChainSpec, ensure_chain_ready
from app.gui.widgets.steps import Steps
from app.gui.widgets.job_panel import clock
from app.services.library_service import LibraryService


MAX_FOLDER_SONGS = 500                  # tope del desplegable «De la última carpeta»
PREF_SAVE = "process_save"             # última respuesta (Guardar / No guardar): es el botón por defecto la próxima vez
PREF_SPEED = "speed/process"           # segundos de proceso por segundo de canción, por separador (para el tiempo restante)


@dataclass
class PendingProcess:
    """Lo que se ha lanzado y aún no ha terminado: al acabar se sabe si hay que marcarlo «sin guardar»."""
    song_id: str
    key: str                              # clave de la separación
    title: str
    keep: bool                            # True = guardar en la biblioteca
    existed: bool                         # ya estaba guardada de antes: nunca se marca como provisional


@dataclass(eq=False)
class ProcessBatch:
    """Canciones elegidas a la vez y la configuración con la que se procesan (guardada al pulsar «Procesar»)."""
    spec: ChainSpec
    transcriber_id: Optional[str]
    paths: list[Path]
    keep: Optional[bool] = None           # respuesta a «¿Guardar?» (se pregunta con la primera que empieza)
    cancelled: bool = False


def expand_selection(paths) -> list[Path]:
    """Archivos y carpetas soltados o elegidos → canciones compatibles, sin repetir y en orden (las de una carpeta,
    por orden alfabético)."""
    out: list[Path] = []
    seen: set[str] = set()
    for path in map(Path, paths):
        for song in (folder_songs(path) if path.is_dir() else [path]):
            key = str(song.resolve()).casefold()
            if dialogs.is_supported_audio(song) and key not in seen:
                seen.add(key)
                out.append(song)
    return out


def speed_key(chain: str, transcriber_id: Optional[str]) -> str:
    name = f"{chain}|{transcriber_id or '-'}"
    return f"{PREF_SPEED}/" + "".join(c if c.isalnum() or c in "-_|" else "_" for c in name)


def folder_songs(folder: Path) -> list[Path]:
    """Canciones compatibles de una carpeta, por orden alfabético (sin distinguir mayúsculas)."""
    try:
        files = [p for p in Path(folder).iterdir() if dialogs.is_supported_audio(p)]
    except OSError:
        return []
    return sorted(files, key=lambda p: p.name.casefold())[:MAX_FOLDER_SONGS]


class ProcessPage(Retranslatable, QWidget):
    notice = Signal(str)                                   # mensaje breve para la barra de estado

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_ProcessPage()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        align_forms(self)
        theme_manager().changed.connect(self._on_theme_changed)
        self.jobs = None
        self._paths: list[Path] = []                       # canciones elegidas (una o varias)
        self._pending: Optional[PendingProcess] = None
        ui = self.ui
        ui.chooseFileButton.clicked.connect(self._choose)
        ui.chooseFolderButton.clicked.connect(self._choose_folder)
        ui.transcribeCheck.toggled.connect(lambda _on: self._show_transcriber())
        ui.transcriberCombo.currentIndexChanged.connect(lambda _i: self._show_transcriber())
        ui.startButton.clicked.connect(self.start)
        ui.folderSongsCombo.activated.connect(self._pick_from_folder)
        ui.separatorChain.changed.connect(self._show_size)
        ui.separatorChain.changed.connect(self._on_chain_changed)
        self._applying_preset = False
        self._preset_buttons = {"speed": ui.speedPresetButton, "balanced": ui.balancedPresetButton,
                                "quality": ui.qualityPresetButton}
        for preset_id, button in self._preset_buttons.items():
            button.clicked.connect(lambda _c=False, pid=preset_id: self.apply_preset(pid))
            button.setVisible(distribution.includes(preset(preset_id).separator))
        self._show_presets()
        ui.transcribeCheck.toggled.connect(lambda _on: self._show_size())
        ui.transcriberCombo.currentIndexChanged.connect(lambda _i: self._show_size())
        self._timing = None
        # Pasos: 1 · Canción → 2 · Separación → 3 · Transcripción y procesar
        self._steps = Steps(ui, lambda: (self.tr("Paso 1 de 3 · Elige la canción"),
                                         self.tr("Paso 2 de 3 · Elige el separador y las pistas"),
                                         self.tr("Paso 3 de 3 · Transcripción, y pulsa «Procesar»")),
                            last_with_next=1, on_change=lambda _i: self._show_summary(), parent=self)
        ui.dropArea.installEventFilter(self)              # arrastrar y soltar archivos sobre el recuadro

    def setup(self, jobs) -> None:
        self.jobs = jobs
        jobs.busy_changed.connect(lambda _b: self._update_start())
        if getattr(jobs, "queue", None) is not None:
            jobs.queue.changed.connect(self._update_start)
        jobs.finished.connect(lambda kind, _r: self.refresh_catalog() if kind == "setup" else None)
        jobs.finished.connect(self._learn_speed)
        self.refresh_catalog()

    def showEvent(self, event) -> None:                    # al volver a la página, por si se instaló algo
        self.refresh_catalog()
        self._fill_folder_songs()                          # y por si has abierto otra carpeta en otra pantalla
        self._show_size()
        super().showEvent(event)

    def refresh_catalog(self) -> None:
        self.ui.separatorChain.refresh()
        catalog_ui.fill_transcribers(self.ui.transcriberCombo)
        self._show_transcriber()

    def _show_transcriber(self) -> None:
        ui = self.ui
        enabled = ui.transcribeCheck.isChecked()
        ui.transcriberCombo.setEnabled(enabled)
        item = catalog_ui.selected(ui.transcriberCombo)
        if not enabled or item is None:
            ui.transcriberInfoLabel.setText("")
        elif item.installed:
            ui.transcriberInfoLabel.setText(item.detail)
        else:
            ui.transcriberInfoLabel.setText(self.tr("No está instalado. Se te preguntará antes de instalarlo."))

    # ------------------------------------------------------------------ configuraciones recomendadas

    def _preset_texts(self) -> dict[str, tuple[str, str]]:
        return {
            "speed": (self.tr("Velocidad"), self.tr("Spleeter (4 pistas): lo más rápido; calidad algo menor.")),
            "balanced": (self.tr("Balanceado"), self.tr("SCNet: buena calidad en un tiempo razonable.")),
            "quality": (self.tr("Calidad"), self.tr("Mega 53: la mejor calidad y además guitarra y piano. "
                                                    "Lento sin tarjeta gráfica.")),
        }

    def _show_presets(self) -> None:
        for preset_id, (title, _info) in self._preset_texts().items():
            self._preset_buttons[preset_id].setText(title)

    def apply_preset(self, preset_id: str) -> None:
        """Pone el separador, el modelo y las pistas de una configuración recomendada (process_presets.py)."""
        chosen = preset(preset_id)
        self._applying_preset = True
        try:
            ok = self.ui.separatorChain.apply(chosen.separator, chosen.model, list(chosen.stems))
        finally:
            self._applying_preset = False
        for pid, button in self._preset_buttons.items():
            button.setChecked(ok and pid == preset_id)
        self.ui.presetInfoLabel.setText(self._preset_texts()[preset_id][1] if ok else "")
        self._show_size()

    def _on_chain_changed(self) -> None:
        if self._applying_preset:
            return
        for button in self._preset_buttons.values():           # lo has cambiado a mano: ya no es la configuración
            button.setChecked(False)
        self.ui.presetInfoLabel.setText("")

    @property
    def step(self) -> int:
        """Paso en el que está la pantalla (0, 1 o 2)."""
        return self._steps.step

    def go_to_step(self, index: int) -> None:
        self._steps.go_to(index)

    def _show_summary(self) -> None:
        """Último paso: resumen de lo elegido antes de pulsar «Procesar»."""
        label = getattr(self.ui, "processSummaryLabel", None)
        if label is None:
            return
        ui = self.ui
        transcriber = catalog_ui.selected(ui.transcriberCombo) if ui.transcribeCheck.isChecked() else None
        song = (self._path.name if len(self._paths) == 1 else self.tr("{0} canciones").format(len(self._paths))) \
            if self._paths else self.tr("sin elegir")
        parts = [self.tr("Canción: {0}").format(song),
                 self.tr("Separación: {0}").format(ui.separatorChain.describe() or "—"),
                 self.tr("Transcripción: {0}").format(transcriber.label if transcriber else self.tr("no"))]
        label.setText("\n".join(parts))

    def retranslate(self) -> None:
        # Lo que pone el código y retranslateUi acaba de pisar: el archivo elegido, el transcriptor y el botón
        self._steps.refresh()
        self._show_presets()
        self._show_summary()
        self._show_file()
        self._fill_folder_songs()
        self._show_size()
        catalog_ui.fill_transcribers(self.ui.transcriberCombo)
        self._show_transcriber()
        self._update_start()

    # ------------------------------------------------------------------ archivo

    @property
    def _path(self) -> Optional[Path]:
        """La (primera) canción elegida."""
        return self._paths[0] if self._paths else None

    @property
    def paths(self) -> list[Path]:
        return list(self._paths)

    def _choose(self) -> None:
        paths = dialogs.choose_audio_files(self)          # recuerda la última carpeta; se pueden elegir varias
        if paths:
            self.set_files(paths)

    def _choose_folder(self) -> None:
        folder = dialogs.choose_folder(self, self.tr("Carpeta con canciones"), "last_audio_folder")
        if folder is not None:
            self.set_files([folder])

    def set_file(self, path: Path) -> None:
        if not dialogs.is_supported_audio(path):
            dialogs.warn(self, self.tr("Formato no compatible"),
                         self.tr("«{0}» no es un archivo de audio compatible.").format(path.name))
            return
        self.set_files([path])

    def set_files(self, paths) -> None:
        """Una o varias canciones; las carpetas se cambian por sus canciones compatibles."""
        songs = expand_selection(paths)
        if not songs:
            dialogs.warn(self, self.tr("Formato no compatible"),
                         self.tr("No hay ninguna canción compatible en lo que has elegido."))
            return
        dialogs.remember_folder(songs[0])
        self._paths = songs
        self._show_file()
        self._fill_folder_songs()
        self._show_size()
        self._update_start()

    # ------------------------------------------------------------------ canciones de la última carpeta

    def _fill_folder_songs(self) -> None:
        """Desplegable con las canciones de la última carpeta usada, para ir procesándolas una tras otra."""
        combo = self.ui.folderSongsCombo
        folder = Path(dialogs.last_folder())
        songs = folder_songs(folder)
        combo.blockSignals(True)
        combo.clear()
        if songs:
            combo.addItem(self.tr("Elegir de «{0}» ({1} canciones)…").format(folder.name or str(folder), len(songs)), None)
            for song in songs:
                combo.addItem(icons.icon("music"), song.name, song)
            # (findData no sabe comparar objetos Path: se busca a mano)
            index = next((i for i in range(1, combo.count()) if combo.itemData(i) == self._path), 0)
            combo.setCurrentIndex(index if index > 0 else 0)
        else:
            combo.addItem(self.tr("No hay canciones compatibles en «{0}»").format(folder.name or str(folder)), None)
        combo.setEnabled(bool(songs))
        combo.blockSignals(False)

    def _pick_from_folder(self, index: int) -> None:
        path = self.ui.folderSongsCombo.itemData(index)
        if path is not None:
            self.set_file(Path(path))

    # ------------------------------------------------------------------ guardar y tamaño en disco

    def _stem_count(self) -> int:
        """Cuántas pistas va a escribir la cadena elegida (las marcadas en cada paso + «otros»)."""
        return len(self.ui.separatorChain.output_stems()) or 4

    def estimated_bytes(self, paths: Optional[list[Path]] = None, stems: Optional[int] = None) -> int:
        """Lo que ocupará procesar `paths` (por defecto, las canciones elegidas)."""
        stems = stems or self._stem_count()
        return sum(storage_estimate.process_bytes(storage_estimate.song_seconds(p), stems)
                   for p in (self._paths if paths is None else paths))

    def _show_size(self) -> None:
        ui = self.ui
        size = self.estimated_bytes()
        stems = self._stem_count()
        if self._path is None:
            text = self.tr("Elige una canción para saber cuánto ocupará")
        elif not size:
            text = self.tr("Tamaño desconocido")
        else:
            text = self.tr("Ocupará {0} · {1} pistas").format(storage_estimate.describe(size), stems)
            if len(self._paths) > 1:
                text += self.tr(" · {0} canciones").format(len(self._paths))
            expected = self.expected_seconds()
            if expected:
                text += self.tr(" · ≈ {0}").format(clock(expected))
        ui.saveInfoLabel.setText(text)
        self._show_summary()

    # ------------------------------------------------------------------ tiempo previsto (aprendido de procesos anteriores)

    def _speed_key(self) -> str:
        """Un historial por cadena de separadores + transcriptor (no tarda lo mismo Spleeter que Mega 53)."""
        ui = self.ui
        transcriber = catalog_ui.selected(ui.transcriberCombo) if ui.transcribeCheck.isChecked() else None
        return speed_key(ui.separatorChain.describe() or "?", transcriber.id if transcriber else None)

    def expected_seconds(self, path: Optional[Path] = None, key: Optional[str] = None) -> Optional[float]:
        """Duración prevista de procesar una canción (por defecto, la elegida y lo elegido en pantalla), si ya se ha
        procesado antes algo con la misma cadena. Con varias canciones elegidas, la suma de todas."""
        key = key or self._speed_key()
        try:
            speed = float(dialogs.prefs().value(key, 0) or 0)
        except (TypeError, ValueError):
            speed = 0.0
        if speed <= 0:
            return None
        paths = [path] if path is not None else self._paths
        seconds = [storage_estimate.song_seconds(p) for p in paths]
        return speed * sum(seconds) if seconds and all(seconds) else None

    def _learn_speed(self, kind: str, _result) -> None:
        run = getattr(self, "_timing", None)
        self._timing = None
        if kind != "process" or not run:
            return
        key, started, seconds = run
        elapsed = time.monotonic() - started
        if seconds and elapsed > 1:
            old = dialogs.prefs().value(key, 0)
            try:
                old = float(old or 0)
            except (TypeError, ValueError):
                old = 0.0
            speed = elapsed / seconds
            dialogs.prefs().setValue(key, speed if old <= 0 else 0.5 * old + 0.5 * speed)    # media con lo anterior
        self._show_size()

    def take_pending(self) -> Optional[PendingProcess]:
        """Lo que se acaba de procesar (y lo olvida). Lo usa la ventana principal al terminar el trabajo."""
        pending, self._pending = self._pending, None
        return pending

    def _show_file(self) -> None:
        if len(self._paths) == 1:
            self.ui.fileLabel.setText(f"🎵 {self._path.name}   ·   {self._path.parent}")
        elif self._paths:
            names = ", ".join(p.name for p in self._paths[:3]) + ("…" if len(self._paths) > 3 else "")
            self.ui.fileLabel.setText(self.tr("🎵 {0} canciones: {1}   ·   se procesarán una tras otra")
                                      .format(len(self._paths), names))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.ui.dropArea:
            if event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove) and event.mimeData().hasUrls():
                event.acceptProposedAction()
                self._hover(True)
                return True
            if event.type() == QEvent.Type.DragLeave:
                self._hover(False)
            if event.type() == QEvent.Type.Drop:
                self._hover(False)
                urls = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
                if urls:
                    self.set_files(urls)                  # una, varias o carpetas
                return True
        return super().eventFilter(watched, event)

    def _hover(self, on: bool) -> None:
        self.ui.dropArea.setProperty("hover", on)
        repolish(self.ui.dropArea)

    # ------------------------------------------------------------------ procesar

    def _queue_busy(self) -> bool:
        """¿Lo que pidas ahora irá a la cola? (hay algo en marcha o ya hay cosas esperando)"""
        queue = getattr(self.jobs, "queue", None)
        if queue is None:
            return self.jobs is not None and self.jobs.is_busy
        return not queue.is_idle or bool(queue.tasks)

    def _update_start(self) -> None:
        queued = self._queue_busy()
        button = self.ui.startButton
        button.setEnabled(bool(self._paths))
        button.setText(self.tr("Añadir a la cola") if queued else self.tr("Procesar"))
        button.setToolTip(self.tr("Hay un trabajo en curso: se procesará cuando acabe lo que hay antes en la cola")
                          if queued else "")

    def start(self) -> None:
        """«Procesar»: las canciones elegidas, con la configuración de ahora, van a la cola (empiezan ya si no hay nada)."""
        if self.jobs is None or not self._paths:
            return
        ui = self.ui
        chain = ui.separatorChain
        if any(step.picker.separator_id is None for step in chain.steps):
            return
        try:
            spec = chain.spec()                            # ¿algún paso sin pistas marcadas?
        except ValueError as exc:
            dialogs.warn(self, self.tr("Elige pistas"), str(exc))
            return
        transcriber = catalog_ui.selected(ui.transcriberCombo) if ui.transcribeCheck.isChecked() else None
        batch = ProcessBatch(spec, transcriber.id if transcriber else None, list(self._paths))
        tasks = [QueuedTask(QUEUE_PROCESS, path.name, lambda b=batch, p=path: self.run_queued(b, p), group=batch,
                            payload=path) for path in batch.paths]
        queue = getattr(self.jobs, "queue", None)
        if queue is None:                                  # sin cola (pruebas antiguas): directamente
            tasks[0].start()
            return
        queued = self._queue_busy()
        queue.submit_many(tasks)
        if queued:
            self.notice.emit(self.tr("{0} canción(es) añadidas a la cola").format(len(tasks)))
        if self.step > 0:
            self.go_to_step(0)                             # vuelve al paso 1, lista para la siguiente canción

    def run_queued(self, batch: ProcessBatch, path: Path) -> None:
        """Le toca a una canción de la cola: el flujo de siempre (instalar lo que falte, ¿guardar?, procesar)."""
        if batch.cancelled or self.jobs is None:
            return
        queue = getattr(self.jobs, "queue", None)
        if queue is not None:
            queue.hold("process")                          # que no empiece otra mientras se pregunta algo
        try:
            self._run_queued(batch, path)
        finally:
            if queue is not None:
                queue.release("process")

    def _run_queued(self, batch: ProcessBatch, path: Path) -> None:
        # Lo que falte (paquete o pesos) se PREGUNTA, se instala/descarga en segundo plano y, al acabar, se vuelve a
        # llamar a esto mismo. Si dices que no, se cancela la tanda entera (las demás necesitarían lo mismo).
        resume = lambda: (self.refresh_catalog(), self.run_queued(batch, path))
        if not ensure_chain_ready(self, self.jobs, batch.spec, resume):
            if not self.jobs.is_busy:
                self._cancel_batch(batch)
            return
        transcriber = next((i for i in catalog_ui.transcriber_items() if i.id == batch.transcriber_id), None) \
            if batch.transcriber_id else None
        if transcriber is not None and not catalog_ui.ensure_installed(self, self.jobs, transcriber, resume):
            if not self.jobs.is_busy:
                self._cancel_batch(batch)
            return
        try:
            song = LibraryService().import_song(path)
            separator = batch.spec.make()
            transcriber_obj = catalog_ui.make_transcriber(transcriber.id) if transcriber else None
        except (FileNotFoundError, ValueError) as exc:
            dialogs.warn(self, self.tr("No se puede procesar"), f"{path.name}: {exc}")
            return                                         # esta se salta; la cola sigue con las demás
        if batch.keep is None and not self._ask_keep(batch, path, song.title):
            return
        song_id, key = compute_song_id(song.path), separator_key(separator.describe())
        existed = self.jobs.store.load(song_id, key) is not None
        if not self.jobs.process(song.path, separator, transcriber_obj, song.title):
            dialogs.warn(self, self.tr("Hay un trabajo en curso"),
                         self.tr("Solo se procesa una canción a la vez. Espera a que termine."))
            return
        self._pending = PendingProcess(song_id, key, song.title, batch.keep, existed)
        key_speed = speed_key(batch.spec.description or "?", batch.transcriber_id)
        self.jobs.expected_seconds = self.expected_seconds(song.path, key_speed)   # la ventanita: tiempo que falta
        self._timing = (key_speed, time.monotonic(), storage_estimate.song_seconds(song.path))
        self.notice.emit(self.tr("Procesando «{0}» en segundo plano").format(song.title))

    def _ask_keep(self, batch: ProcessBatch, path: Path, title: str) -> bool:
        """¿Guardar? Siempre se pregunta, enseñando cuánto va a ocupar: UNA vez por tanda (esta canción y las que
        quedan de ella en la cola). El botón por defecto es la última respuesta. False = Cancelar (toda la tanda)."""
        queue = getattr(self.jobs, "queue", None)
        waiting = [t.payload for t in queue.tasks if t.group is batch] if queue is not None else []
        count = 1 + len(waiting)
        size = storage_estimate.describe(self.estimated_bytes([path, *waiting], len(batch.spec.output_stems) or 4)) \
            or self.tr("tamaño desconocido")
        last = "discard" if str(dialogs.prefs().value(PREF_SAVE, "true")).lower() == "false" else "save"
        if count == 1:
            text = self.tr("Guardar «{0}» ocupará {1} en disco. ¿Quieres guardarla?").format(title, size)
        else:
            text = self.tr("Guardar las {0} canciones de esta tanda (empezando por «{1}») ocupará {2} en disco. "
                           "¿Quieres guardarlas?").format(count, title, size)
        answer = dialogs.ask_save(
            self, self.tr("Guardar en la biblioteca"), text,
            self.tr("No guardar: se procesa igual y puedes escucharla; al salir se te preguntará si la conservas."),
            default=last)
        if answer is None:                                 # Cancelar: no se procesa ninguna de la tanda
            self._cancel_batch(batch)
            return False
        batch.keep = answer == "save"
        dialogs.prefs().setValue(PREF_SAVE, "true" if batch.keep else "false")
        return True

    def _cancel_batch(self, batch: ProcessBatch) -> None:
        batch.cancelled = True
        queue = getattr(self.jobs, "queue", None)
        if queue is not None:
            queue.remove_group(batch)

    def _on_theme_changed(self) -> None:
        icons.apply_label_icons(self)            # los QLabel con «themeIcon» no se actualizan solos
