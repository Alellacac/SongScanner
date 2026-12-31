from __future__ import annotations

# Leer y escribir el .env SIN Qt (para poder probarlo). La página de Opciones lo usa para pintar el formulario.
#
#   * La lista de variables, su descripción y sus secciones salen del .env.example (los comentarios
#     encima de cada variable son su descripción; «# --- Título ---» abre una sección).
#   * Las variables comentadas en el ejemplo («# SONGSCANNER_THEME=dark») son opcionales: si se dejan
#     vacías siguen comentadas en el .env.
#   * Al guardar se reescribe el .env con la estructura del ejemplo; las variables que el usuario tenga en
#     su .env y no estén en el ejemplo se conservan al final.

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

_ASSIGN = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*=(.*)$")
_COMMENTED = re.compile(r"^\s*#\s*([A-Z][A-Z0-9_]*)\s*=(.*)$")
_SECTION = re.compile(r"^\s*#\s*-{2,}\s*(.+?)\s*-*\s*$")

# Valores posibles de algunas variables (se muestran como desplegable). "" = usar el valor por defecto.
# SONGSCANNER_LANGUAGE se rellena con los idiomas de app/gui/i18n.py (ver choices_for).
ENV_CHOICES: dict[str, list[str]] = {
    "SONGSCANNER_LANGUAGE": [],
    "APP_ENV": ["development", "production"],
    "LOG_LEVEL": ["DEBUG", "INFO", "WARNING", "ERROR"],
    "SONGSCANNER_THEME": ["", "dark", "light", "none"],
    "SONGSCANNER_BACKGROUND": ["", "particles", "none"],
    "SONGSCANNER_DISTRIBUTION": ["", "full", "release"],
    "SONGSCANNER_AUDIO_MODE": ["", "pull", "push"],
    "SONGSCANNER_PRELOAD": ["", "1", "0"],
}


@dataclass
class EnvEntry:
    key: str
    example: str                 # valor del .env.example
    description: str             # comentarios justo encima
    optional: bool               # estaba comentada en el ejemplo

    @property
    def kind(self) -> str:
        if self.key in ENV_CHOICES:
            return "choice"
        if self.key.endswith("_DIR"):
            return "folder"
        if self.key.endswith("_PATH"):
            return "file"
        return "text"


@dataclass
class EnvSection:
    title: str
    entries: list[EnvEntry] = field(default_factory=list)


def choices_for(key: str) -> list[str]:
    if key == "SONGSCANNER_LANGUAGE":
        from app.gui.i18n import LANGUAGES
        return ["", *LANGUAGES]
    return ENV_CHOICES.get(key, [])


def _clean(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


DISTRIBUTION_KEYS = ("SONGSCANNER_DISTRIBUTION", "SONGSCANNER_DISABLED", "SONGSCANNER_ENABLED")


def hidden_keys() -> set[str]:
    """Claves que no se enseñan en Opciones → Avanzado. En un ejecutable compilado con un perfil (build.py --release)
    qué componentes lleva ya está decidido: no tiene sentido ofrecerlo (ni nombrar lo que no lleva)."""
    from app.config import distribution
    return set(DISTRIBUTION_KEYS) if distribution.build_profile() else set()


def parse_example(text: str) -> list[EnvSection]:
    sections = [EnvSection("General")]
    comments: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            comments = []
            continue
        section = _SECTION.match(line)
        if section:
            sections.append(EnvSection(section.group(1)))
            comments = []
            continue
        assign, commented = _ASSIGN.match(line), _COMMENTED.match(line)
        match = assign or commented
        if match:
            sections[-1].entries.append(EnvEntry(match.group(1), _clean(match.group(2)), " ".join(comments),
                                                 optional=commented is not None))
            comments = []
        elif line.lstrip().startswith("#"):
            comments.append(line.lstrip()[1:].strip())
    hidden = hidden_keys()
    for section in sections:
        section.entries = [e for e in section.entries if e.key not in hidden]
    return [s for s in sections if s.entries]


def read_env(path: Optional[Path]) -> dict[str, str]:
    values: dict[str, str] = {}
    if path is None or not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = _ASSIGN.match(line)
        if match:
            values[match.group(1)] = _clean(match.group(2))
    return values


def _quote(value: str) -> str:
    return f'"{value}"' if any(c in value for c in " #'\"") else value


def render_env(example_text: str, values: dict[str, str]) -> str:
    """Devuelve el texto del .env: la estructura del ejemplo con los valores de `values`."""
    out, seen = [], set()
    for line in example_text.splitlines():
        assign, commented = _ASSIGN.match(line), _COMMENTED.match(line)
        if assign:
            key = assign.group(1)
            seen.add(key)
            out.append(f"{key}={_quote(values.get(key, ''))}")
        elif commented:
            key = commented.group(1)
            seen.add(key)
            value = values.get(key, "")
            out.append(f"{key}={_quote(value)}" if value else line)
        else:
            out.append(line)
    extra = {k: v for k, v in values.items() if k not in seen}
    if extra:
        out += ["", "# --- Otras variables (no están en .env.example) ---"]
        out += [f"{k}={_quote(v)}" for k, v in extra.items()]
    return "\n".join(out) + "\n"


def default_values(example_text: str) -> dict[str, str]:
    """Los valores del ejemplo para las variables obligatorias (las opcionales, vacías)."""
    return {e.key: ("" if e.optional else e.example) for s in parse_example(example_text) for e in s.entries}


def set_env_value(key: str, value: str) -> Path:
    """Cambia UNA variable del .env (creándolo a partir del ejemplo si no existe) y devuelve su ruta.
    Lo usan las opciones que se eligen fuera de la pestaña .env (idioma, modo del tema)."""
    path = env_target_path()
    example = example_text()
    values = {**default_values(example), **read_env(path), key: value}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_env(example, values), encoding="utf-8")
    return path


# ------------------------------------------------------------------------------------- rutas

def env_target_path() -> Path:
    """El .env que usa la aplicación; si aún no existe, dónde se debe crear."""
    import app.config.settings as config
    from app.config.envfile import ENV_NAME, ENV_OVERRIDE
    import os
    if config.ENV_FILE:
        return Path(config.ENV_FILE)
    explicit = os.environ.get(ENV_OVERRIDE)
    if explicit:
        return Path(explicit).expanduser()
    if config._FROZEN:                    # portable: el .env va junto al ejecutable
        return config._EXE_DIR / ENV_NAME
    return config.PROJECT_ROOT / ENV_NAME


def example_text() -> str:
    """El .env.example del proyecto; en la versión empaquetada, la copia que va dentro de los recursos."""
    import app.config.settings as config
    disk = config.PROJECT_ROOT / ".env.example"
    if disk.is_file():
        return disk.read_text(encoding="utf-8")
    from PySide6.QtCore import QFile, QIODevice
    from app.gui.ui import resources_rc  # noqa: F401
    file = QFile(":/config/env.example")
    if file.open(QIODevice.OpenModeFlag.ReadOnly):
        try:
            return bytes(file.readAll()).decode("utf-8")
        finally:
            file.close()
    return ""
