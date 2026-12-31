from __future__ import annotations

import logging
import os
import threading
from enum import Enum
from pathlib import Path

import numpy as np
from PySide6.QtCore import QIODevice, QObject, Qt, QTimer, Signal
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices

from app.core.audio.decoder import CHANNELS, SAMPLE_RATE, decode_audio
from app.core.audio.mixer import Mixer, Track, to_int16

log = logging.getLogger(__name__)

BYTES_PER_FRAME = CHANNELS * 2          # int16 estéreo

# Nota de compatibilidad: los enums de estado/error de QAudioSink viven en
# clases distintas según la versión de PySide6 (QAudio / QtAudio), así que se
# comparan por nombre en vez de importar la clase.


class _PullDevice(QIODevice):
    """
    Fuente de audio del modo "pull": el propio hilo de audio de Qt llama a readData() cuando necesita
    más muestras. Así la reproducción NO depende de que el bucle de eventos de la aplicación (la GUI,
    el bucle de la terminal) llegue a tiempo: con el modo "push" un retraso de >120 ms del hilo
    principal vacía el buffer y se oyen cortes.
    """

    def __init__(self, engine: "AudioEngine") -> None:
        super().__init__(engine)
        self._engine = engine
        self.retired = False                  # True: ya no se usa, pero el backend aún puede leerlo un momento
        self.open(QIODevice.OpenModeFlag.ReadOnly)

    def isSequential(self) -> bool:
        return True

    def bytesAvailable(self) -> int:
        pending = 0 if self._engine._mixer_at_end() else 1 << 24     # "siempre hay más" salvo al final
        return pending + super().bytesAvailable()

    def readData(self, maxlen: int):
        frames = int(maxlen) // BYTES_PER_FRAME
        if frames <= 0 or self.retired:
            return b""                        # un dispositivo retirado nunca avanza la mezcla ni toca el motor
        return self._engine._render_bytes(frames)

    def writeData(self, data) -> int:
        return -1


class PlaybackState(Enum):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"



def output_device(device_id: str = ""):
    """QAudioDevice de salida con ese id («» = la predeterminada del sistema). Lo usan el motor de las canciones y
    el reproductor del vídeo de Inicio, para que los dos suenen por la salida elegida en Opciones → Audio."""
    device_id = (device_id or "").strip()
    if device_id:
        for device in QMediaDevices.audioOutputs():
            if bytes(device.id()).decode("utf-8", "replace") == device_id:
                return device
        log.warning("La salida de audio elegida ya no está; se usa la predeterminada.")
    return QMediaDevices.defaultAudioOutput()

class AudioEngine(QObject):
    """
    Motor de audio de SongScanner.

        FFmpeg  ->  Mixer (numpy)  ->  QAudioSink (Qt)  ->  tarjeta de sonido

    - Reproduce N pistas a la vez perfectamente sincronizadas (Mixer).
    - Volumen / mute / solo por pista sin parar la reproducción.
    - No necesita ninguna ventana: solo un QCoreApplication (CLI) o
      QApplication (GUI) con el event loop en marcha.

    Dos modos (variable de entorno SONGSCANNER_AUDIO_MODE o parámetro `mode`):

    - "pull" (por defecto): el hilo de audio de Qt pide muestras a `_PullDevice`. Es robusto frente a
      una GUI ocupada. Como el mezclador se usa desde dos hilos (el principal cambia volúmenes o
      posición, el de audio renderiza) todo acceso al mezclador pasa por `self._lock`.
    - "push": un QTimer del hilo principal rellena el buffer del sink. Más simple, pero sensible a
      que el hilo principal se retrase. Queda como alternativa por si un backend de audio da problemas.
    """

    state_changed = Signal(object)      # PlaybackState
    position_changed = Signal(float)    # segundos
    finished = Signal()                 # se llegó al final de la canción
    error = Signal(str)

    BUFFER_MS = 120          # modo push: menos = cambios de volumen más inmediatos, más riesgo de cortes
    PULL_BUFFER_MS = 200     # modo pull: colchón contra cortes (los cambios de volumen llegan con este retraso)
    PUMP_INTERVAL_MS = 10      # modo push
    END_CHECK_INTERVAL_MS = 50  # modo pull: solo detecta el final de la canción
    POSITION_INTERVAL_MS = 50

    def __init__(
            self,
            ffmpeg_path: str | Path | None = None,
            parent: QObject | None = None,
            mode: str | None = None,
    ) -> None:
        super().__init__(parent)

        mode = (mode or os.getenv("SONGSCANNER_AUDIO_MODE", "pull")).strip().lower()
        if mode not in ("pull", "push"):
            log.warning("Modo de audio desconocido '%s': se usa 'pull'.", mode)
            mode = "pull"
        self._mode = mode
        self._lock = threading.RLock()          # protege el mezclador entre el hilo principal y el de audio
        self._base_frame = 0                    # modo pull: frame del mezclador cuando arrancó el sink
        self._device: _PullDevice | None = None

        self._ffmpeg_path = ffmpeg_path
        # Dispositivo de salida elegido (id de QAudioDevice, en texto). Vacío = el predeterminado del sistema.
        self._output_id = os.getenv("SONGSCANNER_AUDIO_OUTPUT", "").strip()
        self._mixer = Mixer()

        self._sink: QAudioSink | None = None
        self._io = None
        self._needs_restart = False
        self._state = PlaybackState.STOPPED

        self._pump_timer = QTimer(self)
        self._pump_timer.setTimerType(Qt.TimerType.PreciseTimer)   # el CoarseTimer en Windows va a saltos de ~15 ms
        self._pump_timer.setInterval(self.PUMP_INTERVAL_MS if mode == "push" else self.END_CHECK_INTERVAL_MS)
        self._pump_timer.timeout.connect(self._pump)

        self._position_timer = QTimer(self)
        self._position_timer.setInterval(self.POSITION_INTERVAL_MS)
        self._position_timer.timeout.connect(self._emit_position)

    # ------------------------------------------------------------ pistas

    def load_track(
            self,
            path: str | Path,
            track_id: str | None = None,
            name: str | None = None,
    ) -> Track:
        """Decodifica un archivo y lo añade como pista. BLOQUEA mientras decodifica."""
        path = Path(path)
        audio = decode_audio(path, self._ffmpeg_path)
        return self.add_track(track_id or path.stem, name or path.stem, audio)

    def add_track(self, track_id: str, name: str, data: np.ndarray) -> Track:
        """Añade audio ya decodificado (útil para decodificar en un hilo aparte)."""
        with self._lock:
            return self._mixer.add_track(track_id, name, data)

    def remove_track(self, track_id: str) -> None:
        with self._lock:
            self._mixer.remove_track(track_id)

    def clear(self) -> None:
        self.stop()
        with self._lock:
            self._mixer.clear()

    @property
    def tracks(self) -> list[Track]:
        return self._mixer.tracks

    def set_volume(self, track_id: str, volume: float) -> None:
        with self._lock:
            self._mixer.set_volume(track_id, volume)

    def set_muted(self, track_id: str, muted: bool) -> None:
        with self._lock:
            self._mixer.set_muted(track_id, muted)

    def set_solo(self, track_id: str, solo: bool) -> None:
        with self._lock:
            self._mixer.set_solo(track_id, solo)

    def take_level_stats(self) -> dict:
        """Pico y % de recorte de lo que se ha enviado a la tarjeta desde la última llamada."""
        with self._lock:
            return self._mixer.take_level_stats()

    def set_master_volume(self, volume: float) -> None:
        with self._lock:
            self._mixer.master_volume = volume

    @property
    def master_volume(self) -> float:
        return self._mixer.master_volume

    # --------------------------------------------------------- transporte

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def duration(self) -> float:
        return self._mixer.length / SAMPLE_RATE

    @property
    def position(self) -> float:
        """Posición REAL de lo que suena (descuenta lo que aún está en el buffer)."""
        with self._lock:
            cursor = self._mixer.position
        if self._mode == "pull":
            return self._pull_position(cursor) / SAMPLE_RATE
        return max(0, cursor - self._buffered_frames()) / SAMPLE_RATE

    def play(self) -> None:
        if not self._mixer.tracks:
            self.error.emit("No hay ninguna pista cargada.")
            return

        if self._state == PlaybackState.PLAYING:
            return

        try:
            if self._mixer_at_end():
                with self._lock:
                    self._mixer.seek(0)
                self._needs_restart = True

            if self._state == PlaybackState.PAUSED and not self._needs_restart:
                self._sink.resume()
            else:
                self._start_sink()
        except RuntimeError as exc:
            self.error.emit(str(exc))
            return

        self._set_state(PlaybackState.PLAYING)
        self._pump_timer.start()
        self._position_timer.start()
        self._pump()                      # push: rellena el buffer de inmediato

    def pause(self) -> None:
        if self._state != PlaybackState.PLAYING:
            return

        self._pump_timer.stop()
        self._position_timer.stop()
        self._sink.suspend()
        self._set_state(PlaybackState.PAUSED)
        self._emit_position()

    def toggle(self) -> None:
        if self._state == PlaybackState.PLAYING:
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        self._pump_timer.stop()
        self._position_timer.stop()

        self._dispose_sink()              # sink y dispositivo se destruyen: cada reproducción empieza limpia

        self._io = None
        self._needs_restart = False
        with self._lock:                  # el sink ya está parado: nadie renderiza
            self._mixer.seek(0)
        self._base_frame = 0
        self._set_state(PlaybackState.STOPPED)
        self._emit_position()

    def seek(self, seconds: float) -> None:
        frame = int(max(0.0, seconds) * SAMPLE_RATE)

        if self._state == PlaybackState.PLAYING:
            try:
                self._start_sink(seek_to=frame)   # descarta el audio viejo del buffer
            except RuntimeError as exc:
                self.error.emit(str(exc))
                return
            self._pump()
        else:
            with self._lock:
                self._mixer.seek(frame)
            if self._state == PlaybackState.PAUSED:
                self._needs_restart = True  # se reinicia el sink al hacer play()

        self._emit_position()

    # ------------------------------------------------------------ dispositivo de salida

    @staticmethod
    def output_devices() -> list[tuple[str, str]]:
        """(id, nombre) de cada salida de audio del sistema. El id es estable entre arranques."""
        return [(bytes(d.id()).decode("utf-8", "replace"), d.description()) for d in QMediaDevices.audioOutputs()]

    @property
    def output_device(self) -> str:
        return self._output_id

    def set_output_device(self, device_id: str) -> None:
        """Cambia la salida («» = la predeterminada). Si está sonando, sigue sonando por la nueva al momento."""
        self._output_id = (device_id or "").strip()
        if self._state == PlaybackState.PLAYING:
            self.seek(self.position)          # recrea el sink (ya con el dispositivo nuevo) donde iba
        elif self._state == PlaybackState.PAUSED:
            self._needs_restart = True

    def _output(self):
        return output_device(self._output_id)

    def close(self) -> None:
        self.stop()                       # stop() ya destruye el sink

    # ------------------------------------------------------------ interno

    def _dispose_sink(self) -> None:
        """
        Para y DESTRUYE el sink y el dispositivo de lectura. Reutilizar el mismo QAudioSink entre canciones
        hacía que, tras varios ciclos cargar -> quit -> cargar, la reproducción fuese cada vez más rápida
        (el backend de audio conservaba estado del arranque anterior). Con objetos nuevos en cada
        reproducción no queda nada que se acumule.
        """
        sink, device = self._sink, self._device
        self._sink = None
        self._device = None
        self._io = None
        if sink is not None:
            sink.stop()                   # primero: cuando vuelve, el hilo de audio ya no llama a readData()
            sink.deleteLater()
        if device is not None:
            # NO cerrarlo ya: con el backend FFmpeg de Qt (el de la versión empaquetada) un hilo interno sigue
            # leyendo el dispositivo un instante tras sink.stop(), y si está cerrado escribe sin parar
            # «QIODevice::read (_PullDevice): device not open». Se retira (lee en vacío) y se cierra más tarde.
            device.retired = True
            QTimer.singleShot(3000, lambda d=device: self._release_device(d))

    @staticmethod
    def _release_device(device) -> None:
        try:
            device.close()
            device.deleteLater()
        except RuntimeError:
            pass                              # ya destruido junto al motor

    def _create_sink(self) -> QAudioSink:
        device = self._output()
        if device.isNull():
            raise RuntimeError("No se ha encontrado ningún dispositivo de salida de audio.")

        fmt = QAudioFormat()
        fmt.setSampleRate(SAMPLE_RATE)
        fmt.setChannelCount(CHANNELS)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)

        if not device.isFormatSupported(fmt):
            log.warning("El dispositivo '%s' no declara soportar %d Hz / %d canales / Int16; Qt intentará adaptarlo.",
                        device.description(), SAMPLE_RATE, CHANNELS)
        log.info("Salida de audio: %s", device.description())

        sink = QAudioSink(device, fmt, self)
        buffer_ms = self.PULL_BUFFER_MS if self._mode == "pull" else self.BUFFER_MS
        sink.setBufferSize(int(SAMPLE_RATE * buffer_ms / 1000) * BYTES_PER_FRAME)
        log.info("Modo de audio: %s (buffer %d ms)", self._mode, buffer_ms)

        return sink

    def _start_sink(self, seek_to: int | None = None) -> None:
        # Para vaciar el buffer (seek) se destruye el sink y se crea otro. NO usar reset(): deja el sink
        # en Stopped y destruye el QIODevice anterior.
        # El stop() va PRIMERO y fuera del lock: así el hilo de audio ya no renderiza cuando movemos
        # el cursor, y no puede haber un interbloqueo con readData().
        self._dispose_sink()
        sink = self._create_sink()
        self._sink = sink
        with self._lock:
            if seek_to is not None:
                self._mixer.seek(seek_to)
            self._base_frame = self._mixer.position
        if self._mode == "pull":
            device = self._device = _PullDevice(self)
            sink.start(device)
            self._io = device
        else:
            self._io = sink.start()
        self._needs_restart = False

        if self._io is None or sink.error().name != "NoError":
            log.error("No se pudo abrir el dispositivo de audio: %s", sink.error().name)
            raise RuntimeError(f"No se pudo abrir el dispositivo de audio ({sink.error().name}).")

    def _buffered_frames(self) -> int:
        if (
                self._sink is None
                or self._io is None
                or self._needs_restart
                or self._state == PlaybackState.STOPPED
        ):
            return 0

        used = self._sink.bufferSize() - self._sink.bytesFree()
        return max(0, used) // BYTES_PER_FRAME

    def _render_bytes(self, frames: int) -> bytes:
        """Renderiza `frames` frames a int16. Lo llama el hilo de audio de Qt (modo pull)."""
        with self._lock:
            block = self._mixer.render(frames)
        return to_int16(block).tobytes()

    def _device_for_tests(self) -> "_PullDevice":
        """Dispositivo de lectura del modo pull (los tests lo usan sin necesidad de tarjeta de sonido)."""
        if self._device is None:
            self._device = _PullDevice(self)
        return self._device

    def _mixer_at_end(self) -> bool:
        with self._lock:
            return self._mixer.at_end

    def _pull_position(self, cursor: int) -> int:
        """
        Frame que está sonando ahora (modo pull). El cursor del mezclador va ADELANTADO por lo que Qt
        ya ha pedido pero aún no ha reproducido. Se estima con el tiempo procesado por el sink y se
        acota entre «cursor - buffer» y «cursor» por si el backend informa de algo raro.
        """
        if self._sink is None or self._state == PlaybackState.STOPPED or self._needs_restart:
            return cursor
        processed = int(self._sink.processedUSecs() * SAMPLE_RATE / 1_000_000)
        lowest = max(0, cursor - self._sink.bufferSize() // BYTES_PER_FRAME)
        return min(max(self._base_frame + processed, lowest), cursor)

    def _pump(self) -> None:
        if self._state != PlaybackState.PLAYING or self._io is None:
            return

        if self._mode == "pull":
            # el audio lo pide Qt; aquí solo se detecta el final de la canción
            if self._mixer_at_end() and (self._sink.state().name == "IdleState"
                                         or self._pull_position(self._mixer.position) >= self._mixer.length):
                self._finish()
            return

        if self._mixer.at_end:
            if self._buffered_frames() == 0 or self._sink.state().name == "IdleState":
                self._finish()
            return

        free_frames = self._sink.bytesFree() // BYTES_PER_FRAME
        if free_frames <= 0:
            return

        with self._lock:
            block = to_int16(self._mixer.render(free_frames))
        data = block.tobytes()
        written = max(0, self._io.write(data))

        unwritten_frames = (len(data) - written) // BYTES_PER_FRAME
        if unwritten_frames:                 # el sink aceptó menos de lo esperado
            with self._lock:
                self._mixer.seek(self._mixer.position - unwritten_frames, fade=False)

    def _finish(self) -> None:
        self.stop()
        self.finished.emit()

    def _emit_position(self) -> None:
        self.position_changed.emit(self.position)

    def _set_state(self, state: PlaybackState) -> None:
        if state != self._state:
            self._state = state
            self.state_changed.emit(state)
