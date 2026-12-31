# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'process_page.ui'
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
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox,
    QFormLayout, QFrame, QGroupBox, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QSizePolicy,
    QSpacerItem, QStackedWidget, QToolButton, QVBoxLayout,
    QWidget)

from app.gui.widgets.chain_editor import ChainEditor
from . import resources_rc

class Ui_ProcessPage(object):
    def setupUi(self, ProcessPage):
        if not ProcessPage.objectName():
            ProcessPage.setObjectName(u"ProcessPage")
        self.outerLayout = QVBoxLayout(ProcessPage)
        self.outerLayout.setSpacing(12)
        self.outerLayout.setObjectName(u"outerLayout")
        self.outerLayout.setContentsMargins(28, 24, 28, 16)
        self.headerRow = QHBoxLayout()
        self.headerRow.setSpacing(10)
        self.headerRow.setObjectName(u"headerRow")
        self.titleColumn = QVBoxLayout()
        self.titleColumn.setSpacing(2)
        self.titleColumn.setObjectName(u"titleColumn")
        self.pageTitle = QLabel(ProcessPage)
        self.pageTitle.setObjectName(u"pageTitle")

        self.titleColumn.addWidget(self.pageTitle)

        self.stepHintLabel = QLabel(ProcessPage)
        self.stepHintLabel.setObjectName(u"stepHintLabel")
        self.stepHintLabel.setProperty(u"role", u"accent")

        self.titleColumn.addWidget(self.stepHintLabel)


        self.headerRow.addLayout(self.titleColumn)

        self.headerSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.headerRow.addItem(self.headerSpacer)

        self.sizeBadge = QFrame(ProcessPage)
        self.sizeBadge.setObjectName(u"sizeBadge")
        self.sizeBadgeLayout = QHBoxLayout(self.sizeBadge)
        self.sizeBadgeLayout.setSpacing(8)
        self.sizeBadgeLayout.setObjectName(u"sizeBadgeLayout")
        self.sizeBadgeLayout.setContentsMargins(12, 6, 14, 6)
        self.sizeIcon = QLabel(self.sizeBadge)
        self.sizeIcon.setObjectName(u"sizeIcon")
        self.sizeIcon.setProperty(u"themeIcon", u"hard-drive")

        self.sizeBadgeLayout.addWidget(self.sizeIcon)

        self.saveInfoLabel = QLabel(self.sizeBadge)
        self.saveInfoLabel.setObjectName(u"saveInfoLabel")
        self.saveInfoLabel.setProperty(u"role", u"accent")

        self.sizeBadgeLayout.addWidget(self.saveInfoLabel)


        self.headerRow.addWidget(self.sizeBadge)


        self.outerLayout.addLayout(self.headerRow)

        self.stepBar = QHBoxLayout()
        self.stepBar.setSpacing(6)
        self.stepBar.setObjectName(u"stepBar")
        self.stepSongButton = QToolButton(ProcessPage)
        self.stepGroup = QButtonGroup(ProcessPage)
        self.stepGroup.setObjectName(u"stepGroup")
        self.stepGroup.addButton(self.stepSongButton)
        self.stepSongButton.setObjectName(u"stepSongButton")
        icon = QIcon()
        iconThemeName = u"music"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/music.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepSongButton.setIcon(icon)
        self.stepSongButton.setCheckable(True)
        self.stepSongButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepSongButton.setProperty(u"stepButton", True)
        self.stepSongButton.setChecked(True)

        self.stepBar.addWidget(self.stepSongButton)

        self.stepSeparateButton = QToolButton(ProcessPage)
        self.stepGroup.addButton(self.stepSeparateButton)
        self.stepSeparateButton.setObjectName(u"stepSeparateButton")
        icon1 = QIcon()
        iconThemeName = u"layers"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/layers.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepSeparateButton.setIcon(icon1)
        self.stepSeparateButton.setCheckable(True)
        self.stepSeparateButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepSeparateButton.setProperty(u"stepButton", True)

        self.stepBar.addWidget(self.stepSeparateButton)

        self.stepTranscribeButton = QToolButton(ProcessPage)
        self.stepGroup.addButton(self.stepTranscribeButton)
        self.stepTranscribeButton.setObjectName(u"stepTranscribeButton")
        icon2 = QIcon()
        iconThemeName = u"file-music"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/file-music.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepTranscribeButton.setIcon(icon2)
        self.stepTranscribeButton.setCheckable(True)
        self.stepTranscribeButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepTranscribeButton.setProperty(u"stepButton", True)

        self.stepBar.addWidget(self.stepTranscribeButton)

        self.stepBarSpacer = QSpacerItem(40, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.stepBar.addItem(self.stepBarSpacer)


        self.outerLayout.addLayout(self.stepBar)

        self.stepStack = QStackedWidget(ProcessPage)
        self.stepStack.setObjectName(u"stepStack")
        self.songStep = QWidget()
        self.songStep.setObjectName(u"songStep")
        self.songStepOuterLayout = QVBoxLayout(self.songStep)
        self.songStepOuterLayout.setObjectName(u"songStepOuterLayout")
        self.songStepOuterLayout.setContentsMargins(0, 0, 0, 0)
        self.songStepScroll = QScrollArea(self.songStep)
        self.songStepScroll.setObjectName(u"songStepScroll")
        self.songStepScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.songStepScroll.setWidgetResizable(True)
        self.songStepContents = QWidget()
        self.songStepContents.setObjectName(u"songStepContents")
        self.songStepLayout = QVBoxLayout(self.songStepContents)
        self.songStepLayout.setSpacing(14)
        self.songStepLayout.setObjectName(u"songStepLayout")
        self.songStepLayout.setContentsMargins(4, 8, 8, 4)
        self.songStepHeader = QHBoxLayout()
        self.songStepHeader.setSpacing(14)
        self.songStepHeader.setObjectName(u"songStepHeader")
        self.songStepIcon = QLabel(self.songStepContents)
        self.songStepIcon.setObjectName(u"songStepIcon")
        self.songStepIcon.setProperty(u"themeIcon", u"music")
        self.songStepIcon.setProperty(u"stepIcon", True)
        self.songStepIcon.setProperty(u"themeIconSize", 30)

        self.songStepHeader.addWidget(self.songStepIcon)

        self.songStepTextColumn = QVBoxLayout()
        self.songStepTextColumn.setSpacing(2)
        self.songStepTextColumn.setObjectName(u"songStepTextColumn")
        self.songStepTitle = QLabel(self.songStepContents)
        self.songStepTitle.setObjectName(u"songStepTitle")
        self.songStepTitle.setProperty(u"stepTitle", True)

        self.songStepTextColumn.addWidget(self.songStepTitle)

        self.songStepText = QLabel(self.songStepContents)
        self.songStepText.setObjectName(u"songStepText")
        self.songStepText.setProperty(u"role", u"muted")
        self.songStepText.setWordWrap(True)

        self.songStepTextColumn.addWidget(self.songStepText)


        self.songStepHeader.addLayout(self.songStepTextColumn)


        self.songStepLayout.addLayout(self.songStepHeader)

        self.fileBox = QGroupBox(self.songStepContents)
        self.fileBox.setObjectName(u"fileBox")
        self.fileLayout = QVBoxLayout(self.fileBox)
        self.fileLayout.setObjectName(u"fileLayout")
        self.dropArea = QFrame(self.fileBox)
        self.dropArea.setObjectName(u"dropArea")
        self.dropArea.setMinimumSize(QSize(0, 130))
        self.dropArea.setAcceptDrops(True)
        self.dropLayout = QVBoxLayout(self.dropArea)
        self.dropLayout.setObjectName(u"dropLayout")
        self.dropIcon = QLabel(self.dropArea)
        self.dropIcon.setObjectName(u"dropIcon")
        self.dropIcon.setProperty(u"themeIcon", u"upload")
        self.dropIcon.setProperty(u"themeIconSize", 40)
        self.dropIcon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.dropLayout.addWidget(self.dropIcon)

        self.dropLabel = QLabel(self.dropArea)
        self.dropLabel.setObjectName(u"dropLabel")
        self.dropLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.dropLayout.addWidget(self.dropLabel)

        self.chooseRow = QHBoxLayout()
        self.chooseRow.setSpacing(10)
        self.chooseRow.setObjectName(u"chooseRow")
        self.chooseSpacerLeft = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.chooseRow.addItem(self.chooseSpacerLeft)

        self.chooseFileButton = QPushButton(self.dropArea)
        self.chooseFileButton.setObjectName(u"chooseFileButton")
        self.chooseFileButton.setIcon(icon2)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.chooseFileButton.sizePolicy().hasHeightForWidth())
        self.chooseFileButton.setSizePolicy(sizePolicy)

        self.chooseRow.addWidget(self.chooseFileButton)

        self.chooseFolderButton = QPushButton(self.dropArea)
        self.chooseFolderButton.setObjectName(u"chooseFolderButton")
        icon3 = QIcon()
        iconThemeName = u"folder-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/folder-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.chooseFolderButton.setIcon(icon3)
        sizePolicy.setHeightForWidth(self.chooseFolderButton.sizePolicy().hasHeightForWidth())
        self.chooseFolderButton.setSizePolicy(sizePolicy)

        self.chooseRow.addWidget(self.chooseFolderButton)

        self.chooseSpacerRight = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.chooseRow.addItem(self.chooseSpacerRight)


        self.dropLayout.addLayout(self.chooseRow)


        self.fileLayout.addWidget(self.dropArea)

        self.fileLabel = QLabel(self.fileBox)
        self.fileLabel.setObjectName(u"fileLabel")
        self.fileLabel.setProperty(u"role", u"muted")

        self.fileLayout.addWidget(self.fileLabel)

        self.folderRow = QHBoxLayout()
        self.folderRow.setObjectName(u"folderRow")
        self.folderLabel = QLabel(self.fileBox)
        self.folderLabel.setObjectName(u"folderLabel")

        self.folderRow.addWidget(self.folderLabel)

        self.folderSongsCombo = QComboBox(self.fileBox)
        self.folderSongsCombo.setObjectName(u"folderSongsCombo")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(1)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.folderSongsCombo.sizePolicy().hasHeightForWidth())
        self.folderSongsCombo.setSizePolicy(sizePolicy1)
        self.folderSongsCombo.setMaxVisibleItems(18)

        self.folderRow.addWidget(self.folderSongsCombo)


        self.fileLayout.addLayout(self.folderRow)


        self.songStepLayout.addWidget(self.fileBox)

        self.songStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.songStepLayout.addItem(self.songStepSpacer)

        self.songStepScroll.setWidget(self.songStepContents)

        self.songStepOuterLayout.addWidget(self.songStepScroll)

        self.stepStack.addWidget(self.songStep)
        self.separateStep = QWidget()
        self.separateStep.setObjectName(u"separateStep")
        self.separateStepOuterLayout = QVBoxLayout(self.separateStep)
        self.separateStepOuterLayout.setObjectName(u"separateStepOuterLayout")
        self.separateStepOuterLayout.setContentsMargins(0, 0, 0, 0)
        self.separateStepScroll = QScrollArea(self.separateStep)
        self.separateStepScroll.setObjectName(u"separateStepScroll")
        self.separateStepScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.separateStepScroll.setWidgetResizable(True)
        self.separateStepContents = QWidget()
        self.separateStepContents.setObjectName(u"separateStepContents")
        self.separateStepLayout = QVBoxLayout(self.separateStepContents)
        self.separateStepLayout.setSpacing(14)
        self.separateStepLayout.setObjectName(u"separateStepLayout")
        self.separateStepLayout.setContentsMargins(4, 8, 8, 4)
        self.separateStepHeader = QHBoxLayout()
        self.separateStepHeader.setSpacing(14)
        self.separateStepHeader.setObjectName(u"separateStepHeader")
        self.separateStepIcon = QLabel(self.separateStepContents)
        self.separateStepIcon.setObjectName(u"separateStepIcon")
        self.separateStepIcon.setProperty(u"themeIcon", u"layers")
        self.separateStepIcon.setProperty(u"stepIcon", True)
        self.separateStepIcon.setProperty(u"themeIconSize", 30)

        self.separateStepHeader.addWidget(self.separateStepIcon)

        self.separateStepTextColumn = QVBoxLayout()
        self.separateStepTextColumn.setSpacing(2)
        self.separateStepTextColumn.setObjectName(u"separateStepTextColumn")
        self.separateStepTitle = QLabel(self.separateStepContents)
        self.separateStepTitle.setObjectName(u"separateStepTitle")
        self.separateStepTitle.setProperty(u"stepTitle", True)

        self.separateStepTextColumn.addWidget(self.separateStepTitle)

        self.separateStepText = QLabel(self.separateStepContents)
        self.separateStepText.setObjectName(u"separateStepText")
        self.separateStepText.setProperty(u"role", u"muted")
        self.separateStepText.setWordWrap(True)

        self.separateStepTextColumn.addWidget(self.separateStepText)


        self.separateStepHeader.addLayout(self.separateStepTextColumn)


        self.separateStepLayout.addLayout(self.separateStepHeader)

        self.presetBox = QGroupBox(self.separateStepContents)
        self.presetBox.setObjectName(u"presetBox")
        self.presetLayout = QVBoxLayout(self.presetBox)
        self.presetLayout.setSpacing(8)
        self.presetLayout.setObjectName(u"presetLayout")
        self.presetHintLabel = QLabel(self.presetBox)
        self.presetHintLabel.setObjectName(u"presetHintLabel")
        self.presetHintLabel.setProperty(u"role", u"muted")
        self.presetHintLabel.setWordWrap(True)

        self.presetLayout.addWidget(self.presetHintLabel)

        self.presetButtons = QHBoxLayout()
        self.presetButtons.setSpacing(8)
        self.presetButtons.setObjectName(u"presetButtons")
        self.speedPresetButton = QToolButton(self.presetBox)
        self.speedPresetButton.setObjectName(u"speedPresetButton")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy2.setHorizontalStretch(1)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.speedPresetButton.sizePolicy().hasHeightForWidth())
        self.speedPresetButton.setSizePolicy(sizePolicy2)
        icon4 = QIcon()
        iconThemeName = u"zap"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/zap.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.speedPresetButton.setIcon(icon4)
        self.speedPresetButton.setIconSize(QSize(22, 22))
        self.speedPresetButton.setCheckable(True)
        self.speedPresetButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.speedPresetButton.setProperty(u"stepButton", True)

        self.presetButtons.addWidget(self.speedPresetButton)

        self.balancedPresetButton = QToolButton(self.presetBox)
        self.balancedPresetButton.setObjectName(u"balancedPresetButton")
        sizePolicy2.setHeightForWidth(self.balancedPresetButton.sizePolicy().hasHeightForWidth())
        self.balancedPresetButton.setSizePolicy(sizePolicy2)
        icon5 = QIcon()
        iconThemeName = u"scale"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/scale.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.balancedPresetButton.setIcon(icon5)
        self.balancedPresetButton.setIconSize(QSize(22, 22))
        self.balancedPresetButton.setCheckable(True)
        self.balancedPresetButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.balancedPresetButton.setProperty(u"stepButton", True)

        self.presetButtons.addWidget(self.balancedPresetButton)

        self.qualityPresetButton = QToolButton(self.presetBox)
        self.qualityPresetButton.setObjectName(u"qualityPresetButton")
        sizePolicy2.setHeightForWidth(self.qualityPresetButton.sizePolicy().hasHeightForWidth())
        self.qualityPresetButton.setSizePolicy(sizePolicy2)
        icon6 = QIcon()
        iconThemeName = u"gem"
        if QIcon.hasThemeIcon(iconThemeName):
            icon6 = QIcon.fromTheme(iconThemeName)
        else:
            icon6.addFile(u":/icons/gem.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.qualityPresetButton.setIcon(icon6)
        self.qualityPresetButton.setIconSize(QSize(22, 22))
        self.qualityPresetButton.setCheckable(True)
        self.qualityPresetButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.qualityPresetButton.setProperty(u"stepButton", True)

        self.presetButtons.addWidget(self.qualityPresetButton)


        self.presetLayout.addLayout(self.presetButtons)

        self.presetInfoLabel = QLabel(self.presetBox)
        self.presetInfoLabel.setObjectName(u"presetInfoLabel")
        self.presetInfoLabel.setText(u"")
        self.presetInfoLabel.setWordWrap(True)

        self.presetLayout.addWidget(self.presetInfoLabel)


        self.separateStepLayout.addWidget(self.presetBox)

        self.separatorBox = QGroupBox(self.separateStepContents)
        self.separatorBox.setObjectName(u"separatorBox")
        self.separatorLayout = QVBoxLayout(self.separatorBox)
        self.separatorLayout.setObjectName(u"separatorLayout")
        self.separatorChain = ChainEditor(self.separatorBox)
        self.separatorChain.setObjectName(u"separatorChain")
        self.separatorChain.setFrameShape(QFrame.Shape.NoFrame)

        self.separatorLayout.addWidget(self.separatorChain)


        self.separateStepLayout.addWidget(self.separatorBox)

        self.separateStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.separateStepLayout.addItem(self.separateStepSpacer)

        self.separateStepScroll.setWidget(self.separateStepContents)

        self.separateStepOuterLayout.addWidget(self.separateStepScroll)

        self.stepStack.addWidget(self.separateStep)
        self.transcribeStep = QWidget()
        self.transcribeStep.setObjectName(u"transcribeStep")
        self.transcribeStepOuterLayout = QVBoxLayout(self.transcribeStep)
        self.transcribeStepOuterLayout.setObjectName(u"transcribeStepOuterLayout")
        self.transcribeStepOuterLayout.setContentsMargins(0, 0, 0, 0)
        self.transcribeStepScroll = QScrollArea(self.transcribeStep)
        self.transcribeStepScroll.setObjectName(u"transcribeStepScroll")
        self.transcribeStepScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.transcribeStepScroll.setWidgetResizable(True)
        self.transcribeStepContents = QWidget()
        self.transcribeStepContents.setObjectName(u"transcribeStepContents")
        self.transcribeStepLayout = QVBoxLayout(self.transcribeStepContents)
        self.transcribeStepLayout.setSpacing(14)
        self.transcribeStepLayout.setObjectName(u"transcribeStepLayout")
        self.transcribeStepLayout.setContentsMargins(4, 8, 8, 4)
        self.transcribeStepHeader = QHBoxLayout()
        self.transcribeStepHeader.setSpacing(14)
        self.transcribeStepHeader.setObjectName(u"transcribeStepHeader")
        self.transcribeStepIcon = QLabel(self.transcribeStepContents)
        self.transcribeStepIcon.setObjectName(u"transcribeStepIcon")
        self.transcribeStepIcon.setProperty(u"themeIcon", u"file-music")
        self.transcribeStepIcon.setProperty(u"stepIcon", True)
        self.transcribeStepIcon.setProperty(u"themeIconSize", 30)

        self.transcribeStepHeader.addWidget(self.transcribeStepIcon)

        self.transcribeStepTextColumn = QVBoxLayout()
        self.transcribeStepTextColumn.setSpacing(2)
        self.transcribeStepTextColumn.setObjectName(u"transcribeStepTextColumn")
        self.transcribeStepTitle = QLabel(self.transcribeStepContents)
        self.transcribeStepTitle.setObjectName(u"transcribeStepTitle")
        self.transcribeStepTitle.setProperty(u"stepTitle", True)

        self.transcribeStepTextColumn.addWidget(self.transcribeStepTitle)

        self.transcribeStepText = QLabel(self.transcribeStepContents)
        self.transcribeStepText.setObjectName(u"transcribeStepText")
        self.transcribeStepText.setProperty(u"role", u"muted")
        self.transcribeStepText.setWordWrap(True)

        self.transcribeStepTextColumn.addWidget(self.transcribeStepText)


        self.transcribeStepHeader.addLayout(self.transcribeStepTextColumn)


        self.transcribeStepLayout.addLayout(self.transcribeStepHeader)

        self.transcriptionBox = QGroupBox(self.transcribeStepContents)
        self.transcriptionBox.setObjectName(u"transcriptionBox")
        self.transcriptionForm = QFormLayout(self.transcriptionBox)
        self.transcriptionForm.setObjectName(u"transcriptionForm")
        self.transcribeCheck = QCheckBox(self.transcriptionBox)
        self.transcribeCheck.setObjectName(u"transcribeCheck")
        self.transcribeCheck.setChecked(True)

        self.transcriptionForm.setWidget(0, QFormLayout.ItemRole.SpanningRole, self.transcribeCheck)

        self.transcriberLabel = QLabel(self.transcriptionBox)
        self.transcriberLabel.setObjectName(u"transcriberLabel")

        self.transcriptionForm.setWidget(1, QFormLayout.ItemRole.LabelRole, self.transcriberLabel)

        self.transcriberCombo = QComboBox(self.transcriptionBox)
        self.transcriberCombo.setObjectName(u"transcriberCombo")
        self.transcriberCombo.setIconSize(QSize(16, 16))

        self.transcriptionForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.transcriberCombo)

        self.transcriberInfoLabel = QLabel(self.transcriptionBox)
        self.transcriberInfoLabel.setObjectName(u"transcriberInfoLabel")
        self.transcriberInfoLabel.setWordWrap(True)
        self.transcriberInfoLabel.setProperty(u"role", u"muted")

        self.transcriptionForm.setWidget(2, QFormLayout.ItemRole.FieldRole, self.transcriberInfoLabel)


        self.transcribeStepLayout.addWidget(self.transcriptionBox)

        self.processSummaryLabel = QLabel(self.transcribeStepContents)
        self.processSummaryLabel.setObjectName(u"processSummaryLabel")
        self.processSummaryLabel.setProperty(u"role", u"accent")
        self.processSummaryLabel.setWordWrap(True)

        self.transcribeStepLayout.addWidget(self.processSummaryLabel)

        self.startLayout = QHBoxLayout()
        self.startLayout.setObjectName(u"startLayout")
        self.startHint = QLabel(self.transcribeStepContents)
        self.startHint.setObjectName(u"startHint")
        self.startHint.setProperty(u"role", u"muted")

        self.startLayout.addWidget(self.startHint)

        self.startSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.startLayout.addItem(self.startSpacer)

        self.startButton = QPushButton(self.transcribeStepContents)
        self.startButton.setObjectName(u"startButton")
        self.startButton.setEnabled(False)
        icon7 = QIcon()
        iconThemeName = u"wand-sparkles"
        if QIcon.hasThemeIcon(iconThemeName):
            icon7 = QIcon.fromTheme(iconThemeName)
        else:
            icon7.addFile(u":/icons/wand-sparkles.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.startButton.setIcon(icon7)
        self.startButton.setProperty(u"accent", True)

        self.startLayout.addWidget(self.startButton)


        self.transcribeStepLayout.addLayout(self.startLayout)

        self.transcribeStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.transcribeStepLayout.addItem(self.transcribeStepSpacer)

        self.transcribeStepScroll.setWidget(self.transcribeStepContents)

        self.transcribeStepOuterLayout.addWidget(self.transcribeStepScroll)

        self.stepStack.addWidget(self.transcribeStep)

        self.outerLayout.addWidget(self.stepStack)

        self.navRow = QHBoxLayout()
        self.navRow.setObjectName(u"navRow")
        self.backButton = QPushButton(ProcessPage)
        self.backButton.setObjectName(u"backButton")
        icon8 = QIcon()
        iconThemeName = u"chevron-left"
        if QIcon.hasThemeIcon(iconThemeName):
            icon8 = QIcon.fromTheme(iconThemeName)
        else:
            icon8.addFile(u":/icons/chevron-left.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.backButton.setIcon(icon8)

        self.navRow.addWidget(self.backButton)

        self.navSpacer = QSpacerItem(40, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.navRow.addItem(self.navSpacer)

        self.nextButton = QPushButton(ProcessPage)
        self.nextButton.setObjectName(u"nextButton")
        icon9 = QIcon()
        iconThemeName = u"chevron-right"
        if QIcon.hasThemeIcon(iconThemeName):
            icon9 = QIcon.fromTheme(iconThemeName)
        else:
            icon9.addFile(u":/icons/chevron-right.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.nextButton.setIcon(icon9)
        self.nextButton.setProperty(u"accent", True)

        self.navRow.addWidget(self.nextButton)


        self.outerLayout.addLayout(self.navRow)


        self.retranslateUi(ProcessPage)

        self.stepStack.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(ProcessPage)
    # setupUi

    def retranslateUi(self, ProcessPage):
        ProcessPage.setWindowTitle(QCoreApplication.translate("ProcessPage", u"Procesar una canci\u00f3n", None))
        self.pageTitle.setText(QCoreApplication.translate("ProcessPage", u"Procesar una canci\u00f3n", None))
        self.stepHintLabel.setText(QCoreApplication.translate("ProcessPage", u"Paso 1 de 3 \u00b7 Elige la canci\u00f3n", None))
#if QT_CONFIG(tooltip)
        self.sizeBadge.setToolTip(QCoreApplication.translate("ProcessPage", u"Espacio en disco que ocupar\u00e1n las pistas separadas si decides guardarlas. Al pulsar \u00abProcesar\u00bb se te pregunta.", None))
#endif // QT_CONFIG(tooltip)
        self.saveInfoLabel.setText(QCoreApplication.translate("ProcessPage", u"Elige una canci\u00f3n para saber cu\u00e1nto ocupar\u00e1.", None))
        self.stepSongButton.setText(QCoreApplication.translate("ProcessPage", u"1 \u00b7 Canci\u00f3n", None))
        self.stepSeparateButton.setText(QCoreApplication.translate("ProcessPage", u"2 \u00b7 Separaci\u00f3n", None))
        self.stepTranscribeButton.setText(QCoreApplication.translate("ProcessPage", u"3 \u00b7 Transcripci\u00f3n y procesar", None))
        self.songStepTitle.setText(QCoreApplication.translate("ProcessPage", u"\u00bfQu\u00e9 canci\u00f3n quieres procesar?", None))
        self.songStepText.setText(QCoreApplication.translate("ProcessPage", u"Arrastra las canciones al recuadro o el\u00edgelas: si eliges varias (o una carpeta), se procesan todas una tras otra con lo que elijas en los pasos siguientes. Tambi\u00e9n puedes ir eligiendo canciones de la \u00faltima carpeta en el desplegable.", None))
        self.dropLabel.setText(QCoreApplication.translate("ProcessPage", u"Arrastra aqu\u00ed una o varias canciones (o una carpeta), o pulsa \u00abElegir archivos\u00bb o \u00abElegir carpeta\u00bb", None))
        self.chooseFileButton.setText(QCoreApplication.translate("ProcessPage", u"Elegir archivos\u2026", None))
#if QT_CONFIG(tooltip)
        self.chooseFileButton.setToolTip(QCoreApplication.translate("ProcessPage", u"Puedes elegir varias canciones a la vez: se procesan una tras otra", None))
#endif // QT_CONFIG(tooltip)
        self.chooseFolderButton.setText(QCoreApplication.translate("ProcessPage", u"Elegir carpeta\u2026", None))
#if QT_CONFIG(tooltip)
        self.chooseFolderButton.setToolTip(QCoreApplication.translate("ProcessPage", u"Todas las canciones compatibles de la carpeta: se procesan una tras otra", None))
#endif // QT_CONFIG(tooltip)
        self.fileLabel.setText(QCoreApplication.translate("ProcessPage", u"Ning\u00fan archivo elegido", None))
        self.folderLabel.setText(QCoreApplication.translate("ProcessPage", u"De la \u00faltima carpeta", None))
#if QT_CONFIG(tooltip)
        self.folderSongsCombo.setToolTip(QCoreApplication.translate("ProcessPage", u"Las canciones compatibles de la \u00faltima carpeta que abriste, por orden alfab\u00e9tico. Elige una para procesarla.", None))
#endif // QT_CONFIG(tooltip)
        self.separateStepTitle.setText(QCoreApplication.translate("ProcessPage", u"\u00bfEn qu\u00e9 pistas la separamos?", None))
        self.separateStepText.setText(QCoreApplication.translate("ProcessPage", u"Elige el separador y marca las pistas con las que te quedas: lo que no marques va a \u00abOtros instrumentos\u00bb. Para sacar m\u00e1s instrumentos, encadena otro separador: trabajar\u00e1 sobre lo que dej\u00f3 el anterior.", None))
        self.presetBox.setTitle(QCoreApplication.translate("ProcessPage", u"Configuraciones recomendadas", None))
        self.presetHintLabel.setText(QCoreApplication.translate("ProcessPage", u"Elige una para empezar (separador y pistas ya marcados); luego puedes cambiar lo que quieras debajo.", None))
#if QT_CONFIG(tooltip)
        self.speedPresetButton.setToolTip(QCoreApplication.translate("ProcessPage", u"Lo m\u00e1s r\u00e1pido: Spleeter, 4 pistas", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.balancedPresetButton.setToolTip(QCoreApplication.translate("ProcessPage", u"Buena calidad en un tiempo razonable: SCNet", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.qualityPresetButton.setToolTip(QCoreApplication.translate("ProcessPage", u"La mejor calidad y m\u00e1s instrumentos (guitarra y piano): Mega 53. Lento sin tarjeta gr\u00e1fica", None))
#endif // QT_CONFIG(tooltip)
        self.transcribeStepTitle.setText(QCoreApplication.translate("ProcessPage", u"Transcripci\u00f3n y \u00a1a procesar!", None))
        self.transcribeStepText.setText(QCoreApplication.translate("ProcessPage", u"La transcripci\u00f3n crea el MIDI de cada pista (piano roll, partitura y sonido sintetizado). Puedes hacerla ahora o m\u00e1s tarde desde el reproductor. Al pulsar \u00abProcesar\u00bb se te preguntar\u00e1 si quieres guardar el resultado.", None))
        self.transcribeCheck.setText(QCoreApplication.translate("ProcessPage", u"Transcribir al terminar de separar", None))
        self.transcriberLabel.setText(QCoreApplication.translate("ProcessPage", u"Transcriptor", None))
#if QT_CONFIG(tooltip)
        self.transcriberCombo.setToolTip(QCoreApplication.translate("ProcessPage", u"Algoritmo de transcripci\u00f3n. El icono indica si est\u00e1 instalado.", None))
#endif // QT_CONFIG(tooltip)
        self.transcriberInfoLabel.setText("")
        self.processSummaryLabel.setText("")
        self.startHint.setText(QCoreApplication.translate("ProcessPage", u"El proceso va en segundo plano: puedes seguir usando la aplicaci\u00f3n.", None))
        self.startButton.setText(QCoreApplication.translate("ProcessPage", u"Procesar", None))
        self.backButton.setText(QCoreApplication.translate("ProcessPage", u"Atr\u00e1s", None))
        self.nextButton.setText(QCoreApplication.translate("ProcessPage", u"Siguiente", None))
    # retranslateUi

