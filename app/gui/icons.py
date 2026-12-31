from __future__ import annotations

# Iconos con el color que se elija en la paleta, cambiables EN CALIENTE.
#
# Cómo funciona:
#   * Los SVG de resources/icons/ son plantillas: dibujan con stroke="currentColor".
#   * Al aplicar el tema se genera una carpeta con un «tema de iconos» de Qt (index.theme + los SVG ya
#     coloreados) y se activa con QIcon.setThemeName(...).
#   * En los .ui los iconos están puestos como «icono de tema» (Designer: icon → Set Icon From Theme…)
#     con el SVG del recurso como respaldo. uic genera QIcon.fromTheme("house").
#   * Al cambiar el color se genera otra carpeta y se cambia el nombre del tema: Qt vuelve a cargar todos
#     los iconos de tema solo. No hay que tocar los botones uno a uno.
#   * Los QLabel no admiten iconos de tema: en Designer se les pone una propiedad dinámica
#     «themeIcon» (string) con el nombre del icono y apply_label_icons() les pone la imagen.

import itertools
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QDir, QDirIterator, QFile, QIODevice, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from app.gui.ui import resources_rc  # noqa: F401  (registra :/icons)

_counter = itertools.count()
_current_folder: Optional[Path] = None


def icon_folder() -> str:
    """Carpeta con los SVG ya coloreados del tema activo (la hoja de estilos la usa como $icon_dir)."""
    return _current_folder.as_posix() if _current_folder else ""


def _cache_root() -> Path:
    """Dentro de la caché de la app (data/cache, portable); si no se puede escribir ahí, la carpeta temporal."""
    from app.config.settings import settings
    folder = Path(settings.CACHE_DIR) / "icon-themes"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    except OSError:
        return Path(tempfile.gettempdir()) / "SongScanner" / "icon-themes"


def icon_names() -> list[str]:
    it = QDirIterator(":/icons", ["*.svg"], QDir.Filter.Files)
    names = []
    while it.hasNext():
        names.append(Path(it.next()).stem)
    return sorted(names)


def _template(name: str) -> str:
    file = QFile(f":/icons/{name}.svg")
    if not file.open(QIODevice.OpenModeFlag.ReadOnly):
        return ""
    try:
        return bytes(file.readAll()).decode("utf-8")
    finally:
        file.close()


def install_icon_theme(color: str, overrides: Optional[dict[str, str]] = None) -> str:
    """Genera los iconos coloreados y activa el tema. Devuelve el nombre del tema activado."""
    overrides = overrides or {}
    root = _cache_root()
    name = f"songscanner-{os.getpid()}-{next(_counter)}"
    folder = root / name / "scalable"
    folder.mkdir(parents=True, exist_ok=True)
    (root / name / "index.theme").write_text(
        f"[Icon Theme]\nName={name}\nComment=SongScanner\nDirectories=scalable\n\n"
        "[scalable]\nSize=48\nMinSize=8\nMaxSize=512\nType=Scalable\n", encoding="utf-8")
    for icon in icon_names():
        svg = _template(icon).replace("currentColor", overrides.get(icon, color))
        (folder / f"{icon}.svg").write_text(svg, encoding="utf-8")
    paths = [p for p in QIcon.themeSearchPaths() if Path(p) != root]
    QIcon.setThemeSearchPaths([str(root)] + paths)
    QIcon.setThemeName(name)
    global _current_folder
    _current_folder = folder
    _cleanup(root, keep=name)
    return name


def _cleanup(root: Path, keep: str) -> None:
    # Borra los temas anteriores de ESTE proceso y los de otros arranques con más de un día
    mine = f"songscanner-{os.getpid()}-"
    for folder in root.glob("songscanner-*"):
        if folder.name == keep:
            continue
        old = time.time() - folder.stat().st_mtime > 86400
        if folder.name.startswith(mine) or old:
            shutil.rmtree(folder, ignore_errors=True)


def icon(name: str) -> QIcon:
    """El icono `name` (sin .svg) con el color del tema actual. Respaldo: la plantilla del recurso."""
    return QIcon.fromTheme(name, QIcon(f":/icons/{name}.svg"))


def tinted(name: str, color: str, size: int = 20) -> QIcon:
    """El icono `name` de un color concreto (p. ej. el de acento para resaltar un botón), sin tocar el tema."""
    svg = _template(name)
    if not svg:
        return icon(name)
    image = QPixmap()
    image.loadFromData(svg.replace("currentColor", color).encode("utf-8"), "SVG")
    return QIcon(image.scaled(QSize(size, size), Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)) if not image.isNull() else icon(name)


def pixmap(name: str, size: int = 20) -> QPixmap:
    return icon(name).pixmap(QSize(size, size))


def apply_label_icons(root: QWidget) -> None:
    """Pone la imagen a todos los QLabel con la propiedad dinámica «themeIcon» (y opcional «themeIconSize»)."""
    for label in root.findChildren(QLabel):
        name = label.property("themeIcon")
        if name:
            size = label.property("themeIconSize") or 20
            label.setPixmap(pixmap(str(name), int(size)))
