from __future__ import annotations

# PLANTILLA PARA AÑADIR UN SEPARADOR (no sale en la aplicación: registrable = False).
#
#   1. Copia este archivo con otro nombre que acabe en «_separator.py»: aquí mismo o en data/plugins/separators/
#      (esa carpeta no se borra al actualizar SongScanner).
#   2. Cambia id, display_name, licencias, URL de los pesos y escribe separate() con tu modelo.
#   3. Pon registrable = True (o borra la línea).
#
# Y ya está: sin tocar ningún otro archivo, sale en Procesar y Evaluar (con «falta descargar» y el botón de descarga
# si no tiene los pesos), en la terminal, en Opciones → Componentes (descargar / eliminar, con su tamaño) y en
# Acerca de. Si lo borras, desaparece de todas partes. Todo lo que puedes declarar está explicado en base.py.

import hashlib
import importlib.util
import os
import urllib.request
from pathlib import Path
from typing import Optional

import numpy as np

from app.config.settings import settings
from app.core.processors.separation.base import (ModelInfo, ProgressCallback, SeparationCancelled, Separator,
                                                 SeparatorUnavailable, remove_weight_files)

# Cada modelo: (URL, tamaño en bytes, SHA-256). El tamaño es el que se enseña antes de descargar.
WEIGHTS = {
    "small": ("https://example.com/mi_modelo_small.ckpt", 40_000_000, "0" * 64),
    "large": ("https://example.com/mi_modelo_large.ckpt", 160_000_000, "0" * 64),
}


def weights_path(model: str, folder: Optional[Path] = None) -> Path:
    return (folder or settings.MODELS_DIR / "example") / f"{model}.ckpt"


class ExampleSeparator(Separator):
    id = "example"                                   # único; también es el nombre de la carpeta de resultados
    display_name = "Ejemplo (IA)"
    description = "Plantilla: separa voz y acompañamiento."
    registrable = False                              # ← quítalo en tu copia
    order = 60                                       # posición en las listas

    # Licencias (Opciones → Acerca de). redistributable = False lo deja fuera de los ejecutables y del instalador.
    code_license = "MIT"
    weights_license = "CC BY 4.0"
    requirements = ()                                # p. ej. ("mi-paquete==1.2",): la app ofrece instalarlo
    uses_torch = True                                # si falta PyTorch, la app ofrece instalarlo

    # Modelos: si solo tienes uno, borra models() y default_model (y usa model=None en lo de los pesos).
    default_model = "small"

    @classmethod
    def models(cls) -> tuple[ModelInfo, ...]:
        return (ModelInfo("small", "Ejemplo small", "40 MB, rápido"),
                ModelInfo("large", "Ejemplo large", "160 MB, mejor"))

    # Pesos que se descargan bajo demanda.
    has_weights = True

    @classmethod
    def weights_downloaded(cls, model: Optional[str] = None, folder: Optional[Path] = None) -> bool:
        return weights_path(model or cls.default_model, folder).is_file()

    @classmethod
    def weights_size(cls, model: Optional[str] = None, online: bool = False) -> int:
        return WEIGHTS[model or cls.default_model][1]

    @classmethod
    def fetch_weights(cls, model: Optional[str] = None, progress: Optional[ProgressCallback] = None,
                      folder: Optional[Path] = None) -> None:
        # Se descarga a un .part y solo se renombra si está entera: si falla o se cancela (la cancelación llega como
        # una excepción desde progress) no queda nada a medias.
        model = model or cls.default_model
        url, size, sha256 = WEIGHTS[model]
        target = weights_path(model, folder)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        digest = hashlib.sha256()
        try:
            with urllib.request.urlopen(url, timeout=60) as response, open(part, "wb") as out:
                done = 0
                while block := response.read(1 << 20):
                    out.write(block)
                    digest.update(block)
                    done += len(block)
                    if progress:
                        progress(min(1.0, done / size), f"Descargando {done // 10**6}/{size // 10**6} MB")
            if digest.hexdigest() != sha256:
                raise SeparatorUnavailable("La descarga está dañada. Reinténtalo.")
            os.replace(part, target)
        finally:
            part.unlink(missing_ok=True)

    @classmethod
    def delete_weights(cls, model: Optional[str] = None) -> None:
        remove_weight_files(weights_path(model or cls.default_model))

    # El constructor recibe lo que devuelve options(): por defecto model=… (si hay modelos) e instruments=… (si hay
    # selectable_stems). Si el tuyo usa otros nombres, sobrescribe options().
    def __init__(self, model: str = "small", device: str = "auto") -> None:
        self.model = model
        self.device = device
        self._net = None

    @property
    def stems(self) -> tuple[str, ...]:
        return ("vocals", "other")

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        if importlib.util.find_spec("torch") is None:
            return False, "Necesita PyTorch."
        return True, ""

    def describe(self) -> dict:
        return {"separator": self.id, "model": self.model}

    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        if not self.weights_downloaded(self.model):
            self.fetch_weights(self.model, progress)
        if self._net is None:
            self._net = weights_path(self.model)     # AQUÍ: carga tu red (torch.load…)

    def unload(self) -> None:
        self._net = None

    def separate(self, audio: np.ndarray, sample_rate: int, progress=None, is_cancelled=None) -> dict[str, np.ndarray]:
        # audio: (frames, 2) float32 a 44,1 kHz. Devuelve cada stem con la MISMA forma.
        self.prepare()
        if is_cancelled and is_cancelled():
            raise SeparationCancelled()
        vocals = np.zeros_like(audio)                # AQUÍ: pasa el audio por tu red
        if progress:
            progress(1.0, "Listo")
        return {"vocals": vocals, "other": audio - vocals}
