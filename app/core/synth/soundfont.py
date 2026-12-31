from __future__ import annotations

# Dónde está el SoundFont (.sf2). SongScanner NO incluye ninguno: la licencia de cada .sf2 es distinta
# (ver Licencias.md) y los que no se pueden redistribuir no deben ir dentro del instalador.
# Orden de búsqueda:
#     1. variable SONGSCANNER_SOUNDFONT / SOUNDFONT_PATH (.env) con la ruta del archivo
#     2. <datos>/soundfonts/*.sf2        (la carpeta de datos de la aplicación)
#     3. <proyecto>/resources/soundfonts/*.sf2
#     4. carpetas del sistema (solo Linux): /usr/share/sounds/sf2, /usr/share/soundfonts...
# En el paso 4 puede haber SoundFonts con licencia GPL: valen para probar en tu equipo, no para distribuir.

import hashlib
import os
from pathlib import Path
from typing import Iterable, Optional

from app.config.settings import PROJECT_ROOT, settings

SYSTEM_DIRS = (
    Path("/usr/share/sounds/sf2"),
    Path("/usr/share/soundfonts"),
    Path("/usr/share/sounds/sf3"),
    Path("/usr/local/share/soundfonts"),
)
# Se prefieren los de calidad general conocida antes que otros (si hay varios en la misma carpeta)
PREFERRED = ("generaluser", "fluidr3", "timgm6mb")

HOW_TO_GET = (
    "No se encontró ningún SoundFont (.sf2). Descarga uno con licencia que permita redistribuirlo "
    "(recomendado: GeneralUser GS) y colócalo en «{where}», o indica su ruta en SONGSCANNER_SOUNDFONT."
)


def user_soundfont_dir() -> Path:
    return settings.DATA_DIR / "soundfonts"


def _sf2_in(folder: Path) -> list[Path]:
    try:
        return sorted(p for p in folder.iterdir() if p.suffix.lower() in (".sf2", ".sf3") and p.is_file())
    except OSError:
        return []


def _rank(path: Path) -> tuple[int, str]:
    name = path.name.lower()
    for i, wanted in enumerate(PREFERRED):
        if wanted in name:
            return i, name
    return len(PREFERRED), name


def candidate_dirs(extra: Iterable[Path] = ()) -> list[Path]:
    return [*extra, user_soundfont_dir(), PROJECT_ROOT / "resources" / "soundfonts", *SYSTEM_DIRS]


def find_soundfont(explicit: Optional[str | Path] = None, *, env: Optional[dict] = None,
                   search_dirs: Optional[Iterable[Path]] = None) -> Optional[Path]:
    # Devuelve la ruta del SoundFont a usar, o None si no hay ninguno.
    env = os.environ if env is None else env
    chosen = explicit or env.get("SONGSCANNER_SOUNDFONT") or env.get("SOUNDFONT_PATH")
    if chosen:
        path = Path(str(chosen)).expanduser()
        return path if path.is_file() else None          # si lo pidieron explícitamente y no existe, no se sustituye
    for folder in (candidate_dirs() if search_dirs is None else search_dirs):
        found = sorted(_sf2_in(Path(folder)), key=_rank)
        if found:
            return found[0]
    return None


def soundfont_key(path: Path) -> str:
    # Identificador corto y estable para la caché: nombre + tamaño. Cambiar de SoundFont no reutiliza audio viejo.
    path = Path(path)
    stat = path.stat()
    digest = hashlib.sha1(f"{path.name}:{stat.st_size}".encode()).hexdigest()[:8]
    stem = "".join(c if c.isalnum() else "" for c in path.stem.lower())[:16] or "sf"
    return f"{stem}{digest}"
