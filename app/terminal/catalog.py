from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.processors.separation.registry import available_separators, separator_class
from app.core.processors.transcription.registry import available_transcribers


@dataclass(frozen=True)
class CatalogItem:
    # Algo que se puede elegir en el menú, y si ya está listo para usarse.

    id: str
    label: str
    installed: bool                  # instalado (paquete) o descargado (pesos)
    detail: str = ""
    placeholder: bool = False


def separator_items() -> list[CatalogItem]:
    return [
        CatalogItem(s["id"], s["name"], s["available"], s["description"] if s["available"] else s["reason"],
                    s["placeholder"])
        for s in available_separators()
    ]


def model_items(separator_id: str, weights_dir: Optional[Path] = None) -> list[CatalogItem]:
    """Modelos de un separador que tiene varios (los declara su clase: `models()` en base.py); los demás, lista
    vacía. `weights_dir` = otra carpeta de pesos (None = la de cada separador)."""
    cls = separator_class(separator_id)
    if cls is None:
        return []
    return [CatalogItem(m.id, m.label, cls.weights_downloaded(m.id, weights_dir), m.detail) for m in cls.models()]


def transcriber_items() -> list[CatalogItem]:
    return [
        CatalogItem(t["id"], t["name"], t["available"], t["description"] if t["available"] else t["reason"],
                    t["placeholder"])
        for t in available_transcribers()
    ]
