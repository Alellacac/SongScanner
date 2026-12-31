from __future__ import annotations

# Reproductor de una canción ya separada.
#
#   ┌ barra de herramientas: Restablecer layout · Transcribir · Preparar sintetizado · Piano roll · Pistas ┐
#   │ zona con scroll: un QMainWindow interno («tracksHost») con UN DOCK POR PISTA (se arrastran/apilan)    │
#   │ dock «Pistas que escuchas» (derecha) · dock «Piano roll de todas» (derecha) · dock «Reproducción»    │
#   └────────────────────────────────────────────────────────────────────────────────────────────────────────┘
#
# Los docks fijos (transporte, mezclador, piano roll completo) están en ui/player_page.ui; los de pista se
# crean aquí porque su número depende de la canción. «Restablecer layout» vuelve al estado guardado al abrir.

import importlib.util
import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QByteArray, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QCheckBox, QDockWidget, QHBoxLayout, QMainWindow, QToolButton,
                               QWidget)

from app.core.audio.audio_engine import AudioEngine, PlaybackState
from app.core.music.score import score_summary
from app.core.models.stems import base_stem, copy_number, copy_track_id, is_synth_track, synth_track_id
from app.core.storage.stem_store import LibrarySong, StemStore
from app.core.storage.transcription_store import TranscriptionStore
from app.config import distribution
from app.gui import catalog_ui, dialogs, exports, icons, input_guard
from app.gui.i18n import Retranslatable, stem_name
from app.gui.theme import theme_manager
from app.gui.ui.ui_player_page import Ui_PlayerPage
from app.gui.widgets.click_slider import jump_on_click
from app.gui.widgets.toolbar_spacers import install_spacers
from app.gui.widgets.roll_controls import RollControls
from app.gui.widgets.track_panel import TrackPanel, stem_icon
from app.services.score_service import ScoreService
from app.services.synth_playback import (attach_live_sources, build_live_synth_sources, live_total_frames,
                                         set_live_program)
from app.services.track_loader import TrackLoader

log = logging.getLogger(__name__)
TRACK_HEIGHT = 210                 # alto mínimo de cada dock de pista dentro de la zona con scroll
FLOATING_MIN_WIDTH = 420           # ancho mínimo de una pista (acoplada o flotando)
SIDE_DOCK_WIDTH = 300              # ancho inicial del panel derecho (mezclador / piano roll completo)
REFRESH_MS = 40                    # cada cuánto se repinta la posición (25 fps)
DOCK_FEATURES = QDockWidget.DockWidgetFeature.DockWidgetMovable | QDockWidget.DockWidgetFeature.DockWidgetFloatable


def fmt(seconds: float) -> str:
    seconds = max(0.0, seconds or 0.0)
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


BLINK_MS = 450                  # cada cuánto cambian las vistas de la transcripción entre acento y normal
BLINK_AFTER_TRANSCRIBE_MS = 5000   # cuánto parpadean al terminar de transcribir


class PlayerPage(Retranslatable, QMainWindow):
    closed = Signal()                                    # «Salir de la canción»

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_PlayerPage()
        self.ui.setupUi(self)
        install_spacers(self)                             # actionSpacer / actionGap de la barra → huecos de verdad
        icons.apply_label_icons(self)
        self.setWindowFlags(Qt.WindowType.Widget)        # es una página dentro de la ventana, no otra ventana

        # Contenedor de los docks de pista, dentro del QScrollArea del .ui
        self.tracksHost = QMainWindow()
        self.tracksHost.setWindowFlags(Qt.WindowType.Widget)
        self.tracksHost.setDockNestingEnabled(True)
        # Sin AnimatedDocks: con muchos paneles, las animaciones de recolocar son lo que más carga y lo menos fiable
        self.tracksHost.setDockOptions(QMainWindow.DockOption.AllowNestedDocks | QMainWindow.DockOption.AllowTabbedDocks)
        hidden_center = QWidget()
        hidden_center.hide()                             # sin zona central: los docks ocupan todo
        self.tracksHost.setCentralWidget(hidden_center)
        self.ui.tracksLayout.addWidget(self.tracksHost)

        self.engine: Optional[AudioEngine] = None
        self.jobs = None
        self.loader: Optional[TrackLoader] = None
        self._song: Optional[LibrarySong] = None
        self._key = ""
        self._session = 0                                # cambia al abrir otra canción (descarta resultados viejos)
        self._panels: dict[str, TrackPanel] = {}
        self._docks: list[QDockWidget] = []
        self._mixer_rows: dict[str, tuple[QCheckBox, QToolButton]] = {}
        self._muted: dict[str, bool] = {}
        self._solo: Optional[str] = None
        self._midi: dict[str, Path] = {}
        self._notes: dict = {}                           # notas por pista y análisis (para exportar piano rolls)
        self._analysis = None
        self._wants_synth: set[str] = set()              # pistas que pidieron «Sintetizado» antes de estar listo
        self._has_synth = False
        self._dragging = False
        self._position = 0.0
        self._queued_position: Optional[float] = None
        self._loading = self._analyzing = False
        self._summary = ""
        self._default_outer = QByteArray()
        self._default_tracks = QByteArray()

    # ------------------------------------------------------------------------------ montaje

    def setup(self, engine: AudioEngine, jobs) -> None:
        self.engine, self.jobs = engine, jobs
        self.loader = TrackLoader(engine, parent=self)
        self.loader.batch_finished.connect(self._on_loaded)
        self.loader.failed.connect(lambda tid, msg: dialogs.warn(self, self.tr("No se pudo cargar una pista"), f"{tid}: {msg}"))

        ui = self.ui
        # La posición llega muchas veces por segundo: se guarda y un temporizador repinta como mucho a 25 fps,
        # y solo lo que se ve. Así, tener muchas pistas (o muchas flotando) no satura la interfaz.
        engine.position_changed.connect(self._queue_position)
        self._refresh_timer = QTimer(self, interval=REFRESH_MS, timeout=self._flush_position)
        self._refresh_timer.start()
        # Parpadeo de Piano roll / Partitura (y futuras vistas de la transcripción) para que se vea dónde están
        self._blink_on = False
        self._blink_after_notes = False                   # al llegar las notas transcritas, parpadear 5 s
        self._blink_timer = QTimer(self, interval=BLINK_MS, timeout=self._blink_step)
        self._blink_stop_timer = QTimer(self, singleShot=True, timeout=self.stop_highlight)
        engine.state_changed.connect(self._on_state)
        ui.playButton.clicked.connect(lambda: engine.tracks and engine.toggle())
        ui.stopButton.clicked.connect(lambda: (engine.stop(), self._queue_position(0.0)))
        jump_on_click(ui.positionSlider)                  # clic en la barra = saltar a ese punto
        jump_on_click(ui.masterVolumeSlider)
        ui.positionSlider.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        ui.positionSlider.sliderReleased.connect(self._seek_from_slider)
        ui.masterVolumeSlider.valueChanged.connect(lambda v: engine.set_master_volume(v / 100))

        ui.actionResetLayout.triggered.connect(self.reset_layout)
        ui.actionTranscribe.triggered.connect(lambda: self.transcribe())
        ui.actionCloseSong.triggered.connect(self.close_song)
        ui.actionExportMidi.triggered.connect(self.export_midi)
        ui.actionExportMix.triggered.connect(self.export_mix)
        ui.actionExportRolls.triggered.connect(self.export_rolls)
        ui.actionKeep.triggered.connect(self.keep_song)
        jobs.unsaved.changed.connect(self._update_actions)
        # Atajo de teclado: funciona aunque el ratón no responda, y también desde una ventana flotante
        ui.actionResetLayout.setShortcut(QKeySequence("Ctrl+R"))
        ui.actionResetLayout.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        ui.actionShowFullRoll.triggered.connect(lambda: (ui.fullRollDock.show(), ui.fullRollDock.raise_()))
        ui.actionShowMixer.triggered.connect(lambda: (ui.mixerDock.show(), ui.mixerDock.raise_()))
        ui.actionFollowAll.triggered.connect(self.follow_all)
        ui.fullRoll.seek_requested.connect(engine.seek)
        self.full_roll_controls = RollControls(ui.fullRoll, ui.fullRollFollowButton, ui.fullRollZoomInButton,
                                               ui.fullRollZoomOutButton, self)
        jobs.finished.connect(self._on_job_finished)
        theme_manager().changed.connect(self._on_theme_changed)

        self.tabifyDockWidget(ui.mixerDock, ui.fullRollDock)      # mezclador y piano roll, en pestañas
        ui.mixerDock.raise_()
        self.resizeDocks([ui.mixerDock], [SIDE_DOCK_WIDTH], Qt.Orientation.Horizontal)
        QTimer.singleShot(0, self, self._save_outer_layout)             # cuando la página ya tiene su tamaño real
        self._set_actions_enabled(False)

    def _set_actions_enabled(self, loaded: bool) -> None:
        for action in (self.ui.actionTranscribe, self.ui.actionResetLayout, self.ui.actionFollowAll):
            action.setEnabled(loaded)
        if loaded and self.from_evaluation:                    # canción de una evaluación: solo se escucha
            self.ui.actionTranscribe.setEnabled(False)
            self.ui.actionTranscribe.setToolTip(self.tr("Las canciones de una evaluación se pueden escuchar, "
                                                        "pero no transcribir: procésala con «Procesar»"))
        else:
            self.ui.actionTranscribe.setToolTip("")
        self._update_actions()

    @property
    def from_evaluation(self) -> bool:
        """¿La canción abierta es de una evaluación guardada (Biblioteca → Evaluaciones)?"""
        return getattr(self._song, "store_root", None) is not None

    def _store(self, song: Optional[LibrarySong] = None) -> StemStore:
        """Dónde están las pistas: la biblioteca, o la carpeta de la evaluación si la canción es de una."""
        root = getattr(song or self._song, "store_root", None)
        return StemStore(root) if root is not None else self.jobs.store

    def _update_actions(self) -> None:
        """Acciones que dependen de lo que hay cargado: salir, exportar (hace falta MIDI) y guardar."""
        ui = self.ui
        ui.actionCloseSong.setEnabled(self._song is not None)
        ui.actionExportMix.setEnabled(self._song is not None and bool(self._stem_paths()))
        ui.actionExportMidi.setEnabled(bool(self._midi))
        ui.actionExportRolls.setEnabled(bool(self._midi))
        unsaved = self._song is not None and self.jobs is not None and self.jobs.unsaved.contains(self._song.song_id, self._key)
        ui.actionKeep.setVisible(unsaved)                     # solo aparece si esta canción se procesó «sin guardar»

    @property
    def has_song(self) -> bool:
        """¿Hay una canción abierta? (Mientras la haya, «Biblioteca» lleva al reproductor.)"""
        return self._song is not None

    def close_song(self) -> None:
        """«Salir de la canción»: para la música, vacía el reproductor y avisa para volver a la lista."""
        if self._song is None:
            return
        self._session += 1                                    # descarta lo que estuviera cargándose
        self._clear()
        self._song, self._key, self._summary = None, "", ""
        self._loading = self._analyzing = False
        self._position = 0.0
        self.ui.retranslateUi(self)                           # «Ninguna canción cargada», «00:00 / 00:00»…
        self.ui.positionSlider.setValue(0)
        self._update_actions()
        self.closed.emit()

    # ------------------------------------------------------------------------------ exportar y guardar

    def export_midi(self) -> None:
        """Copia los MIDI a la carpeta que elijas, con el nombre que elijas («<nombre> - <pista>.mid»)."""
        if not self._midi or self._song is None:
            dialogs.info(self, self.tr("Sin MIDI"), self.tr("Transcribe primero la canción."))
            return
        name = dialogs.ask_text(self, self.tr("Exportar MIDI"),
                                self.tr("Nombre para los archivos («<nombre> - <pista>.mid»):"), self._song.title)
        if not name or not name.strip():
            return
        folder = dialogs.choose_folder(self, self.tr("Carpeta donde guardar los MIDI"), "last_export_folder")
        if folder is None:
            return
        try:
            files = exports.export_midis(name, self._midi, folder)
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo exportar"), str(exc))
            return
        dialogs.info(self, self.tr("Exportar MIDI"), self.tr("{0} archivo(s) MIDI guardados en:\n{1}").format(len(files), folder))

    def export_rolls(self) -> None:
        """Copia las imágenes de piano roll guardadas (todas las pistas + cada una) a la carpeta que elijas."""
        if not self._midi or self._song is None:
            dialogs.info(self, self.tr("Sin MIDI"), self.tr("Transcribe primero la canción."))
            return
        try:
            images = exports.ensure_roll_images(self._midi, self._analysis, self._notes, self._song.title)
        except Exception as exc:
            dialogs.warn(self, self.tr("No se pudo exportar"), str(exc))
            return
        if not images:
            dialogs.info(self, self.tr("Exportar piano rolls"),
                         self.tr("Todavía no hay imágenes de piano roll para esta canción (se crean al analizar las notas)."))
            return
        folder = dialogs.choose_folder(self, self.tr("Carpeta donde guardar los piano rolls"), "last_export_folder")
        if folder is None:
            return
        try:
            files = exports.export_rolls(images, self._song.title, folder)
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo exportar"), str(exc))
            return
        dialogs.info(self, self.tr("Exportar piano rolls"), self.tr("{0} imagen(es) guardadas en:\n{1}").format(len(files), folder))

    def _stem_paths(self) -> dict[str, Path]:
        """Los WAV de las pistas separadas de la canción abierta (sin la mezcla original)."""
        if self._song is None or self.jobs is None:
            return {}
        stored = self._store().load(self._song.song_id, self._key)
        if stored is None:
            return {}
        return {stem: path for stem, path in stored.stems.items() if stem != "mix" and Path(path).is_file()}

    def _export_tracks(self) -> dict[str, Path]:
        """Las pistas que se pueden exportar, en el orden del reproductor: cada stem y sus copias («Bajo (2)»),
        que apuntan al WAV de su stem (así el bajo duplicado sale dos veces en la mezcla)."""
        paths = self._stem_paths()
        originals = [t for t in self._panels if not copy_number(t) and t in paths]
        order = []
        for stem in originals:                                # cada stem seguido de sus copias, como en pantalla
            order.append(stem)
            order += sorted((t for t in self._panels if copy_number(t) and base_stem(t) == stem), key=copy_number)
        return {tid: paths[base_stem(tid)] for tid in order}

    def _export_synth(self, tracks) -> dict[str, "SynthPart"]:
        """Las pistas que están en «Sintetizado» (y con el sintetizador listo): se exportan sintetizadas."""
        from app.core.models.drums import is_drum_stem
        from app.services.mix_export import SynthPart
        parts = {}
        for tid in tracks:
            panel, midi = self._panels.get(tid), self._midi.get(base_stem(tid))
            if panel is not None and midi is not None and self._active_id(tid) != tid:
                parts[tid] = SynthPart(Path(midi), int(panel.program), is_drum_stem(base_stem(tid)))
        return parts

    def audible_stems(self) -> set[str]:
        """Las pistas que suenan ahora (respetando solo y silencio), copias incluidas."""
        tracks = set(self._export_tracks())
        if self._solo is not None:
            return {self._solo} & tracks
        return {t for t in tracks if not self._muted.get(t, False)}

    def export_mix(self) -> None:
        """«Exportar mezcla…»: un WAV con las pistas elegidas (copias incluidas; las que están en «Sintetizado»
        salen sintetizadas con su instrumento). En segundo plano."""
        from app.gui.dialogs_ui.export_mix_dialog import ExportMixDialog
        from app.services.mix_export import export_mix
        paths = self._export_tracks()
        if not paths:
            return
        synth = self._export_synth(paths)
        names = {tid: self._panels[tid].ui.instrumentCombo.currentText() for tid in synth}
        folder = Path(dialogs.last_folder("last_export_folder"))
        default = folder / f"{exports.safe_name(self._song.title)} - mezcla.wav"
        dialog = ExportMixDialog(list(paths), self.audible_stems(), default, self, synth=names)
        if not dialog.exec():
            return
        chosen = {tid: paths[tid] for tid in dialog.chosen_stems()}
        synth = {tid: part for tid, part in synth.items() if tid in chosen}
        volumes = ({tid: panel.ui.volumeSlider.value() / 100 for tid, panel in self._panels.items()}
                   if dialog.use_volumes else None)
        target, normalize = dialog.path, dialog.normalize
        dialogs.remember_folder(target, "last_export_folder")
        self.jobs.light.run(lambda: export_mix(chosen, target, volumes, normalize, synth=synth),
                            lambda saved: dialogs.info(self, self.tr("Exportar mezcla"),
                                                       self.tr("Mezcla guardada en:\n{0}").format(saved)),
                            lambda message: dialogs.warn(self, self.tr("No se pudo exportar"), message))

    def keep_song(self) -> None:
        """La canción se procesó «sin guardar»: deja de ser provisional y se queda en la biblioteca."""
        if self._song is not None:
            self.jobs.unsaved.keep(self._song.song_id, self._key)

    # ------------------------------------------------------------------------------ abrir canción

    def open_song(self, song: LibrarySong, key: str) -> bool:
        if self.loader is None or self.loader.is_busy:
            return False
        stored = self._store(song).load(song.song_id, key)
        if stored is None:
            dialogs.warn(self, self.tr("Separación dañada"), self.tr("Esos resultados están incompletos o dañados."))
            return False
        sources: dict[str, Path] = {}
        if song.source_exists:
            sources["mix"] = song.source_path
        sources.update(stored.stems)

        self._session += 1
        self._clear()
        self._song, self._key = song, key
        # nombre de la separación: en una evaluación, el del modelo («SCNet (Batería) → Mega 53»)
        self._separation_name = str(stored.info.get("model") or key) if song.store_root is not None else key
        self._loading, self._analyzing, self._summary = True, False, ""
        self._update_info()
        self.loader.load_batch([(tid, stem_name(tid, path.stem), path) for tid, path in sources.items()])
        return True

    def _update_info(self) -> None:
        """Título y línea de información de la canción, según el estado (se rehace también al cambiar de idioma)."""
        if self._song is None:
            return                                         # sin canción: se quedan los textos del .ui
        self.ui.songTitleLabel.setText(self._song.title)
        if self.from_evaluation:
            parts = [self.tr("Evaluación · modelo: {0}").format(getattr(self, "_separation_name", self._key))]
        else:
            parts = [self.tr("Separación: {0}").format(self._key)]
        if self._loading:
            parts.append(self.tr("cargando pistas…"))
        else:
            count = len(self._panels)
            parts += [self.tr("{0} pistas").format(count), fmt(self.engine.duration)]
            if not self._song.source_exists:
                parts.append(self.tr("original no encontrado"))
            if self._analyzing:
                parts.append(self.tr("analizando notas…"))
            elif self._summary:
                parts.append(self._summary)
        self.ui.songInfoLabel.setText("  ·  ".join(parts))

    def retranslate(self) -> None:
        # retranslateUi ha vuelto a poner «Ninguna canción cargada», «00:00 / 00:00»…: se restaura el estado
        self._update_info()
        if self._song is not None:
            self._on_position(self._position)
        for dock in self._docks:
            stem = dock.objectName().removeprefix("track_")
            dock.setWindowTitle(stem_name(stem))
        for stem, (check, solo) in self._mixer_rows.items():
            check.setText(stem_name(stem))
            solo.setToolTip(self.tr("Solo"))

    def _clear(self) -> None:
        self.stop_highlight()
        self._blink_after_notes = False
        self.engine.clear()                                   # para la reproducción y libera la sesión anterior
        self._queued_position = None
        for dock in self._docks:
            dock.hide()                                       # también los que estén flotando como ventana
            self.tracksHost.removeDockWidget(dock)
            dock.setParent(None)
            dock.deleteLater()
        self._docks.clear()
        self._panels.clear()
        layout = self.ui.mixerLayout
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._mixer_rows.clear()
        self._muted.clear()
        self._solo, self._midi, self._has_synth = None, {}, False
        self._notes, self._analysis = {}, None
        self._wants_synth.clear()
        self.ui.fullRoll.clear()
        self._set_actions_enabled(False)

    def _on_loaded(self, count: int) -> None:
        if count == 0:
            return
        tracks = [t for t in self.engine.tracks if not is_synth_track(t.id)]
        previous: Optional[QDockWidget] = None
        for track in tracks:
            panel = self._add_track_dock(track, previous)
            previous = self._docks[-1]
            self._muted[track.id] = (track.id == "mix" and len(tracks) > 1)     # la original = suma de stems
            self._add_mixer_row(track.id, track.name)
            panel.set_muted(self._muted[track.id])
            self._apply(track.id)
        self.tracksHost.setMinimumHeight(len(tracks) * TRACK_HEIGHT)
        self.ui.fullRoll.set_duration(self.engine.duration)
        self.ui.timeLabel.setText(f"00:00 / {fmt(self.engine.duration)}")
        self._loading = False
        self._update_info()
        self._set_actions_enabled(True)
        QTimer.singleShot(0, self, self._save_default_layout)    # cuando Qt ya ha colocado los docks
        self._load_midi()

    def _add_track_dock(self, track, previous: Optional[QDockWidget]) -> TrackPanel:
        dock = QDockWidget(track.name, self.tracksHost)
        dock.setObjectName(f"track_{track.id}")              # imprescindible para saveState/restoreState
        dock.setFeatures(DOCK_FEATURES)
        dock.setMinimumSize(FLOATING_MIN_WIDTH, 0)
        dock.topLevelChanged.connect(lambda floating, d=dock: self._on_dock_floated(d, floating))
        panel = TrackPanel(track.id, track.name)
        panel.set_audio(track.data)
        panel.set_duration(self.engine.duration)
        dock.setWidget(panel)
        if previous is None:
            self.tracksHost.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, dock)
        else:
            self.tracksHost.splitDockWidget(previous, dock, Qt.Orientation.Vertical)
        panel.mute_toggled.connect(self.set_muted)
        panel.solo_toggled.connect(self.set_solo)
        panel.volume_changed.connect(self._on_volume)
        panel.source_changed.connect(lambda stem, _synth: self._apply(stem))
        panel.program_changed.connect(self._on_program)
        panel.synth_requested.connect(self._on_synth_requested)
        panel.seek_requested.connect(self.engine.seek)
        panel.duplicate_requested.connect(self.duplicate_track)
        panel.remove_requested.connect(self.remove_copy)
        self._docks.append(dock)
        self._panels[track.id] = panel
        return panel

    def _add_mixer_row(self, track_id: str, name: str) -> None:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        check = QCheckBox(name)
        check.setIcon(stem_icon(track_id))
        check.setChecked(not self._muted.get(track_id, False))
        solo = QToolButton()
        solo.setIcon(icons.icon("headphones"))
        solo.setCheckable(True)
        solo.setToolTip(self.tr("Solo"))
        layout.addWidget(check, 1)
        layout.addWidget(solo)
        check.toggled.connect(lambda on, t=track_id: self.set_muted(t, not on))
        solo.toggled.connect(lambda on, t=track_id: self.set_solo(t, on))
        self.ui.mixerLayout.addWidget(row)
        self._mixer_rows[track_id] = (check, solo)

    # ------------------------------------------------------------------------------ duplicar pistas

    def copies(self) -> list[str]:
        return [tid for tid in self._panels if copy_number(tid)]

    def duplicate_track(self, stem: str) -> Optional[str]:
        """«Duplicar pista»: otra pista con el MISMO audio (no se copia nada en disco ni en memoria), para escucharla
        con otro instrumento sintetizado. Aparece justo debajo de la original. Devuelve el id de la copia."""
        base = base_stem(stem)
        original = next((t for t in self.engine.tracks if t.id == base), None)
        if original is None or base == "mix":
            return None
        number = 2
        while copy_track_id(base, number) in self._panels:
            number += 1
        copy_id = copy_track_id(base, number)
        track = self.engine.add_track(copy_id, stem_name(copy_id), original.data)    # mismo array: sin copiar
        after = next((d for d in reversed(self._docks)
                      if base_stem(d.objectName().removeprefix("track_")) == base), None)
        panel = self._add_track_dock(track, after)
        panel.set_notes(self._notes.get(base, []), self._analysis, self._song.title if self._song else "")
        self._muted[copy_id] = False
        self._add_mixer_row(copy_id, stem_name(copy_id))
        self.tracksHost.setMinimumHeight(len(self._docks) * TRACK_HEIGHT)
        self._apply(copy_id)
        if self._has_synth and base in self._midi:          # el sintetizador ya está: se prepara solo para la copia
            self._build_synth({copy_id: self._midi[base]}, {copy_id: panel.program})
        return copy_id

    def remove_copy(self, copy_id: str) -> None:
        if not copy_number(copy_id) or copy_id not in self._panels:
            return
        for tid in (copy_id, synth_track_id(copy_id)):
            if any(t.id == tid for t in self.engine.tracks):
                self.engine.remove_track(tid)
        dock = next(d for d in self._docks if d.objectName() == f"track_{copy_id}")
        self._docks.remove(dock)
        dock.hide()
        self.tracksHost.removeDockWidget(dock)
        dock.setParent(None)
        dock.deleteLater()
        self._panels.pop(copy_id, None)
        self._muted.pop(copy_id, None)
        row = self._mixer_rows.pop(copy_id, None)
        if row is not None:
            row[0].parentWidget().deleteLater()
        if self._solo == copy_id:
            self.set_solo(copy_id, False)
        self.tracksHost.setMinimumHeight(len(self._docks) * TRACK_HEIGHT)

    def _midi_with_copies(self) -> dict[str, Path]:
        """Los MIDI de las pistas + las copias (cada copia usa el MIDI de su pista)."""
        midi = dict(self._midi)
        for copy_id in self.copies():
            if base_stem(copy_id) in self._midi:
                midi[copy_id] = self._midi[base_stem(copy_id)]
        return midi

    # ------------------------------------------------------------------------------ layout

    def _on_dock_floated(self, dock: QDockWidget, floating: bool) -> None:
        # Esta señal llega EN MITAD del arrastre (con el botón todavía pulsado). Tocar el dock ahora
        # —cambiarle el tamaño, por ejemplo— puede hacer que Qt pierda el «soltar» y el ratón se quede
        # capturado. Por eso el tamaño cómodo se pone después, cuando el arrastre ya ha terminado.
        if floating:
            QTimer.singleShot(150, self, lambda d=dock: self._grow_floating(d))

    def _grow_floating(self, dock: QDockWidget, tries: int = 40) -> None:
        if dock not in self._docks or not dock.isFloating():
            return                                        # ya se ha vuelto a acoplar, o es de otra canción
        if input_guard.buttons_down():
            if tries > 0:                                 # sigue arrastrando: se mira otra vez en un momento
                QTimer.singleShot(150, self, lambda d=dock, n=tries - 1: self._grow_floating(d, n))
            return
        if dock.width() < FLOATING_MIN_WIDTH or dock.height() < TRACK_HEIGHT:
            dock.resize(max(dock.width(), 760), max(dock.height(), TRACK_HEIGHT + 30))

    def follow_all(self) -> None:
        """Todos los piano rolls (los de cada pista y el completo) vuelven a seguir la canción."""
        for panel in self._panels.values():
            panel.roll_controls.set_follow(True)
        self.full_roll_controls.set_follow(True)

    def _save_outer_layout(self) -> None:
        self.resizeDocks([self.ui.mixerDock], [SIDE_DOCK_WIDTH], Qt.Orientation.Horizontal)
        self._default_outer = self.saveState()

    def _save_default_layout(self) -> None:
        self._default_tracks = self.tracksHost.saveState()

    def reset_layout(self) -> None:
        """Vuelve a colocar TODAS las ventanas como estaban al abrir la canción (también las flotantes)."""
        input_guard.recover("restablecer layout")        # por si un arrastre dejó el ratón capturado
        if not self._default_outer.isEmpty():
            self.restoreState(self._default_outer)
        self.tracksHost.restoreState(self._default_tracks)
        for dock in self._docks + [self.ui.transportDock, self.ui.mixerDock, self.ui.fullRollDock]:
            dock.show()
        self.ui.mixerDock.raise_()

    # ------------------------------------------------------------------------------ mezcla

    def set_muted(self, track_id: str, muted: bool) -> None:
        self._muted[track_id] = muted
        if track_id in self._panels:
            self._panels[track_id].set_muted(muted)
        check, _solo = self._mixer_rows.get(track_id, (None, None))
        if check is not None:
            check.blockSignals(True)
            check.setChecked(not muted)
            check.blockSignals(False)
        self.ui.fullRoll.set_stem_hidden(track_id, muted)
        self._apply(track_id)

    def set_solo(self, track_id: str, solo: bool) -> None:
        self._solo = track_id if solo else (None if self._solo == track_id else self._solo)
        for tid, panel in self._panels.items():
            panel.set_solo(tid == self._solo)
            _check, button = self._mixer_rows[tid]
            button.blockSignals(True)
            button.setChecked(tid == self._solo)
            button.blockSignals(False)
            self._apply(tid)

    def _active_id(self, stem: str) -> str:
        panel = self._panels.get(stem)
        return synth_track_id(stem) if (panel and panel.wants_synth and self._has_synth_for(stem)) else stem

    def _has_synth_for(self, stem: str) -> bool:
        return any(t.id == synth_track_id(stem) for t in self.engine.tracks)

    def _apply(self, stem: str) -> None:
        """Lleva al motor el estado de una pista: qué versión suena (original o sintetizada), mute y solo."""
        active = self._active_id(stem)
        muted = self._muted.get(stem, False)
        self.engine.set_muted(stem, muted or active != stem)
        if self._has_synth_for(stem):
            self.engine.set_muted(synth_track_id(stem), muted or active == stem)
        if self._solo == stem:
            self.engine.set_solo(active, True)           # el solo del motor es exclusivo: va a la versión que suena
        elif self._solo is None:
            self.engine.set_solo(stem, False)
            if self._has_synth_for(stem):
                self.engine.set_solo(synth_track_id(stem), False)

    def _on_volume(self, stem: str, volume: float) -> None:
        self.engine.set_volume(stem, volume)
        if self._has_synth_for(stem):
            self.engine.set_volume(synth_track_id(stem), volume)

    def _on_program(self, stem: str, program: int) -> None:
        if program is not None:
            set_live_program(self.engine, synth_track_id(stem), program)   # suena al instante, sin regenerar nada

    # ------------------------------------------------------------------------------ transporte

    def _queue_position(self, seconds: float) -> None:
        self._queued_position = seconds

    def _flush_position(self) -> None:
        if self._queued_position is not None:
            seconds, self._queued_position = self._queued_position, None
            self._on_position(seconds)

    def _on_position(self, seconds: float) -> None:
        duration = self.engine.duration if self.engine else 0
        if not self._dragging and duration:
            self.ui.positionSlider.blockSignals(True)
            self.ui.positionSlider.setValue(int(seconds / duration * 1000))
            self.ui.positionSlider.blockSignals(False)
        self._position = seconds
        self.ui.timeLabel.setText(f"{fmt(seconds)} / {fmt(duration)}")
        for panel in self._panels.values():
            panel.set_position(seconds)
        if self.ui.fullRoll.isVisible():
            self.ui.fullRoll.set_position(seconds)
            self.full_roll_controls.sync()

    def _on_state(self, state) -> None:
        icon = "pause" if state == PlaybackState.PLAYING else "play"
        self.ui.playButton.setIcon(icons.icon(icon))

    def _seek_from_slider(self) -> None:
        self._dragging = False
        if self.engine.duration:
            self.engine.seek(self.ui.positionSlider.value() / 1000 * self.engine.duration)

    # ------------------------------------------------------------------------------ MIDI y partituras

    def _load_midi(self) -> None:
        song, key, session = self._song, self._key, self._session
        root = getattr(song, "store_root", None)
        store = TranscriptionStore(root) if root is not None else self.jobs.transcription_store
        midi: dict[str, Path] = {}
        for tkey in sorted(store.list_transcriptions(song.song_id, key), key=lambda k: k.startswith("demo")):
            stored = store.load(song.song_id, key, tkey)
            if stored:
                midi = {stem: v.midi_path for stem, v in stored.stems.items()}
                break
        self._midi = midi
        self._update_actions()
        if not midi:
            for panel in self._panels.values():
                panel.set_notes([], None, song.title)
            return
        # el análisis musical (music21) tarda: en la cola ligera, sin parar la música
        self._analyzing = True
        self._update_info()
        self.jobs.light.run(lambda: ScoreService().analyze_song(midi, title=song.title),
                            lambda result: self._on_notes(session, result),
                            lambda msg: log.warning("No se pudo analizar el MIDI: %s", msg))

    def _on_notes(self, session: int, result) -> None:
        if session != self._session:
            return                                          # ya se abrió otra canción
        analysis, notes, _cached = result
        self._notes, self._analysis = notes, analysis
        self._update_actions()
        for stem, panel in self._panels.items():
            panel.set_notes(notes.get(base_stem(stem), []), analysis, self._song.title)
        self.ui.fullRoll.set_notes({s: n for s, n in notes.items() if n})
        self.ui.fullRoll.set_analysis(analysis)
        self._analyzing, self._summary = False, score_summary(analysis)    # resumen: texto del backend
        self._update_info()
        if self._blink_after_notes:
            self._blink_after_notes = False
            self.highlight_views(BLINK_AFTER_TRANSCRIBE_MS)
        if self._synth_ready_without_asking():
            self.prepare_synth(ask=False)

    # ------------------------------------------------------------------------------ síntesis en vivo

    @staticmethod
    def _synth_ready_without_asking() -> bool:
        from app.core.synth.fluid import fluidsynth_available
        from app.core.synth.soundfont import find_soundfont
        return (importlib.util.find_spec("fluidsynth") is not None and fluidsynth_available()[0]
                and find_soundfont(None) is not None)

    def _on_synth_requested(self, stem: str) -> None:
        # Se pulsó «Sintetizado» en una pista y el sintetizador aún no está preparado: se prepara (preguntando si
        # hay que instalar algo) y, al terminar, esa pista pasa sola a la versión sintetizada.
        self._wants_synth.add(stem)
        self.prepare_synth(ask=True)

    def prepare_synth(self, ask: bool = True) -> None:
        if not distribution.is_enabled("synth"):             # apagado en esta versión
            return
        if not self._midi:
            if ask:
                dialogs.info(self, self.tr("Sin MIDI"), self.tr("Transcribe primero la canción para poder sintetizarla."))
            return
        if ask and not catalog_ui.ensure_synth(self, self.jobs, lambda: self.prepare_synth(ask=True)):
            return
        midi = self._midi_with_copies()
        programs = {stem: panel.program for stem, panel in self._panels.items() if stem in midi}
        self._build_synth(midi, programs)

    def _build_synth(self, midi: dict[str, Path], programs: dict[str, int]) -> None:
        session, total = self._session, live_total_frames(self.engine)
        self.jobs.light.run(
            lambda: build_live_synth_sources(midi, total_frames=total, programs=programs),
            lambda built: self._on_synth_built(session, built),
            lambda msg: (self._wants_synth.clear(), dialogs.warn(self, self.tr("No se pudo sintetizar"), msg)))

    def _on_synth_built(self, session: int, built) -> None:
        if session != self._session:
            for _tid, _program, source in built:             # canción ya cerrada: liberar los sintetizadores
                source.close()
            return
        attach_live_sources(self.engine, built, muted=True)
        self._has_synth = True
        for stem, panel in self._panels.items():
            panel.set_synth_available(self._has_synth_for(stem))
            if stem in self._wants_synth:
                panel.use_synth()                            # la pista que lo pidió pasa a «Sintetizado»
            self._apply(stem)
        self._wants_synth.clear()

    # ------------------------------------------------------------------------------ transcribir

    def transcribe(self, transcriber_id: Optional[str] = None) -> None:
        """Transcribe la canción abierta. Sin `transcriber_id` pregunta con cuál (ventana modal)."""
        song = self._song
        if song is None:
            return
        if not song.source_exists:
            dialogs.warn(self, self.tr("Falta el original"),
                         self.tr("La canción original ya no está en su sitio: no se puede transcribir."))
            return
        # Solo se avisa si YA hay una transcripción (para no rehacerla sin querer); si no, se sigue directamente.
        # Mientras el aviso está abierto, las vistas de la transcripción parpadean: así se ve dónde está.
        if transcriber_id is None and self._midi:
            self.highlight_views()
            try:
                again = dialogs.ask(
                    self, self.tr("Ya está transcrita"),
                    self.tr("Esta canción ya tiene una transcripción. ¿Quieres volver a transcribirla?"),
                    self.tr("Con otro transcriptor se crea una transcripción nueva; con el mismo, se reutiliza la "
                            "que hay. Mientras tanto, las vistas que parpadean (Piano roll, Partitura…) son las "
                            "que ya tienes."))
            finally:
                self.stop_highlight()
            if not again:
                return
        items = sorted(catalog_ui.transcriber_items(), key=lambda i: (not i.installed, i.placeholder))
        item = next((i for i in items if i.id == transcriber_id), None)
        if item is None:
            labels = [f"{i.label}   ·   " + (self.tr("instalado") if i.installed else self.tr("falta instalar (se te preguntará)"))
                      for i in items]
            index = dialogs.ask_item(self, self.tr("Transcribir"), self.tr("Transcriptor:"), labels)
            if index is None:
                return
            item = items[index]
        # si hay que instalarlo, al terminar se reanuda con el mismo transcriptor (sin volver a preguntar cuál)
        if not catalog_ui.ensure_installed(self, self.jobs, item, lambda: self.transcribe(item.id)):
            return
        if not self.jobs.transcribe(song.source_path, catalog_ui.make_transcriber(item.id), self._key, song.title):
            dialogs.warn(self, self.tr("Hay un trabajo en curso"), self.tr("Espera a que termine el trabajo actual."))

    def _on_job_finished(self, kind: str, report) -> None:
        # Si se acaba de transcribir la canción que está abierta, se cargan sus notas sin reabrirla
        if kind in ("transcribe", "process") and self._song is not None and \
                getattr(report, "song_id", None) == self._song.song_id and getattr(report, "separator_key", None) == self._key:
            self._blink_after_notes = kind == "transcribe"     # cuando lleguen las notas, parpadean las vistas
            self._load_midi()

    # ------------------------------------------------------------------------------ resaltar vistas

    def highlight_views(self, duration_ms: Optional[int] = None) -> None:
        """Hace parpadear (acento ↔ normal) los botones de las vistas de la transcripción en todas las pistas.
        Sin `duration_ms`, hasta que se llame a stop_highlight()."""
        self._blink_on = False
        self._blink_step()
        self._blink_timer.start()
        if duration_ms:
            self._blink_stop_timer.start(duration_ms)
        else:
            self._blink_stop_timer.stop()

    def stop_highlight(self) -> None:
        self._blink_timer.stop()
        self._blink_stop_timer.stop()
        self._blink_on = False
        for panel in self._panels.values():
            panel.reset_view_highlight()                     # siempre acaba en texto normal

    @property
    def is_highlighting(self) -> bool:
        return self._blink_timer.isActive()

    def _blink_step(self) -> None:
        self._blink_on = not self._blink_on
        for panel in self._panels.values():
            panel.set_views_highlighted(self._blink_on)

    def _on_theme_changed(self) -> None:
        icons.apply_label_icons(self)            # los QLabel con «themeIcon» no se actualizan solos
