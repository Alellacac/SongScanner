from __future__ import annotations

# Forma de onda de una pista con una línea vertical que avanza mientras suena.
# Se usa desde Qt Designer «promocionando» un QWidget a WaveformWidget (cabecera: app.gui.widgets.waveform).
#
# Rendimiento: la onda se dibuja UNA vez en dos imágenes de tamaño fijo (parte ya sonada y parte por sonar),
# con NumPy. Cada repintado solo copia esas imágenes escaladas, así que redimensionar o tener muchas pistas
# flotando no cuesta nada. El dibujado nunca lanza excepciones (una excepción dentro de paintEvent puede
# tumbar la aplicación).

import logging
from typing import Optional

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from app.core.audio.decoder import SAMPLE_RATE
from app.gui.theme import theme_manager

log = logging.getLogger(__name__)
BUCKETS = 2400                       # columnas de la imagen (más que píxeles tiene una pantalla normal)
IMAGE_HEIGHT = 96


def compute_peaks(data: Optional[np.ndarray], buckets: int = BUCKETS) -> np.ndarray:
    """(frames, canales) int16 o float -> pico 0..1 de cada columna. Sin copiar el audio entero."""
    if data is None or len(data) == 0:
        return np.zeros(0, dtype=np.float32)
    data = np.asarray(data)
    scale = 32768.0 if data.dtype == np.int16 else 1.0
    if data.dtype.kind == "f" and not np.isfinite(data).all():
        data = np.nan_to_num(data, nan=0.0, posinf=1.0, neginf=-1.0)      # un archivo dañado no debe romper el dibujo
    size = len(data) // buckets
    if size < 1:
        flat = data.reshape(len(data), -1).astype(np.float32)
        return np.clip(np.abs(flat).max(axis=1) / scale, 0.0, 1.0)
    block = data[: size * buckets].reshape(buckets, -1)          # cada fila = un tramo de la canción
    peaks = np.maximum(block.max(axis=1).astype(np.float32), -block.min(axis=1).astype(np.float32))
    return np.clip(peaks / scale, 0.0, 1.0)


def render_wave_image(peaks: np.ndarray, color: QColor, background: QColor, height: int = IMAGE_HEIGHT) -> QImage:
    """Imagen (len(peaks) × height) con la onda simétrica respecto al centro."""
    width = max(1, len(peaks))
    half = np.maximum(1.0, peaks * (height / 2 - 2)) if len(peaks) else np.ones(1, dtype=np.float32)
    distance = np.abs(np.arange(height, dtype=np.float32)[:, None] - (height - 1) / 2)
    mask = distance <= half[None, :]
    pixels = np.empty((height, width, 4), dtype=np.uint8)
    pixels[:] = (background.blue(), background.green(), background.red(), 255)        # formato BGRA
    pixels[mask] = (color.blue(), color.green(), color.red(), 255)
    return QImage(pixels.data, width, height, width * 4, QImage.Format.Format_ARGB32).copy()


class WaveformWidget(QWidget):
    seek_requested = Signal(float)                    # segundos (clic sobre la onda)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(60)
        self._peaks = np.zeros(0, dtype=np.float32)
        self._duration = 0.0
        self._position = 0.0
        self._live = False                            # pista sin audio guardado (se genera en vivo)
        self._images: Optional[tuple[QImage, QImage]] = None        # (ya sonado, por sonar)
        self._paint_failed = False
        theme_manager().changed.connect(self._invalidate)

    # ------------------------------------------------------------------ datos

    def set_audio(self, data: Optional[np.ndarray]) -> None:
        self._live = data is not None and not isinstance(data, np.ndarray)
        if isinstance(data, np.ndarray) and len(data):
            self._peaks = compute_peaks(data)
            self._duration = len(data) / SAMPLE_RATE
        else:
            self._peaks = np.zeros(0, dtype=np.float32)
        self._invalidate()

    def set_duration(self, seconds: float) -> None:
        self._duration = max(0.0, seconds)
        self.update()

    def set_position(self, seconds: float) -> None:
        if seconds != self._position:
            self._position = seconds
            self.update()

    def _invalidate(self) -> None:
        self._images = None                           # se vuelven a dibujar con los datos/colores nuevos
        self.update()

    # ------------------------------------------------------------------ ratón

    def mousePressEvent(self, event) -> None:
        if self._duration > 0 and self.width() > 0 and event.button() == Qt.MouseButton.LeftButton:
            self.seek_requested.emit(max(0.0, min(1.0, event.position().x() / self.width())) * self._duration)

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.LanguageChange:
            self.update()                             # el mensaje de «sin audio» se dibuja traducido
        super().changeEvent(event)

    # ------------------------------------------------------------------ dibujo

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint(painter)
        except Exception:                             # nunca dejar escapar una excepción de un paintEvent
            if not self._paint_failed:
                log.exception("No se pudo dibujar la forma de onda")
                self._paint_failed = True
        finally:
            painter.end()

    def _paint(self, p: QPainter) -> None:
        colors = theme_manager().palette()
        rect = QRectF(self.rect())
        if rect.width() < 1 or rect.height() < 1:
            return
        background = QColor(colors.background)
        if not len(self._peaks):
            p.fillRect(rect, background)
            p.setPen(QColor(colors.border))
            message = (self.tr("Esta pista se genera en vivo: no tiene forma de onda") if self._live
                       else self.tr("Sin audio"))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, message)
            return
        if self._images is None:
            self._images = (render_wave_image(self._peaks, QColor(colors.primary), background),
                            render_wave_image(self._peaks, QColor(colors.border), background))
        played, rest = self._images
        fraction = max(0.0, min(1.0, self._position / self._duration)) if self._duration > 0 else 0.0
        x = fraction * rect.width()
        p.drawImage(rect, rest)
        if x >= 1:
            p.drawImage(QRectF(0, 0, x, rect.height()), played, QRectF(0, 0, fraction * played.width(), played.height()))
        p.setPen(QPen(QColor(colors.accent), 2))                     # cabezal de reproducción
        p.drawLine(QPointF(x, 0), QPointF(x, rect.height()))
