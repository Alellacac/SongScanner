from __future__ import annotations

# Documento Markdown con índice navegable a la derecha (Preguntas frecuentes). En el .md:
#
#     ## Sección                  → grupo del índice
#     ### ¿Pregunta?              → entrada del índice (clic = ir a ella)
#     Respuesta…
#
# Espacio entre párrafos: ya hay un poco de serie (rich_text.FAQ_STYLE). Para separar MÁS, deja varias líneas en blanco
# seguidas (cada línea en blanco extra = una línea vacía) o escribe una línea que solo tenga <br>.
#
# El buscador de arriba filtra el índice. Al desplazarte por el documento, el índice marca dónde estás.
# Aspecto: ui/doc_viewer.ui.

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QTreeWidgetItem, QWidget

from app.gui import docs_content, rich_text
from app.gui.i18n import Retranslatable
from app.gui.theme import theme_manager
from app.gui.ui.ui_doc_viewer import Ui_DocViewer

BLOCK_ROLE = Qt.ItemDataRole.UserRole + 1        # nº de bloque del documento donde está el encabezado
BLANK = "\u00a0"                                  # párrafo «vacío» que Markdown no se come
# Márgenes, interlineado y colores: rich_text.FAQ_STYLE (cámbialo allí si lo quieres más o menos aireado).


def keep_blank_lines(text: str) -> str:
    """Markdown junta las líneas en blanco seguidas: aquí cada línea en blanco EXTRA (y cada «<br>» solo en su
    línea) se convierte en un párrafo vacío, para que puedas separar el texto con Intro."""
    out: list[str] = []
    blanks = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower() in ("<br>", "<br/>", "<br />"):
            out += ["", BLANK, ""]
            blanks = 0
            continue
        if not stripped:
            blanks += 1
            if blanks >= 2:                              # la primera línea en blanco es la normal entre párrafos
                out += [BLANK, ""]
            else:
                out.append("")
            continue
        blanks = 0
        out.append(line)
    return "\n".join(out)


class DocViewer(Retranslatable, QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_DocViewer()
        self.ui.setupUi(self)
        self._syncing = False
        ui = self.ui
        ui.tocTree.itemClicked.connect(lambda item, _c: self.go_to_item(item))
        ui.tocSearchEdit.textChanged.connect(self._filter)
        ui.docBrowser.verticalScrollBar().valueChanged.connect(lambda _v: self._sync_toc())
        theme_manager().changed.connect(self._space_blocks)     # colores de los títulos según el tema

    # ------------------------------------------------------------------ cargar

    def load_file(self, path: Optional[Path]) -> bool:
        if path is None or not Path(path).is_file():
            self.load_markdown(self.tr("## Preguntas frecuentes\n\nNo se ha encontrado el documento."))
            return False
        try:
            self.load_markdown(docs_content.read_markdown(Path(path)), Path(path).parent)
        except OSError as exc:
            self.load_markdown(str(exc))
            return False
        return True

    def load_markdown(self, text: str, base: Optional[Path] = None) -> None:
        ui = self.ui
        ui.docBrowser.setSearchPaths([str(base)] if base else [])
        ui.docBrowser.setMarkdown(keep_blank_lines(text))
        self._space_blocks()
        self._build_toc()

    def _space_blocks(self) -> None:
        """Aire entre bloques, títulos y **negrita** en el color de acento (ver app/gui/rich_text.py)."""
        rich_text.style_document(self.ui.docBrowser.document(), theme_manager().palette(), rich_text.FAQ_STYLE)

    def _build_toc(self) -> None:
        """Índice a partir de los encabezados reales del documento ya dibujado (niveles 2 y 3)."""
        tree = self.ui.tocTree
        tree.clear()
        section: Optional[QTreeWidgetItem] = None
        block = self.ui.docBrowser.document().begin()
        while block.isValid():
            level = block.blockFormat().headingLevel()
            text = block.text().strip()
            if level == 2 and text:                          # el título (#) no entra en el índice
                section = QTreeWidgetItem(tree, [text])
                section.setData(0, BLOCK_ROLE, block.blockNumber())
                font = section.font(0)
                font.setBold(True)
                section.setFont(0, font)
                section.setExpanded(True)
            elif level == 3 and text:
                item = QTreeWidgetItem(section if section is not None else tree, [text])
                item.setData(0, BLOCK_ROLE, block.blockNumber())
                item.setToolTip(0, text)
            block = block.next()
        tree.expandAll()

    # ------------------------------------------------------------------ navegar

    def entries(self) -> list[str]:
        """Todas las entradas del índice (secciones y preguntas), en orden."""
        out = []
        for i in range(self.ui.tocTree.topLevelItemCount()):
            top = self.ui.tocTree.topLevelItem(i)
            out.append(top.text(0))
            out.extend(top.child(j).text(0) for j in range(top.childCount()))
        return out

    def go_to_item(self, item: QTreeWidgetItem) -> None:
        number = item.data(0, BLOCK_ROLE)
        if number is not None:
            self.go_to_block(int(number))

    def go_to_block(self, number: int) -> None:
        browser = self.ui.docBrowser
        block = browser.document().findBlockByNumber(number)
        if not block.isValid():
            return
        browser.setTextCursor(QTextCursor(block))
        top = browser.document().documentLayout().blockBoundingRect(block).top()
        self._syncing = True
        browser.verticalScrollBar().setValue(int(top))    # el encabezado arriba del todo
        self._syncing = False

    def find(self, text: str) -> Optional[QTreeWidgetItem]:
        """La primera entrada del índice que contiene `text` (sin distinguir mayúsculas)."""
        wanted = text.casefold()
        iterator = [self.ui.tocTree.topLevelItem(i) for i in range(self.ui.tocTree.topLevelItemCount())]
        for top in iterator:
            for item in (top, *[top.child(j) for j in range(top.childCount())]):
                if wanted in item.text(0).casefold():
                    return item
        return None

    def _filter(self, text: str) -> None:
        words = text.casefold().split()
        tree = self.ui.tocTree
        for i in range(tree.topLevelItemCount()):
            top = tree.topLevelItem(i)
            any_child = False
            for j in range(top.childCount()):
                child = top.child(j)
                match = all(w in child.text(0).casefold() for w in words)
                child.setHidden(not match)
                any_child |= match
            top.setHidden(bool(words) and not any_child and not all(w in top.text(0).casefold() for w in words))

    def _sync_toc(self) -> None:
        """Marca en el índice el encabezado que está arriba de la vista."""
        if self._syncing:
            return
        browser = self.ui.docBrowser
        position = browser.cursorForPosition(browser.viewport().rect().topLeft()).blockNumber()
        best = None
        tree = self.ui.tocTree
        for i in range(tree.topLevelItemCount()):
            top = tree.topLevelItem(i)
            for item in (top, *[top.child(j) for j in range(top.childCount())]):
                number = item.data(0, BLOCK_ROLE)
                if number is not None and number <= position + 1:
                    best = item
        if best is not None and tree.currentItem() is not best:
            tree.blockSignals(True)
            tree.setCurrentItem(best)
            tree.blockSignals(False)

    def retranslate(self) -> None:
        pass
