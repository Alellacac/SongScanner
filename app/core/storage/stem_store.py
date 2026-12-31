from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

from app.config.settings import settings
from app.core.audio.wav import write_wav
from app.core.storage.atomic import read_json_object, swap_in

log = logging.getLogger(__name__)

_SAFE_NAME = re.compile(r"[A-Za-z0-9_\-]+")

# id de canción ya calculado, por (ruta, tamaño, fecha de modificación)
_ID_CACHE: dict[tuple[str, int, int], str] = {}
_ID_CACHE_MAX = 20000
_ID_LOCK = threading.Lock()


def compute_song_id(path: str | Path) -> str:
    # Identificador estable de una canción: hash de su contenido, así sigue siendo el
    # mismo si mueves o renombras el archivo. Se cachea por (ruta, tamaño, fecha de modificación):
    # solo la primera vez se lee el archivo entero

    resolved = Path(path).resolve()
    stat = resolved.stat()                                   # FileNotFoundError si no existe
    cache_key = (str(resolved), stat.st_size, stat.st_mtime_ns)

    with _ID_LOCK:
        cached = _ID_CACHE.get(cache_key)
    if cached:
        return cached

    digest = hashlib.sha256()
    with open(resolved, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    song_id = digest.hexdigest()[:16]

    with _ID_LOCK:
        if len(_ID_CACHE) >= _ID_CACHE_MAX:
            _ID_CACHE.pop(next(iter(_ID_CACHE)))             # descarta el más antiguo
        _ID_CACHE[cache_key] = song_id
    return song_id


def separator_key(description: dict) -> str:
    # Identifica "esta forma de separar": 'demo', 'scnet-scnet_large'...
    # Incluye los parámetros que cambian el resultado (shifts, overlap, segment); si no, al
    # cambiarlos se devolverían en silencio los resultados guardados con otros valores.

    sep_id = description.get("separator", "unknown")
    model = description.get("model")
    key = f"{sep_id}-{model}" if model else str(sep_id)

    shifts = description.get("shifts")
    if shifts is not None and max(1, int(shifts)) != 1:         # 0 equivale a 1
        key += f"-s{int(shifts)}"
    overlap = description.get("overlap")
    if overlap is not None and abs(float(overlap) - 0.25) > 1e-9:
        key += f"-o{int(round(float(overlap) * 100))}"
    segment = description.get("segment")
    if segment is not None:
        key += "-g" + str(segment).replace(".", "_")
    return key


@dataclass
class LibrarySong:
    # Una canción de la biblioteca que ya tiene al menos una separación guardada.

    song_id: str
    title: str
    source_path: Optional[Path]          # el archivo original (puede haberse movido o borrado)
    duration: Optional[float]
    separations: list[str]               # claves de separador: 'spleeter4', 'demo'...
    store_root: Optional[Path] = None    # None = la biblioteca; si no, otra carpeta (una evaluación guardada)

    @property
    def source_exists(self) -> bool:
        return self.source_path is not None and self.source_path.is_file()


@dataclass
class StoredSeparation:
    song_id: str
    key: str
    directory: Path
    stems: dict[str, Path]
    info: dict


class StemStore:
    #
    # Guarda los stems en disco:
    #
    #    <LIBRARY_DIR>/<song_id>/song.json
    #    <LIBRARY_DIR>/<song_id>/stems/<separator_key>/<stem>.wav
    #    <LIBRARY_DIR>/<song_id>/stems/<separator_key>/separation.json

    #    La escritura es atomica: se escribe en una carpeta temporal y se renombra al
    #    final, así una cancelación o un fallo nunca deja resultados a medias.


    INFO_FILE = "separation.json"
    SONG_FILE = "song.json"

    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = Path(root) if root else settings.LIBRARY_DIR

    # rutas

    def song_dir(self, song_id: str) -> Path:
        self._check(song_id)
        return self.root / song_id

    def separation_dir(self, song_id: str, key: str) -> Path:
        self._check(key)
        return self.song_dir(song_id) / "stems" / key

    @staticmethod
    def _check(name: str) -> None:
        if not _SAFE_NAME.fullmatch(name):
            raise ValueError(f"Nombre no válido para usar en una ruta: {name!r}")

    # lectura

    def load(self, song_id: str, key: str) -> Optional[StoredSeparation]:
        directory = self.separation_dir(song_id, key)
        info_path = directory / self.INFO_FILE
        if not info_path.is_file():
            return None

        info = read_json_object(info_path)
        names = info.get("stems") if info else None
        if not isinstance(names, list) or not all(isinstance(n, str) and _SAFE_NAME.fullmatch(n) for n in names):
            log.warning("Resultados dañados en %s", directory)
            return None

        stems = {name: directory / f"{name}.wav" for name in names}
        if not stems or not all(p.is_file() for p in stems.values()):
            return None                     # incompleta o dañada: se considera inexistente

        return StoredSeparation(song_id, key, directory, stems, info)

    def list_songs(self) -> list[LibrarySong]:
        # Canciones con resultados guardados, ordenadas por título. Ignora carpetas dañadas
        songs: list[LibrarySong] = []
        if not self.root.is_dir():
            return songs
        for directory in sorted(self.root.iterdir()):
            if not directory.is_dir() or not _SAFE_NAME.fullmatch(directory.name):
                continue
            song_id = directory.name
            separations = [key for key in self.list_separations(song_id) if self.load(song_id, key)]
            if not separations:
                continue
            meta = read_json_object(directory / self.SONG_FILE) or {}     # song.json dañado: se lista igual
            source, duration = meta.get("source_path"), meta.get("duration")
            songs.append(LibrarySong(
                song_id=song_id,
                title=str(meta.get("title") or song_id),
                source_path=Path(source) if isinstance(source, str) and source else None,
                duration=duration if isinstance(duration, (int, float)) else None,
                separations=sorted(separations, key=lambda k: k.startswith("demo")),   # primero las reales
            ))
        return sorted(songs, key=lambda song: song.title.lower())

    def list_separations(self, song_id: str) -> list[str]:
        base = self.song_dir(song_id) / "stems"
        if not base.is_dir():
            return []
        return sorted(p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith("."))

    # Escritura

    def write_song_meta(self, song_id: str, title: str, source_path: Path, duration: float) -> None:
        directory = self.song_dir(song_id)
        directory.mkdir(parents=True, exist_ok=True)
        meta = {"id": song_id, "title": title, "source_path": str(source_path), "duration": duration}
        (directory / self.SONG_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    def save(self, song_id: str, key: str, stems: dict[str, np.ndarray], info: dict) -> StoredSeparation:
        if not stems:
            raise ValueError("No hay stems que guardar")
        for name in stems:
            self._check(name)

        final = self.separation_dir(song_id, key)
        final.parent.mkdir(parents=True, exist_ok=True)
        temp = final.parent / f".{key}.tmp-{os.getpid()}-{uuid.uuid4().hex[:6]}"

        try:
            temp.mkdir()
            for name, data in stems.items():
                write_wav(temp / f"{name}.wav", data)

            full_info = dict(info)
            full_info["stems"] = list(stems)
            (temp / self.INFO_FILE).write_text(
                json.dumps(full_info, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
            )

            self._swap_in(temp, final)
        except BaseException:
            shutil.rmtree(temp, ignore_errors=True)
            raise

        return StoredSeparation(song_id, key, final, {n: final / f"{n}.wav" for n in stems}, full_info)

    _swap_in = staticmethod(swap_in)

    def disk_usage(self, song_id: Optional[str] = None, key: Optional[str] = None) -> int:
        # Bytes ocupados por toda la biblioteca, una canción o una separación.
        if song_id is None:
            target = self.root
        elif key is None:
            target = self.song_dir(song_id)
        else:
            target = self.separation_dir(song_id, key)
        if not target.exists():
            return 0
        return sum(f.stat().st_size for f in target.rglob("*") if f.is_file())

    def delete(self, song_id: str, key: Optional[str] = None) -> None:
        target = self.separation_dir(song_id, key) if key else self.song_dir(song_id)
        shutil.rmtree(target, ignore_errors=True)
