from __future__ import annotations

# Dónde están el manual y las preguntas frecuentes, y cómo se trocean.
#
#   app/gui/resources/manual/<idioma>/manual.md   ← presentación: diapositivas separadas por una línea «---»
#   app/gui/resources/manual/<idioma>/manual.pdf  ← (opcional) si existe, se enseña ESTE en lugar del .md:
#                                                   exporta tu PowerPoint a PDF y ponlo aquí
#   app/gui/resources/manual/<idioma>/faq.md      ← documento: «## Sección» y «### Pregunta»
#   app/gui/resources/manual/images/              ← imágenes que usan los .md (![texto](../images/x.png))
#
# Son archivos normales (no van dentro del .qrc) para que se puedan editar sin recompilar nada. Si falta el
# idioma, se usa el español.
#
# Texto que solo vale si un componente está incluido en esta versión (p. ej. un
# separador que no se reparte): enciérralo entre estas dos líneas y desaparece cuando ese componente no está (ids de
# app/config/distribution.py; varios separados por comas = basta con que esté uno):
#
#   <!-- si: mega53 -->
#   …texto que habla de Mega 53…
#   <!-- fin -->

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent / "resources" / "manual"
FALLBACK = "es"
SLIDE_SEPARATOR = re.compile(r"^\s*---\s*$", re.M)
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.M)


def content_file(name: str, language: str, root: Path = ROOT) -> Optional[Path]:
    """`name` en el idioma pedido o, si no existe, en español."""
    for code in (language, FALLBACK):
        path = Path(root) / code / name
        if path.is_file():
            return path
    return None


def manual_file(language: str, root: Path = ROOT) -> Optional[Path]:
    """El manual del idioma: su PDF si lo hay, si no su .md; y si el idioma no tiene, el del español."""
    for code in (language, FALLBACK):
        for name in ("manual.pdf", "manual.md"):
            path = Path(root) / code / name
            if path.is_file():
                return path
    return None


GAP = "\x00"                                    # marca: «aquí hace falta una línea en blanco»
LIST_ITEM = re.compile(r"^\s*(\d+[.)]|[-*+])\s")
ONLY_IF = re.compile(r"^[ \t]*<!--\s*si:\s*([\w, ]+?)\s*-->[ \t]*\n(.*?)^[ \t]*<!--\s*fin\s*-->[ \t]*\n?",
                     re.M | re.S)


def filter_components(text: str) -> str:
    """Quita los bloques «<!-- si: x -->…<!-- fin -->» de componentes que esta versión no incluye."""
    from app.config import distribution

    def keep(match: re.Match) -> str:
        ids = [part.strip().lower() for part in match.group(1).split(",") if part.strip()]
        if not any(distribution.includes(i) for i in ids):
            return ""
        body = match.group(2)
        lines = body.rstrip("\n").splitlines()
        # si el bloque acaba en una lista, una línea en blanco detrás: si no, la lista se come el párrafo que viene
        # después (y dos listas seguidas se funden en una). Las filas de tabla no la llevan: partiría la tabla.
        return body + GAP if lines and LIST_ITEM.match(lines[-1]) else body
    text = ONLY_IF.sub(keep, text)
    return re.sub(GAP + r"(?=\n|\Z)", "", text).replace(GAP, "\n")     # si ya hay línea en blanco, no se duplica


def read_markdown(path: Path) -> str:
    """Lee un .md del manual o de las preguntas, ya sin lo que no vale para esta versión."""
    return filter_components(Path(path).read_text(encoding="utf-8"))


@dataclass
class Slide:
    title: str
    markdown: str


def split_slides(text: str) -> list[Slide]:
    """Trocea el manual por las líneas «---». El título de cada diapositiva es su primer encabezado."""
    slides = []
    for chunk in SLIDE_SEPARATOR.split(text):
        chunk = chunk.strip()
        if not chunk:
            continue
        match = HEADING.search(chunk)
        title = match.group(2).strip() if match else chunk.splitlines()[0][:60]
        slides.append(Slide(title, chunk))
    return slides


@dataclass
class Heading:
    level: int
    text: str


def headings(text: str, max_level: int = 3) -> list[Heading]:
    """Encabezados del documento (para el índice de la derecha), fuera de los bloques de código."""
    out, in_code = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        match = None if in_code else HEADING.match(line)
        if match and len(match.group(1)) <= max_level:
            out.append(Heading(len(match.group(1)), match.group(2).strip()))
    return out
