from __future__ import annotations

# ╔════════════════════════════════════════════════════════════════════════════════════════════╗
# ║  COLORES Y APARIENCIA DE SONGSCANNER — este es el archivo que tienes que tocar para        ║
# ║  personalizar el aspecto. Los valores de aquí son los POR DEFECTO; desde Opciones →        ║
# ║  Apariencia el usuario puede cambiarlos y «Restaurar colores» vuelve a estos.              ║
# ╚════════════════════════════════════════════════════════════════════════════════════════════╝
#
# Cómo se usa cada color:
#   primary     botones, barras de progreso, selección, onda ya reproducida (qt-material: primaryColor)
#   accent      segundo color: botón marcado del menú lateral, resaltados, sliders (primaryLightColor)
#   text        texto general (secondaryTextColor)
#   input_text  texto de los campos (líneas de texto, desplegables, listas) y de la selección (primaryTextColor)
#   background  fondo de la ventana (secondaryDarkColor)
#   surface     fondo de tarjetas, grupos, docks, listas (secondaryColor)
#   border      bordes y separadores (secondaryLightColor)
#   sidebar     fondo del menú lateral
#   icon        color de TODOS los iconos (salvo los de ICON_COLOR_ROLES)
#   danger / warning / success   estados (error, aviso, correcto) y el botón de salir
#
# El texto encima de un botón principal (fondo primary) se calcula solo: blanco o negro según el contraste.
#
# Para añadir un color nuevo: añádelo a Palette, a DARK y LIGHT, a COLOR_LABELS (si quieres que
# salga en Opciones) y úsalo en resources/style/songscanner.qss como $nombre.

from dataclasses import dataclass, fields, replace

from PySide6.QtCore import QT_TRANSLATE_NOOP

# Los nombres visibles van con QT_TRANSLATE_NOOP("Theme", ...): así lupdate los encuentra para traducirlos
# y la página de Opciones los traduce al mostrarlos con translate("Theme", texto).


@dataclass(frozen=True)
class Palette:
    primary: str
    accent: str
    text: str
    input_text: str
    background: str
    surface: str
    border: str
    sidebar: str
    icon: str
    danger: str
    warning: str
    success: str

    def as_dict(self) -> dict[str, str]:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def with_overrides(self, overrides: dict[str, str]) -> "Palette":
        valid = {k: v for k, v in overrides.items() if k in self.as_dict() and v}
        return replace(self, **valid)


# ------------------------------------------------------------------ modo oscuro: azules, lilas y blancos
DARK = Palette(
    primary="#5B8CFF",      # azul
    accent="#B69CFF",       # lila
    text="#F4F5FF",         # blanco suave
    input_text="#FFFFFF",
    background="#11121B",
    surface="#1A1C2A",
    border="#2C2F47",
    sidebar="#0C0D15",
    icon="#E9EBFF",
    danger="#FF5C7A",
    warning="#FFC857",
    success="#4FD1A5",
)

# ------------------------------------------------------------------ modo claro (cámbialo a tu gusto)
LIGHT = Palette(
    primary="#3D63DD",      # azul
    accent="#8A63D2",       # lila
    text="#1D2033",
    input_text="#1D2033",
    background="#F4F5FB",
    surface="#FFFFFF",
    border="#D6D9EA",
    sidebar="#E9EBF7",
    icon="#363B63",
    danger="#D93B5C",
    warning="#B97F00",
    success="#1F9D74",
)

PALETTES = {"dark": DARK, "light": LIGHT}
DEFAULT_MODE = "dark"
MODE_LABELS = {"dark": QT_TRANSLATE_NOOP("Theme", "Oscuro"), "light": QT_TRANSLATE_NOOP("Theme", "Claro")}

# Colores que se pueden cambiar desde Opciones → Apariencia (y su nombre en pantalla)
COLOR_LABELS = {
    "primary": QT_TRANSLATE_NOOP("Theme", "Principal"),
    "accent": QT_TRANSLATE_NOOP("Theme", "Secundario (acento)"),
    "text": QT_TRANSLATE_NOOP("Theme", "Texto"),
    "input_text": QT_TRANSLATE_NOOP("Theme", "Texto de los campos"),
    "background": QT_TRANSLATE_NOOP("Theme", "Fondo"),
    "surface": QT_TRANSLATE_NOOP("Theme", "Tarjetas y paneles"),
    "border": QT_TRANSLATE_NOOP("Theme", "Bordes"),
    "sidebar": QT_TRANSLATE_NOOP("Theme", "Menú lateral"),
    "icon": QT_TRANSLATE_NOOP("Theme", "Iconos"),
    "danger": QT_TRANSLATE_NOOP("Theme", "Error / salir"),
    "warning": QT_TRANSLATE_NOOP("Theme", "Aviso"),
    "success": QT_TRANSLATE_NOOP("Theme", "Correcto"),
}

# Iconos que NO usan el color «icon» sino otro color de la paleta. Clave = nombre del icono (sin .svg).
ICON_COLOR_ROLES = {
    "x": "danger",                 # el botón de salir, en rojo
    "circle-check": "success",     # estado: instalado / listo
    "download": "warning",         # estado: falta descargar
    "circle-alert": "danger",      # estado: falta instalar
}

# Densidad de qt-material: cuánto espacio dejan los botones y campos. 0 = la normal de Material.
DENSITIES = {QT_TRANSLATE_NOOP("Theme", "Compacta"): -2, QT_TRANSLATE_NOOP("Theme", "Media"): -1, QT_TRANSLATE_NOOP("Theme", "Normal"): 0}
DEFAULT_DENSITY = -1

# Fuente (qt-material trae Roboto; pon "Segoe UI", "Inter"… si la tienes instalada)
FONT_FAMILY = "Roboto"
FONT_SIZE_PX = 13
