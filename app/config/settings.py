from pathlib import Path
import os
import sys

from dotenv import load_dotenv

from app.config.envfile import base_dir, find_env_file
from app.config.paths import default_data_dir, user_data_dir
from app.config.runtime import is_frozen

PROJECT_ROOT = Path(__file__).resolve().parents[2]          # en la build es la carpeta de recursos (_internal)
_FROZEN = is_frozen()
_EXE_DIR = Path(sys.executable).resolve().parent
_APP_NAME = os.getenv("APP_NAME", "SongScanner")
ENV_FILE = find_env_file(
    frozen=_FROZEN, project_root=PROJECT_ROOT, executable_dir=_EXE_DIR, env=os.environ,
    user_dir=user_data_dir(_APP_NAME, env=os.environ, platform=sys.platform, home=Path.home()),
)
if ENV_FILE:
    load_dotenv(ENV_FILE)
BASE_DIR = base_dir(frozen=_FROZEN, project_root=PROJECT_ROOT, executable_dir=_EXE_DIR, env_file=ENV_FILE)

def _file(env_name: str) -> str:
    # Ruta de un archivo del .env: las relativas se cuentan desde BASE_DIR y se dejan absolutas también en el entorno,
    # para el código que lee os.environ directamente (SoundFont).
    value = os.getenv(env_name, "")
    if value and not Path(value).expanduser().is_absolute():
        value = str(BASE_DIR / Path(value).expanduser())
        os.environ[env_name] = value
    return value


"""
    Clase para que toda la aplicación pueda acceder a la configuración
    sin la necesidad de variables de entorno
"""

def _dir(env_name: str, default: Path) -> Path:
    # Variable de entorno (absoluta o relativa al proyecto) o el valor por defecto.
    value = os.getenv(env_name)
    path = Path(value).expanduser() if value else None
    return default if path is None else (path if path.is_absolute() else BASE_DIR / path)


_DATA_DIR = default_data_dir(
    os.getenv("APP_NAME", "SongScanner"),
    frozen=is_frozen(), env=os.environ, platform=sys.platform,
    home=Path.home(), project_root=BASE_DIR,
)


class Settings:
    APP_NAME = os.getenv("APP_NAME", "SongScanner")
    APP_ENV = os.getenv("APP_ENV", "development")

    # Siempre <raíz>/data: en desarrollo la raíz es el proyecto; compilada, la carpeta del ejecutable (portable:
    # se reparte la carpeta y sus datos viajan con ella). Todo se puede cambiar con variables del .env

    DATA_DIR = _DATA_DIR
    LIBRARY_DIR = _dir("LIBRARY_DIR", _DATA_DIR / "library")
    CACHE_DIR = _dir("CACHE_DIR", _DATA_DIR / "cache")
    PROJECTS_DIR = _dir("PROJECTS_DIR", _DATA_DIR / "projects")
    MODELS_DIR = _dir("MODELS_DIR", _DATA_DIR / "models")      # pesos de los modelos
    LOG_DIR = _dir("LOG_DIR", _DATA_DIR / "logs")

    SOUNDFONT_PATH = _file("SOUNDFONT_PATH")           # .sf2 para la síntesis (vacío = buscarlo)
    FFMPEG_PATH = _file("FFMPEG_PATH")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()