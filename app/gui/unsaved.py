from __future__ import annotations

# Resultados «sin guardar».
#
# El backend siempre escribe en la biblioteca lo que procesa (hace falta para poder reproducirlo). Cuando el
# usuario desmarca «Guardar en la biblioteca», la canción se procesa igual, se puede abrir y escuchar, pero
# queda apuntada aquí como PROVISIONAL: al salir se pregunta si se guarda o se borra. La lista se guarda en
# las preferencias, así que si la aplicación se cierra de golpe se vuelve a preguntar la próxima vez.
#
# Para evaluar (ground truth / encadenado) no hace falta lista: los audios se borran al terminar (clean_folder).
#
# Solo se usan funciones que el backend ya tenía: StemStore.delete / disk_usage / list_separations y
# TranscriptionStore.delete.

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal

from app.gui import dialogs

PREF_KEY = "unsaved_results"


@dataclass(frozen=True)
class UnsavedItem:
    song_id: str
    key: str                  # clave de la separación
    title: str


class UnsavedResults(QObject):
    changed = Signal()

    def __init__(self, store, transcription_store, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.store, self.transcription_store = store, transcription_store
        self._items: list[UnsavedItem] = []
        self._load()

    # ------------------------------------------------------------------ consulta

    def items(self) -> list[UnsavedItem]:
        return list(self._items)

    def contains(self, song_id: str, key: str) -> bool:
        return any(i.song_id == song_id and i.key == key for i in self._items)

    def size(self) -> int:
        """Bytes que ocupan en disco (lo que se liberaría al no guardarlos)."""
        return sum(self.store.disk_usage(i.song_id, i.key) for i in self._items)

    # ------------------------------------------------------------------ cambios

    def add(self, song_id: str, key: str, title: str) -> None:
        if not self.contains(song_id, key):
            self._items.append(UnsavedItem(song_id, key, title))
            self._store()

    def keep(self, song_id: str, key: str) -> None:
        """Se queda en la biblioteca: deja de ser provisional (no se toca nada en disco)."""
        self._items = [i for i in self._items if not (i.song_id == song_id and i.key == key)]
        self._store()

    def keep_all(self) -> None:
        self._items = []
        self._store()

    def discard(self, song_id: str, key: str) -> None:
        """Borra del disco esa separación y sus transcripciones (y la canción, si no le queda ninguna otra)."""
        self.transcription_store.delete(song_id, key)
        self.store.delete(song_id, key)
        if not self.store.list_separations(song_id):
            self.store.delete(song_id)
        self.keep(song_id, key)

    def discard_all(self) -> None:
        for item in self.items():
            self.discard(item.song_id, item.key)

    # ------------------------------------------------------------------ preferencias

    def _load(self) -> None:
        try:
            raw = json.loads(dialogs.prefs().value(PREF_KEY, "[]") or "[]")
            root = str(self.store.root)
            self._items = [UnsavedItem(r["song_id"], r["key"], r.get("title", "")) for r in raw
                           if r.get("root") == root and self.store.load(r["song_id"], r["key"]) is not None]
        except (ValueError, TypeError, KeyError, OSError):
            self._items = []

    def _store(self) -> None:
        root = str(self.store.root)
        data = [{"root": root, "song_id": i.song_id, "key": i.key, "title": i.title} for i in self._items]
        dialogs.prefs().setValue(PREF_KEY, json.dumps(data))
        self.changed.emit()


# ---------------------------------------------------------------------------------- evaluaciones

AUDIO_SUFFIXES = {".wav"}


def snapshot(folder: Path) -> set[str]:
    """Lo que ya había en la carpeta de un informe ANTES de evaluar (para no borrar datos guardados otra vez)."""
    try:
        return {entry.name for entry in Path(folder).iterdir()}
    except OSError:
        return set()


def clean_folder(folder: Path, before: set[str]) -> int:
    """
    Borra los AUDIOS que la evaluación acaba de crear en `folder` (subcarpetas nuevas y .wav nuevos) y deja
    los informes (report.json, report.csv…). Lo que ya existía antes no se toca. Devuelve los bytes liberados.
    """
    freed = 0
    try:
        entries = list(Path(folder).iterdir())
    except OSError:
        return 0
    for entry in entries:
        if entry.name in before:
            continue
        try:
            if entry.is_dir():
                freed += sum(f.stat().st_size for f in entry.rglob("*") if f.is_file())
                shutil.rmtree(entry, ignore_errors=True)
            elif entry.suffix.lower() in AUDIO_SUFFIXES:
                freed += entry.stat().st_size
                entry.unlink()
        except OSError:
            continue
    return freed
