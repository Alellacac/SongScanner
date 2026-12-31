from __future__ import annotations

# Datos de «Acerca de» (Opciones → Acerca de y `songscanner --version`).
# Las licencias van en la raíz del proyecto y, en la versión compilada, JUNTO AL EJECUTABLE (las copia
# scripts/build.py): LICENSE, NOTICE, THIRD_PARTY_LICENSES.md y la carpeta licenses/.

import sys
from pathlib import Path

from app.config.runtime import is_frozen

APP_NAME = "SongScanner"
VERSION = "1.0.0"
COPYRIGHT = "© 2026 Àlex Llamas Cáceres"
LICENSE_NAME = "Apache License 2.0"


def license_root() -> Path:
    """Carpeta donde están LICENSE, NOTICE, THIRD_PARTY_LICENSES.md y licenses/."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def license_file(name: str = "LICENSE") -> Path:
    return license_root() / name


def licenses_folder() -> Path:
    return license_root() / "licenses"
