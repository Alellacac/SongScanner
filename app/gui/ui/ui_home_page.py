# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'home_page.ui'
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
from PySide6.QtWidgets import (QApplication, QLabel, QSizePolicy, QTabWidget,
    QVBoxLayout, QWidget)

from app.gui.widgets.doc_viewer import DocViewer
from app.gui.widgets.slide_viewer import SlideViewer
from app.gui.widgets.video_player import VideoPlayer
from . import resources_rc

class Ui_HomePage(object):
    def setupUi(self, HomePage):
        if not HomePage.objectName():
            HomePage.setObjectName(u"HomePage")
        HomePage.resize(900, 640)
        self.homeLayout = QVBoxLayout(HomePage)
        self.homeLayout.setSpacing(10)
        self.homeLayout.setObjectName(u"homeLayout")
        self.homeLayout.setContentsMargins(28, 24, 28, 24)
        self.pageTitle = QLabel(HomePage)
        self.pageTitle.setObjectName(u"pageTitle")

        self.homeLayout.addWidget(self.pageTitle)

        self.pageSubtitle = QLabel(HomePage)
        self.pageSubtitle.setObjectName(u"pageSubtitle")
        self.pageSubtitle.setWordWrap(True)

        self.homeLayout.addWidget(self.pageSubtitle)

        self.homeTabs = QTabWidget(HomePage)
        self.homeTabs.setObjectName(u"homeTabs")
        self.homeTabs.setProperty(u"pills", True)
        self.manualTab = QWidget()
        self.manualTab.setObjectName(u"manualTab")
        self.manualLayout = QVBoxLayout(self.manualTab)
        self.manualLayout.setObjectName(u"manualLayout")
        self.manualViewer = SlideViewer(self.manualTab)
        self.manualViewer.setObjectName(u"manualViewer")

        self.manualLayout.addWidget(self.manualViewer)

        icon = QIcon()
        iconThemeName = u"presentation"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/presentation.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.homeTabs.addTab(self.manualTab, icon, "")
        self.videoTab = QWidget()
        self.videoTab.setObjectName(u"videoTab")
        self.videoLayout = QVBoxLayout(self.videoTab)
        self.videoLayout.setObjectName(u"videoLayout")
        self.videoPlayer = VideoPlayer(self.videoTab)
        self.videoPlayer.setObjectName(u"videoPlayer")

        self.videoLayout.addWidget(self.videoPlayer)

        icon1 = QIcon()
        iconThemeName = u"play"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/play.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.homeTabs.addTab(self.videoTab, icon1, "")
        self.faqTab = QWidget()
        self.faqTab.setObjectName(u"faqTab")
        self.faqLayout = QVBoxLayout(self.faqTab)
        self.faqLayout.setObjectName(u"faqLayout")
        self.faqViewer = DocViewer(self.faqTab)
        self.faqViewer.setObjectName(u"faqViewer")

        self.faqLayout.addWidget(self.faqViewer)

        icon2 = QIcon()
        iconThemeName = u"circle-help"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/circle-help.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.homeTabs.addTab(self.faqTab, icon2, "")

        self.homeLayout.addWidget(self.homeTabs)


        self.retranslateUi(HomePage)

        self.homeTabs.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(HomePage)
    # setupUi

    def retranslateUi(self, HomePage):
        self.pageTitle.setText(QCoreApplication.translate("HomePage", u"Bienvenido a SongScanner", None))
        self.pageSubtitle.setText(QCoreApplication.translate("HomePage", u"Separa canciones en pistas, transcr\u00edbelas a MIDI, visual\u00edzalas y esc\u00fachalas sintetizadas. Todo en tu ordenador.", None))
        self.homeTabs.setTabText(self.homeTabs.indexOf(self.manualTab), QCoreApplication.translate("HomePage", u"Manual", None))
        self.homeTabs.setTabText(self.homeTabs.indexOf(self.videoTab), QCoreApplication.translate("HomePage", u"V\u00eddeo", None))
        self.homeTabs.setTabText(self.homeTabs.indexOf(self.faqTab), QCoreApplication.translate("HomePage", u"Preguntas frecuentes", None))
        pass
    # retranslateUi

