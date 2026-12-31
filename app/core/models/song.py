from dataclasses import dataclass
from pathlib import Path
from typing import Optional

@dataclass
class Song:
    """
        Reprsenta una canción dentro de SongScanner.
        Contiene una variable Path, un titulo y una duración (opcional por el momento)
    """
    path: Path
    title: str
    duration: Optional[float]= None

    @property
    def filename(self) -> str:
        return self.path.name
