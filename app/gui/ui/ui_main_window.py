# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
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
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout,
    QMainWindow, QSizePolicy, QSpacerItem, QStatusBar,
    QToolButton, QVBoxLayout, QWidget)

from app.gui.pages.evaluate_page import EvaluatePage
from app.gui.pages.home_page import HomePage
from app.gui.pages.library_page import LibraryPage
from app.gui.pages.options_page import OptionsPage
from app.gui.pages.player_page import PlayerPage
from app.gui.pages.process_page import ProcessPage
from app.gui.widgets.particles import ParticleStack
from . import resources_rc

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1280, 800)
        MainWindow.setMinimumSize(QSize(980, 620))
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.rootLayout = QHBoxLayout(self.centralwidget)
        self.rootLayout.setSpacing(0)
        self.rootLayout.setObjectName(u"rootLayout")
        self.rootLayout.setContentsMargins(0, 0, 0, 0)
        self.sideBar = QFrame(self.centralwidget)
        self.sideBar.setObjectName(u"sideBar")
        self.sideBar.setMinimumSize(QSize(88, 0))
        self.sideBar.setMaximumSize(QSize(88, 16777215))
        self.sideBarLayout = QVBoxLayout(self.sideBar)
        self.sideBarLayout.setSpacing(4)
        self.sideBarLayout.setObjectName(u"sideBarLayout")
        self.sideBarLayout.setContentsMargins(0, 12, 0, 12)
        self.navHomeButton = QToolButton(self.sideBar)
        self.navGroup = QButtonGroup(MainWindow)
        self.navGroup.setObjectName(u"navGroup")
        self.navGroup.addButton(self.navHomeButton)
        self.navHomeButton.setObjectName(u"navHomeButton")
        icon = QIcon()
        iconThemeName = u"house"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/house.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.navHomeButton.setIcon(icon)
        self.navHomeButton.setIconSize(QSize(24, 24))
        self.navHomeButton.setCheckable(True)
        self.navHomeButton.setChecked(True)
        self.navHomeButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.navHomeButton.sizePolicy().hasHeightForWidth())
        self.navHomeButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.navHomeButton)

        self.navLibraryButton = QToolButton(self.sideBar)
        self.navGroup.addButton(self.navLibraryButton)
        self.navLibraryButton.setObjectName(u"navLibraryButton")
        icon1 = QIcon()
        iconThemeName = u"library"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/library.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.navLibraryButton.setIcon(icon1)
        self.navLibraryButton.setIconSize(QSize(24, 24))
        self.navLibraryButton.setCheckable(True)
        self.navLibraryButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy.setHeightForWidth(self.navLibraryButton.sizePolicy().hasHeightForWidth())
        self.navLibraryButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.navLibraryButton)

        self.navProcessButton = QToolButton(self.sideBar)
        self.navGroup.addButton(self.navProcessButton)
        self.navProcessButton.setObjectName(u"navProcessButton")
        icon2 = QIcon()
        iconThemeName = u"file-plus-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/file-plus-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.navProcessButton.setIcon(icon2)
        self.navProcessButton.setIconSize(QSize(24, 24))
        self.navProcessButton.setCheckable(True)
        self.navProcessButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy.setHeightForWidth(self.navProcessButton.sizePolicy().hasHeightForWidth())
        self.navProcessButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.navProcessButton)

        self.navEvaluateButton = QToolButton(self.sideBar)
        self.navGroup.addButton(self.navEvaluateButton)
        self.navEvaluateButton.setObjectName(u"navEvaluateButton")
        icon3 = QIcon()
        iconThemeName = u"flask-conical"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/flask-conical.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.navEvaluateButton.setIcon(icon3)
        self.navEvaluateButton.setIconSize(QSize(24, 24))
        self.navEvaluateButton.setCheckable(True)
        self.navEvaluateButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy.setHeightForWidth(self.navEvaluateButton.sizePolicy().hasHeightForWidth())
        self.navEvaluateButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.navEvaluateButton)

        self.sideBarSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.sideBarLayout.addItem(self.sideBarSpacer)

        self.navOptionsButton = QToolButton(self.sideBar)
        self.navGroup.addButton(self.navOptionsButton)
        self.navOptionsButton.setObjectName(u"navOptionsButton")
        icon4 = QIcon()
        iconThemeName = u"settings"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/settings.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.navOptionsButton.setIcon(icon4)
        self.navOptionsButton.setIconSize(QSize(24, 24))
        self.navOptionsButton.setCheckable(True)
        self.navOptionsButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy.setHeightForWidth(self.navOptionsButton.sizePolicy().hasHeightForWidth())
        self.navOptionsButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.navOptionsButton)

        self.exitButton = QToolButton(self.sideBar)
        self.exitButton.setObjectName(u"exitButton")
        icon5 = QIcon()
        iconThemeName = u"x"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/x.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.exitButton.setIcon(icon5)
        self.exitButton.setIconSize(QSize(26, 26))
        self.exitButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        sizePolicy.setHeightForWidth(self.exitButton.sizePolicy().hasHeightForWidth())
        self.exitButton.setSizePolicy(sizePolicy)

        self.sideBarLayout.addWidget(self.exitButton)


        self.rootLayout.addWidget(self.sideBar)

        self.contentStack = ParticleStack(self.centralwidget)
        self.contentStack.setObjectName(u"contentStack")
        self.homePage = HomePage()
        self.homePage.setObjectName(u"homePage")
        self.contentStack.addWidget(self.homePage)
        self.libraryPage = LibraryPage()
        self.libraryPage.setObjectName(u"libraryPage")
        self.contentStack.addWidget(self.libraryPage)
        self.processPage = ProcessPage()
        self.processPage.setObjectName(u"processPage")
        self.contentStack.addWidget(self.processPage)
        self.evaluatePage = EvaluatePage()
        self.evaluatePage.setObjectName(u"evaluatePage")
        self.contentStack.addWidget(self.evaluatePage)
        self.playerPage = PlayerPage()
        self.playerPage.setObjectName(u"playerPage")
        self.contentStack.addWidget(self.playerPage)
        self.optionsPage = OptionsPage()
        self.optionsPage.setObjectName(u"optionsPage")
        self.contentStack.addWidget(self.optionsPage)

        self.rootLayout.addWidget(self.contentStack)

        MainWindow.setCentralWidget(self.centralwidget)
        self.statusbar = QStatusBar(MainWindow)
        self.statusbar.setObjectName(u"statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.retranslateUi(MainWindow)

        self.contentStack.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"SongScanner", None))
#if QT_CONFIG(tooltip)
        self.navHomeButton.setToolTip(QCoreApplication.translate("MainWindow", u"Inicio: manual, v\u00eddeo y preguntas frecuentes", None))
#endif // QT_CONFIG(tooltip)
        self.navHomeButton.setText(QCoreApplication.translate("MainWindow", u"Inicio", None))
#if QT_CONFIG(tooltip)
        self.navLibraryButton.setToolTip(QCoreApplication.translate("MainWindow", u"Biblioteca: canciones ya procesadas", None))
#endif // QT_CONFIG(tooltip)
        self.navLibraryButton.setText(QCoreApplication.translate("MainWindow", u"Biblioteca", None))
#if QT_CONFIG(tooltip)
        self.navProcessButton.setToolTip(QCoreApplication.translate("MainWindow", u"Procesar una canci\u00f3n nueva (separar y transcribir)", None))
#endif // QT_CONFIG(tooltip)
        self.navProcessButton.setText(QCoreApplication.translate("MainWindow", u"Procesar", None))
#if QT_CONFIG(tooltip)
        self.navEvaluateButton.setToolTip(QCoreApplication.translate("MainWindow", u"Evaluar separadores (ground truth y encadenado)", None))
#endif // QT_CONFIG(tooltip)
        self.navEvaluateButton.setText(QCoreApplication.translate("MainWindow", u"Evaluar", None))
#if QT_CONFIG(tooltip)
        self.navOptionsButton.setToolTip(QCoreApplication.translate("MainWindow", u"Opciones: apariencia y configuraci\u00f3n (.env)", None))
#endif // QT_CONFIG(tooltip)
        self.navOptionsButton.setText(QCoreApplication.translate("MainWindow", u"Opciones", None))
#if QT_CONFIG(tooltip)
        self.exitButton.setToolTip(QCoreApplication.translate("MainWindow", u"Salir de SongScanner", None))
#endif // QT_CONFIG(tooltip)
        self.exitButton.setText(QCoreApplication.translate("MainWindow", u"Salir", None))
    # retranslateUi

