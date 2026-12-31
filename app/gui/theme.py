from __future__ import annotations

# Aspecto de la aplicación: qt-material (BSD-2-Clause) + nuestra hoja de estilos encima.
#
#   theme_config.py  → colores por defecto (modo oscuro y claro), densidad, fuente   ← edítalo tú
#   .env             → SONGSCANNER_THEME = modo (dark / light / none); Opciones lo cambia y lo guarda ahí
#   QSettings        → colores y densidad que el usuario retoca en Opciones (sobrescriben los por defecto)
#   qt-material      → estilo Material para todos los widgets, con NUESTROS colores (se le pasa un XML generado)
#   songscanner.qss  → retoques propios (menú lateral, docks, ventanita…) con variables $primary, $accent…
#   icons.py         → iconos coloreados con el color «icon»
#
# SONGSCANNER_THEME=none en el .env desactiva todo (Qt "de serie", útil para comparar).

import logging
import os
import tempfile
from pathlib import Path
from string import Template
from typing import Optional

from PySide6.QtCore import QFile, QIODevice, QObject, QSettings, Signal
from PySide6.QtWidgets import QApplication, QWidget

from app.gui import icons, theme_config
from app.gui.theme_config import Palette
from app.gui.ui import resources_rc  # noqa: F401  (registra :/style)

log = logging.getLogger(__name__)
QSS_RESOURCE = ":/style/songscanner.qss"

# Correspondencia entre nuestra paleta y los 7 colores que entiende qt-material
QT_MATERIAL_COLORS = {
    "primaryColor": "primary",
    "primaryLightColor": "accent",
    "secondaryColor": "surface",
    "secondaryLightColor": "border",
    "secondaryDarkColor": "background",
    "primaryTextColor": "input_text",
    "secondaryTextColor": "text",
}


def _settings() -> QSettings:
    from app.gui.preferences import preferences
    return preferences()


def load_qss_template() -> str:
    file = QFile(QSS_RESOURCE)
    if not file.open(QIODevice.OpenModeFlag.ReadOnly | QIODevice.OpenModeFlag.Text):
        return ""
    try:
        return bytes(file.readAll()).decode("utf-8")
    finally:
        file.close()


def mix(color_a: str, color_b: str, amount: float) -> str:
    """Mezcla dos colores #RRGGBB (amount = 0 → a, 1 → b)."""
    a = [int(color_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(a, b))


def contrast(color: str) -> str:
    """Blanco o casi negro, lo que se lea mejor encima de `color`."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#10121C" if (0.299 * r + 0.587 * g + 0.114 * b) > 160 else "#FFFFFF"


def render_qss(palette: Palette) -> str:
    """Sustituye $primary, $accent… en la hoja de estilos propia (string.Template: no choca con las llaves del CSS)."""
    values = palette.as_dict()
    values["muted"] = mix(palette.text, palette.background, 0.4)
    values["on_primary"] = contrast(palette.primary)
    values["on_accent"] = contrast(palette.accent)
    values["field"] = mix(palette.surface, palette.background, 0.35)        # fondo de combos y campos
    values["icon_dir"] = icons.icon_folder()                                  # url($icon_dir/chevron-down.svg)
    return Template(load_qss_template()).safe_substitute(values)


def material_xml(palette: Palette) -> str:
    colors = "\n".join(f'  <color name="{name}">{getattr(palette, key)}</color>'
                       for name, key in QT_MATERIAL_COLORS.items())
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<resources>\n{colors}\n</resources>\n'


class ThemeManager(QObject):
    """Un único objeto (theme_manager()) que guarda el modo y los colores y los aplica a toda la app."""

    changed = Signal()                       # tras aplicar: los widgets que pintan a mano se repintan

    def __init__(self) -> None:
        super().__init__()
        env = os.getenv("SONGSCANNER_THEME", "").lower()
        self.enabled = env != "none"
        self._mode = env if env in theme_config.PALETTES else theme_config.DEFAULT_MODE   # el modo vive en el .env
        self._density = int(_settings().value("theme/density", theme_config.DEFAULT_DENSITY))
        self._app: Optional[QApplication] = None

    # ------------------------------------------------------------------ estado

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def density(self) -> int:
        return self._density

    def overrides(self, mode: Optional[str] = None) -> dict[str, str]:
        s = _settings()
        s.beginGroup(f"theme/colors/{mode or self._mode}")
        try:
            return {key: s.value(key) for key in s.childKeys()}
        finally:
            s.endGroup()

    def palette(self) -> Palette:
        return theme_config.PALETTES[self._mode].with_overrides(self.overrides())

    def color(self, key: str) -> str:
        return getattr(self.palette(), key)

    # ------------------------------------------------------------------ cambios (se guardan y se aplican)

    def set_mode(self, mode: str) -> None:
        if mode in theme_config.PALETTES and mode != self._mode:
            self._mode = mode
            from app.gui import env_editor          # el modo se guarda en el .env (SONGSCANNER_THEME)
            env_editor.set_env_value("SONGSCANNER_THEME", mode)
            os.environ["SONGSCANNER_THEME"] = mode
            self.apply()

    def set_color(self, key: str, value: str) -> None:
        _settings().setValue(f"theme/colors/{self._mode}/{key}", value)
        self.apply()

    def reset_colors(self) -> None:
        _settings().remove(f"theme/colors/{self._mode}")
        self.apply()

    def set_density(self, density: int) -> None:
        self._density = density
        _settings().setValue("theme/density", density)
        self.apply()

    # ------------------------------------------------------------------ aplicar

    def apply(self, app: Optional[QApplication] = None) -> str:
        self._app = app or self._app or QApplication.instance()
        palette = self.palette()
        overrides = {name: getattr(palette, role) for name, role in theme_config.ICON_COLOR_ROLES.items()}
        icons.install_icon_theme(palette.icon, overrides)          # también sin tema: iconos visibles
        if not self.enabled:
            return "none"
        # La paleta de Qt también, no solo la hoja de estilos: si no, lo que la hoja no pinta (textos de etiquetas,
        # fondo de las ventanas emergentes, del manual…) sale con los colores del sistema. En Windows con el modo
        # oscuro del sistema y SongScanner en claro, eso dejaba textos blancos sobre fondo blanco.
        self._app.setPalette(qt_palette(palette))
        try:
            from qt_material import build_stylesheet
        except ImportError:
            log.warning("qt-material no está instalado (pip install qt-material): se usa Fusion")
            self._app.setStyle("Fusion")
            self._app.setStyleSheet(render_qss(palette))
        else:
            from app.config.settings import settings
            folder = Path(settings.CACHE_DIR) / "theme"            # dentro de data/ (portable)
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError:
                folder = Path(tempfile.gettempdir()) / "SongScanner"
                folder.mkdir(parents=True, exist_ok=True)
            xml = folder / f"songscanner_{self._mode}.xml"
            xml.write_text(material_xml(palette), encoding="utf-8")
            # build_stylesheet + UN solo setStyleSheet: aplicar la hoja es lo lento (≈1 s), no hacerlo dos veces
            try:
                material = build_stylesheet(str(xml), False, {
                    "danger": palette.danger, "warning": palette.warning, "success": palette.success,
                    "font_family": theme_config.FONT_FAMILY, "font_size": theme_config.FONT_SIZE_PX,
                    "density_scale": str(self._density),
                }, str((folder / "qt_material").resolve()))   # sus iconos también en data/cache (no en ~/.qt_material)
            except Exception:                              # nunca dejar la app sin tema: queda la hoja propia
                log.exception("qt-material no ha podido generar su hoja de estilos; se usa solo la propia")
                material = ""
            if not material:
                log.warning("qt-material no ha devuelto hoja de estilos: se usa solo songscanner.qss")
            if self._app.style().objectName().lower() != "fusion":
                self._app.setStyle("Fusion")
            self._app.setStyleSheet((material or "") + "\n/* --- SongScanner --- */\n" + render_qss(palette))
        self.changed.emit()
        return f"qt-material {self._mode}"


_manager: Optional[ThemeManager] = None


def theme_manager() -> ThemeManager:
    global _manager
    if _manager is None:
        _manager = ThemeManager()
    return _manager


def apply_theme(app: QApplication, name: Optional[str] = None) -> str:
    """Lo llama app/main.py antes de crear la ventana (los iconos de tema tienen que existir antes de setupUi)."""
    manager = theme_manager()
    if name in theme_config.PALETTES:
        manager._mode = name
    return manager.apply(app)


def qt_palette(palette) -> "QPalette":
    """QPalette de Qt con los colores del tema (para todo lo que la hoja de estilos no pinta)."""
    from PySide6.QtGui import QColor, QPalette
    qp = QPalette()
    roles = {
        QPalette.ColorRole.Window: palette.background, QPalette.ColorRole.WindowText: palette.text,
        QPalette.ColorRole.Base: palette.surface, QPalette.ColorRole.AlternateBase: palette.background,
        QPalette.ColorRole.Text: palette.input_text, QPalette.ColorRole.Button: palette.surface,
        QPalette.ColorRole.ButtonText: palette.text, QPalette.ColorRole.ToolTipBase: palette.surface,
        QPalette.ColorRole.ToolTipText: palette.text, QPalette.ColorRole.Highlight: palette.primary,
        QPalette.ColorRole.HighlightedText: contrast(palette.primary), QPalette.ColorRole.Link: palette.accent,
        QPalette.ColorRole.PlaceholderText: mix(palette.text, palette.background, 0.45),
        QPalette.ColorRole.BrightText: palette.danger,
    }
    for role, color in roles.items():
        qp.setColor(role, QColor(color))
    muted = QColor(mix(palette.text, palette.background, 0.5))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        qp.setColor(QPalette.ColorGroup.Disabled, role, muted)
    return qp


def align_forms(root: QWidget) -> None:
    """En los formularios (QFormLayout), cada etiqueta centrada en vertical con su campo (si no, queda más alta)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFormLayout
    for form in root.findChildren(QFormLayout):
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def repolish(widget: QWidget) -> None:
    """Tras cambiar una propiedad dinámica usada en el QSS (p. ej. state="busy"), Qt necesita re-aplicar el estilo."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
