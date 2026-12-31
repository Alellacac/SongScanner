from __future__ import annotations

# El contenido de cada dock de pista: controles a la izquierda (nombre, mute, solo, volumen, Original /
# Sintetizado, instrumento) y la vista a la derecha (Ondas / Piano roll / Partitura). Aspecto: ui/track_panel.ui.
# Este widget NO toca el motor de audio: solo emite señales; PlayerPage decide qué hacer con ellas.

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QWidget

from app.config import distribution
from app.core.models.stems import base_stem, copy_number
from app.core.models.drums import DRUM_KITS, is_drum_stem
from app.core.synth.fluid import program_for
from app.core.synth.gm import GM_NAMES
from app.gui import icons
from app.gui.i18n import Retranslatable, stem_name
from app.gui.theme import theme_manager
from app.gui.ui.ui_track_panel import Ui_TrackPanel
from app.gui.widgets.roll_controls import ZOOM_STEP, RollControls
from app.gui.widgets.score_view import ScoreZoom

PAGE_WAVE, PAGE_ROLL, PAGE_SCORE, PAGE_EMPTY = range(4)
# Vistas que existen gracias a la transcripción: parpadean al transcribir (PlayerPage.highlight_views) para que se
# vea dónde están. Una vista nueva que salga de la transcripción se añade aquí y a _view_buttons. Valor: su icono.
TRANSCRIPTION_VIEWS = {PAGE_ROLL: "piano", PAGE_SCORE: "file-music"}
HIGHLIGHT_QSS = "color: {accent}; font-weight: bold;"
_NORMAL_MIN_WIDTH = "_normalMinWidth"           # propiedad: ancho mínimo que tenía el botón antes de resaltarlo

# Icono (de :/icons) para cada stem. Los que no estén aquí usan «music».
STEM_ICONS = {
    "mix": "audio-waveform", "vocals": "mic-vocal", "vocal": "mic-vocal", "lead-vocal": "mic-vocal",
    "back-vocal": "mic-vocal", "drums": "drum", "kick": "drum", "snare": "drum", "toms": "drum", "hh": "drum",
    "bass": "guitar", "guitar": "guitar", "electric-guitar": "guitar", "acoustic-guitar": "guitar",
    "piano": "piano", "keys": "piano", "digital-piano": "piano", "organ": "piano", "other": "music",
}


def stem_icon(stem: str) -> QIcon:
    from app.core.models.stems import base_stem
    return icons.icon(STEM_ICONS.get(base_stem(stem), "music"))


class TrackPanel(Retranslatable, QWidget):
    mute_toggled = Signal(str, bool)
    solo_toggled = Signal(str, bool)
    volume_changed = Signal(str, float)
    source_changed = Signal(str, bool)          # (stem, True = sintetizado)
    program_changed = Signal(str, int)
    seek_requested = Signal(float)
    synth_requested = Signal(str)               # se pidió «Sintetizado» y todavía no está preparado
    duplicate_requested = Signal(str)           # «Duplicar pista»
    remove_requested = Signal(str)              # «Quitar esta copia»

    def __init__(self, stem: str, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_TrackPanel()
        self.ui.setupUi(self)
        self.stem = stem
        self._notes: list = []
        self._analysis = None
        self._song_title = ""
        self._score_ready = False
        self._position = 0.0
        self._synth_available = False

        ui = self.ui
        ui.trackName.setText(title)
        ui.trackIcon.setProperty("themeIcon", STEM_ICONS.get(base_stem(stem), "music"))   # icono según el stem
        icons.apply_label_icons(self)
        theme_manager().changed.connect(self._on_theme_changed)
        is_mix = stem == "mix"
        synth = distribution.is_enabled("synth")          # se puede apagar (app/config/distribution.py)
        for widget in (ui.originalButton, ui.synthButton, ui.instrumentCombo):
            widget.setVisible(not is_mix and synth)       # la mezcla original no tiene versión sintetizada
        ui.rollButton.setVisible(not is_mix)
        ui.scoreButton.setVisible(not is_mix and not is_drum_stem(stem) and distribution.is_enabled("score"))
        ui.synthButton.setEnabled(False)
        ui.duplicateButton.setVisible(not is_mix)
        ui.removeCopyButton.setVisible(self.is_copy)
        ui.duplicateButton.clicked.connect(lambda: self.duplicate_requested.emit(stem))
        ui.removeCopyButton.clicked.connect(lambda: self.remove_requested.emit(stem))
        self._fill_instruments()

        ui.muteButton.toggled.connect(self._on_mute)
        ui.soloButton.toggled.connect(lambda on: self.solo_toggled.emit(stem, on))
        ui.volumeSlider.valueChanged.connect(lambda v: self.volume_changed.emit(stem, v / 100))
        ui.synthButton.toggled.connect(self._on_source)
        ui.instrumentCombo.currentIndexChanged.connect(
            lambda _i: self.program_changed.emit(stem, ui.instrumentCombo.currentData()))
        # Ondas / Piano roll / Partitura son un QButtonGroup exclusivo (definido en el .ui): solo uno marcado.
        self._view_buttons = {PAGE_WAVE: ui.waveButton, PAGE_ROLL: ui.rollButton, PAGE_SCORE: ui.scoreButton}
        for page, button in self._view_buttons.items():
            button.clicked.connect(lambda _checked=False, p=page: self.show_view(p))
        ui.waveform.seek_requested.connect(self.seek_requested)
        ui.pianoRoll.seek_requested.connect(self.seek_requested)
        self.roll_controls = RollControls(ui.pianoRoll, ui.followButton, parent=self)
        # Los botones + / − hacen zoom en la vista que se está viendo: piano roll o partitura
        self.score_zoom = ScoreZoom(ui.scoreScroll, ui.scoreLabel, ui.zoomFitButton, self)
        ui.zoomInButton.clicked.connect(lambda: self.zoom(ZOOM_STEP))
        ui.zoomOutButton.clicked.connect(lambda: self.zoom(1 / ZOOM_STEP))
        self._wanted = PAGE_WAVE                          # la vista que ha pedido el usuario
        self._show_roll_tools()

    @property
    def is_copy(self) -> bool:
        """¿Es una copia hecha con «Duplicar pista»?"""
        return copy_number(self.stem) > 0

    # ------------------------------------------------------------------ datos

    def _fill_instruments(self) -> None:
        combo = self.ui.instrumentCombo
        combo.blockSignals(True)
        if is_drum_stem(self.stem):
            for kit, name in DRUM_KITS.items():
                combo.addItem(self.tr("Kit {0}").format(name), kit)
        else:
            for number, name in enumerate(GM_NAMES):
                combo.addItem(f"{number:3d} · {name}", number)
        default = program_for(self.stem)
        combo.setCurrentIndex(max(0, combo.findData(default)))
        combo.blockSignals(False)

    def set_audio(self, data) -> None:
        self.ui.waveform.set_audio(data)

    def set_duration(self, seconds: float) -> None:
        self.ui.waveform.set_duration(seconds)
        self.ui.pianoRoll.set_duration(seconds)

    def set_notes(self, notes: list, analysis, song_title: str) -> None:
        """Notas transcritas de ESTA pista (lista vacía = sin transcribir)."""
        self._notes, self._analysis, self._song_title = notes or [], analysis, song_title
        self._score_ready = False
        self.ui.pianoRoll.set_notes({self.stem: self._notes} if self._notes else {})
        self.ui.pianoRoll.set_analysis(analysis)
        self._show_status()
        self.ui.synthButton.setEnabled(bool(self._notes))  # con notas ya se puede pedir la versión sintetizada
        self.show_view(self._wanted)                      # si esperaba notas, ahora ya puede enseñarlas

    def set_synth_available(self, available: bool) -> None:
        self._synth_available = available
        self.ui.synthButton.setEnabled(bool(self._notes))
        if not available and self.ui.synthButton.isChecked():
            self.ui.originalButton.setChecked(True)

    def use_synth(self) -> None:
        """Pasa a la versión sintetizada (si ya está preparada)."""
        if self._synth_available and self._notes:
            self.ui.synthButton.setChecked(True)

    @property
    def wants_synth(self) -> bool:
        return self.ui.synthButton.isChecked()

    @property
    def program(self) -> int:
        return self.ui.instrumentCombo.currentData()

    # ------------------------------------------------------------------ estado (sin reemitir señales)

    def set_muted(self, muted: bool) -> None:
        self.ui.muteButton.blockSignals(True)
        self.ui.muteButton.setChecked(muted)
        self.ui.muteButton.blockSignals(False)
        self._mute_icon(muted)

    def set_solo(self, solo: bool) -> None:
        self.ui.soloButton.blockSignals(True)
        self.ui.soloButton.setChecked(solo)
        self.ui.soloButton.blockSignals(False)

    def set_position(self, seconds: float) -> None:
        self._position = seconds
        if not self.isVisible():
            return                                        # nada que repintar (otra página, dock oculto…)
        index = self.ui.viewStack.currentIndex()
        if index == PAGE_WAVE:
            self.ui.waveform.set_position(seconds)
        elif index == PAGE_ROLL:
            self.ui.pianoRoll.set_position(seconds)
            self.roll_controls.sync()

    # ------------------------------------------------------------------ vistas

    def show_view(self, page: int) -> None:
        """Cambia la vista (PAGE_WAVE / PAGE_ROLL / PAGE_SCORE) y marca su botón; sin notas, enseña el aviso."""
        if page not in self._view_buttons or not self._view_buttons[page].isVisibleTo(self):
            page = PAGE_WAVE                              # p. ej. la mezcla original solo tiene ondas
        self._wanted = page
        self._view_buttons[page].setChecked(True)         # el grupo desmarca los otros dos
        shown = page
        if page in (PAGE_ROLL, PAGE_SCORE) and not self._notes:
            shown = PAGE_EMPTY
        elif page == PAGE_SCORE and not self._score_ready:
            self._render_score()
        self.ui.viewStack.setCurrentIndex(shown)
        self._show_roll_tools()
        if shown == PAGE_WAVE:
            self.ui.waveform.set_position(self._position)
        elif shown == PAGE_ROLL:
            self.ui.pianoRoll.set_position(self._position)

    @property
    def view(self) -> int:
        return self._wanted

    def zoom(self, factor: float) -> None:
        """Acerca (> 1) o aleja (< 1) la vista actual: piano roll o partitura."""
        index = self.ui.viewStack.currentIndex()
        if index == PAGE_ROLL:
            self.roll_controls.zoom(factor)
        elif index == PAGE_SCORE:
            self.score_zoom.zoom(factor)

    def _show_roll_tools(self) -> None:
        index = self.ui.viewStack.currentIndex()
        on_roll, on_score = index == PAGE_ROLL, index == PAGE_SCORE
        self.ui.followButton.setVisible(on_roll)          # «Seguir» solo tiene sentido en el piano roll
        self.ui.zoomFitButton.setVisible(on_score)        # tamaño de la partitura (clic = ajustar al ancho)
        for button in (self.ui.zoomInButton, self.ui.zoomOutButton):
            button.setVisible(on_roll or on_score)

    def _render_score(self) -> None:
        # Se dibuja solo la primera vez que se pide (usa QPainter: tiene que ser en el hilo de la interfaz)
        from app.gui.widgets.score_render import render_score_image
        try:
            image = render_score_image(self._notes, self._analysis, stem=self.stem, title=self._song_title,
                                       stem_name=stem_name(self.stem))
            self.score_zoom.set_image(image)
        except Exception as exc:
            self.score_zoom.clear()
            self.ui.scoreLabel.setText(self.tr("No se pudo dibujar la partitura: {0}").format(exc))
        self._score_ready = True

    # ------------------------------------------------------------------ slots

    def _on_mute(self, muted: bool) -> None:
        self._mute_icon(muted)
        self.mute_toggled.emit(self.stem, muted)

    def _mute_icon(self, muted: bool) -> None:
        self.ui.muteButton.setIcon(icons.icon("volume-x" if muted else "volume-2"))

    def _on_source(self, synth: bool) -> None:
        if synth and not self._synth_available:
            # Aún no hay sintetizador para esta pista: se vuelve a «Original» y se pide que lo preparen.
            # Cuando esté listo, el reproductor llama a use_synth() y el botón queda marcado.
            self.ui.originalButton.setChecked(True)
            self.synth_requested.emit(self.stem)
            return
        self.ui.instrumentCombo.setEnabled(synth)
        self.source_changed.emit(self.stem, synth)

    def _show_status(self) -> None:
        if self._notes:
            self.ui.statusLabel.setText(self.tr("{0} notas transcritas").format(len(self._notes)))
        else:
            self.ui.statusLabel.setText("" if self.stem == "mix" else self.tr("Sin transcribir"))

    def retranslate(self) -> None:
        # retranslateUi vuelve a poner «Pista» y vacía el estado: se restauran
        self.ui.trackName.setText(stem_name(self.stem))
        self._show_status()
        if self._score_ready and self.ui.viewStack.currentIndex() == PAGE_SCORE:
            self._score_ready = False
            self._render_score()                 # la partitura lleva el nombre del instrumento

    def _on_theme_changed(self) -> None:
        icons.apply_label_icons(self)            # los QLabel con «themeIcon» no se actualizan solos
        self.reset_view_highlight()

    def transcription_view_buttons(self) -> list:
        """Botones de las vistas que salen de la transcripción y que se ven en esta pista."""
        return [self._view_buttons[page] for page in TRANSCRIPTION_VIEWS
                if page in self._view_buttons and self._view_buttons[page].isVisibleTo(self)]

    def set_views_highlighted(self, on: bool) -> None:
        """Un paso del parpadeo: vistas de la transcripción en negrita y color de acento (on) o normales (off).
        Mientras dura el parpadeo, cada botón guarda el ancho de su versión en negrita para que las pestañas no
        se muevan; reset_view_highlight() lo devuelve todo a como estaba."""
        accent = theme_manager().palette().accent
        for page, name in TRANSCRIPTION_VIEWS.items():
            button = self._view_buttons.get(page)
            if button is None:
                continue
            if on and button.property(_NORMAL_MIN_WIDTH) is None:      # primer destello: reservar el ancho
                button.setProperty(_NORMAL_MIN_WIDTH, button.minimumWidth())
                button.setStyleSheet(HIGHLIGHT_QSS.format(accent=accent))
                button.ensurePolished()
                button.setMinimumWidth(max(button.minimumWidth(), button.sizeHint().width()))
            button.setStyleSheet(HIGHLIGHT_QSS.format(accent=accent) if on else "")
            size = 2 * max(button.iconSize().width(), 16)          # el doble: nítido en pantallas HiDPI
            button.setIcon(icons.tinted(name, accent, size) if on else icons.icon(name))

    def reset_view_highlight(self) -> None:
        """Fin del parpadeo: texto normal (sin negrita ni color), icono del tema y ancho original. Siempre."""
        for page, name in TRANSCRIPTION_VIEWS.items():
            button = self._view_buttons.get(page)
            if button is None:
                continue
            button.setStyleSheet("")
            button.setIcon(icons.icon(name))
            normal = button.property(_NORMAL_MIN_WIDTH)
            if normal is not None:
                button.setMinimumWidth(int(normal))
                button.setProperty(_NORMAL_MIN_WIDTH, None)

    def views_highlighted(self) -> bool:
        """¿Queda algún botón de vista resaltado? (para comprobar que el parpadeo siempre acaba limpio)"""
        return any(button.styleSheet() or button.property(_NORMAL_MIN_WIDTH) is not None
                   for page in TRANSCRIPTION_VIEWS if (button := self._view_buttons.get(page)) is not None)
