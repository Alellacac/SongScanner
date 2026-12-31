from __future__ import annotations

from pathlib import Path
from typing import Mapping


def user_data_dir(app_name: str, *, env: Mapping[str, str], platform: str, home: Path) -> Path:
    """
    Carpeta donde una aplicación INSTALADA puede escribir sus datos (biblioteca, pesos, logs):

        Windows  %LOCALAPPDATA%\\<App>                 (local, no se sincroniza entre equipos)
        Linux    $XDG_DATA_HOME/<app>  o  ~/.local/share/<app>
        macOS    ~/Library/Application Support/<App>

    La carpeta del programa (Archivos de programa, /opt…) NO es escribible para un usuario normal.
    """
    if platform.startswith("win"):
        return Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local") / app_name
    if platform == "darwin":
        return home / "Library" / "Application Support" / app_name
    return Path(env.get("XDG_DATA_HOME") or home / ".local" / "share") / app_name.lower()


def default_data_dir(
        app_name: str,
        *,
        frozen: bool,
        env: Mapping[str, str],
        platform: str,
        home: Path,
        project_root: Path,
) -> Path:
    """
    Orden de decisión:
        1. variable DATA_DIR (absoluta, o relativa a la raíz del proyecto / a la carpeta del ejecutable)
        2. si no: <raíz>/data. En desarrollo la raíz es el proyecto; en la build, la carpeta del ejecutable
           (SongScanner es PORTABLE: todo vive en la carpeta data junto al .exe, nunca en la del usuario)
    `frozen`, `platform` y `home` se mantienen por compatibilidad; ya no cambian el resultado.
    """
    override = env.get("DATA_DIR")
    if override:
        path = Path(override).expanduser()
        return path if path.is_absolute() else project_root / path
    return project_root / "data"
