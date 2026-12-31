from __future__ import annotations

# Gráficos de barras y de pastel dibujados con QPainter. Es código propio a propósito: el módulo Qt Charts
# solo se ofrece con licencia GPL (o comercial), no LGPL como el resto de Qt, y obligaría a cambiar la licencia
# de toda la aplicación. Esto son ~250 líneas, sin dependencias, con los colores del tema.
#
#     chart.set_bars("SDR por pista", ["Voz", "Bajo"], [("SCNet", [8.1, 6.0]), ("Mega 53", [9.0, 5.2])], "dB",
#                    bands=[(6, 9), (5, 10)])          # bandas = rango normal de cada categoría (opcional)
#     chart.set_pie("Pistas que gana cada modelo", [("SCNet", 3), ("Mega 53", 1)])
#     chart.save_png(ruta)

import math
from pathlib import Path
from typing import Optional, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.gui.theme import theme_manager

EXTRA_COLORS = ("#f59e0b", "#10b981", "#ef4444", "#06b6d4", "#a855f7", "#84cc16", "#f97316", "#64748b")
MARGIN = 16
LEGEND_ROW = 20


def series_colors(count: int) -> list[QColor]:
    """Colores de las series: primero los del tema (principal, acento), luego una paleta fija y distinguible."""
    palette = theme_manager().palette()
    base = [palette.primary, palette.accent, *EXTRA_COLORS]
    return [QColor(base[i % len(base)]) for i in range(count)]


class ChartWidget(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(220)
        self._kind = "empty"
        self._title = ""
        self._message = ""
        self._categories: list[str] = []
        self._series: list[tuple[str, list[Optional[float]]]] = []
        self._unit = ""
        self._bands: Optional[list[Optional[tuple[float, float]]]] = None
        self._slices: list[tuple[str, float]] = []
        self._hatched: list[bool] = []
        self._slice_colors: Optional[list[QColor]] = None
        theme_manager().changed.connect(self.update)

    # ------------------------------------------------------------------ datos

    def clear(self, message: str = "") -> None:
        self._kind, self._message, self._title = "empty", message, ""
        self.update()

    def set_bars(self, title: str, categories: Sequence[str], series: Sequence[tuple[str, Sequence[Optional[float]]]],
                 unit: str = "", bands: Optional[Sequence[Optional[tuple[float, float]]]] = None) -> None:
        self._kind, self._title, self._unit = "bars", title, unit
        self._categories = list(categories)
        self._series = [(name, list(values)) for name, values in series]
        self._bands = list(bands) if bands is not None else None
        values = [v for _n, vs in self._series for v in vs if v is not None]
        if not self._categories or not values:
            self.clear(self._message or "")
            return
        self.update()

    def set_pie(self, title: str, slices: Sequence[tuple[str, float]], colors: Optional[Sequence[QColor]] = None,
                hatched: Optional[Sequence[bool]] = None) -> None:
        """`colors` y `hatched` van alineados con `slices` (los trozos a 0 se quitan junto con su color, así cada
        modelo conserva el suyo). Un trozo `hatched` se dibuja rayado (p. ej. «Empate»)."""
        self._kind, self._title = "pie", title
        colors = list(colors) if colors is not None else series_colors(len(slices))
        hatched = list(hatched) if hatched is not None else [False] * len(slices)
        keep = [i for i, (_l, value) in enumerate(slices) if value and value > 0]
        self._slices = [(slices[i][0], float(slices[i][1])) for i in keep]
        self._slice_colors = [colors[i % len(colors)] for i in keep] if colors else None
        self._hatched = [hatched[i] if i < len(hatched) else False for i in keep]
        if not self._slices:
            self.clear(self._message or "")
            return
        self.update()

    def set_message(self, message: str) -> None:
        """Texto que se enseña cuando no hay nada que dibujar."""
        self._message = message
        if self._kind == "empty":
            self.update()

    @property
    def kind(self) -> str:
        return self._kind

    def sizeHint(self) -> QSize:
        return QSize(520, 320)

    def render_image(self, scale: float = 2.0) -> QImage:
        size = self.size() if self.width() > 50 else QSize(900, 500)
        image = QImage(int(size.width() * scale), int(size.height() * scale), QImage.Format.Format_ARGB32)
        image.fill(QColor(theme_manager().palette().background))
        painter = QPainter(image)
        painter.scale(scale, scale)
        self._paint(painter, QRectF(0, 0, size.width(), size.height()))
        painter.end()
        return image

    def save_png(self, path: Path) -> Path:
        path = Path(path)
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            path = path.with_suffix(".png")
        if not self.render_image().save(str(path)):
            raise OSError(f"No se pudo guardar {path}")
        return path

    # ------------------------------------------------------------------ dibujo

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint(painter, QRectF(self.rect()))
        except Exception:                                 # un fallo al dibujar nunca debe salir de paintEvent
            pass
        finally:
            painter.end()

    def _paint(self, p: QPainter, area: QRectF) -> None:
        palette = theme_manager().palette()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        text = QColor(palette.text)
        muted = QColor(palette.text)
        muted.setAlpha(150)
        top = area.top() + MARGIN
        if self._title:
            font = QFont(self.font())
            font.setBold(True)
            font.setPointSizeF(font.pointSizeF() + 1)
            p.setFont(font)
            p.setPen(text)
            p.drawText(QRectF(area.left() + MARGIN, top, area.width() - 2 * MARGIN, 24),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title)
            top += 30
            p.setFont(self.font())
        body = QRectF(area.left() + MARGIN, top, area.width() - 2 * MARGIN, area.bottom() - MARGIN - top)
        if self._kind == "bars":
            self._paint_bars(p, body, text, muted, QColor(palette.border), QColor(palette.success))
        elif self._kind == "pie":
            self._paint_pie(p, body, text, QColor(palette.background))
        else:
            p.setPen(muted)
            p.drawText(body, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._message)

    def _paint_bars(self, p: QPainter, body: QRectF, text: QColor, muted: QColor, grid: QColor, band: QColor) -> None:
        metrics = QFontMetrics(self.font())
        colors = series_colors(len(self._series))
        # leyenda arriba (una fila por cada ~4 series)
        legend_h = self._legend(p, body, [name for name, _v in self._series], colors, text) if len(self._series) > 1 else 0
        has_bands = any(self._bands or [])
        if self._unit or has_bands:                      # unidad y aviso de la banda, en su fila bajo la leyenda, a la izquierda
            parts = [self.tr("Unidad: %1").replace("%1", self._unit)] if self._unit else []
            x = body.left()
            p.setPen(muted)
            text_rect = QRectF(x, body.top() + legend_h, body.width(), LEGEND_ROW)
            p.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "   ".join(parts))
            if has_bands:
                x += metrics.horizontalAdvance("   ".join(parts)) + (18 if parts else 0)
                shade = QColor(band)
                shade.setAlpha(70)
                p.fillRect(QRectF(x, body.top() + legend_h + 4, 12, 12), shade)
                p.drawText(QRectF(x + 16, body.top() + legend_h, body.right() - x - 16, LEGEND_ROW),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.tr("rango normal"))
            legend_h += LEGEND_ROW
        values = [v for _n, vs in self._series for v in vs if v is not None]
        bands = [b for b in (self._bands or []) if b]
        low = min([0.0, *values, *(b[0] for b in bands)])
        high = max([0.0, *values, *(b[1] for b in bands)])
        if high - low < 1e-9:
            high = low + 1.0
        step = _nice_step((high - low) / 5)
        low, high = math.floor(low / step) * step, math.ceil(high / step) * step
        axis_w = max(metrics.horizontalAdvance(f"{v:g}") for v in (low, high)) + 10
        label_h = metrics.height() + 6
        plot = QRectF(body.left() + axis_w, body.top() + legend_h + 6, body.width() - axis_w,
                      body.height() - legend_h - 6 - label_h)
        if plot.height() < 40 or plot.width() < 40:
            return

        def y_of(value: float) -> float:
            return plot.bottom() - (value - low) / (high - low) * plot.height()

        # rejilla y eje
        p.setFont(self.font())
        value = low
        while value <= high + 1e-9:
            y = y_of(value)
            p.setPen(QPen(grid, 1, Qt.PenStyle.SolidLine if abs(value) < 1e-9 else Qt.PenStyle.DotLine))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(muted)
            p.drawText(QRectF(body.left(), y - 9, axis_w - 6, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       f"{value:g}")
            value += step

        groups = len(self._categories)
        group_w = plot.width() / groups
        bar_w = min(46.0, group_w * 0.8 / max(1, len(self._series)))
        for g, category in enumerate(self._categories):
            x0 = plot.left() + g * group_w
            center = x0 + group_w / 2
            if self._bands and g < len(self._bands) and self._bands[g]:       # rango normal
                b_low, b_high = self._bands[g]
                shade = QColor(band)
                shade.setAlpha(40)
                p.fillRect(QRectF(x0 + group_w * 0.06, y_of(b_high), group_w * 0.88, y_of(b_low) - y_of(b_high)), shade)
            start = center - bar_w * len(self._series) / 2
            for s, (_name, vals) in enumerate(self._series):
                v = vals[g] if g < len(vals) else None
                if v is None:
                    continue
                y_top, y_zero = y_of(max(v, 0.0)), y_of(min(v, 0.0) if v < 0 else 0.0)
                rect = QRectF(start + s * bar_w + 1, min(y_of(v), y_of(0)), bar_w - 2, abs(y_of(v) - y_of(0)))
                path = QPainterPath()
                path.addRoundedRect(rect, 3, 3)
                p.fillPath(path, colors[s])
                p.setPen(text)
                label = f"{v:.1f}"
                if rect.width() >= metrics.horizontalAdvance(label) - 4:
                    ly = rect.top() - 4 if v >= 0 else rect.bottom() + metrics.ascent() + 2
                    p.drawText(QPointF(rect.center().x() - metrics.horizontalAdvance(label) / 2, ly), label)
            p.setPen(text)
            elided = metrics.elidedText(category, Qt.TextElideMode.ElideRight, int(group_w - 4))
            p.drawText(QRectF(x0, plot.bottom() + 4, group_w, label_h), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                       elided)

    def _paint_pie(self, p: QPainter, body: QRectF, text: QColor, background: QColor) -> None:
        metrics = QFontMetrics(self.font())
        total = sum(v for _l, v in self._slices)
        colors = self._slice_colors or series_colors(len(self._slices))
        legend_w = min(body.width() * 0.45, max(metrics.horizontalAdvance(f"{l}  {v:g} (100 %)") for l, v in self._slices) + 40)
        diameter = max(40.0, min(body.height(), body.width() - legend_w - 20))
        circle = QRectF(body.left(), body.top() + (body.height() - diameter) / 2, diameter, diameter)
        angle = 90 * 16
        hatched = self._hatched or [False] * len(self._slices)
        if len(self._slices) == 1:                       # un solo trozo (100 %): círculo entero, sin raya de separación
            p.setPen(Qt.PenStyle.NoPen)
            for brush in self._brushes(colors[0], hatched[0], text):
                p.setBrush(brush)
                p.drawEllipse(circle)
        for (label, value), color, stripes in zip(self._slices if len(self._slices) > 1 else [], colors, hatched):
            span = -int(round(value / total * 360 * 16))
            for n, brush in enumerate(self._brushes(color, stripes, text)):
                p.setPen(QPen(background, 2) if n == 0 else Qt.PenStyle.NoPen)
                p.setBrush(brush)
                p.drawPie(circle, angle, span)
            angle += span
        # agujero central (anillo) con el total
        hole = circle.adjusted(diameter * 0.28, diameter * 0.28, -diameter * 0.28, -diameter * 0.28)
        p.setBrush(background)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(hole)
        p.setPen(text)
        p.drawText(hole, Qt.AlignmentFlag.AlignCenter, f"{total:g}")
        # leyenda a la derecha
        x = circle.right() + 24
        y = body.top() + max(0.0, (body.height() - LEGEND_ROW * len(self._slices)) / 2)
        for (label, value), color, stripes in zip(self._slices, colors, hatched):
            p.setPen(Qt.PenStyle.NoPen)
            for brush in self._brushes(color, stripes, text):
                p.setBrush(brush)
                p.drawRoundedRect(QRectF(x, y + 2, 16, 16), 3, 3)
            p.setPen(text)
            share = 100 * value / total
            p.drawText(QRectF(x + 22, y, body.right() - x - 22, LEGEND_ROW), Qt.AlignmentFlag.AlignVCenter,
                       metrics.elidedText(f"{label}  {value:g} ({share:.0f} %)", Qt.TextElideMode.ElideRight,
                                          int(body.right() - x - 18)))
            y += LEGEND_ROW

    @staticmethod
    def _brushes(color: QColor, hatched: bool, ink: QColor) -> list[QBrush]:
        """Relleno de un trozo: liso, o (rayado) un fondo apagado con rayas diagonales encima."""
        if not hatched:
            return [QBrush(color)]
        base = QColor(color)
        base.setAlpha(90)
        stripes = QColor(ink)
        stripes.setAlpha(170)
        return [QBrush(base), QBrush(stripes, Qt.BrushStyle.BDiagPattern)]

    def _legend(self, p: QPainter, body: QRectF, names: list[str], colors: list[QColor], text: QColor) -> float:
        metrics = QFontMetrics(self.font())
        x, y = body.left(), body.top()
        for name, color in zip(names, colors):
            width = metrics.horizontalAdvance(name) + 30
            if x + width > body.right() and x > body.left():
                x, y = body.left(), y + LEGEND_ROW
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(x, y + 4, 12, 12), 3, 3)
            p.setPen(text)
            p.drawText(QRectF(x + 16, y, width, LEGEND_ROW), Qt.AlignmentFlag.AlignVCenter, name)
            x += width
        return y - body.top() + LEGEND_ROW


def _nice_step(raw: float) -> float:
    if raw <= 0:
        return 1.0
    exponent = math.floor(math.log10(raw))
    fraction = raw / 10 ** exponent
    nice = 1 if fraction <= 1 else 2 if fraction <= 2 else 5 if fraction <= 5 else 10
    return nice * 10 ** exponent
