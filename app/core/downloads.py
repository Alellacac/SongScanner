from __future__ import annotations

# LO QUE SONGSCANNER DESCARGA BAJO DEMANDA (y solo eso), para Opciones → Componentes:
#
#   * pesos de los separadores: los de cada separador que los declare (has_weights en base.py), uno por modelo
#   * FluidSynth (solo Windows: en Linux es un paquete del sistema) y el SoundFont GeneralUser GS
#
# Todo va a la carpeta de datos (data/), así que se puede volver a descargar o borrar sin tocar la aplicación.
# Lo que se instala CON la aplicación (paquetes de Python: Basic Pitch y su modelo, PyTorch, music21…) no está
# aquí: quitarlo la rompería y, en la versión instalada, no hay forma de volver a ponerlo.

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from app.config import distribution

ProgressCallback = Callable[[Optional[float], str], None]

SEPARATOR, SYNTH = "separator", "synth"


@dataclass(frozen=True)
class Download:
    id: str                                        # "scnet:scnet_large", "mega53", "soundfont"…
    name: str
    kind: str                                      # SEPARATOR / SYNTH
    component: str                                 # id en app/config/distribution.py
    size: int                                      # bytes de la descarga (0 = desconocido)
    downloaded: Callable[[], bool]
    fetch: Callable[[Optional[ProgressCallback]], object]
    delete: Callable[[], None]
    measure: Optional[Callable[[], int]] = None    # si `size` no se sabe aún: lo pregunta al servidor (lento)

    def remove(self) -> None:
        self.delete()
        if self.kind == SEPARATOR:                 # el modelo ya cargado en memoria se suelta también
            from app.core.processors.separation.registry import release_separators
            release_separators()


def _unlink(*paths: Path) -> None:
    for path in paths:                         # y los restos de una descarga cortada (si se cerró a la fuerza)
        for leftover in (path, path.with_suffix(".part"), path.with_name(path.name + ".part")):
            leftover.unlink(missing_ok=True)


def _separators() -> list[Download]:
    """Los pesos de cada separador incluido que los use (has_weights), uno por modelo si tiene varios.
    Sale de lo que declara cada separador (base.py): uno nuevo aparece aquí sin tocar este archivo."""
    from app.core.processors.separation.registry import separator_classes

    items = []
    for cls in separator_classes():
        if not cls.has_weights or not cls.can_fetch_weights():
            continue
        for model in [m.id for m in cls.models()] or [None]:
            size = cls.weights_size(model)                   # sin red: lo que ya se sabe
            items.append(Download(
                f"{cls.id}:{model}" if model else cls.id, cls.model_label(model), SEPARATOR, cls.id, size,
                lambda c=cls, m=model: c.weights_downloaded(m),
                lambda progress, c=cls, m=model: c.fetch_weights(m, progress),
                lambda c=cls, m=model: c.delete_weights(m),
                None if size else (lambda c=cls, m=model: c.weights_size(m, online=True))))
    return items


def _synth() -> list[Download]:
    from app.core.synth import provision as pv

    items = []
    if pv.can_download_fluidsynth():
        items.append(Download("fluidsynth", f"FluidSynth {pv.FLUIDSYNTH_VERSION}", SYNTH, "synth",
                              pv.FLUIDSYNTH_BYTES, pv.fluidsynth_downloaded,
                              lambda progress: pv.download_fluidsynth(progress),
                              lambda: shutil.rmtree(pv.fluidsynth_dir())))     # sin ignore: una DLL en uso avisa
    items.append(Download("soundfont", "SoundFont GeneralUser GS", SYNTH, "synth", pv.SOUNDFONT_BYTES,
                          lambda: pv.soundfont_path().is_file(),
                          lambda progress: pv.download_soundfont(progress),
                          lambda: _unlink(pv.soundfont_path(), pv.soundfont_dir() / "LICENCIA.txt")))
    return items


def catalog() -> list[Download]:
    """Las descargas de esta versión (lo que no incluye ni aparece)."""
    return [item for item in _separators() + _synth() if distribution.is_enabled(item.component)]
