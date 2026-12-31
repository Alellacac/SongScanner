# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'doc_viewer.ui'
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
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QSizePolicy, QTextBrowser, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget)
from . import resources_rc

class Ui_DocViewer(object):
    def setupUi(self, DocViewer):
        if not DocViewer.objectName():
            DocViewer.setObjectName(u"DocViewer")
        DocViewer.resize(900, 560)
        self.docLayout = QHBoxLayout(DocViewer)
        self.docLayout.setSpacing(12)
        self.docLayout.setObjectName(u"docLayout")
        self.docLayout.setContentsMargins(0, 4, 0, 0)
        self.docBrowser = QTextBrowser(DocViewer)
        self.docBrowser.setObjectName(u"docBrowser")
        self.docBrowser.setOpenExternalLinks(True)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy.setHorizontalStretch(3)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.docBrowser.sizePolicy().hasHeightForWidth())
        self.docBrowser.setSizePolicy(sizePolicy)

        self.docLayout.addWidget(self.docBrowser)

        self.tocLayout = QVBoxLayout()
        self.tocLayout.setObjectName(u"tocLayout")
        self.tocTitleLabel = QLabel(DocViewer)
        self.tocTitleLabel.setObjectName(u"tocTitleLabel")
        self.tocTitleLabel.setProperty(u"role", u"accent")

        self.tocLayout.addWidget(self.tocTitleLabel)

        self.tocSearchEdit = QLineEdit(DocViewer)
        self.tocSearchEdit.setObjectName(u"tocSearchEdit")
        self.tocSearchEdit.setClearButtonEnabled(True)

        self.tocLayout.addWidget(self.tocSearchEdit)

        self.tocTree = QTreeWidget(DocViewer)
        __qtreewidgetitem = QTreeWidgetItem()
        __qtreewidgetitem.setText(0, u"1");
        self.tocTree.setHeaderItem(__qtreewidgetitem)
        self.tocTree.setObjectName(u"tocTree")
        self.tocTree.setMinimumSize(QSize(240, 0))
        self.tocTree.setMaximumSize(QSize(340, 16777215))
        self.tocTree.setHeaderHidden(True)
        self.tocTree.setWordWrap(True)

        self.tocLayout.addWidget(self.tocTree)


        self.docLayout.addLayout(self.tocLayout)


        self.retranslateUi(DocViewer)

        QMetaObject.connectSlotsByName(DocViewer)
    # setupUi

    def retranslateUi(self, DocViewer):
        DocViewer.setWindowTitle(QCoreApplication.translate("DocViewer", u"Preguntas frecuentes", None))
        self.tocTitleLabel.setText(QCoreApplication.translate("DocViewer", u"Preguntas", None))
        self.tocSearchEdit.setPlaceholderText(QCoreApplication.translate("DocViewer", u"Buscar una pregunta\u2026", None))
#if QT_CONFIG(tooltip)
        self.tocTree.setToolTip(QCoreApplication.translate("DocViewer", u"Clic para ir a esa pregunta", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

