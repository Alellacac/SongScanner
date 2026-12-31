from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, ClassVar, Optional, Sequence

import numpy as np

# progress(fracción 0..1, mensaje legible)
ProgressCallback = Callable[[float, str], None]
# is_cancelled() -> True si el usuario ha pedido cancelar
CancelCheck = Callable[[], bool]


class SeparationCancelled(Exception):
    """El usuario canceló la separación."""


class SeparatorUnavailable(RuntimeError):
    """Falta una dependencia o los pesos del modelo; el mensaje explica cómo arreglarlo."""


class WeightsError(RuntimeError):
    """No se pudo averiguar o descargar los pesos de un modelo."""


def remove_weight_files(*paths: Path) -> None:
    """Borra unos pesos y los restos de una descarga cortada (x.part y x.ckpt.part)."""
    for path in paths:
        for leftover in (path, path.with_suffix(".part"), path.with_name(path.name + ".part")):
            leftover.unlink(missing_ok=True)


@dataclass(frozen=True)
class SeparatorInfo:
    id: str
    display_name: str
    stems: tuple[str, ...]
    description: str
    is_placeholder: bool = False


@dataclass(frozen=True)
class ModelInfo:
    """Un modelo (variante) de un separador que tiene varios, p. ej. SCNet y SCNet-large."""
    id: str
    label: str                                     # lo que se ve en el desplegable de modelos
    detail: str = ""                               # una línea de descripción (tamaño, calidad, velocidad…)


class Separator(ABC):
    """
    Contrato común de todos los algoritmos de separación.

    AÑADIR UN SEPARADOR = crear UN archivo «<nombre>_separator.py» en esta carpeta (o en data/plugins/separators/,
    que no se borra al actualizar SongScanner) con una clase que herede de Separator. registry.py lo encuentra solo y
    aparece en Procesar, Evaluar, la terminal, Opciones → Componentes (descargar / eliminar sus pesos) y Acerca de.
    BORRARLO = borrar su archivo: desaparece de todas partes sin tocar nada más. Plantilla: example_separator.py.

    Obligatorio:  id, display_name, stems, availability() y separate().
    Opcional (todo tiene un valor por defecto):
        licencia ........ code_license, weights_license, redistributable (False = fuera de la versión que se reparte),
                          packages (paquetes de Python solo suyos), requirements (pip install si faltan)
        modelos ......... models() y default_model, si tiene varios (como SCNet)
        pesos ........... has_weights = True y weights_downloaded / weights_size / fetch_weights / delete_weights
        pistas .......... selectable_stems() y default_stems, si se eligen cuáles sacar (como Mega 53)
        construcción .... options(): qué parámetros recibe el constructor según lo elegido en la interfaz

    `separate` recibe audio (frames, 2) float32 a 44,1 kHz y devuelve un dict
    {nombre_del_stem: array (frames, 2) float32} con la MISMA longitud.
    """

    # ---- identidad
    id: ClassVar[str]
    display_name: ClassVar[str]
    description: ClassVar[str] = ""
    is_placeholder: ClassVar[bool] = False
    cold_start_hint: ClassVar[str] = ""        # aviso para el usuario sobre la primera carga (lenta)
    order: ClassVar[int] = 100                 # posición en las listas (menor = antes); el primero incluido es el
    #                                            separador por defecto
    registrable: ClassVar[bool] = True         # False = no sale en las listas (p. ej. el encadenado, que se arma solo)

    # ---- licencia (Opciones → Acerca de, versión que se reparte y compilación)
    code_license: ClassVar[str] = "—"
    weights_license: ClassVar[str] = "—"
    redistributable: ClassVar[bool] = True     # False = la versión que se reparte no lo incluye
    unavailable_reason: ClassVar[str] = ""     # lo que se dice si está apagado (vacío = «X no está incluido…»)
    packages: ClassVar[tuple[str, ...]] = ()   # paquetes de Python que solo usa él: no van al ejecutable si se apaga
    requirements: ClassVar[tuple[str, ...]] = ()   # «pip install» que ofrece la app si faltan (además de PyTorch)
    uses_torch: ClassVar[bool] = False         # necesita PyTorch: si falta, la app ofrece instalarlo

    # ---- separación (obligatorio)
    @property
    @abstractmethod
    def stems(self) -> tuple[str, ...]:
        """Nombres de los stems que producirá."""

    @classmethod
    @abstractmethod
    def availability(cls) -> tuple[bool, str]:
        """(¿se puede usar ahora?, motivo/instrucciones si no)."""

    @abstractmethod
    def separate(
            self,
            audio: np.ndarray,
            sample_rate: int,
            progress: Optional[ProgressCallback] = None,
            is_cancelled: Optional[CancelCheck] = None,
    ) -> dict[str, np.ndarray]:
        """Separa `audio`. Lanza SeparationCancelled si `is_cancelled()` devuelve True."""

    def describe(self) -> dict:
        """Parámetros que se guardan junto a los resultados (reproducibilidad, T13)."""
        return {"separator": self.id}

    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        """
        Carga el modelo (si hace falta) ANTES de empezar a medir. Así el tiempo de separación y el
        factor de tiempo real no incluyen los segundos de arranque en frío (imports, lectura de pesos).
        `progress(fracción, texto)` es opcional: los separadores que descargan pesos lo usan para mostrar la descarga.
        """

    def unload(self) -> None:
        """Libera la memoria del modelo cargado (si lo hay). Por defecto no hace nada."""

    @classmethod
    def info(cls) -> SeparatorInfo:
        return SeparatorInfo(cls.id, cls.display_name, (), cls.description, cls.is_placeholder)

    # ---- modelos (si tiene varios)
    default_model: ClassVar[Optional[str]] = None

    @classmethod
    def models(cls) -> tuple[ModelInfo, ...]:
        """Sus modelos, si se puede elegir entre varios. Vacío = uno solo (no sale el desplegable de modelos)."""
        return ()

    @classmethod
    def model_label(cls, model: Optional[str]) -> str:
        """Nombre completo para listas como Opciones → Componentes: «SCNet-large»…"""
        found = next((m for m in cls.models() if m.id == model), None)
        if found is None:
            return cls.display_name.split(" (")[0]
        return found.label if found.label.startswith(cls.display_name.split(" (")[0]) else \
            f"{cls.display_name.split(' (')[0]} {found.label}"

    # ---- pesos que se descargan bajo demanda (`model` = None si no tiene varios modelos)
    has_weights: ClassVar[bool] = False        # True = sale en Opciones → Componentes y se pregunta antes de usarlo

    @classmethod
    def can_fetch_weights(cls) -> bool:
        """¿Se pueden descargar ya? False si hace falta antes un paquete que sabe qué bajar: entonces no
        sale en Opciones → Componentes y Procesar ofrece instalarlo primero."""
        return True

    @classmethod
    def weights_downloaded(cls, model: Optional[str] = None, folder: Optional[Path] = None) -> bool:
        """¿Están ya en disco? `folder` = otra carpeta de pesos (None = la suya)."""
        return True

    @classmethod
    def weights_size(cls, model: Optional[str] = None, online: bool = False) -> int:
        """Bytes que faltan por descargar (0 = no se sabe). Con `online` puede preguntarlo al servidor (lento)."""
        return 0

    @classmethod
    def fetch_weights(cls, model: Optional[str] = None, progress: Optional[ProgressCallback] = None,
                      folder: Optional[Path] = None) -> None:
        """Descarga los pesos. Debe llamar a `progress` a menudo (la cancelación se comprueba ahí) y no dejar nada
        a medias si falla o se cancela (descargar a un .part y renombrarlo al final)."""

    @classmethod
    def delete_weights(cls, model: Optional[str] = None) -> None:
        """Borra los pesos descargados (Opciones → Componentes → Eliminar)."""

    # ---- pistas a elegir (como los 53 instrumentos de Mega 53)
    default_stems: ClassVar[tuple[str, ...]] = ()

    @classmethod
    def selectable_stems(cls) -> tuple[str, ...]:
        """Pistas entre las que el usuario elige cuáles sacar. Vacío = siempre saca las mismas (`stems`)."""
        return ()

    def with_stems(self, stems: Sequence[str]) -> "Separator":
        """Este mismo separador pidiendo solo `stems` (la instancia compartida del registro)."""
        from app.core.processors.separation.registry import get_separator
        return get_separator(self.id, **type(self).options(stems=stems))

    # ---- construcción con lo elegido en la interfaz
    @classmethod
    def options(cls, model: Optional[str] = None, stems: Optional[Sequence[str]] = None,
                folder: Optional[Path] = None) -> dict:
        """Parámetros del constructor según el modelo y las pistas elegidas. Si tu constructor usa otros nombres,
        sobrescríbelo. La misma combinación de opciones reutiliza la misma instancia (no recarga el modelo)."""
        result: dict = {}
        if cls.models():
            result["model"] = model or cls.default_model or cls.models()[0].id
        if stems and cls.selectable_stems():
            result["instruments"] = tuple(stems)
        return result
