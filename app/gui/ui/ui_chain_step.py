# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'chain_step.ui'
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
    QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from app.gui.widgets.separator_picker import SeparatorPicker
from . import resources_rc

class Ui_ChainStep(object):
    def setupUi(self, ChainStep):
        if not ChainStep.objectName():
            ChainStep.setObjectName(u"ChainStep")
        ChainStep.resize(620, 260)
        self.stepLayout = QVBoxLayout(ChainStep)
        self.stepLayout.setSpacing(6)
        self.stepLayout.setObjectName(u"stepLayout")
        self.stepLayout.setContentsMargins(10, 8, 10, 10)
        self.stepHeader = QHBoxLayout()
        self.stepHeader.setObjectName(u"stepHeader")
        self.stepIcon = QLabel(ChainStep)
        self.stepIcon.setObjectName(u"stepIcon")
        self.stepIcon.setProperty(u"themeIcon", u"layers")

        self.stepHeader.addWidget(self.stepIcon)

        self.stepTitleLabel = QLabel(ChainStep)
        self.stepTitleLabel.setObjectName(u"stepTitleLabel")
        self.stepTitleLabel.setStyleSheet(u"font-weight: 600;")

        self.stepHeader.addWidget(self.stepTitleLabel)

        self.stepHintLabel = QLabel(ChainStep)
        self.stepHintLabel.setObjectName(u"stepHintLabel")
        self.stepHintLabel.setProperty(u"role", u"muted")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.stepHintLabel.sizePolicy().hasHeightForWidth())
        self.stepHintLabel.setSizePolicy(sizePolicy)

        self.stepHeader.addWidget(self.stepHintLabel)

        self.moveUpButton = QToolButton(ChainStep)
        self.moveUpButton.setObjectName(u"moveUpButton")
        icon = QIcon()
        iconThemeName = u"arrow-up"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/arrow-up.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.moveUpButton.setIcon(icon)

        self.stepHeader.addWidget(self.moveUpButton)

        self.moveDownButton = QToolButton(ChainStep)
        self.moveDownButton.setObjectName(u"moveDownButton")
        icon1 = QIcon()
        iconThemeName = u"arrow-down"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/arrow-down.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.moveDownButton.setIcon(icon1)

        self.stepHeader.addWidget(self.moveDownButton)

        self.removeStepButton = QToolButton(ChainStep)
        self.removeStepButton.setObjectName(u"removeStepButton")
        icon2 = QIcon()
        iconThemeName = u"trash-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/trash-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.removeStepButton.setIcon(icon2)

        self.stepHeader.addWidget(self.removeStepButton)


        self.stepLayout.addLayout(self.stepHeader)

        self.picker = SeparatorPicker(ChainStep)
        self.picker.setObjectName(u"picker")

        self.stepLayout.addWidget(self.picker)


        self.retranslateUi(ChainStep)

        QMetaObject.connectSlotsByName(ChainStep)
    # setupUi

    def retranslateUi(self, ChainStep):
        ChainStep.setWindowTitle(QCoreApplication.translate("ChainStep", u"Paso de la cadena", None))
        self.stepTitleLabel.setText(QCoreApplication.translate("ChainStep", u"Paso 1", None))
        self.stepHintLabel.setText(QCoreApplication.translate("ChainStep", u"separa la canci\u00f3n", None))
#if QT_CONFIG(tooltip)
        self.moveUpButton.setToolTip(QCoreApplication.translate("ChainStep", u"Subir este paso", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.moveDownButton.setToolTip(QCoreApplication.translate("ChainStep", u"Bajar este paso", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.removeStepButton.setToolTip(QCoreApplication.translate("ChainStep", u"Quitar este paso de la cadena", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

