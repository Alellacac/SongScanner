from __future__ import annotations

# Fondo animado: puntos que flotan despacio y se unen con líneas cuando están cerca (entre ellos y con el
# ratón). Es código propio con QPainter: no depende de ninguna librería, así que no añade licencias.
#
# ParticleStack es un QStackedWidget normal que, además, se pinta ese fondo. En main_window.ui es el
# «contentStack» (promocionado): las páginas son transparentes y el fondo se ve entre sus tarjetas.
#
# Para que no cueste nada cuando no hace falta, la animación se PARA sola si la ventana no está activa o
# visible, y en las páginas indicadas en `quiet_pages` (el reproductor: ahí manda la música).
#
# Se activa / desactiva en Opciones (SONGSCANNER_BACKGROUND=particles | none en el .env).

import math
import os
import random
from typing import Optional

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import QStackedWidget, QWidget

from app.gui.theme import theme_manager

ENV_KEY = "SONGSCANNER_BACKGROUND"
PARTICLES, NONE = "particles", "none"

FPS = 30
DENSITY = 1 / 9000             # puntos por píxel² (≈ 90 en una ventana de 1200 × 700)
MAX_POINTS = 110
SPEED = 16.0                   # píxeles por segundo
LINK_DISTANCE = 130.0          # dos puntos más cerca que esto se unen
MOUSE_DISTANCE = 190.0         # el ratón une los puntos de alrededor…
MOUSE_PULL = 0.35              # …y los atrae un poco (0 = nada)
DOT_RADIUS = 2.0
DOT_ALPHA, LINK_ALPHA, MOUSE_ALPHA = 130, 75, 150      # opacidad máxima (0-255)


def background_mode() -> str:
    return NONE if os.getenv(ENV_KEY, PARTICLES).strip().lower() in ("none", "off", "0", "false", "no") else PARTICLES


class ParticleField:
    """La simulación, sin nada de Qt de pantalla: se puede probar sola."""

    def __init__(self, seed: Optional[int] = None) -> None:
        self._random = random.Random(seed)
        self.points: list[list[float]] = []            # [x, y, vx, vy]
        self.width = self.height = 0.0

    def resize(self, width: float, height: float) -> None:
        self.width, self.height = max(0.0, width), max(0.0, height)
        wanted = min(MAX_POINTS, int(self.width * self.height * DENSITY))
        while len(self.points) < wanted:
            angle = self._random.uniform(0, 2 * math.pi)
            speed = self._random.uniform(0.4, 1.0) * SPEED
            self.points.append([self._random.uniform(0, self.width), self._random.uniform(0, self.height),
                                math.cos(angle) * speed, math.sin(angle) * speed])
        del self.points[wanted:]
        for point in self.points:                      # al encoger la ventana, nadie se queda fuera
            point[0], point[1] = min(point[0], self.width), min(point[1], self.height)

    def step(self, dt: float, mouse: Optional[tuple[float, float]] = None) -> None:
        dt = min(dt, 0.1)                              # tras una pausa larga no se da un salto
        for point in self.points:
            x, y, vx, vy = point
            if mouse is not None:
                dx, dy = mouse[0] - x, mouse[1] - y
                distance = math.hypot(dx, dy)
                if 1.0 < distance < MOUSE_DISTANCE:
                    pull = MOUSE_PULL * SPEED * (1 - distance / MOUSE_DISTANCE) * dt
                    x, y = x + dx / distance * pull, y + dy / distance * pull
            x, y = x + vx * dt, y + vy * dt
            if x < 0 or x > self.width:                # rebota en los bordes
                vx, x = -vx, min(max(x, 0.0), self.width)
            if y < 0 or y > self.height:
                vy, y = -vy, min(max(y, 0.0), self.height)
            point[0], point[1], point[2], point[3] = x, y, vx, vy

    def links(self) -> list[tuple[int, int, float]]:
        """Pares de puntos cercanos: (i, j, cercanía 0-1)."""
        found = []
        points, limit = self.points, LINK_DISTANCE
        for i in range(len(points)):
            xi, yi = points[i][0], points[i][1]
            for j in range(i + 1, len(points)):
                dx = points[j][0] - xi
                if dx > limit or dx < -limit:
                    continue
                dy = points[j][1] - yi
                if dy > limit or dy < -limit:
                    continue
                distance = math.hypot(dx, dy)
                if distance < limit:
                    found.append((i, j, 1 - distance / limit))
        return found


class ParticleStack(QStackedWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.field = ParticleField()
        self.quiet_pages: set[int] = set()             # índices de página donde NO se anima
        self._enabled = background_mode() == PARTICLES
        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / FPS))
        self._timer.timeout.connect(self._tick)
        self.currentChanged.connect(lambda _i: self._update_running())
        theme_manager().changed.connect(self.update)

    # ------------------------------------------------------------------ encender / apagar

    @property
    def animated(self) -> bool:
        return self._enabled

    def set_animated(self, on: bool) -> None:
        self._enabled = bool(on)
        self._update_running()
        self.update()

    @property
    def running(self) -> bool:
        """¿Se está moviendo ahora mismo?"""
        return self._timer.isActive() and self._should_run()

    def _should_run(self) -> bool:
        window = self.window()
        return (self._enabled and self.isVisible() and self.currentIndex() not in self.quiet_pages
                and window is not None and window.isActiveWindow() and not window.isMinimized())

    def _update_running(self) -> None:
        # El reloj va mientras el fondo está activado y a la vista; cada tic decide si toca moverse (un tic
        # «en blanco» no cuesta nada y así la animación se reanuda sola al volver a la ventana).
        if self._enabled and self.isVisible():
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._update_running()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.field.resize(self.width(), self.height())

    # ------------------------------------------------------------------ animación

    def _mouse(self) -> Optional[tuple[float, float]]:
        position = self.mapFromGlobal(QCursor.pos())
        if self.rect().contains(position):
            return float(position.x()), float(position.y())
        return None

    def _tick(self) -> None:
        if not self._should_run():                     # ventana sin foco, minimizada, página «tranquila»…
            return
        self.field.step(self._timer.interval() / 1000, self._mouse())
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            palette = theme_manager().palette()
            painter.fillRect(self.rect(), QColor(palette.background))
            if not self._enabled or self.currentIndex() in self.quiet_pages:
                return
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            points = self.field.points
            line = QColor(palette.primary)
            for i, j, closeness in self.field.links():
                line.setAlpha(int(LINK_ALPHA * closeness))
                painter.setPen(QPen(line, 1.0))
                painter.drawLine(QPointF(points[i][0], points[i][1]), QPointF(points[j][0], points[j][1]))
            mouse = self._mouse()
            if mouse is not None:
                glow = QColor(palette.accent)
                for x, y, _vx, _vy in points:
                    distance = math.hypot(mouse[0] - x, mouse[1] - y)
                    if distance < MOUSE_DISTANCE:
                        glow.setAlpha(int(MOUSE_ALPHA * (1 - distance / MOUSE_DISTANCE)))
                        painter.setPen(QPen(glow, 1.2))
                        painter.drawLine(QPointF(x, y), QPointF(*mouse))
            dot = QColor(palette.accent)
            dot.setAlpha(DOT_ALPHA)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(dot)
            for x, y, _vx, _vy in points:
                painter.drawEllipse(QPointF(x, y), DOT_RADIUS, DOT_RADIUS)
        except Exception:                              # un fallo al dibujar nunca debe salir de paintEvent
            pass
        finally:
            painter.end()
