from __future__ import annotations

# Tiempo que falta de un trabajo (la ventanita de progreso).
#
# Por qué no basta con «llevas T y vas por el f %»: los separadores avisan del progreso a saltos (al acabar cada
# trozo de canción) y el primer trozo incluye cargar el modelo. Con la fórmula ingenua T·(1−f)/f, entre aviso y aviso
# f no cambia pero T sí, así que la cifra CRECE sin parar; y al principio sale disparada por el tiempo de carga.
#
# Lo que se hace aquí:
#   * El ritmo se mide entre avisos de progreso, a partir del primer aviso con avance real (> 2 %): lo anterior
#     (cargar o descargar el modelo, el primer trozo) no cuenta.
#     Se usa una ventana de los últimos avisos para adaptarse si el ritmo cambia (p. ej. de separar a transcribir).
#   * Entre aviso y aviso la cifra solo BAJA (cuenta atrás). En cada aviso se recalcula y se suaviza para que no salte.
#   * Mientras no hay ritmo propio, se usa la previsión (historial de este separador o la estimación de Evaluar).
#   * Cuando ya hay ritmo propio, la previsión pierde peso según avanza el trabajo.

import time
from typing import Callable, Optional

WINDOW = 8                 # avisos que se miran para el ritmo
LOADING = 0.02             # avisos hasta aquí = «cargando modelo»: no sirven de referencia
SMOOTH = 0.5               # 0 = solo lo nuevo, 1 = no cambia nunca


class Eta:
    def __init__(self, clock: Optional[Callable[[], float]] = None) -> None:
        self._clock = clock or (lambda: time.monotonic())     # se lee al llamar (los tests cambian el reloj)
        self.reset()

    def reset(self) -> None:
        self.started = self._clock()
        self._samples: list[tuple[float, float]] = []            # (instante, fracción) cuando la fracción sube
        self._estimate: Optional[float] = None                   # segundos que faltaban en el último aviso
        self._at = self.started

    def update(self, fraction: float) -> None:
        if fraction is None or fraction <= LOADING:
            return
        now = self._clock()
        if self._samples and fraction <= self._samples[-1][1]:
            return                                               # sin avance: la cuenta atrás sigue sola
        self._samples.append((now, fraction))
        if len(self._samples) < 2:
            return
        t0, f0 = self._samples[max(0, len(self._samples) - 1 - WINDOW)]
        if now <= t0 or fraction <= f0:
            return
        raw = (1.0 - fraction) * (now - t0) / (fraction - f0)
        if self._estimate is None:
            self._estimate = raw
        else:
            projected = max(0.0, self._estimate - (now - self._at))
            self._estimate = SMOOTH * projected + (1 - SMOOTH) * raw
        self._at = now

    def remaining(self, expected: Optional[float] = None) -> Optional[float]:
        """Segundos que faltan (None si aún no se sabe). `expected` = duración prevista del trabajo entero."""
        now = self._clock()
        by_plan = max(0.0, expected - (now - self.started)) if expected else None
        if self._estimate is None:
            return by_plan
        own = max(0.0, self._estimate - (now - self._at))
        if by_plan is None:
            return own
        progress = self._samples[-1][1] if self._samples else 0.0
        weight = min(1.0, progress / 0.25)                       # al 25 % ya manda el ritmo real
        return weight * own + (1 - weight) * by_plan
