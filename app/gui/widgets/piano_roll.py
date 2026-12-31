from __future__ import annotations

# Fase 8: piano roll. Se dibuja directamente con QPainter (sin matplotlib): es rápido, se sincroniza
# con el reproductor y no añade dependencias. Solo muestra datos (NoteEvent): no conoce el motor de
# audio; quien lo use le pasa la posición con set_position() y recibe seek_requested al hacer clic.

from bisect import bisect_left
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QScrollBar, QVBoxLayout, QWidget

from app.core.models.note import NoteEvent
from app.core.music.analysis import MusicAnalysis, pitch_name
from app.gui.qt_app import ensure_qt_app          # noqa: F401  (se reexporta: lo usan la terminal y los tests)

# Un color por stem. Con el tema oscuro por defecto se distinguen bien; la velocidad regula la opacidad.
STEM_COLORS = {
    "vocals": "#ff7043",
    "bass": "#42a5f5",
    "other": "#ab47bc",
    "guitar": "#66bb6a",
    "piano": "#ffca28",
}
DEFAULT_COLOR = "#90a4ae"
BLACK_KEYS = {1, 3, 6, 8, 10}

KEYBOARD_WIDTH = 46          # px del teclado de la izquierda
RULER_HEIGHT = 22            # px de la regla de tiempo
MIN_PX_PER_SECOND = 8.0
# Al seguir la canción, el cabezal se queda SIEMPRE a esta fracción del ancho visible (0 = borde izquierdo).
# Así, con «Seguir» activo, la línea roja está en el mismo sitio en todas las pistas (si tienen el mismo ancho).
FOLLOW_AT = 0.25
MAX_PX_PER_SECOND = 600.0


def _format_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    return f"{int(seconds // 60):d}:{int(seconds % 60):02d}"


class _Canvas(QWidget):
    # La zona de dibujo. Guarda el estado de la vista; PianoRollWidget la envuelve con una barra de scroll.

    seek_requested = Signal(float)
    view_changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(140)
        self.setMouseTracking(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.notes: dict[str, list[NoteEvent]] = {}
        self._starts: dict[str, list[float]] = {}       # inicios ordenados por stem (búsqueda binaria)
        self._max_len: dict[str, float] = {}            # duración máxima por stem (para el recorte por la izquierda)
        self.hidden: set[str] = set()
        self.only: Optional[str] = None                 # si no es None, solo se dibuja este stem
        self.analysis: Optional[MusicAnalysis] = None
        self.duration = 0.0
        self.position = 0.0
        self.follow = True
        self.px_per_second = 80.0
        self.view_start = 0.0
        self.low, self.high = 36, 84                    # rango de tonos visible (inclusive)

    # ---------------------------------------------------------------- datos

    def set_notes(self, notes_by_stem: dict[str, list[NoteEvent]]) -> None:
        self.notes = {s: sorted(n, key=lambda x: x.start) for s, n in notes_by_stem.items() if n}
        self._starts = {s: [n.start for n in ns] for s, ns in self.notes.items()}
        self._max_len = {s: max(n.duration for n in ns) for s, ns in self.notes.items()}
        pitches = [n.pitch for ns in self.notes.values() for n in ns]
        if pitches:
            low, high = min(pitches) - 2, max(pitches) + 2
            if high - low < 24:                          # nunca menos de dos octavas
                mid = (high + low) // 2
                low, high = mid - 12, mid + 12
            self.low, self.high = max(0, low), min(127, high)
        end = max((ns[-1].end for ns in self.notes.values()), default=0.0)
        self.duration = max(self.duration, end)
        self.view_start = 0.0
        self.view_changed.emit()
        self.update()

    # ---------------------------------------------------------------- geometría (puro, sin dibujar)

    @property
    def roll_width(self) -> int:
        return max(1, self.width() - KEYBOARD_WIDTH)

    @property
    def visible_seconds(self) -> float:
        return self.roll_width / self.px_per_second

    @property
    def row_height(self) -> float:
        return max(1.0, (self.height() - RULER_HEIGHT) / (self.high - self.low + 1))

    def time_to_x(self, t: float) -> float:
        return KEYBOARD_WIDTH + (t - self.view_start) * self.px_per_second

    def x_to_time(self, x: float) -> float:
        return self.view_start + (x - KEYBOARD_WIDTH) / self.px_per_second

    def pitch_to_y(self, pitch: int) -> float:
        # y del borde superior de la fila del tono
        return RULER_HEIGHT + (self.high - pitch) * self.row_height

    def y_to_pitch(self, y: float) -> int:
        return int(self.high - (y - RULER_HEIGHT) // self.row_height)

    def max_view_start(self) -> float:
        return max(0.0, self.duration - self.visible_seconds * 0.5)

    def set_view_start(self, value: float) -> None:
        value = max(0.0, min(value, self.max_view_start()))
        if abs(value - self.view_start) > 1e-9:
            self.view_start = value
            self.view_changed.emit()
            self.update()

    def set_zoom(self, px_per_second: float, anchor_time: Optional[float] = None) -> None:
        px_per_second = max(MIN_PX_PER_SECOND, min(MAX_PX_PER_SECOND, px_per_second))
        anchor_time = self.position if anchor_time is None else anchor_time
        rel = (anchor_time - self.view_start) * self.px_per_second       # posición del ancla en pantalla
        self.px_per_second = px_per_second
        self.view_start = max(0.0, min(anchor_time - rel / px_per_second, self.max_view_start()))
        self.view_changed.emit()
        self.update()

    def set_position(self, seconds: float) -> None:
        self.position = seconds
        if self.follow:
            # El cabezal queda FIJO en pantalla (a FOLLOW_AT del ancho) y la música pasa por debajo. Para que
            # esté en el mismo sitio en todas las pistas, la vista no se recorta ni al principio ni al final:
            # antes del segundo 0 se ve una zona vacía (sombreada) y después del final, lo mismo.
            start = seconds - FOLLOW_AT * self.visible_seconds
            if abs(start - self.view_start) > 1e-9:
                self.view_start = start
                self.view_changed.emit()
        self.update()

    def visible_notes(self, stem: str, t0: float, t1: float) -> list[NoteEvent]:
        # Notas de `stem` que se solapan con [t0, t1]. Búsqueda binaria: con miles de notas no se recorren todas.
        starts = self._starts.get(stem)
        if not starts:
            return []
        i = bisect_left(starts, t0 - self._max_len[stem])
        out = []
        for note in self.notes[stem][i:]:
            if note.start > t1:
                break
            if note.end >= t0:
                out.append(note)
        return out

    # ---------------------------------------------------------------- dibujo

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pal = self.palette()
        bg, fg = pal.window().color(), pal.windowText().color()
        dark = bg.lightness() < 128
        p.fillRect(self.rect(), QColor("#1b1f23") if dark else QColor("#fafafa"))

        t0, t1 = self.view_start, self.view_start + self.visible_seconds
        row = self.row_height
        left = KEYBOARD_WIDTH
        outside = QColor(0, 0, 0, 70 if dark else 22)               # antes del principio / después del final
        if t0 < 0:
            p.fillRect(QRectF(left, RULER_HEIGHT, min(self.width(), self.time_to_x(0)) - left, self.height()), outside)
        if self.duration > 0 and t1 > self.duration:
            x_end = max(left, self.time_to_x(self.duration))
            p.fillRect(QRectF(x_end, RULER_HEIGHT, self.width() - x_end, self.height()), outside)

        # filas (teclas negras más oscuras)
        for pitch in range(self.low, self.high + 1):
            y = self.pitch_to_y(pitch)
            if pitch % 12 in BLACK_KEYS:
                p.fillRect(QRectF(left, y, self.roll_width, row), QColor(0, 0, 0, 60 if dark else 18))
            if pitch % 12 == 0:                                     # línea en cada Do
                p.setPen(QPen(QColor(255, 255, 255, 40) if dark else QColor(0, 0, 0, 50), 1))
                p.drawLine(QPointF(left, y + row), QPointF(self.width(), y + row))

        self._draw_grid(p, t0, t1, dark)

        # notas
        clip = QRectF(left, RULER_HEIGHT, self.roll_width, self.height() - RULER_HEIGHT)
        p.save()
        p.setClipRect(clip)
        for stem in self.notes:
            if stem in self.hidden or (self.only is not None and stem != self.only):
                continue
            base = QColor(STEM_COLORS.get(stem, DEFAULT_COLOR))
            for note in self.visible_notes(stem, t0, t1):
                if not self.low <= note.pitch <= self.high:
                    continue
                x0 = self.time_to_x(note.start)
                w = max(2.0, note.duration * self.px_per_second)
                color = QColor(base)
                color.setAlpha(int(110 + 145 * note.velocity / 127))
                rect = QRectF(x0, self.pitch_to_y(note.pitch) + 0.5, w, max(1.0, row - 1))
                p.fillRect(rect, color)
                if w > 6 and row > 5:
                    p.setPen(QPen(base.darker(150), 1))
                    p.drawRect(rect)
        p.restore()

        # cabezal
        x = self.time_to_x(self.position)
        if left <= x <= self.width():
            p.setPen(QPen(QColor("#ff5252"), 2))
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))

        self._draw_keyboard(p, dark, fg)
        self._draw_ruler(p, t0, t1, dark, fg)
        p.end()

    def _draw_grid(self, p: QPainter, t0: float, t1: float, dark: bool) -> None:
        # Con análisis: líneas de compás (marcadas) y de pulso. Sin análisis: una línea por segundo.
        top, bottom = RULER_HEIGHT, self.height()
        if self.analysis is not None:
            spb = self.analysis.seconds_per_beat
            origin = self.analysis.bar_origin
            bar = self.analysis.meter.beats_per_bar
            first = int((t0 - origin) // spb)
            n = first
            while True:
                t = origin + n * spb
                if t > t1:
                    break
                if t >= max(t0, 0.0) and spb * self.px_per_second >= 5:   # no pintar pulsos si están apelmazados
                    is_bar = n % bar == 0
                    alpha = 90 if is_bar else 35
                    p.setPen(QPen(QColor(255, 255, 255, alpha) if dark else QColor(0, 0, 0, alpha), 1))
                    x = self.time_to_x(t)
                    p.drawLine(QPointF(x, top), QPointF(x, bottom))
                n += 1
        else:
            p.setPen(QPen(QColor(255, 255, 255, 25) if dark else QColor(0, 0, 0, 25), 1))
            for s in range(max(0, int(t0)), int(t1) + 1):
                x = self.time_to_x(s)
                p.drawLine(QPointF(x, top), QPointF(x, bottom))

    def _draw_keyboard(self, p: QPainter, dark: bool, fg: QColor) -> None:
        p.fillRect(QRectF(0, RULER_HEIGHT, KEYBOARD_WIDTH, self.height()), QColor("#2a2f35") if dark else QColor("#eceff1"))
        row = self.row_height
        font = QFont(self.font())
        font.setPointSizeF(max(6.0, min(9.0, row * 0.7)))
        p.setFont(font)
        for pitch in range(self.low, self.high + 1):
            y = self.pitch_to_y(pitch)
            black = pitch % 12 in BLACK_KEYS
            key = QRectF(0, y, KEYBOARD_WIDTH * (0.62 if black else 1.0), row)
            p.fillRect(key, QColor("#111") if black else QColor("#f5f5f5"))
            p.setPen(QPen(QColor(0, 0, 0, 90), 1))
            p.drawRect(key)
            if pitch % 12 == 0 and row >= 7:                           # etiqueta en cada Do
                p.setPen(QColor("#333"))
                p.drawText(QRectF(KEYBOARD_WIDTH * 0.45, y, KEYBOARD_WIDTH * 0.55 - 2, row),
                           Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, pitch_name(pitch))

    def _draw_ruler(self, p: QPainter, t0: float, t1: float, dark: bool, fg: QColor) -> None:
        p.fillRect(QRectF(0, 0, self.width(), RULER_HEIGHT), QColor("#2a2f35") if dark else QColor("#eceff1"))
        p.setPen(fg)
        # paso de la marca: 1, 2, 5, 10, 30, 60 s según el zoom (que haya ~70 px entre etiquetas)
        step = next((s for s in (1, 2, 5, 10, 15, 30, 60, 120, 300) if s * self.px_per_second >= 70), 600)
        t = max(0, int(t0 // step) * step)
        while t <= t1:
            x = self.time_to_x(t)
            if x >= KEYBOARD_WIDTH:
                p.drawLine(QPointF(x, RULER_HEIGHT - 6), QPointF(x, RULER_HEIGHT))
                p.drawText(QPointF(x + 3, RULER_HEIGHT - 8), _format_time(t))
            t += step

    # ---------------------------------------------------------------- ratón

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().x() >= KEYBOARD_WIDTH:
            self.seek_requested.emit(max(0.0, min(self.x_to_time(event.position().x()), self.duration)))

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y() or event.angleDelta().x()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:        # Ctrl + rueda: zoom bajo el ratón
            factor = 1.15 if delta > 0 else 1 / 1.15
            self.set_zoom(self.px_per_second * factor, self.x_to_time(event.position().x()))
        elif event.modifiers() & Qt.KeyboardModifier.ShiftModifier:        # Mayús + rueda: subir/bajar tonos
            self.scroll_pitch(1 if delta > 0 else -1)
        else:                                                              # rueda: desplazar en el tiempo
            self.follow = False
            self.set_view_start(self.view_start - (delta / 120.0) * self.visible_seconds * 0.15)
        event.accept()

    def scroll_pitch(self, steps: int) -> None:
        span = self.high - self.low
        low = max(0, min(127 - span, self.low + steps * 2))
        if low != self.low:
            self.low, self.high = low, low + span
            self.update()


MAX_IMAGE_WIDTH = 16000         # px: límite para que una canción larga no genere una imagen enorme
MIN_IMAGE_PX_PER_SECOND = 20.0


def render_roll_image(notes_by_stem: dict, analysis=None, duration: float = 0.0, *, hidden=(), only: Optional[str] = None,
                      max_width: int = MAX_IMAGE_WIDTH, height: Optional[int] = None, palette=None):
    """
    Piano roll completo como QImage, sin necesitar una ventana visible (sirve también desde la terminal).
    Requiere que exista una QApplication (ver ensure_qt_app).
    """
    canvas = _Canvas()
    if palette is not None:
        canvas.setPalette(palette)
    canvas.duration = max(0.0, duration)
    canvas.set_notes(notes_by_stem)
    canvas.analysis = analysis
    canvas.hidden = set(hidden)
    canvas.only = only
    seconds = max(canvas.duration, 1.0)
    canvas.px_per_second = max(MIN_IMAGE_PX_PER_SECOND, min(80.0, (max_width - KEYBOARD_WIDTH) / seconds))
    width = int(min(max_width, KEYBOARD_WIDTH + seconds * canvas.px_per_second + 1))
    rows = canvas.high - canvas.low + 1
    canvas.setMinimumHeight(0)
    canvas.resize(width, height or int(RULER_HEIGHT + rows * 12))
    canvas.view_start = 0.0
    canvas.position = -1.0                      # fuera de la vista: no se dibuja el cabezal
    canvas.follow = False
    image = canvas.grab().toImage()
    canvas.deleteLater()
    return image


def save_roll_image(image, path, quality: int = 92) -> Path:
    """Guarda un QImage; el formato sale de la extensión (.png, .jpg). Los JPG no admiten transparencia: la imagen es opaca."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fmt = "JPG" if target.suffix.lower() in (".jpg", ".jpeg") else None
    if image.isNull() or not (image.save(str(target), fmt, quality) if fmt else image.save(str(target))):
        raise OSError(f"No se pudo guardar la imagen en {target}")
    return target


class PianoRollWidget(QWidget):
    # Piano roll con barra de desplazamiento. API pública:
    #   set_notes({stem: [NoteEvent]}) · set_analysis(MusicAnalysis | None) · set_position(s)
    #   set_stem_hidden(stem, bool) · set_duration(s) · set_zoom(px/s) · set_follow(bool)
    #   señal seek_requested(segundos) al hacer clic en la zona de notas

    seek_requested = Signal(float)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.canvas = _Canvas()
        self.scrollbar = QScrollBar(Qt.Orientation.Horizontal)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.scrollbar)

        self.canvas.seek_requested.connect(self.seek_requested)
        self.canvas.view_changed.connect(self._sync_scrollbar)
        self.scrollbar.valueChanged.connect(self._on_scroll)
        self._syncing = False
        self._sync_scrollbar()

    # ---------------------------------------------------------------- API

    def set_notes(self, notes_by_stem: dict[str, list[NoteEvent]]) -> None:
        self.canvas.set_notes(notes_by_stem)

    def set_analysis(self, analysis: Optional[MusicAnalysis]) -> None:
        self.canvas.analysis = analysis
        self.canvas.update()

    def set_duration(self, seconds: float) -> None:
        self.canvas.duration = max(0.0, seconds)
        self._sync_scrollbar()

    def set_position(self, seconds: float) -> None:
        self.canvas.set_position(seconds)

    def set_stem_hidden(self, stem: str, hidden: bool) -> None:
        (self.canvas.hidden.add if hidden else self.canvas.hidden.discard)(stem)
        self.canvas.update()

    def set_only_stem(self, stem: Optional[str]) -> None:
        # Muestra solo un stem (None = todos a la vez, cada uno de su color)
        self.canvas.only = stem
        self.canvas.update()

    def set_zoom(self, px_per_second: float) -> None:
        self.canvas.set_zoom(px_per_second)

    def set_follow(self, follow: bool) -> None:
        self.canvas.follow = follow
        if follow:
            self.canvas.set_position(self.canvas.position)

    def has_notes(self) -> bool:
        return bool(self.canvas.notes)

    def clear(self) -> None:
        self.canvas.hidden.clear()
        self.canvas.only = None
        self.canvas.analysis = None
        self.canvas.position = 0.0
        self.canvas.set_notes({})

    @property
    def stems(self) -> list[str]:
        return list(self.canvas.notes)

    def render_image(self, max_width: int = MAX_IMAGE_WIDTH, height: Optional[int] = None):
        """Dibuja la canción ENTERA (sin cabezal) en un QImage. Respeta pistas ocultas, la pista elegida y el análisis."""
        return render_roll_image(self.canvas.notes, self.canvas.analysis, self.canvas.duration,
                                 hidden=self.canvas.hidden, only=self.canvas.only, max_width=max_width,
                                 height=height, palette=self.canvas.palette())

    def save_image(self, path, max_width: int = MAX_IMAGE_WIDTH) -> Path:
        """Guarda el piano roll completo como PNG (u otro formato según la extensión)."""
        return save_roll_image(self.render_image(max_width), path)

    # ---------------------------------------------------------------- barra de scroll

    def _sync_scrollbar(self) -> None:
        c = self.canvas
        self._syncing = True
        try:
            self.scrollbar.setRange(0, int(c.max_view_start() * 1000))
            self.scrollbar.setPageStep(int(c.visible_seconds * 1000))
            self.scrollbar.setValue(int(max(0.0, min(c.view_start, c.max_view_start())) * 1000))
        finally:
            self._syncing = False

    def _on_scroll(self, value: int) -> None:
        if self._syncing:
            return
        self.canvas.follow = False                     # si el usuario mueve la barra, deja de seguir al cabezal
        self.canvas.set_view_start(value / 1000.0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_scrollbar()
