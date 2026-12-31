from __future__ import annotations

from pathlib import Path
from typing import Iterable

from app.core.models.song import Song


SUPPORTED_AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".flac",
    ".aac",
    ".ogg",
    ".m4a",
}


class LibraryService:
    """
    Gestiona la biblioteca y todo

    """

    def import_song(self, source: Path) -> Song:
        source = Path(source).expanduser().resolve()

        if not source.exists():
            raise FileNotFoundError(
                f"No existe el archivo: {source}"
            )

        if not source.is_file():
            raise ValueError(
                f"No es un archivo: {source}"
            )

        if source.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            raise ValueError(
                f"Formato no soportado: {source.suffix}"
            )

        return Song(
            path=source,
            title=source.stem,
        )

    def import_songs(self, sources: Iterable[Path]) -> list[Song]:
        songs: list[Song] = []

        for source in sources:
            songs.append(
                self.import_song(source)
            )

        return songs