# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'chain_editor.ui'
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
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QSpacerItem, QToolButton,
    QVBoxLayout, QWidget)
from . import resources_rc

class Ui_ChainEditor(object):
    def setupUi(self, ChainEditor):
        if not ChainEditor.objectName():
            ChainEditor.setObjectName(u"ChainEditor")
        ChainEditor.resize(640, 320)
        self.chainLayout = QVBoxLayout(ChainEditor)
        self.chainLayout.setSpacing(8)
        self.chainLayout.setObjectName(u"chainLayout")
        self.chainLayout.setContentsMargins(0, 0, 0, 0)
        self.chainHeader = QHBoxLayout()
        self.chainHeader.setObjectName(u"chainHeader")
        self.chainTitleLabel = QLabel(ChainEditor)
        self.chainTitleLabel.setObjectName(u"chainTitleLabel")
        self.chainTitleLabel.setStyleSheet(u"font-weight: 600; font-size: 11pt;")

        self.chainHeader.addWidget(self.chainTitleLabel)

        self.chainSummaryLabel = QLabel(ChainEditor)
        self.chainSummaryLabel.setObjectName(u"chainSummaryLabel")
        self.chainSummaryLabel.setProperty(u"role", u"accent")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.chainSummaryLabel.sizePolicy().hasHeightForWidth())
        self.chainSummaryLabel.setSizePolicy(sizePolicy)
        self.chainSummaryLabel.setWordWrap(True)

        self.chainHeader.addWidget(self.chainSummaryLabel)

        self.removeChainButton = QToolButton(ChainEditor)
        self.removeChainButton.setObjectName(u"removeChainButton")
        icon = QIcon()
        iconThemeName = u"trash-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/trash-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.removeChainButton.setIcon(icon)

        self.chainHeader.addWidget(self.removeChainButton)


        self.chainLayout.addLayout(self.chainHeader)

        self.stepsLayout = QVBoxLayout()
        self.stepsLayout.setSpacing(8)
        self.stepsLayout.setObjectName(u"stepsLayout")

        self.chainLayout.addLayout(self.stepsLayout)

        self.addStepRow = QHBoxLayout()
        self.addStepRow.setObjectName(u"addStepRow")
        self.addStepButton = QPushButton(ChainEditor)
        self.addStepButton.setObjectName(u"addStepButton")
        icon1 = QIcon()
        iconThemeName = u"link"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/link.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.addStepButton.setIcon(icon1)

        self.addStepRow.addWidget(self.addStepButton)

        self.addStepSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.addStepRow.addItem(self.addStepSpacer)


        self.chainLayout.addLayout(self.addStepRow)


        self.retranslateUi(ChainEditor)

        QMetaObject.connectSlotsByName(ChainEditor)
    # setupUi

    def retranslateUi(self, ChainEditor):
        ChainEditor.setWindowTitle(QCoreApplication.translate("ChainEditor", u"Separadores encadenados", None))
        self.chainTitleLabel.setText(QCoreApplication.translate("ChainEditor", u"Modelo 1", None))
        self.chainSummaryLabel.setText("")
#if QT_CONFIG(tooltip)
        self.removeChainButton.setToolTip(QCoreApplication.translate("ChainEditor", u"Quitar este modelo de la comparaci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.addStepButton.setText(QCoreApplication.translate("ChainEditor", u"Encadenar otro separador", None))
#if QT_CONFIG(tooltip)
        self.addStepButton.setToolTip(QCoreApplication.translate("ChainEditor", u"El siguiente separador trabaja sobre \u00abOtros instrumentos\u00bb del paso anterior y a\u00f1ade (o refuerza) las pistas que marques.", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

