from __future__ import annotations

# Preferencias de la interfaz (colores, densidad, últimas carpetas, último dataset, separador elegido…).
# Se guardan en <DATA_DIR>/preferencias.ini y NO en el registro de Windows ni en ~/.config: así la aplicación es
# portable (todo lo suyo está en la carpeta data junto al ejecutable) y la versión compilada no ve las
# preferencias de tu entorno de desarrollo ni al revés.

from pathlib import Path

from PySide6.QtCore import QSettings

FILE_NAME = "preferencias.ini"


def default_preferences_file() -> Path:
    from app.config.settings import settings
    return Path(settings.DATA_DIR) / FILE_NAME


def preferences_file() -> Path:                 # los tests la cambian por un .ini temporal (tests/conftest.py)
    return default_preferences_file()


def preferences() -> QSettings:
    path = preferences_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass                                   # carpeta de solo lectura: QSettings funciona en memoria
    return QSettings(str(path), QSettings.Format.IniFormat)
