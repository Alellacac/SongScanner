from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional


def read_json_object(path: Path) -> Optional[dict]:
    """El JSON de `path` si es un objeto ({...}); None si falta, está dañado, no es UTF-8 o es otra cosa.
    Nunca lanza: una carpeta de la biblioteca tocada a mano no debe tumbar la aplicación."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):                      # ValueError incluye JSON roto y bytes que no son UTF-8
        return None
    return data if isinstance(data, dict) else None


def make_temp_dir(parent: Path, name: str) -> Path:
    # Carpeta temporal
    parent.mkdir(parents=True, exist_ok=True)
    temp = parent / f".{name}.tmp-{os.getpid()}-{uuid.uuid4().hex[:6]}"
    temp.mkdir()
    return temp


def swap_in(temp: Path, final: Path) -> None:
    # Coloca `temp` como `final` sin perder los resultados anteriores si algo falla:

    if not final.exists():
        os.replace(temp, final)
        return

    old = final.parent / f".{final.name}.old-{os.getpid()}-{uuid.uuid4().hex[:6]}"
    os.replace(final, old)
    try:
        os.replace(temp, final)
    except BaseException:
        os.replace(old, final)                               # restaura lo que había
        raise
    shutil.rmtree(old, ignore_errors=True)


def write_text_atomic(path: Path, text: str) -> None:
    # Escribe a un archivo temporal y lo renombra: nunca queda un archivo a medias
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp-{os.getpid()}-{uuid.uuid4().hex[:6]}")
    try:
        temp.write_text(text, encoding="utf-8")
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
