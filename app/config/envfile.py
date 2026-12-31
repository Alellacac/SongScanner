from __future__ import annotations

from pathlib import Path
from typing import Mapping, Optional

ENV_NAME = ".env"
ENV_OVERRIDE = "SONGSCANNER_ENV_FILE"


def find_env_file(*, frozen: bool, project_root: Path, executable_dir: Path, user_dir: Path,
                  env: Mapping[str, str]) -> Optional[Path]:
    """
    Dónde está el .env. Orden:
        1. SONGSCANNER_ENV_FILE (ruta explícita; si no existe no se sustituye por otro)
        2. desarrollo:  <proyecto>/.env
        3. empaquetada: <carpeta del .exe>/.env   (portable: nunca se mira la carpeta del usuario)
    `user_dir` se mantiene por compatibilidad y ya no se usa.
    """
    explicit = env.get(ENV_OVERRIDE)
    if explicit:
        path = Path(explicit).expanduser()
        return path if path.is_file() else None
    candidates = [executable_dir / ENV_NAME] if frozen else [project_root / ENV_NAME]
    return next((c for c in candidates if c.is_file()), None)


def base_dir(*, frozen: bool, project_root: Path, executable_dir: Path, env_file: Optional[Path]) -> Path:
    """Carpeta desde la que se cuentan las rutas relativas del .env: el proyecto (desarrollo) o la carpeta del .env
    (empaquetada, junto al .exe si no hay .env)."""
    if not frozen:
        return project_root
    return env_file.parent if env_file else executable_dir
