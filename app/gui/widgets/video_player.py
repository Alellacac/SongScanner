from __future__ import annotations

# Reproductor del vídeo explicativo (Inicio → Vídeo). Aspecto: ui/video_player.ui.
#
# El vídeo se busca en app/gui/resources/ con el nombre «video» y cualquier extensión de vídeo (video.mp4,
# video.webm…). Si existe video_<idioma> (video_en.mp4) se usa ese para ese idioma. No va dentro de
# resources.qrc: un vídeo es demasiado grande; se lee del disco (y songscanner.spec lo copia al ejecutable).
#
# Teclas (con el vídeo enfocado): Espacio reproducir/pausa · ← → 10 s atrás/adelante · F o doble clic
# pantalla completa · Esc salir de pantalla completa · M silenciar.
#
# Seguir oyéndolo en otra pantalla: el vídeo NO se para al salir de Inicio. Al volver, Inicio abre la pestaña
# del vídeo si estaba empezado (lo hace HomePage.showEvent).

import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtWidgets import QWidget

from app.gui import icons
from app.gui.i18n import Retranslatable
from app.gui.ui.ui_video_player import Ui_VideoPlayer
from app.gui.widgets.click_slider import jump_on_click

FOLDER = Path(__file__).resolve().parents[1] / "resources"
EXTENSIONS = (".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi")
STEP_MS = 10_000
PAGE_EMPTY, PAGE_VIDEO = 0, 1


def find_video(language: str = "", folder: Path = FOLDER) -> Optional[Path]:
    """video_<idioma>.<ext> si existe; si no, video.<ext>. None si no hay vídeo."""
    names = ([f"video_{language}"] if language else []) + ["video"]
    for name in names:
        for ext in EXTENSIONS:
            for candidate in (folder / f"{name}{ext}", folder / f"{name}{ext.upper()}"):
                if candidate.is_file():
                    return candidate
    return None


def clock(ms: int) -> str:
    seconds = max(0, int(ms // 1000))
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60:02d}:{rest % 60:02d}"


class VideoPlayer(Retranslatable, QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_VideoPlayer()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        self._player = None                       # QMediaPlayer, se crea al cargar el primer vídeo
        self._audio = None
        self._source: Optional[Path] = None
        self._output_id = os.getenv("SONGSCANNER_AUDIO_OUTPUT", "").strip()   # la misma salida que las canciones
        self._dragging = False
        ui = self.ui
        jump_on_click(ui.positionSlider)
        jump_on_click(ui.volumeSlider)
        ui.playButton.clicked.connect(self.toggle)
        ui.backButton.clicked.connect(lambda: self.skip(-STEP_MS))
        ui.forwardButton.clicked.connect(lambda: self.skip(STEP_MS))
        ui.fullscreenButton.clicked.connect(self.toggle_fullscreen)
        ui.muteButton.toggled.connect(self._on_mute)
        ui.volumeSlider.valueChanged.connect(self._on_volume)
        ui.positionSlider.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        ui.positionSlider.sliderReleased.connect(self._seek_from_slider)
        ui.positionSlider.valueChanged.connect(self._on_slider_value)
        for widget in (self, ui.videoSurface):
            widget.installEventFilter(self)
        ui.videoStack.setCurrentIndex(PAGE_EMPTY)                 # hasta que se cargue un vídeo
        ui.videoControls.setEnabled(False)
        self._show_buttons()

    # ------------------------------------------------------------------ cargar

    @property
    def source(self) -> Optional[Path]:
        return self._source

    def load(self, path: Optional[Path]) -> bool:
        """Carga un vídeo (o ninguno). Si ya era ese, no hace nada (sigue por donde iba)."""
        if path == self._source and (path is None or self._player is not None):
            return path is not None
        self.stop()
        self._source = path
        has_video = path is not None and path.is_file()
        self.ui.videoStack.setCurrentIndex(PAGE_VIDEO if has_video else PAGE_EMPTY)
        self.ui.videoControls.setEnabled(has_video)
        if not has_video:
            return False
        player = self._ensure_player()
        if player is None:
            self.ui.videoStack.setCurrentIndex(PAGE_EMPTY)
            self.ui.emptyLabel.setText(self.tr("Este equipo no puede reproducir vídeo (falta el módulo multimedia de Qt)."))
            return False
        player.setSource(QUrl.fromLocalFile(str(path)))
        return True

    def _ensure_player(self):
        if self._player is not None:
            return self._player
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            return None
        from app.core.audio.audio_engine import output_device
        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(output_device(self._output_id), self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(self.ui.videoSurface)
        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(lambda _s: self._show_buttons())
        self._on_volume(self.ui.volumeSlider.value())
        return self._player

    # ------------------------------------------------------------------ control

    @property
    def is_playing(self) -> bool:
        if self._player is None:
            return False
        from PySide6.QtMultimedia import QMediaPlayer
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @property
    def started(self) -> bool:
        """¿Se ha empezado a ver? (sonando, o en pausa a mitad)."""
        return self._player is not None and (self.is_playing or self._player.position() > 0)

    def position(self) -> int:
        return self._player.position() if self._player is not None else 0

    @property
    def output_id(self) -> str:
        return self._output_id

    def set_output_device(self, device_id: str) -> None:
        """Salida de audio del vídeo («» = la predeterminada). Opciones → Audio la cambia a la vez que la del motor."""
        self._output_id = (device_id or "").strip()
        if self._audio is not None:
            from app.core.audio.audio_engine import output_device
            self._audio.setDevice(output_device(self._output_id))

    def toggle(self) -> None:
        if self._player is None:
            return
        self._player.pause() if self.is_playing else self._player.play()

    def play(self) -> None:
        if self._player is not None:
            self._player.play()

    def pause(self) -> None:
        if self._player is not None:
            self._player.pause()

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()

    def skip(self, ms: int) -> None:
        if self._player is not None:
            duration = self._player.duration() or 0
            target = max(0, self._player.position() + ms)
            self._player.setPosition(min(target, duration) if duration else target)

    def seek(self, ms: int) -> None:
        if self._player is not None:
            self._player.setPosition(max(0, int(ms)))

    def toggle_fullscreen(self) -> None:
        surface = self.ui.videoSurface
        surface.setFullScreen(not surface.isFullScreen())

    # ------------------------------------------------------------------ señales del reproductor

    def _on_position(self, ms: int) -> None:
        if not self._dragging:
            slider = self.ui.positionSlider
            slider.blockSignals(True)
            slider.setValue(int(ms))
            slider.blockSignals(False)
        self._show_time(ms)

    def _on_duration(self, ms: int) -> None:
        self.ui.positionSlider.setRange(0, max(0, int(ms)))
        self._show_time(self.position())

    def _on_slider_value(self, value: int) -> None:
        if self._dragging:
            self._show_time(value)
        else:
            self.seek(value)                              # clic en la barra (jump_on_click)

    def _seek_from_slider(self) -> None:
        self._dragging = False
        self.seek(self.ui.positionSlider.value())

    def _show_time(self, ms: int) -> None:
        duration = self._player.duration() if self._player is not None else 0
        self.ui.timeLabel.setText(f"{clock(ms)} / {clock(duration)}")

    def _on_volume(self, value: int) -> None:
        if self._audio is not None:
            self._audio.setVolume(max(0, min(100, value)) / 100)

    def _on_mute(self, on: bool) -> None:
        if self._audio is not None:
            self._audio.setMuted(on)
        self.ui.muteButton.setIcon(icons.icon("volume-x" if on else "volume-2"))

    def _show_buttons(self) -> None:
        playing = self.is_playing
        self.ui.playButton.setIcon(icons.icon("pause" if playing else "play"))
        self.ui.playButton.setToolTip(self.tr("Pausa (Espacio)") if playing else self.tr("Reproducir (Espacio)"))

    # ------------------------------------------------------------------ teclado y ratón

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.MouseButtonDblClick and watched is self.ui.videoSurface:
            self.toggle_fullscreen()
            return True
        keys = (Qt.Key.Key_Space, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_F, Qt.Key.Key_M, Qt.Key.Key_Escape)
        if kind == QEvent.Type.ShortcutOverride and self._player is not None and event.key() in keys:
            event.accept()                                # Espacio es del vídeo, no del reproductor de canciones
            return True
        if kind == QEvent.Type.KeyPress and self._player is not None:
            key = event.key()
            if key == Qt.Key.Key_Space:
                self.toggle()
            elif key == Qt.Key.Key_Left:
                self.skip(-STEP_MS)
            elif key == Qt.Key.Key_Right:
                self.skip(STEP_MS)
            elif key == Qt.Key.Key_F:
                self.toggle_fullscreen()
            elif key == Qt.Key.Key_Escape and self.ui.videoSurface.isFullScreen():
                self.ui.videoSurface.setFullScreen(False)
            elif key == Qt.Key.Key_M:
                self.ui.muteButton.toggle()
            else:
                return False
            return True
        return False

    def retranslate(self) -> None:
        self._show_buttons()
        self._show_time(self.position())
