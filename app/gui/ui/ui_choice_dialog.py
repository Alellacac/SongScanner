# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'choice_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSizePolicy,
    QSpacerItem, QVBoxLayout, QWidget)
from . import resources_rc

class Ui_ChoiceDialog(object):
    def setupUi(self, ChoiceDialog):
        if not ChoiceDialog.objectName():
            ChoiceDialog.setObjectName(u"ChoiceDialog")
        ChoiceDialog.resize(460, 170)
        ChoiceDialog.setWindowTitle(u"SongScanner")
        ChoiceDialog.setModal(True)
        ChoiceDialog.setMinimumSize(QSize(440, 0))
        self.choiceLayout = QVBoxLayout(ChoiceDialog)
        self.choiceLayout.setSpacing(14)
        self.choiceLayout.setObjectName(u"choiceLayout")
        self.messageRow = QHBoxLayout()
        self.messageRow.setSpacing(16)
        self.messageRow.setObjectName(u"messageRow")
        self.iconLabel = QLabel(ChoiceDialog)
        self.iconLabel.setObjectName(u"iconLabel")
        self.iconLabel.setAlignment(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop)

        self.messageRow.addWidget(self.iconLabel)

        self.textColumn = QVBoxLayout()
        self.textColumn.setObjectName(u"textColumn")
        self.textLabel = QLabel(ChoiceDialog)
        self.textLabel.setObjectName(u"textLabel")
        self.textLabel.setWordWrap(True)
        self.textLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.textColumn.addWidget(self.textLabel)

        self.detailsLabel = QLabel(ChoiceDialog)
        self.detailsLabel.setObjectName(u"detailsLabel")
        self.detailsLabel.setWordWrap(True)
        self.detailsLabel.setProperty(u"role", u"muted")

        self.textColumn.addWidget(self.detailsLabel)

        self.textEdit = QLineEdit(ChoiceDialog)
        self.textEdit.setObjectName(u"textEdit")

        self.textColumn.addWidget(self.textEdit)

        self.itemCombo = QComboBox(ChoiceDialog)
        self.itemCombo.setObjectName(u"itemCombo")

        self.textColumn.addWidget(self.itemCombo)


        self.messageRow.addLayout(self.textColumn)


        self.choiceLayout.addLayout(self.messageRow)

        self.buttonRow = QHBoxLayout()
        self.buttonRow.setObjectName(u"buttonRow")
        self.cancelButton = QPushButton(ChoiceDialog)
        self.cancelButton.setObjectName(u"cancelButton")
        icon = QIcon()
        iconThemeName = u"x"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/x.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.cancelButton.setIcon(icon)
        self.cancelButton.setAutoDefault(False)

        self.buttonRow.addWidget(self.cancelButton)

        self.buttonSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.buttonRow.addItem(self.buttonSpacer)

        self.secondaryButton = QPushButton(ChoiceDialog)
        self.secondaryButton.setObjectName(u"secondaryButton")

        self.buttonRow.addWidget(self.secondaryButton)

        self.primaryButton = QPushButton(ChoiceDialog)
        self.primaryButton.setObjectName(u"primaryButton")
        self.primaryButton.setProperty(u"accent", True)

        self.buttonRow.addWidget(self.primaryButton)


        self.choiceLayout.addLayout(self.buttonRow)


        self.retranslateUi(ChoiceDialog)

        self.primaryButton.setDefault(True)


        QMetaObject.connectSlotsByName(ChoiceDialog)
    # setupUi

    def retranslateUi(self, ChoiceDialog):
        self.cancelButton.setText(QCoreApplication.translate("ChoiceDialog", u"Cancelar", None))
        pass
    # retranslateUi

