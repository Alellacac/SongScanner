# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'history_dialog.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QDialog, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QSpacerItem, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)
from . import resources_rc

class Ui_HistoryDialog(object):
    def setupUi(self, HistoryDialog):
        if not HistoryDialog.objectName():
            HistoryDialog.setObjectName(u"HistoryDialog")
        HistoryDialog.resize(880, 520)
        self.historyLayout = QVBoxLayout(HistoryDialog)
        self.historyLayout.setObjectName(u"historyLayout")
        self.historyHelp = QLabel(HistoryDialog)
        self.historyHelp.setObjectName(u"historyHelp")
        self.historyHelp.setWordWrap(True)
        self.historyHelp.setProperty(u"role", u"muted")

        self.historyLayout.addWidget(self.historyHelp)

        self.historySearchEdit = QLineEdit(HistoryDialog)
        self.historySearchEdit.setObjectName(u"historySearchEdit")
        self.historySearchEdit.setClearButtonEnabled(True)

        self.historyLayout.addWidget(self.historySearchEdit)

        self.historyTable = QTableWidget(HistoryDialog)
        self.historyTable.setObjectName(u"historyTable")
        self.historyTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.historyTable.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.historyTable.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.historyTable.setAlternatingRowColors(True)
        self.historyTable.setSortingEnabled(True)
        self.historyTable.setWordWrap(False)

        self.historyLayout.addWidget(self.historyTable)

        self.historyButtons = QHBoxLayout()
        self.historyButtons.setObjectName(u"historyButtons")
        self.historyCountLabel = QLabel(HistoryDialog)
        self.historyCountLabel.setObjectName(u"historyCountLabel")
        self.historyCountLabel.setProperty(u"role", u"muted")

        self.historyButtons.addWidget(self.historyCountLabel)

        self.historySpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.historyButtons.addItem(self.historySpacer)

        self.refreshHistoryButton = QPushButton(HistoryDialog)
        self.refreshHistoryButton.setObjectName(u"refreshHistoryButton")
        icon = QIcon()
        iconThemeName = u"refresh-cw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/refresh-cw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.refreshHistoryButton.setIcon(icon)

        self.historyButtons.addWidget(self.refreshHistoryButton)

        self.historyFolderButton = QPushButton(HistoryDialog)
        self.historyFolderButton.setObjectName(u"historyFolderButton")
        icon1 = QIcon()
        iconThemeName = u"folder-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/folder-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.historyFolderButton.setIcon(icon1)

        self.historyButtons.addWidget(self.historyFolderButton)

        self.closeHistoryButton = QPushButton(HistoryDialog)
        self.closeHistoryButton.setObjectName(u"closeHistoryButton")

        self.historyButtons.addWidget(self.closeHistoryButton)

        self.loadHistoryButton = QPushButton(HistoryDialog)
        self.loadHistoryButton.setObjectName(u"loadHistoryButton")
        icon2 = QIcon()
        iconThemeName = u"upload"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/upload.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.loadHistoryButton.setIcon(icon2)
        self.loadHistoryButton.setProperty(u"accent", True)

        self.historyButtons.addWidget(self.loadHistoryButton)


        self.historyLayout.addLayout(self.historyButtons)


        self.retranslateUi(HistoryDialog)

        self.loadHistoryButton.setDefault(True)


        QMetaObject.connectSlotsByName(HistoryDialog)
    # setupUi

    def retranslateUi(self, HistoryDialog):
        HistoryDialog.setWindowTitle(QCoreApplication.translate("HistoryDialog", u"Evaluaciones anteriores", None))
        self.historyHelp.setText(QCoreApplication.translate("HistoryDialog", u"Evaluaciones guardadas en este equipo. Elige una para ver sus resultados, o varias (Ctrl + clic) para compararlas. No se vuelve a calcular nada.", None))
        self.historySearchEdit.setPlaceholderText(QCoreApplication.translate("HistoryDialog", u"Buscar por dataset o modelo\u2026", None))
        self.historyCountLabel.setText("")
        self.refreshHistoryButton.setText(QCoreApplication.translate("HistoryDialog", u"Actualizar", None))
        self.historyFolderButton.setText(QCoreApplication.translate("HistoryDialog", u"Abrir carpeta", None))
        self.closeHistoryButton.setText(QCoreApplication.translate("HistoryDialog", u"Cerrar", None))
        self.loadHistoryButton.setText(QCoreApplication.translate("HistoryDialog", u"Cargar", None))
    # retranslateUi

