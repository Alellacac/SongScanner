# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'library_page.ui'
##
## Created by: Qt User Interface Compiler version 6.9.3
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSizePolicy, QSpacerItem,
    QSplitter, QStackedWidget, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget)
from . import resources_rc

class Ui_LibraryPage(object):
    def setupUi(self, LibraryPage):
        if not LibraryPage.objectName():
            LibraryPage.setObjectName(u"LibraryPage")
        LibraryPage.resize(900, 640)
        self.libraryLayout = QVBoxLayout(LibraryPage)
        self.libraryLayout.setSpacing(12)
        self.libraryLayout.setObjectName(u"libraryLayout")
        self.libraryLayout.setContentsMargins(28, 24, 28, 24)
        self.headerLayout = QHBoxLayout()
        self.headerLayout.setObjectName(u"headerLayout")
        self.pageTitle = QLabel(LibraryPage)
        self.pageTitle.setObjectName(u"pageTitle")

        self.headerLayout.addWidget(self.pageTitle)

        self.titleGap = QSpacerItem(18, 10, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)

        self.headerLayout.addItem(self.titleGap)

        self.songsViewButton = QToolButton(LibraryPage)
        self.libraryViewGroup = QButtonGroup(LibraryPage)
        self.libraryViewGroup.setObjectName(u"libraryViewGroup")
        self.libraryViewGroup.addButton(self.songsViewButton)
        self.songsViewButton.setObjectName(u"songsViewButton")
        icon = QIcon()
        iconThemeName = u"music"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/music.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.songsViewButton.setIcon(icon)
        self.songsViewButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.songsViewButton.setCheckable(True)
        self.songsViewButton.setChecked(True)
        self.songsViewButton.setProperty(u"stepButton", True)

        self.headerLayout.addWidget(self.songsViewButton)

        self.evaluationsViewButton = QToolButton(LibraryPage)
        self.libraryViewGroup.addButton(self.evaluationsViewButton)
        self.evaluationsViewButton.setObjectName(u"evaluationsViewButton")
        icon1 = QIcon()
        iconThemeName = u"flask-conical"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/flask-conical.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.evaluationsViewButton.setIcon(icon1)
        self.evaluationsViewButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.evaluationsViewButton.setCheckable(True)
        self.evaluationsViewButton.setProperty(u"stepButton", True)

        self.headerLayout.addWidget(self.evaluationsViewButton)

        self.headerSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.headerLayout.addItem(self.headerSpacer)

        self.searchEdit = QLineEdit(LibraryPage)
        self.searchEdit.setObjectName(u"searchEdit")
        self.searchEdit.setMinimumSize(QSize(240, 0))
        self.searchEdit.setClearButtonEnabled(True)

        self.headerLayout.addWidget(self.searchEdit)

        self.refreshButton = QToolButton(LibraryPage)
        self.refreshButton.setObjectName(u"refreshButton")
        icon2 = QIcon()
        iconThemeName = u"refresh-cw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/refresh-cw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.refreshButton.setIcon(icon2)
        self.refreshButton.setIconSize(QSize(20, 20))

        self.headerLayout.addWidget(self.refreshButton)


        self.libraryLayout.addLayout(self.headerLayout)

        self.librarySplitter = QSplitter(LibraryPage)
        self.librarySplitter.setObjectName(u"librarySplitter")
        self.librarySplitter.setOrientation(Qt.Orientation.Horizontal)
        self.librarySplitter.setChildrenCollapsible(False)
        self.listStack = QStackedWidget(self.librarySplitter)
        self.listStack.setObjectName(u"listStack")
        self.songsPage = QWidget()
        self.songsPage.setObjectName(u"songsPage")
        self.songsPageLayout = QVBoxLayout(self.songsPage)
        self.songsPageLayout.setObjectName(u"songsPageLayout")
        self.songsPageLayout.setContentsMargins(0, 0, 0, 0)
        self.songList = QListWidget(self.songsPage)
        self.songList.setObjectName(u"songList")
        self.songList.setIconSize(QSize(22, 22))
        self.songList.setAlternatingRowColors(False)

        self.songsPageLayout.addWidget(self.songList)

        self.listStack.addWidget(self.songsPage)
        self.evaluationsPage = QWidget()
        self.evaluationsPage.setObjectName(u"evaluationsPage")
        self.evaluationsPageLayout = QVBoxLayout(self.evaluationsPage)
        self.evaluationsPageLayout.setObjectName(u"evaluationsPageLayout")
        self.evaluationsPageLayout.setContentsMargins(0, 0, 0, 0)
        self.evaluationTree = QTreeWidget(self.evaluationsPage)
        __qtreewidgetitem = QTreeWidgetItem()
        __qtreewidgetitem.setText(0, u"1");
        self.evaluationTree.setHeaderItem(__qtreewidgetitem)
        self.evaluationTree.setObjectName(u"evaluationTree")
        self.evaluationTree.setIconSize(QSize(20, 20))
        self.evaluationTree.setHeaderHidden(True)
        self.evaluationTree.setUniformRowHeights(True)
        self.evaluationTree.setAnimated(True)

        self.evaluationsPageLayout.addWidget(self.evaluationTree)

        self.listStack.addWidget(self.evaluationsPage)
        self.librarySplitter.addWidget(self.listStack)
        self.detailsBox = QGroupBox(self.librarySplitter)
        self.detailsBox.setObjectName(u"detailsBox")
        self.detailsLayout = QVBoxLayout(self.detailsBox)
        self.detailsLayout.setObjectName(u"detailsLayout")
        self.titleRow = QHBoxLayout()
        self.titleRow.setSpacing(12)
        self.titleRow.setObjectName(u"titleRow")
        self.songTitleLabel = QLabel(self.detailsBox)
        self.songTitleLabel.setObjectName(u"songTitleLabel")
        self.songTitleLabel.setWordWrap(True)
        self.songTitleLabel.setStyleSheet(u"font-size: 14pt; font-weight: 600;")

        self.titleRow.addWidget(self.songTitleLabel)

        self.transcribedLabel = QLabel(self.detailsBox)
        self.transcribedLabel.setObjectName(u"transcribedLabel")
        self.transcribedLabel.setProperty(u"role", u"accent")

        self.titleRow.addWidget(self.transcribedLabel)

        self.titleSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.titleRow.addItem(self.titleSpacer)


        self.detailsLayout.addLayout(self.titleRow)

        self.songInfoLabel = QLabel(self.detailsBox)
        self.songInfoLabel.setObjectName(u"songInfoLabel")
        self.songInfoLabel.setWordWrap(True)
        self.songInfoLabel.setProperty(u"role", u"muted")

        self.detailsLayout.addWidget(self.songInfoLabel)

        self.separationLabel = QLabel(self.detailsBox)
        self.separationLabel.setObjectName(u"separationLabel")

        self.detailsLayout.addWidget(self.separationLabel)

        self.separationButtons = QWidget(self.detailsBox)
        self.separationButtons.setObjectName(u"separationButtons")
        self.separationButtonsLayout = QVBoxLayout(self.separationButtons)
        self.separationButtonsLayout.setSpacing(6)
        self.separationButtonsLayout.setObjectName(u"separationButtonsLayout")
        self.separationButtonsLayout.setContentsMargins(0, 0, 0, 0)

        self.detailsLayout.addWidget(self.separationButtons)

        self.detailsSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.detailsLayout.addItem(self.detailsSpacer)

        self.deleteEvaluationButton = QPushButton(self.detailsBox)
        self.deleteEvaluationButton.setObjectName(u"deleteEvaluationButton")
        icon3 = QIcon()
        iconThemeName = u"trash-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/trash-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.deleteEvaluationButton.setIcon(icon3)

        self.detailsLayout.addWidget(self.deleteEvaluationButton)

        self.openButton = QPushButton(self.detailsBox)
        self.openButton.setObjectName(u"openButton")
        self.openButton.setEnabled(False)
        icon4 = QIcon()
        iconThemeName = u"play"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/play.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.openButton.setIcon(icon4)
        self.openButton.setProperty(u"accent", True)

        self.detailsLayout.addWidget(self.openButton)

        self.librarySplitter.addWidget(self.detailsBox)

        self.libraryLayout.addWidget(self.librarySplitter)


        self.retranslateUi(LibraryPage)

        QMetaObject.connectSlotsByName(LibraryPage)
    # setupUi

    def retranslateUi(self, LibraryPage):
        self.pageTitle.setText(QCoreApplication.translate("LibraryPage", u"Biblioteca", None))
        self.songsViewButton.setText(QCoreApplication.translate("LibraryPage", u"Canciones separadas", None))
#if QT_CONFIG(tooltip)
        self.songsViewButton.setToolTip(QCoreApplication.translate("LibraryPage", u"Las canciones que has procesado con \u00abProcesar\u00bb", None))
#endif // QT_CONFIG(tooltip)
        self.evaluationsViewButton.setText(QCoreApplication.translate("LibraryPage", u"Evaluaciones", None))
#if QT_CONFIG(tooltip)
        self.evaluationsViewButton.setToolTip(QCoreApplication.translate("LibraryPage", u"Las evaluaciones guardadas: una carpeta por evaluaci\u00f3n, con sus modelos y, en cada modelo, sus canciones", None))
#endif // QT_CONFIG(tooltip)
        self.searchEdit.setPlaceholderText(QCoreApplication.translate("LibraryPage", u"Buscar canci\u00f3n\u2026", None))
#if QT_CONFIG(tooltip)
        self.refreshButton.setToolTip(QCoreApplication.translate("LibraryPage", u"Volver a leer la biblioteca", None))
#endif // QT_CONFIG(tooltip)
        self.detailsBox.setTitle(QCoreApplication.translate("LibraryPage", u"Canci\u00f3n seleccionada", None))
        self.songTitleLabel.setText(QCoreApplication.translate("LibraryPage", u"Elige una canci\u00f3n de la lista", None))
        self.transcribedLabel.setText("")
#if QT_CONFIG(tooltip)
        self.transcribedLabel.setToolTip(QCoreApplication.translate("LibraryPage", u"Con MIDI hay piano roll, partitura y sonido sintetizado en el reproductor", None))
#endif // QT_CONFIG(tooltip)
        self.songInfoLabel.setText("")
        self.separationLabel.setText(QCoreApplication.translate("LibraryPage", u"Separaci\u00f3n (algoritmo con el que se separ\u00f3)", None))
#if QT_CONFIG(tooltip)
        self.separationButtons.setToolTip(QCoreApplication.translate("LibraryPage", u"Cada bot\u00f3n es una separaci\u00f3n guardada de esta canci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.deleteEvaluationButton.setText(QCoreApplication.translate("LibraryPage", u"Borrar evaluaci\u00f3n\u2026", None))
#if QT_CONFIG(tooltip)
        self.deleteEvaluationButton.setToolTip(QCoreApplication.translate("LibraryPage", u"Borra de la biblioteca la evaluaci\u00f3n elegida y sus audios (los informes de \u00abEvaluaciones anteriores\u00bb se quedan)", None))
#endif // QT_CONFIG(tooltip)
        self.openButton.setText(QCoreApplication.translate("LibraryPage", u"Abrir en el reproductor", None))
        pass
    # retranslateUi

