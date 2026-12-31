# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'job_panel.ui'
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
    QProgressBar, QPushButton, QSizePolicy, QSpacerItem,
    QToolButton, QVBoxLayout, QWidget)
from . import resources_rc

class Ui_JobPanel(object):
    def setupUi(self, JobPanel):
        if not JobPanel.objectName():
            JobPanel.setObjectName(u"JobPanel")
        JobPanel.resize(340, 128)
        JobPanel.setMinimumSize(QSize(340, 0))
        JobPanel.setMaximumSize(QSize(340, 16777215))
        JobPanel.setCursor(QCursor(Qt.CursorShape.SizeAllCursor))
        self.jobLayout = QVBoxLayout(JobPanel)
        self.jobLayout.setSpacing(6)
        self.jobLayout.setObjectName(u"jobLayout")
        self.jobLayout.setContentsMargins(14, 10, 10, 10)
        self.headerRow = QHBoxLayout()
        self.headerRow.setObjectName(u"headerRow")
        self.jobIcon = QLabel(JobPanel)
        self.jobIcon.setObjectName(u"jobIcon")
        self.jobIcon.setProperty(u"themeIcon", u"loader-circle")

        self.headerRow.addWidget(self.jobIcon)

        self.jobTitle = QLabel(JobPanel)
        self.jobTitle.setObjectName(u"jobTitle")
        self.jobTitle.setWordWrap(True)

        self.headerRow.addWidget(self.jobTitle)

        self.headerSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.headerRow.addItem(self.headerSpacer)

        self.hideButton = QToolButton(JobPanel)
        self.hideButton.setObjectName(u"hideButton")
        icon = QIcon()
        iconThemeName = u"minus"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/minus.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.hideButton.setIcon(icon)

        self.headerRow.addWidget(self.hideButton)


        self.jobLayout.addLayout(self.headerRow)

        self.stepLabel = QLabel(JobPanel)
        self.stepLabel.setObjectName(u"stepLabel")
        self.stepLabel.setWordWrap(True)
        self.stepLabel.setProperty(u"role", u"muted")

        self.jobLayout.addWidget(self.stepLabel)

        self.progressBar = QProgressBar(JobPanel)
        self.progressBar.setObjectName(u"progressBar")
        self.progressBar.setMaximum(1000)
        self.progressBar.setTextVisible(False)

        self.jobLayout.addWidget(self.progressBar)

        self.footerRow = QHBoxLayout()
        self.footerRow.setObjectName(u"footerRow")
        self.elapsedLabel = QLabel(JobPanel)
        self.elapsedLabel.setObjectName(u"elapsedLabel")
        self.elapsedLabel.setWordWrap(True)
        self.elapsedLabel.setProperty(u"role", u"muted")

        self.footerRow.addWidget(self.elapsedLabel)

        self.footerSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.footerRow.addItem(self.footerSpacer)

        self.cancelButton = QPushButton(JobPanel)
        self.cancelButton.setObjectName(u"cancelButton")

        self.footerRow.addWidget(self.cancelButton)


        self.jobLayout.addLayout(self.footerRow)

        self.queueLabel = QLabel(JobPanel)
        self.queueLabel.setObjectName(u"queueLabel")
        self.queueLabel.setWordWrap(True)
        self.queueLabel.setTextFormat(Qt.TextFormat.RichText)
        self.queueLabel.setProperty(u"role", u"muted")

        self.jobLayout.addWidget(self.queueLabel)


        self.retranslateUi(JobPanel)

        QMetaObject.connectSlotsByName(JobPanel)
    # setupUi

    def retranslateUi(self, JobPanel):
#if QT_CONFIG(tooltip)
        JobPanel.setToolTip(QCoreApplication.translate("JobPanel", u"Arr\u00e1strame para moverme", None))
#endif // QT_CONFIG(tooltip)
        self.jobTitle.setText(QCoreApplication.translate("JobPanel", u"Procesando\u2026", None))
#if QT_CONFIG(tooltip)
        self.hideButton.setToolTip(QCoreApplication.translate("JobPanel", u"Ocultar (el trabajo sigue en marcha)", None))
#endif // QT_CONFIG(tooltip)
        self.stepLabel.setText("")
        self.elapsedLabel.setText("")
        self.cancelButton.setText(QCoreApplication.translate("JobPanel", u"Cancelar", None))
        self.queueLabel.setText("")
#if QT_CONFIG(tooltip)
        self.queueLabel.setToolTip(QCoreApplication.translate("JobPanel", u"Lo que has pedido mientras hab\u00eda algo en marcha: empieza solo, por orden, cuando acaba lo anterior", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

