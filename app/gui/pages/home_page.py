from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QWidget

from app.gui import docs_content, i18n
from app.gui.i18n import Retranslatable
from app.gui.ui.ui_home_page import Ui_HomePage
from app.gui.widgets.video_player import find_video

TAB_MANUAL, TAB_VIDEO, TAB_FAQ = 0, 1, 2


class HomePage(Retranslatable, QWidget):
    """Pantalla de inicio: manual (presentación), vídeo y preguntas frecuentes. Los textos del manual y de las
    preguntas están en app/gui/resources/manual/<idioma>/ (ver docs_content.py), no en el .ui: así se editan
    sin Designer y cada idioma tiene los suyos."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_HomePage()
        self.ui.setupUi(self)
        self.load_content()

    def load_content(self) -> None:
        language = i18n.current()
        self.ui.manualViewer.load_file(docs_content.manual_file(language))
        self.ui.faqViewer.load_file(docs_content.content_file("faq.md", language))
        self.ui.videoPlayer.load(find_video(language))     # si es el mismo vídeo, sigue por donde iba

    def showEvent(self, event) -> None:
        # El vídeo sigue sonando aunque vayas a otra pantalla; al volver a Inicio, se abre su pestaña.
        super().showEvent(event)
        if self.ui.videoPlayer.started:
            self.ui.homeTabs.setCurrentIndex(TAB_VIDEO)

    def retranslate(self) -> None:
        index = self.ui.manualViewer.index
        self.load_content()                               # el manual del idioma nuevo, en la misma diapositiva
        self.ui.manualViewer.go_to(index)
