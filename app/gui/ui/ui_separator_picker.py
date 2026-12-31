# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'separator_picker.ui'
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
from PySide6.QtWidgets import (QApplication, QComboBox, QGridLayout, QHBoxLayout,
    QLabel, QListView, QListWidget, QListWidgetItem,
    QSizePolicy, QVBoxLayout, QWidget)
from . import resources_rc

class Ui_SeparatorPicker(object):
    def setupUi(self, SeparatorPicker):
        if not SeparatorPicker.objectName():
            SeparatorPicker.setObjectName(u"SeparatorPicker")
        SeparatorPicker.resize(640, 300)
        self.pickerLayout = QGridLayout(SeparatorPicker)
        self.pickerLayout.setObjectName(u"pickerLayout")
        self.pickerLayout.setVerticalSpacing(6)
        self.pickerLayout.setContentsMargins(0, 0, 0, 0)
        self.separatorCombo = QComboBox(SeparatorPicker)
        self.separatorCombo.setObjectName(u"separatorCombo")
        self.separatorCombo.setIconSize(QSize(16, 16))

        self.pickerLayout.addWidget(self.separatorCombo, 0, 0, 1, 1)

        self.modelCombo = QComboBox(SeparatorPicker)
        self.modelCombo.setObjectName(u"modelCombo")
        self.modelCombo.setIconSize(QSize(16, 16))

        self.pickerLayout.addWidget(self.modelCombo, 0, 1, 1, 1)

        self.statusRow = QHBoxLayout()
        self.statusRow.setSpacing(6)
        self.statusRow.setObjectName(u"statusRow")
        self.statusIcon = QLabel(SeparatorPicker)
        self.statusIcon.setObjectName(u"statusIcon")
        self.statusIcon.setProperty(u"themeIcon", u"circle-check")
        self.statusIcon.setProperty(u"themeIconSize", 16)

        self.statusRow.addWidget(self.statusIcon)

        self.statusLabel = QLabel(SeparatorPicker)
        self.statusLabel.setObjectName(u"statusLabel")
        self.statusLabel.setWordWrap(True)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.statusLabel.sizePolicy().hasHeightForWidth())
        self.statusLabel.setSizePolicy(sizePolicy)

        self.statusRow.addWidget(self.statusLabel)


        self.pickerLayout.addLayout(self.statusRow, 1, 0, 1, 2)

        self.descriptionLabel = QLabel(SeparatorPicker)
        self.descriptionLabel.setObjectName(u"descriptionLabel")
        self.descriptionLabel.setWordWrap(True)
        self.descriptionLabel.setProperty(u"role", u"muted")

        self.pickerLayout.addWidget(self.descriptionLabel, 2, 0, 1, 2)

        self.instrumentsBox = QWidget(SeparatorPicker)
        self.instrumentsBox.setObjectName(u"instrumentsBox")
        self.instrumentsLayout = QVBoxLayout(self.instrumentsBox)
        self.instrumentsLayout.setObjectName(u"instrumentsLayout")
        self.instrumentsLayout.setContentsMargins(0, 4, 0, 0)
        self.instrumentsLabel = QLabel(self.instrumentsBox)
        self.instrumentsLabel.setObjectName(u"instrumentsLabel")
        self.instrumentsLabel.setWordWrap(True)

        self.instrumentsLayout.addWidget(self.instrumentsLabel)

        self.instrumentsList = QListWidget(self.instrumentsBox)
        self.instrumentsList.setObjectName(u"instrumentsList")
        self.instrumentsList.setMinimumSize(QSize(0, 96))
        self.instrumentsList.setMaximumSize(QSize(16777215, 150))
        self.instrumentsList.setFlow(QListView.Flow.LeftToRight)
        self.instrumentsList.setProperty(u"isWrapping", True)
        self.instrumentsList.setResizeMode(QListView.ResizeMode.Adjust)
        self.instrumentsList.setSpacing(2)

        self.instrumentsLayout.addWidget(self.instrumentsList)


        self.pickerLayout.addWidget(self.instrumentsBox, 3, 0, 1, 2)

        self.pickerLayout.setColumnStretch(0, 3)
        self.pickerLayout.setColumnStretch(1, 2)

        self.retranslateUi(SeparatorPicker)

        QMetaObject.connectSlotsByName(SeparatorPicker)
    # setupUi

    def retranslateUi(self, SeparatorPicker):
#if QT_CONFIG(tooltip)
        self.separatorCombo.setToolTip(QCoreApplication.translate("SeparatorPicker", u"Algoritmo de separaci\u00f3n. El icono indica si est\u00e1 listo, falta descargarlo o falta instalarlo.", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.modelCombo.setToolTip(QCoreApplication.translate("SeparatorPicker", u"Modelo del separador. El icono indica si ya est\u00e1 descargado.", None))
#endif // QT_CONFIG(tooltip)
        self.statusLabel.setText(QCoreApplication.translate("SeparatorPicker", u"Listo para usar", None))
        self.descriptionLabel.setText("")
        self.instrumentsLabel.setText(QCoreApplication.translate("SeparatorPicker", u"Instrumentos que se separan (el resto va a \u00abOtros instrumentos\u00bb)", None))
        pass
    # retranslateUi

