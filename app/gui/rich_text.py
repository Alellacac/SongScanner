from __future__ import annotations

# Aspecto del texto Markdown que dibuja Qt (manual y preguntas frecuentes). QTextDocument.setMarkdown deja los
# párrafos muy pegados y la negrita en el mismo color que el texto; esto, aplicado DESPUÉS de cargar el Markdown:
#
#   · aire arriba / abajo de cada bloque según su tipo (título 1-3, párrafo, elemento de lista) e interlineado
#   · títulos 1-2 en el color de acento y 3 en el del texto (las preguntas del FAQ)
#   · **negrita** en el color de acento (Opciones → Apariencia: si el acento es verde, verde)
#   · tablas con relleno en las celdas y bordes del color del tema
#
# Se vuelve a llamar al cambiar el tema: los colores se sobrescriben.

from dataclasses import dataclass, field

from PySide6.QtGui import (QBrush, QColor, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument,
                           QTextFrameFormat, QTextTable)


@dataclass(frozen=True)
class TextStyle:
    # márgenes en px (arriba, abajo) por nivel de título; 0 = párrafo normal
    spacing: dict[int, tuple[int, int]] = field(default_factory=lambda: {1: (0, 14), 2: (26, 10), 3: (18, 6),
                                                                         0: (0, 10)})
    list_item: tuple[int, int] = (2, 6)       # elementos de lista: más juntos que los párrafos
    line_height: int = 135                    # interlineado (%)
    cell_padding: int = 6
    accent_bold: bool = True


FAQ_STYLE = TextStyle()
# Diapositivas del manual: mucho espacio disponible → más aire y más interlineado.
SLIDE_STYLE = TextStyle(spacing={1: (0, 24), 2: (28, 12), 3: (22, 8), 0: (0, 18)}, list_item=(4, 10),
                        line_height=160, cell_padding=10)

BOLD = 600                                    # QFont.Weight.DemiBold: a partir de aquí cuenta como negrita


def style_document(document: QTextDocument, palette, style: TextStyle = FAQ_STYLE) -> None:
    accent = QBrush(QColor(palette.accent))
    text = QBrush(QColor(palette.text))
    cursor = QTextCursor(document)
    block = document.begin()
    while block.isValid():
        level = block.blockFormat().headingLevel()
        top, bottom = style.list_item if block.textList() is not None and not level else \
            style.spacing.get(level, style.spacing[0])
        fmt = QTextBlockFormat()
        fmt.setTopMargin(top)
        fmt.setBottomMargin(bottom)
        fmt.setLineHeight(style.line_height, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.setPosition(block.position())
        cursor.mergeBlockFormat(fmt)
        if level:                                # títulos en el color de acento; los de nivel 3, en el del texto
            chars = QTextCharFormat()
            chars.setForeground(accent if level <= 2 else text)
            _paint(cursor, block.position(), block.position() + max(0, block.length() - 1), chars)
        elif style.accent_bold:                  # **negrita** → color de acento
            chars = QTextCharFormat()
            chars.setForeground(accent)
            for part in block.textFormats():
                if part.format.fontWeight() >= BOLD:
                    start = block.position() + part.start
                    _paint(cursor, start, start + part.length, chars)
        block = block.next()
    _style_tables(document, palette, style)


def _paint(cursor: QTextCursor, start: int, end: int, chars: QTextCharFormat) -> None:
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    cursor.mergeCharFormat(chars)


def _style_tables(document: QTextDocument, palette, style: TextStyle) -> None:
    for frame in document.rootFrame().childFrames():
        if isinstance(frame, QTextTable):
            fmt = frame.format()
            fmt.setCellPadding(style.cell_padding)
            fmt.setCellSpacing(0)
            fmt.setBorder(1)
            fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
            fmt.setBorderBrush(QBrush(QColor(palette.border)))
            fmt.setBorderCollapse(True)
            fmt.setTopMargin(style.spacing[0][1] / 2)
            fmt.setBottomMargin(style.spacing[0][1])
            frame.setFormat(fmt)
