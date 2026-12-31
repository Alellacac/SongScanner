from __future__ import annotations

# Dibuja una partitura SIMPLIFICADA de un stem como imagen (QImage), sin music21, sin MuseScore y sin ventana.
# Parte de las mismas notas cuantizadas y reducidas que usa la exportación MusicXML (reduce_to_chords), así que
# lo que se ve es lo que contiene la partitura: un pentagrama, una voz, acordes cuando hay notas simultáneas.
# Limitaciones a propósito: sin ligaduras de corchea (cada corchea lleva su corchete), sin voces múltiples ni
# articulaciones. Para una partitura editable y completa está el MusicXML.

import statistics
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QImage, QPainter, QPainterPath, QPen

from app.core.models.note import NoteEvent
from app.core.music.analysis import MusicAnalysis, quantize
from app.core.music.score import MONOPHONIC_STEMS, reduce_to_chords, score_summary

SPACE = 9.0                       # distancia entre líneas del pentagrama (unidades lógicas)
SCALE = 1.6                       # factor de resolución de la imagen
MARGIN = 34.0
BARS_PER_SYSTEM = 4
MAX_BARS = 240                    # tope para que una canción larga no genere una imagen gigante
HEAD_W = SPACE * 1.3
DURATIONS = (4.0, 3.0, 2.0, 1.5, 1.0, 0.75, 0.5, 0.25)      # en negras: redonda, blanca con puntillo, ... semicorchea

_SHARP_SPELL = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (3, 0), (3, 1), (4, 0), (4, 1), (5, 0), (5, 1), (6, 0)]
_FLAT_SPELL = [(0, 0), (1, -1), (1, 0), (2, -1), (2, 0), (3, 0), (4, -1), (4, 0), (5, -1), (5, 0), (6, -1), (6, 0)]
_SHARP_ORDER = [3, 0, 4, 1, 5, 2, 6]       # fa do sol re la mi si
_FLAT_ORDER = [6, 2, 5, 1, 4, 0, 3]        # si mi la re sol do fa
_KEY_SIGN_POSITIONS = {                    # dónde se escribe cada alteración de la armadura (fa do sol re la mi si / si mi la re sol do fa)
    ("treble", True): [38, 35, 39, 36, 33, 37, 34], ("treble", False): [34, 37, 33, 36, 32, 35, 31],
    ("bass", True): [24, 21, 25, 22, 19, 23, 20], ("bass", False): [20, 23, 19, 22, 18, 21, 17],
}
_CLEF_BOTTOM = {"treble": 30, "bass": 18}  # índice diatónico (octava*7 + letra) de la línea inferior: Mi4 / Sol2


@dataclass
class _Piece:
    bar: int
    beat: float
    duration: float
    pitches: list[int]              # vacío = silencio
    tie_next: bool = False


def split_duration(start: float, length: float, bar_beats: int) -> list[tuple[float, float, bool]]:
    """Parte una duración en figuras escribibles sin cruzar el compás: [(inicio, figura, ligada_con_la_siguiente)]."""
    out: list[tuple[float, float, bool]] = []
    eps = 1e-6
    while length > eps:
        bar_end = (int(start // bar_beats + eps) + 1) * bar_beats
        chunk = min(length, bar_end - start)
        figure = next((d for d in DURATIONS if d <= chunk + eps), None)
        if figure is None:
            break
        out.append((start, figure, True))
        start += figure
        length -= figure
    if out:
        s, f, _ = out[-1]
        out[-1] = (s, f, False)
    return out


def build_pieces(events: list[tuple[float, float, list[int], int]], bar_beats: int) -> list[_Piece]:
    pieces: list[_Piece] = []
    cursor = 0.0

    def add(start: float, length: float, pitches: list[int]) -> None:
        for s, figure, tied in split_duration(start, length, bar_beats):
            pieces.append(_Piece(int(s // bar_beats + 1e-6), s % bar_beats if s % bar_beats > 1e-6 else 0.0,
                                 figure, list(pitches), tied and bool(pitches)))

    for offset, length, pitches, _velocity in events:
        if offset > cursor + 1e-6:
            add(cursor, offset - cursor, [])
        add(offset, length, pitches)
        cursor = max(cursor, offset + length)
    return pieces


def spell(pitch: int, flats: bool) -> tuple[int, int, int]:
    """(índice diatónico, alteración -1/0/+1, letra 0-6) de una altura MIDI."""
    letter, alter = (_FLAT_SPELL if flats else _SHARP_SPELL)[pitch % 12]
    octave = pitch // 12 - 1
    return octave * 7 + letter, alter, letter


def key_alterations(fifths: int) -> dict[int, int]:
    order = _SHARP_ORDER if fifths > 0 else _FLAT_ORDER
    sign = 1 if fifths > 0 else -1
    return {letter: sign for letter in order[:abs(fifths)]}


def _pick_font(candidates: list[str], codepoint: int, fallback: str) -> str:
    families = set(QFontDatabase.families())
    for name in candidates:
        if name in families and QFontMetrics(QFont(name, 20)).inFontUcs4(codepoint):
            return name
    return fallback


def _clef_for(events) -> str:
    median = statistics.median(p for _, _, pitches, _ in events for p in pitches)
    return "bass" if median < 55 else "treble"


class _Engraver:
    def __init__(self, analysis: MusicAnalysis, clef: str, title: str, subtitle: str, pieces: list[_Piece]) -> None:
        self.analysis, self.clef, self.title, self.subtitle = analysis, clef, title, subtitle
        self.pieces = pieces
        self.flats = analysis.key.uses_flats
        self.bar_beats = analysis.meter.beats_per_bar
        self.bottom_idx = _CLEF_BOTTOM[clef]
        self.key_alter = key_alterations(analysis.key.fifths)
        self.beat_px = 58.0
        self.bar_w = self.bar_beats * self.beat_px
        self.n_bars = min(MAX_BARS, max((p.bar for p in pieces), default=0) + 1)
        self.truncated = any(p.bar >= MAX_BARS for p in pieces)
        self.by_bar: dict[int, list[_Piece]] = defaultdict(list)
        for p in pieces:
            if p.bar < MAX_BARS:
                self.by_bar[p.bar].append(p)
        self.clef_font = _pick_font(["Bravura", "Noto Music", "Segoe UI Symbol", "Symbola", "DejaVu Sans"], 0x1D11E, "")
        self.sign_font = _pick_font(["Segoe UI Symbol", "DejaVu Sans", "Arial Unicode MS", "Noto Sans Symbols2"], 0x266F, "Serif")
        self.head_x = MARGIN + 10 + 34 + abs(analysis.key.fifths) * 11 + 6      # tras corchete, clave y armadura
        self.time_w = 30.0

    # ------------------------------------------------------------ geometría

    def idx_to_y(self, idx: int, staff_bottom: float) -> float:
        return staff_bottom - (idx - self.bottom_idx) * SPACE / 2

    def system_range(self, first_bar: int, count: int) -> tuple[int, int]:
        idxs = [spell(pitch, self.flats)[0] for b in range(first_bar, first_bar + count)
                for p in self.by_bar.get(b, []) for pitch in p.pitches]
        if not idxs:
            return self.bottom_idx, self.bottom_idx + 8
        return min(idxs + [self.bottom_idx]), max(idxs + [self.bottom_idx + 8])

    # ------------------------------------------------------------ imagen

    def render(self) -> QImage:
        systems = [(first, min(BARS_PER_SYSTEM, self.n_bars - first)) for first in range(0, self.n_bars, BARS_PER_SYSTEM)]
        header = 74.0
        heights = []
        for first, count in systems:
            low, high = self.system_range(first, count)
            above = 3.5 * SPACE + max(0, high - (self.bottom_idx + 8)) * SPACE / 2 + 12
            below = 3.5 * SPACE + max(0, self.bottom_idx - low) * SPACE / 2 + 12
            heights.append((above, below))
        width = self.head_x + self.time_w + self.bar_w * BARS_PER_SYSTEM + MARGIN
        height = header + sum(a + 4 * SPACE + b for a, b in heights) + (24 if self.truncated else 0) + MARGIN
        image = QImage(int(width * SCALE), int(height * SCALE), QImage.Format.Format_RGB32)
        image.fill(QColor("#ffffff"))
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.scale(SCALE, SCALE)
        ink = QColor("#111111")
        p.setPen(ink)
        self._header(p, width)
        y = header
        for (first, count), (above, below) in zip(systems, heights):
            staff_top = y + above
            self._system(p, first, count, staff_top, first == 0, width)
            y = staff_top + 4 * SPACE + below
        if self.truncated:
            f = QFont("Serif", 9)
            f.setItalic(True)
            p.setFont(f)
            p.drawText(QPointF(MARGIN, y + 12), f"… partitura recortada a {MAX_BARS} compases; el MusicXML contiene la canción entera.")
        p.end()
        return image

    def _header(self, p: QPainter, width: float) -> None:
        f = QFont("Serif", 17)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 12, width, 28), Qt.AlignmentFlag.AlignCenter, self.title)
        f2 = QFont("Serif", 10)
        p.setFont(f2)
        p.drawText(QRectF(0, 42, width, 20), Qt.AlignmentFlag.AlignCenter, self.subtitle)

    # ------------------------------------------------------------ un sistema (una línea de compases)

    def _system(self, p: QPainter, first: int, count: int, staff_top: float, first_system: bool, width: float) -> None:
        bottom = staff_top + 4 * SPACE
        left = MARGIN + 10
        x_start = self.head_x - 6 + (self.time_w if first_system else 0.0)
        right = x_start + self.bar_w * count
        p.setPen(QPen(QColor("#111111"), 0.9))
        for line in range(5):
            y = staff_top + line * SPACE
            p.drawLine(QPointF(left, y), QPointF(right, y))
        p.drawLine(QPointF(left, staff_top), QPointF(left, bottom))
        self._draw_clef(p, left + 4, staff_top, bottom)
        self._draw_key_signature(p, left + 38, bottom)
        if first_system:
            self._draw_time_signature(p, self.head_x - 6 + 4, staff_top)
        f = QFont("Sans Serif", 7)
        p.setFont(f)
        for k in range(count):
            bar_x = x_start + k * self.bar_w
            p.setPen(QColor("#666666"))
            if k == 0:
                p.drawText(QPointF(bar_x + 3, staff_top - 9), str(first + k + 1))
            p.setPen(QPen(QColor("#111111"), 1.1))
            end_x = bar_x + self.bar_w
            last = first + k == self.n_bars - 1
            if last:
                p.drawLine(QPointF(end_x - 3, staff_top), QPointF(end_x - 3, bottom))
                p.setPen(QPen(QColor("#111111"), 3))
                p.drawLine(QPointF(end_x, staff_top), QPointF(end_x, bottom))
            else:
                p.drawLine(QPointF(end_x, staff_top), QPointF(end_x, bottom))
            self._draw_bar(p, first + k, bar_x, bottom)
        self._draw_ties(p, first, count, x_start, bottom)

    def _draw_clef(self, p: QPainter, x: float, top: float, bottom: float) -> None:
        p.setPen(QColor("#111111"))
        if self.clef_font:
            glyph = "\U0001D11E" if self.clef == "treble" else "\U0001D122"
            f = QFont(self.clef_font)
            f.setPixelSize(int(SPACE * (6.6 if self.clef == "treble" else 4.2)))
            p.setFont(f)
            y = bottom + SPACE * (0.9 if self.clef == "treble" else -2.0)
            p.drawText(QPointF(x, y), glyph)
            return
        f = QFont("Serif", 24)                       # sin fuente musical: letra de la clave (G = Sol, F = Fa)
        f.setBold(True)
        f.setItalic(True)
        p.setFont(f)
        line_y = bottom - SPACE if self.clef == "treble" else top + SPACE
        p.drawText(QPointF(x + 2, line_y + 9), "G" if self.clef == "treble" else "F")

    def _draw_key_signature(self, p: QPainter, x: float, bottom: float) -> None:
        fifths = self.analysis.key.fifths
        if fifths == 0:
            return
        sharps = fifths > 0
        positions = _KEY_SIGN_POSITIONS[(self.clef, sharps)]          # índice diatónico de cada alteración, en orden
        for n in range(abs(fifths)):
            self._draw_sign(p, x + n * 11, self.idx_to_y(positions[n], bottom), 1 if sharps else -1)

    def _draw_sign(self, p: QPainter, x: float, y: float, alter: int) -> None:
        f = QFont(self.sign_font)
        f.setPixelSize(int(SPACE * 2.4))
        p.setFont(f)
        p.setPen(QColor("#111111"))
        p.drawText(QPointF(x, y + SPACE * 0.8), {1: "♯", -1: "♭", 0: "♮"}[alter])

    def _draw_time_signature(self, p: QPainter, x: float, top: float) -> None:
        f = QFont("Serif", 15)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#111111"))
        p.drawText(QRectF(x, top - 2, 22, 2 * SPACE), Qt.AlignmentFlag.AlignCenter, str(self.bar_beats))
        p.drawText(QRectF(x, top + 2 * SPACE - 2, 22, 2 * SPACE), Qt.AlignmentFlag.AlignCenter, "4")

    # ------------------------------------------------------------ un compás

    def _piece_x(self, bar_x: float, piece: _Piece) -> float:
        pad = 16.0
        return bar_x + pad + piece.beat / self.bar_beats * (self.bar_w - 2 * pad)

    def _draw_bar(self, p: QPainter, bar: int, bar_x: float, staff_bottom: float) -> None:
        state: dict[int, int] = {}
        self._positions = getattr(self, "_positions", {})
        pieces = sorted(self.by_bar.get(bar, []), key=lambda q: q.beat)
        if not pieces:
            self._draw_rest(p, bar_x + self.bar_w / 2, staff_bottom, 4.0, whole_bar=True)
            return
        for piece in pieces:
            x = self._piece_x(bar_x, piece)
            if not piece.pitches:
                whole = piece.duration >= self.bar_beats
                self._draw_rest(p, bar_x + self.bar_w / 2 if whole else x, staff_bottom, piece.duration, whole_bar=whole)
                continue
            self._draw_chord(p, piece, x, staff_bottom, state, bar)

    def _draw_chord(self, p: QPainter, piece: _Piece, x: float, bottom: float, state: dict[int, int], bar: int) -> None:
        spelled = sorted({spell(pitch, self.flats) for pitch in piece.pitches})
        middle = self.bottom_idx + 4
        extreme = max(spelled, key=lambda s: abs(s[0] - middle))
        stem_up = extreme[0] < middle
        has_stem = piece.duration < 4.0
        hollow = piece.duration >= 2.0
        # cabezas desplazadas cuando hay segundas (notas contiguas en el pentagrama)
        shifted: set[int] = set()
        ordered = spelled if stem_up else list(reversed(spelled))
        for prev, cur in zip(ordered, ordered[1:]):
            if abs(cur[0] - prev[0]) == 1 and prev[0] not in shifted:
                shifted.add(cur[0])
        offset_x = HEAD_W if stem_up else -HEAD_W
        ink = QColor("#111111")

        for idx, alter, letter in spelled:
            y = self.idx_to_y(idx, bottom)
            hx = x + (offset_x if idx in shifted else 0.0)
            self._ledger_lines(p, hx, idx, bottom)
            current = state.get(idx, self.key_alter.get(letter, 0))
            if alter != current:
                self._draw_sign(p, hx - HEAD_W - 10, y, alter)
                state[idx] = alter
            p.save()
            p.translate(hx, y)
            p.rotate(-20)
            p.setPen(QPen(ink, 1.2))
            p.setBrush(QColor("#ffffff") if hollow else ink)
            p.drawEllipse(QRectF(-HEAD_W / 2, -SPACE / 2 + 0.4, HEAD_W, SPACE - 0.8))
            p.restore()
            if piece.duration in (3.0, 1.5, 0.75):
                dot_y = y - SPACE / 2 if (idx - self.bottom_idx) % 2 == 0 else y
                p.setBrush(ink)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(hx + HEAD_W * 0.5 + 4.5, dot_y), 1.5, 1.5)
        if has_stem:
            ys = [self.idx_to_y(s[0], bottom) for s in spelled]
            stem_x = x + HEAD_W / 2 - 0.6 if stem_up else x - HEAD_W / 2 + 0.6
            if stem_up:
                y0, y1 = max(ys), min(ys) - 3.5 * SPACE
            else:
                y0, y1 = min(ys), max(ys) + 3.5 * SPACE
            p.setPen(QPen(ink, 1.1))
            p.drawLine(QPointF(stem_x, y0), QPointF(stem_x, y1))
            flags = 2 if piece.duration < 0.5 else (1 if piece.duration < 1.0 else 0)
            for k in range(flags):
                d = k * SPACE * 0.8
                path = QPainterPath()
                if stem_up:
                    path.moveTo(stem_x, y1 + d)
                    path.cubicTo(stem_x + SPACE * 0.2, y1 + d + SPACE * 1.0, stem_x + SPACE * 1.5, y1 + d + SPACE * 1.2, stem_x + SPACE * 1.0, y1 + d + SPACE * 2.6)
                else:
                    path.moveTo(stem_x, y1 - d)
                    path.cubicTo(stem_x + SPACE * 0.2, y1 - d - SPACE * 1.0, stem_x + SPACE * 1.5, y1 - d - SPACE * 1.2, stem_x + SPACE * 1.0, y1 - d - SPACE * 2.6)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(ink, 1.5))
                p.drawPath(path)
        self._positions[(bar, piece.beat, tuple(sorted(piece.pitches)))] = (x, stem_up, bottom)

    def _ledger_lines(self, p: QPainter, x: float, idx: int, bottom: float) -> None:
        p.setPen(QPen(QColor("#111111"), 0.9))
        half = HEAD_W * 0.95
        if idx < self.bottom_idx:
            for line in range(self.bottom_idx - 2, idx - 1, -2):
                y = self.idx_to_y(line, bottom)
                p.drawLine(QPointF(x - half, y), QPointF(x + half, y))
        top_idx = self.bottom_idx + 8
        if idx > top_idx:
            for line in range(top_idx + 2, idx + 1, 2):
                y = self.idx_to_y(line, bottom)
                p.drawLine(QPointF(x - half, y), QPointF(x + half, y))

    def _draw_rest(self, p: QPainter, x: float, bottom: float, duration: float, *, whole_bar: bool) -> None:
        ink = QColor("#111111")
        top = bottom - 4 * SPACE
        p.setPen(QPen(ink, 1.2))
        p.setBrush(ink)
        if whole_bar or duration >= 4.0:                       # silencio de redonda: cuelga de la 4.ª línea
            y = top + SPACE
            p.drawRect(QRectF(x - HEAD_W / 2, y, HEAD_W, SPACE * 0.5))
        elif duration >= 2.0:                                  # de blanca: se apoya en la línea central
            y = top + 2 * SPACE
            p.drawRect(QRectF(x - HEAD_W / 2, y - SPACE * 0.5, HEAD_W, SPACE * 0.5))
        elif duration >= 1.0:                                  # de negra: zigzag
            path = QPainterPath()
            cx, cy = x, top + SPACE * 0.8
            path.moveTo(cx - 2, cy)
            path.lineTo(cx + 3, cy + SPACE * 0.9)
            path.lineTo(cx - 2, cy + SPACE * 1.7)
            path.lineTo(cx + 3, cy + SPACE * 2.5)
            path.cubicTo(cx - 3, cy + SPACE * 2.4, cx - 3, cy + SPACE * 3.2, cx + 1, cy + SPACE * 3.3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink, 1.8))
            p.drawPath(path)
        else:                                                  # corchea / semicorchea: bolitas y diagonal
            marks = 1 if duration >= 0.5 else 2
            cy = top + 2 * SPACE
            p.setPen(QPen(ink, 1.3))
            p.drawLine(QPointF(x + 2.5, cy - SPACE * 0.6), QPointF(x - 2.0, cy + SPACE * (1.1 + 0.8 * (marks - 1))))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            for k in range(marks):
                p.drawEllipse(QPointF(x - 2.5 + k * -1.5, cy - SPACE * 0.4 + k * SPACE * 0.8), 2.0, 2.0)
        if duration in (3.0, 1.5, 0.75) and not whole_bar:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            p.drawEllipse(QPointF(x + HEAD_W * 0.5 + 3.5, top + 2 * SPACE - SPACE * 0.5), 1.5, 1.5)

    def _draw_ties(self, p: QPainter, first: int, count: int, x_start: float, bottom: float) -> None:
        # Ligaduras de unión entre figuras de un mismo sistema (las que cruzan de una línea a otra se omiten).
        flat = sorted((piece for b in range(first, first + count) for piece in self.by_bar.get(b, [])),
                      key=lambda q: (q.bar, q.beat))
        for piece, nxt in zip(flat, flat[1:]):
            if not piece.tie_next or not nxt.pitches:
                continue
            x0 = x_start + (piece.bar - first) * self.bar_w
            x1 = x_start + (nxt.bar - first) * self.bar_w
            ax, bx = self._piece_x(x0, piece), self._piece_x(x1, nxt)
            stem_up = self._positions.get((piece.bar, piece.beat, tuple(sorted(piece.pitches))), (0, True, 0))[1]
            for pitch in set(piece.pitches) & set(nxt.pitches):
                idx = spell(pitch, self.flats)[0]
                y = self.idx_to_y(idx, bottom) + (SPACE * 0.7 if stem_up else -SPACE * 0.7)
                path = QPainterPath(QPointF(ax + HEAD_W * 0.5, y))
                bend = SPACE * 0.9 if stem_up else -SPACE * 0.9
                path.quadTo(QPointF((ax + bx) / 2, y + bend), QPointF(bx - HEAD_W * 0.5, y))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor("#111111"), 1.1))
                p.drawPath(path)


def render_score_image(notes: list[NoteEvent], analysis: MusicAnalysis, *, stem: str, title: str = "",
                       stem_name: Optional[str] = None) -> QImage:
    """
    Partitura simplificada de un stem como QImage. Lanza ValueError si no hay notas que escribir.
    Requiere una QApplication (ver app.gui.qt_app.ensure_qt_app).
    """
    quantized = quantize(notes, analysis)
    events = reduce_to_chords(quantized, monophonic=stem in MONOPHONIC_STEMS)
    if not events:
        raise ValueError("No hay notas que escribir en la partitura")
    pieces = build_pieces(events, analysis.meter.beats_per_bar)
    name = stem_name or stem
    subtitle = f"{name} · {score_summary(analysis)} · transcripción automática (notación simplificada)"
    engraver = _Engraver(analysis, _clef_for(events), title or "SongScanner", subtitle, pieces)
    return engraver.render()
