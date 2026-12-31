from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def application_root() -> Path:
    """
    Devuelve la raíz de los recursos de la aplicación.
    En desarrollo:      raíz del proyecto
    En PyInstaller:     directorio del ejecutable / bundle

    """

    if is_frozen():
        # PyInstaller >= 6 (--onedir) deja los recursos en "_internal/", NO junto
        # al ejecutable; en --onefile son una carpeta temporal. En ambos casos
        # PyInstaller la expone como sys._MEIPASS.
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))


    return Path(__file__).resolve().parents[2]


def bundled_path(*parts: str) -> Path:
    return application_root().joinpath(*parts)
