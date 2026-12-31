from __future__ import annotations

# Icono de la aplicación: el de la ventana (arriba a la izquierda), la barra de tareas y el ejecutable.
#
# Para poner el tuyo, copia UNA imagen en app/gui/resources/app_icon/ con uno de estos nombres:
#     app.ico   app.png   app.jpg   app.jpeg   app.svg   app.webp
# (se usa la primera que exista, en ese orden; si no hay ninguna, el marcador de posición placeholder.png).
# No hace falta recompilar nada: se lee del disco al arrancar. Mejor cuadrada y de 256 × 256 o más; si no es
# cuadrada, se recorta el centro. Para el .exe de Windows hace falta un .ico: scripts/build.py lo genera solo
# a partir de la imagen si tienes Pillow (pip install pillow), o pon tú un app.ico.

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap

FOLDER = Path(__file__).resolve().parent / "resources" / "app_icon"
NAMES = ("app.ico", "app.png", "app.jpg", "app.jpeg", "app.svg", "app.webp")
PLACEHOLDER = "placeholder.png"
APP_ID = "SongScanner.App"                      # Windows agrupa las ventanas en la barra de tareas por este nombre


def icon_path(folder: Path = FOLDER) -> Optional[Path]:
    for name in (*NAMES, PLACEHOLDER):
        path = folder / name
        if path.is_file():
            return path
    return None


def _square(image: QImage) -> QImage:
    side = min(image.width(), image.height())
    if image.width() == image.height():
        return image
    return image.copy(QRect((image.width() - side) // 2, (image.height() - side) // 2, side, side))


def load_icon(path: Optional[Path] = None) -> QIcon:
    """QIcon de la imagen (recortada a cuadrado), con varios tamaños para que se vea nítida en todas partes."""
    path = path or icon_path()
    if path is None:
        return QIcon()
    if path.suffix.lower() in (".ico", ".svg"):
        return QIcon(str(path))
    image = QImage(str(path))
    if image.isNull():
        return QIcon()
    image = _square(image)
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(image.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation)))
    return icon


def install(app) -> QIcon:
    """Pone el icono a toda la aplicación (todas las ventanas lo heredan). Lo llama app/main.py."""
    if sys.platform.startswith("win"):
        try:                                     # sin esto, en Windows la barra de tareas enseña el icono de Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass
    icon = load_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    return icon
