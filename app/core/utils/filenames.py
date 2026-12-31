from __future__ import annotations

import re

# Nombres de archivo seguros en Windows y Linux a partir del título de una canción (lo usan todas las exportaciones).

_FORBIDDEN = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')      # lo que Windows no admite (y saltos de línea, tabuladores…)
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_filename(text: str, fallback: str = "cancion", max_length: int = 80) -> str:
    """«AC/DC: T.N.T» → «AC_DC_ T.N.T». Sin caracteres prohibidos, sin puntos ni espacios en los extremos, con
    longitud acotada y sin los nombres reservados de Windows («CON», «nul.remix»… → «_CON», «_nul.remix»)."""
    clean = _FORBIDDEN.sub("_", str(text)).strip(" .")[:max_length].strip(" .")
    if clean.split(".")[0].strip().upper() in _RESERVED:
        clean = "_" + clean
    return clean or fallback
