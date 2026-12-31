from __future__ import annotations

# El manual como PRESENTACIÓN: diapositivas con Anterior / Siguiente, un índice a la izquierda para saltar a
# cualquiera y «Pantalla completa». Teclas: ← → (también Re Pág / Av Pág), Inicio, Fin y Esc.
#
# Dos fuentes posibles (ver docs_content.py):
#   · manual.md: Markdown con una línea «---» entre diapositivas (lo dibuja Qt; es lo que trae la aplicación)
#   · manual.pdf: si existe, se enseña página a página. Así puedes hacer el manual en PowerPoint (o Keynote,
#     Impress, Google Slides…) y exportarlo a PDF. Usa el módulo Qt PDF (LGPL, como el resto de Qt).
# Aspecto: ui/slide_viewer.ui.

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from app.gui import docs_content, rich_text
from app.gui.i18n import Retranslatable
from app.gui.theme import theme_manager
from app.gui.ui.ui_slide_viewer import Ui_SlideViewer
from app.gui.widgets.doc_viewer import keep_blank_lines
from app.gui.widgets.pill_list import make_pill_list

PAGE_TEXT, PAGE_PDF = 0, 1
SLIDE_FONT_SCALE = 1.4                 # letra de las diapositivas respecto a la de la aplicación
SLIDE_MARGIN = 28                      # margen (px) del texto dentro de la diapositiva
# Aire entre párrafos, interlineado y **negrita** en el color de acento: rich_text.SLIDE_STYLE


def scaled_font(base: QFont, scale: float) -> QFont:
    """`base` más grande. El tema (qt-material) fija la letra en píxeles: entonces pointSizeF() vale -1 y hay que
    escalar el tamaño en píxeles (si no, la letra se quedaba igual)."""
    font = QFont(base)
    if font.pointSizeF() > 0:
        font.setPointSizeF(font.pointSizeF() * scale)
    elif font.pixelSize() > 0:
        font.setPixelSize(round(font.pixelSize() * scale))
    return font


class SlideViewer(Retranslatable, QWidget):
    slide_changed = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_SlideViewer()
        self.ui.setupUi(self)
        self._slides: list[docs_content.Slide] = []
        self._pdf = None                                 # QPdfDocument si se usa un PDF
        self._base: Optional[Path] = None
        self._index = 0
        self._source: Optional[Path] = None
        ui = self.ui
        ui.slideBrowser.setFont(scaled_font(ui.slideBrowser.font(), SLIDE_FONT_SCALE))
        theme_manager().changed.connect(self._restyle)   # la negrita y los títulos siguen el color de acento
        ui.prevButton.clicked.connect(self.previous)
        ui.nextButton.clicked.connect(self.next)
        ui.presentButton.clicked.connect(self.present)
        make_pill_list(ui.indexList, row_height=30, spacing=3)          # el índice: un botón por diapositiva
        ui.indexList.currentRowChanged.connect(lambda row: self.go_to(row) if row >= 0 else None)
        # Teclas de presentación. Se capturan con un filtro (no con QShortcut) porque el visor de texto se queda
        # con ← → Inicio y Fin para mover su cursor, y así nunca llegarían.
        self._keys = {Qt.Key.Key_Right: self.next, Qt.Key.Key_PageDown: self.next,
                      Qt.Key.Key_Left: self.previous, Qt.Key.Key_PageUp: self.previous,
                      Qt.Key.Key_Home: lambda: self.go_to(0), Qt.Key.Key_End: lambda: self.go_to(self.count - 1)}
        for widget in (self, ui.slideBrowser, ui.pdfScroll, ui.indexList):
            widget.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride):
            action = self._keys.get(event.key())
            if action is not None and not (watched is self.ui.indexList and event.key() in (Qt.Key.Key_Home, Qt.Key.Key_End)):
                if event.type() == QEvent.Type.KeyPress:
                    action()
                event.accept()
                return True
        return False

    # ------------------------------------------------------------------ cargar

    def load_file(self, path: Optional[Path]) -> bool:
        """Carga un manual .md o .pdf. Devuelve False si no se pudo (y enseña un aviso en su lugar)."""
        self._source = Path(path) if path else None
        self._slides, self._pdf, self._index = [], None, 0
        if path is None or not Path(path).is_file():
            self.load_markdown(self.tr("# Manual\n\nNo se ha encontrado el manual."))
            return False
        path = Path(path)
        if path.suffix.lower() == ".pdf":
            return self._load_pdf(path)
        try:
            text = docs_content.read_markdown(path)
        except OSError as exc:
            self.load_markdown(self.tr("# Manual\n\nNo se pudo leer el manual: {0}").format(exc))
            return False
        self.load_markdown(text, path.parent)
        return True

    def load_markdown(self, text: str, base: Optional[Path] = None) -> None:
        self._pdf, self._base = None, base
        self._slides = docs_content.split_slides(text) or [docs_content.Slide("", text)]
        self.ui.slideBrowser.setSearchPaths([str(base)] if base else [])
        self.ui.slideStack.setCurrentIndex(PAGE_TEXT)
        self._fill_index([s.title for s in self._slides])
        self.go_to(0)

    def _load_pdf(self, path: Path) -> bool:
        try:
            from PySide6.QtPdf import QPdfDocument
        except ImportError:
            self.load_markdown(self.tr("# Manual\n\nPara ver el manual en PDF hace falta el módulo Qt PDF."))
            return False
        document = QPdfDocument(self)
        document.load(str(path))
        if document.pageCount() <= 0:
            self.load_markdown(self.tr("# Manual\n\nNo se pudo abrir {0}.").format(path.name))
            return False
        self._pdf = document
        titles = []
        for page in range(document.pageCount()):         # título = primera línea de texto de la página
            text = document.getAllText(page).text().strip().splitlines() if hasattr(document, "getAllText") else []
            titles.append(text[0][:60] if text else self.tr("Diapositiva {0}").format(page + 1))
        self.ui.slideStack.setCurrentIndex(PAGE_PDF)
        self._fill_index(titles)
        self.go_to(0)
        return True

    # ------------------------------------------------------------------ navegar

    @property
    def count(self) -> int:
        return self._pdf.pageCount() if self._pdf is not None else len(self._slides)

    @property
    def index(self) -> int:
        return self._index

    def titles(self) -> list[str]:
        return [self.ui.indexList.item(i).text() for i in range(self.ui.indexList.count())]

    def next(self) -> None:
        self.go_to(self._index + 1)

    def previous(self) -> None:
        self.go_to(self._index - 1)

    def go_to(self, index: int) -> None:
        if self.count == 0:
            return
        index = max(0, min(index, self.count - 1))
        self._index = index
        ui = self.ui
        if self._pdf is not None:
            self._render_pdf_page()
        else:
            ui.slideBrowser.setMarkdown(keep_blank_lines(self._slides[index].markdown))
            ui.slideBrowser.document().setDocumentMargin(SLIDE_MARGIN)
            self._restyle()
            ui.slideBrowser.verticalScrollBar().setValue(0)
        ui.counterLabel.setText(f"{index + 1} / {self.count}")
        ui.prevButton.setEnabled(index > 0)
        ui.nextButton.setEnabled(index < self.count - 1)
        if ui.indexList.currentRow() != index:
            ui.indexList.blockSignals(True)
            ui.indexList.setCurrentRow(index)
            ui.indexList.blockSignals(False)
        self.slide_changed.emit(index)

    def _restyle(self) -> None:
        if self._pdf is None and self._slides:
            rich_text.style_document(self.ui.slideBrowser.document(), theme_manager().palette(), rich_text.SLIDE_STYLE)

    def _render_pdf_page(self) -> None:
        if self._pdf is None:
            return
        available = self.ui.pdfScroll.viewport().size()
        page = self._pdf.pagePointSize(self._index)
        if page.width() <= 0 or page.height() <= 0:
            return
        scale = min(max(available.width() - 8, 200) / page.width(), max(available.height() - 8, 150) / page.height())
        ratio = self.devicePixelRatioF()
        size = QSize(int(page.width() * scale * ratio), int(page.height() * scale * ratio))
        image = self._pdf.render(self._index, size)
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(ratio)
        self.ui.pdfLabel.setPixmap(pixmap)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._pdf is not None:
            self._render_pdf_page()                       # el PDF se vuelve a dibujar al tamaño nuevo

    def _fill_index(self, titles: list[str]) -> None:
        index = self.ui.indexList
        index.blockSignals(True)
        index.clear()
        for number, title in enumerate(titles, start=1):
            index.addItem(f"{number}. {title}" if title else str(number))
        index.blockSignals(False)

    # ------------------------------------------------------------------ pantalla completa

    def present(self) -> None:
        """Abre el mismo manual en una ventana a pantalla completa, en la diapositiva actual."""
        dialog = QDialog(self.window())
        dialog.setWindowTitle(self.tr("Manual de SongScanner"))
        layout = QVBoxLayout(dialog)
        viewer = SlideViewer(dialog)
        viewer.ui.presentButton.setText(self.tr("Salir"))
        viewer.ui.presentButton.clicked.disconnect()
        viewer.ui.presentButton.clicked.connect(dialog.accept)
        if self._source is not None:
            viewer.load_file(self._source)
        else:
            viewer.load_markdown("\n\n---\n\n".join(s.markdown for s in self._slides), self._base)
        viewer.go_to(self._index)
        layout.addWidget(viewer)
        viewer.slide_changed.connect(self.go_to)          # al cerrar, sigues donde lo dejaste
        dialog.showFullScreen()
        viewer.setFocus()
        dialog.exec()

    def retranslate(self) -> None:
        pass                                              # el contenido lo recarga quien lo usa (HomePage)
