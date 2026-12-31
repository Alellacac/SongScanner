# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'slide_viewer.ui'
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
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QScrollArea, QSizePolicy, QSpacerItem,
    QStackedWidget, QTextBrowser, QToolButton, QVBoxLayout,
    QWidget)
from . import resources_rc

class Ui_SlideViewer(object):
    def setupUi(self, SlideViewer):
        if not SlideViewer.objectName():
            SlideViewer.setObjectName(u"SlideViewer")
        SlideViewer.resize(900, 560)
        self.slideLayout = QHBoxLayout(SlideViewer)
        self.slideLayout.setSpacing(12)
        self.slideLayout.setObjectName(u"slideLayout")
        self.slideLayout.setContentsMargins(0, 4, 0, 0)
        self.indexLayout = QVBoxLayout()
        self.indexLayout.setObjectName(u"indexLayout")
        self.indexTitleLabel = QLabel(SlideViewer)
        self.indexTitleLabel.setObjectName(u"indexTitleLabel")
        self.indexTitleLabel.setProperty(u"role", u"accent")

        self.indexLayout.addWidget(self.indexTitleLabel)

        self.indexList = QListWidget(SlideViewer)
        self.indexList.setObjectName(u"indexList")
        self.indexList.setMinimumSize(QSize(200, 0))
        self.indexList.setMaximumSize(QSize(260, 16777215))

        self.indexLayout.addWidget(self.indexList)


        self.slideLayout.addLayout(self.indexLayout)

        self.slideColumn = QVBoxLayout()
        self.slideColumn.setObjectName(u"slideColumn")
        self.slideStack = QStackedWidget(SlideViewer)
        self.slideStack.setObjectName(u"slideStack")
        self.slideBrowser = QTextBrowser()
        self.slideBrowser.setObjectName(u"slideBrowser")
        self.slideBrowser.setOpenExternalLinks(True)
        self.slideStack.addWidget(self.slideBrowser)
        self.pdfScroll = QScrollArea()
        self.pdfScroll.setObjectName(u"pdfScroll")
        self.pdfScroll.setWidgetResizable(True)
        self.pdfScroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pdfLabel = QLabel()
        self.pdfLabel.setObjectName(u"pdfLabel")
        self.pdfLabel.setGeometry(QRect(0, 0, 600, 400))
        self.pdfLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pdfScroll.setWidget(self.pdfLabel)
        self.slideStack.addWidget(self.pdfScroll)

        self.slideColumn.addWidget(self.slideStack)

        self.navRow = QHBoxLayout()
        self.navRow.setObjectName(u"navRow")
        self.prevButton = QToolButton(SlideViewer)
        self.prevButton.setObjectName(u"prevButton")
        icon = QIcon()
        iconThemeName = u"chevron-left"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/chevron-left.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.prevButton.setIcon(icon)
        self.prevButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.navRow.addWidget(self.prevButton)

        self.navSpacerLeft = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.navRow.addItem(self.navSpacerLeft)

        self.counterLabel = QLabel(SlideViewer)
        self.counterLabel.setObjectName(u"counterLabel")
        self.counterLabel.setText(u"1 / 1")
        self.counterLabel.setProperty(u"role", u"muted")

        self.navRow.addWidget(self.counterLabel)

        self.navSpacerRight = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.navRow.addItem(self.navSpacerRight)

        self.presentButton = QToolButton(SlideViewer)
        self.presentButton.setObjectName(u"presentButton")
        icon1 = QIcon()
        iconThemeName = u"presentation"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/presentation.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.presentButton.setIcon(icon1)
        self.presentButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.navRow.addWidget(self.presentButton)

        self.nextButton = QToolButton(SlideViewer)
        self.nextButton.setObjectName(u"nextButton")
        icon2 = QIcon()
        iconThemeName = u"chevron-right"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/chevron-right.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.nextButton.setIcon(icon2)
        self.nextButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.nextButton.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.navRow.addWidget(self.nextButton)


        self.slideColumn.addLayout(self.navRow)


        self.slideLayout.addLayout(self.slideColumn)


        self.retranslateUi(SlideViewer)

        QMetaObject.connectSlotsByName(SlideViewer)
    # setupUi

    def retranslateUi(self, SlideViewer):
        SlideViewer.setWindowTitle(QCoreApplication.translate("SlideViewer", u"Manual de SongScanner", None))
        self.indexTitleLabel.setText(QCoreApplication.translate("SlideViewer", u"\u00cdndice", None))
#if QT_CONFIG(tooltip)
        self.indexList.setToolTip(QCoreApplication.translate("SlideViewer", u"Clic para ir a esa diapositiva", None))
#endif // QT_CONFIG(tooltip)
        self.prevButton.setText(QCoreApplication.translate("SlideViewer", u"Anterior", None))
#if QT_CONFIG(tooltip)
        self.prevButton.setToolTip(QCoreApplication.translate("SlideViewer", u"Diapositiva anterior (\u2190)", None))
#endif // QT_CONFIG(tooltip)
        self.presentButton.setText(QCoreApplication.translate("SlideViewer", u"Pantalla completa", None))
#if QT_CONFIG(tooltip)
        self.presentButton.setToolTip(QCoreApplication.translate("SlideViewer", u"Abre el manual en una ventana a pantalla completa (Esc para salir)", None))
#endif // QT_CONFIG(tooltip)
        self.nextButton.setText(QCoreApplication.translate("SlideViewer", u"Siguiente", None))
#if QT_CONFIG(tooltip)
        self.nextButton.setToolTip(QCoreApplication.translate("SlideViewer", u"Diapositiva siguiente (\u2192)", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

