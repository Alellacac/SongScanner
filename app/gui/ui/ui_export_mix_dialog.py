# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'export_mix_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QSizePolicy, QSpacerItem, QVBoxLayout,
    QWidget)
from . import resources_rc

class Ui_ExportMixDialog(object):
    def setupUi(self, ExportMixDialog):
        if not ExportMixDialog.objectName():
            ExportMixDialog.setObjectName(u"ExportMixDialog")
        ExportMixDialog.resize(520, 420)
        self.exportLayout = QVBoxLayout(ExportMixDialog)
        self.exportLayout.setObjectName(u"exportLayout")
        self.exportHelp = QLabel(ExportMixDialog)
        self.exportHelp.setObjectName(u"exportHelp")
        self.exportHelp.setWordWrap(True)
        self.exportHelp.setProperty(u"role", u"muted")

        self.exportLayout.addWidget(self.exportHelp)

        self.stemsList = QListWidget(ExportMixDialog)
        self.stemsList.setObjectName(u"stemsList")

        self.exportLayout.addWidget(self.stemsList)

        self.synthNote = QLabel(ExportMixDialog)
        self.synthNote.setObjectName(u"synthNote")
        self.synthNote.setVisible(False)
        self.synthNote.setWordWrap(True)
        self.synthNote.setProperty(u"role", u"accent")

        self.exportLayout.addWidget(self.synthNote)

        self.quickRow = QHBoxLayout()
        self.quickRow.setObjectName(u"quickRow")
        self.allButton = QPushButton(ExportMixDialog)
        self.allButton.setObjectName(u"allButton")

        self.quickRow.addWidget(self.allButton)

        self.noneButton = QPushButton(ExportMixDialog)
        self.noneButton.setObjectName(u"noneButton")

        self.quickRow.addWidget(self.noneButton)

        self.audibleButton = QPushButton(ExportMixDialog)
        self.audibleButton.setObjectName(u"audibleButton")

        self.quickRow.addWidget(self.audibleButton)

        self.quickSpacer = QSpacerItem(20, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.quickRow.addItem(self.quickSpacer)


        self.exportLayout.addLayout(self.quickRow)

        self.volumesCheck = QCheckBox(ExportMixDialog)
        self.volumesCheck.setObjectName(u"volumesCheck")
        self.volumesCheck.setChecked(True)

        self.exportLayout.addWidget(self.volumesCheck)

        self.normalizeCheck = QCheckBox(ExportMixDialog)
        self.normalizeCheck.setObjectName(u"normalizeCheck")
        self.normalizeCheck.setChecked(True)

        self.exportLayout.addWidget(self.normalizeCheck)

        self.fileRow = QHBoxLayout()
        self.fileRow.setObjectName(u"fileRow")
        self.fileEdit = QLineEdit(ExportMixDialog)
        self.fileEdit.setObjectName(u"fileEdit")

        self.fileRow.addWidget(self.fileEdit)

        self.browseButton = QPushButton(ExportMixDialog)
        self.browseButton.setObjectName(u"browseButton")
        icon = QIcon()
        iconThemeName = u"folder-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/folder-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.browseButton.setIcon(icon)

        self.fileRow.addWidget(self.browseButton)


        self.exportLayout.addLayout(self.fileRow)

        self.buttonRow = QHBoxLayout()
        self.buttonRow.setObjectName(u"buttonRow")
        self.cancelButton = QPushButton(ExportMixDialog)
        self.cancelButton.setObjectName(u"cancelButton")
        icon1 = QIcon()
        iconThemeName = u"x"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/x.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.cancelButton.setIcon(icon1)
        self.cancelButton.setAutoDefault(False)

        self.buttonRow.addWidget(self.cancelButton)

        self.buttonSpacer = QSpacerItem(20, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonRow.addItem(self.buttonSpacer)

        self.summaryLabel = QLabel(ExportMixDialog)
        self.summaryLabel.setObjectName(u"summaryLabel")
        self.summaryLabel.setProperty(u"role", u"muted")

        self.buttonRow.addWidget(self.summaryLabel)

        self.exportButton = QPushButton(ExportMixDialog)
        self.exportButton.setObjectName(u"exportButton")
        icon2 = QIcon()
        iconThemeName = u"file-audio"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/file-audio.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.exportButton.setIcon(icon2)
        self.exportButton.setProperty(u"accent", True)

        self.buttonRow.addWidget(self.exportButton)


        self.exportLayout.addLayout(self.buttonRow)


        self.retranslateUi(ExportMixDialog)

        self.exportButton.setDefault(True)


        QMetaObject.connectSlotsByName(ExportMixDialog)
    # setupUi

    def retranslateUi(self, ExportMixDialog):
        ExportMixDialog.setWindowTitle(QCoreApplication.translate("ExportMixDialog", u"Exportar mezcla", None))
        self.exportHelp.setText(QCoreApplication.translate("ExportMixDialog", u"Marca las pistas que quieres en el archivo. Se suman en un \u00fanico WAV (16 bits, est\u00e9reo, 44,1 kHz).", None))
        self.synthNote.setText(QCoreApplication.translate("ExportMixDialog", u"Las pistas de este color se exportar\u00e1n sintetizadas, con el instrumento elegido en el reproductor.", None))
        self.allButton.setText(QCoreApplication.translate("ExportMixDialog", u"Todas", None))
        self.noneButton.setText(QCoreApplication.translate("ExportMixDialog", u"Ninguna", None))
        self.audibleButton.setText(QCoreApplication.translate("ExportMixDialog", u"Las que suenan ahora", None))
        self.volumesCheck.setText(QCoreApplication.translate("ExportMixDialog", u"Aplicar el volumen que tiene cada pista en el reproductor", None))
        self.normalizeCheck.setText(QCoreApplication.translate("ExportMixDialog", u"Bajar el volumen si la suma satura (recomendado)", None))
        self.fileEdit.setPlaceholderText(QCoreApplication.translate("ExportMixDialog", u"Archivo de destino (.wav)", None))
        self.browseButton.setText(QCoreApplication.translate("ExportMixDialog", u"Examinar\u2026", None))
        self.cancelButton.setText(QCoreApplication.translate("ExportMixDialog", u"Cancelar", None))
        self.summaryLabel.setText("")
        self.exportButton.setText(QCoreApplication.translate("ExportMixDialog", u"Exportar", None))
    # retranslateUi

