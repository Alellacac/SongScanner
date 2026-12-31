# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'evaluate_page.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox,
    QComboBox, QFormLayout, QFrame, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListView, QListWidget, QListWidgetItem, QPlainTextEdit,
    QPushButton, QScrollArea, QSizePolicy, QSpacerItem,
    QSpinBox, QSplitter, QStackedWidget, QTabWidget,
    QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout,
    QWidget)

from app.gui.widgets.charts import ChartWidget
from . import resources_rc

class Ui_EvaluatePage(object):
    def setupUi(self, EvaluatePage):
        if not EvaluatePage.objectName():
            EvaluatePage.setObjectName(u"EvaluatePage")
        self.evaluateLayout = QVBoxLayout(EvaluatePage)
        self.evaluateLayout.setSpacing(12)
        self.evaluateLayout.setObjectName(u"evaluateLayout")
        self.evaluateLayout.setContentsMargins(28, 24, 28, 16)
        self.headerRow = QHBoxLayout()
        self.headerRow.setSpacing(10)
        self.headerRow.setObjectName(u"headerRow")
        self.titleColumn = QVBoxLayout()
        self.titleColumn.setSpacing(2)
        self.titleColumn.setObjectName(u"titleColumn")
        self.pageTitle = QLabel(EvaluatePage)
        self.pageTitle.setObjectName(u"pageTitle")

        self.titleColumn.addWidget(self.pageTitle)

        self.stepHintLabel = QLabel(EvaluatePage)
        self.stepHintLabel.setObjectName(u"stepHintLabel")
        self.stepHintLabel.setProperty(u"role", u"accent")

        self.titleColumn.addWidget(self.stepHintLabel)


        self.headerRow.addLayout(self.titleColumn)

        self.headerSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.headerRow.addItem(self.headerSpacer)

        self.sizeBadge = QFrame(EvaluatePage)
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

        self.historyButton = QPushButton(EvaluatePage)
        self.historyButton.setObjectName(u"historyButton")
        icon = QIcon()
        iconThemeName = u"history"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/history.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.historyButton.setIcon(icon)

        self.headerRow.addWidget(self.historyButton)


        self.evaluateLayout.addLayout(self.headerRow)

        self.stepBar = QHBoxLayout()
        self.stepBar.setSpacing(6)
        self.stepBar.setObjectName(u"stepBar")
        self.stepDatasetButton = QToolButton(EvaluatePage)
        self.stepGroup = QButtonGroup(EvaluatePage)
        self.stepGroup.setObjectName(u"stepGroup")
        self.stepGroup.addButton(self.stepDatasetButton)
        self.stepDatasetButton.setObjectName(u"stepDatasetButton")
        icon1 = QIcon()
        iconThemeName = u"folder-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/folder-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepDatasetButton.setIcon(icon1)
        self.stepDatasetButton.setCheckable(True)
        self.stepDatasetButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepDatasetButton.setProperty(u"stepButton", True)
        self.stepDatasetButton.setChecked(True)

        self.stepBar.addWidget(self.stepDatasetButton)

        self.stepModelsButton = QToolButton(EvaluatePage)
        self.stepGroup.addButton(self.stepModelsButton)
        self.stepModelsButton.setObjectName(u"stepModelsButton")
        icon2 = QIcon()
        iconThemeName = u"layers"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/layers.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepModelsButton.setIcon(icon2)
        self.stepModelsButton.setCheckable(True)
        self.stepModelsButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepModelsButton.setProperty(u"stepButton", True)

        self.stepBar.addWidget(self.stepModelsButton)

        self.stepRunButton = QToolButton(EvaluatePage)
        self.stepGroup.addButton(self.stepRunButton)
        self.stepRunButton.setObjectName(u"stepRunButton")
        icon3 = QIcon()
        iconThemeName = u"flask-conical"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/flask-conical.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepRunButton.setIcon(icon3)
        self.stepRunButton.setCheckable(True)
        self.stepRunButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepRunButton.setProperty(u"stepButton", True)

        self.stepBar.addWidget(self.stepRunButton)

        self.stepResultsButton = QToolButton(EvaluatePage)
        self.stepGroup.addButton(self.stepResultsButton)
        self.stepResultsButton.setObjectName(u"stepResultsButton")
        icon4 = QIcon()
        iconThemeName = u"chart-bar"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/chart-bar.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stepResultsButton.setIcon(icon4)
        self.stepResultsButton.setCheckable(True)
        self.stepResultsButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.stepResultsButton.setProperty(u"stepButton", True)

        self.stepBar.addWidget(self.stepResultsButton)

        self.stepBarSpacer = QSpacerItem(40, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.stepBar.addItem(self.stepBarSpacer)


        self.evaluateLayout.addLayout(self.stepBar)

        self.stepStack = QStackedWidget(EvaluatePage)
        self.stepStack.setObjectName(u"stepStack")
        self.datasetStep = QWidget()
        self.datasetStep.setObjectName(u"datasetStep")
        self.datasetStepLayout = QVBoxLayout(self.datasetStep)
        self.datasetStepLayout.setSpacing(14)
        self.datasetStepLayout.setObjectName(u"datasetStepLayout")
        self.datasetStepLayout.setContentsMargins(4, 8, 4, 4)
        self.datasetStepHeader = QHBoxLayout()
        self.datasetStepHeader.setSpacing(14)
        self.datasetStepHeader.setObjectName(u"datasetStepHeader")
        self.datasetStepIcon = QLabel(self.datasetStep)
        self.datasetStepIcon.setObjectName(u"datasetStepIcon")
        self.datasetStepIcon.setProperty(u"themeIcon", u"folder-open")
        self.datasetStepIcon.setProperty(u"stepIcon", True)
        self.datasetStepIcon.setProperty(u"themeIconSize", 30)

        self.datasetStepHeader.addWidget(self.datasetStepIcon)

        self.datasetStepTextColumn = QVBoxLayout()
        self.datasetStepTextColumn.setSpacing(2)
        self.datasetStepTextColumn.setObjectName(u"datasetStepTextColumn")
        self.datasetStepTitle = QLabel(self.datasetStep)
        self.datasetStepTitle.setObjectName(u"datasetStepTitle")
        self.datasetStepTitle.setProperty(u"stepTitle", True)

        self.datasetStepTextColumn.addWidget(self.datasetStepTitle)

        self.datasetStepText = QLabel(self.datasetStep)
        self.datasetStepText.setObjectName(u"datasetStepText")
        self.datasetStepText.setProperty(u"role", u"muted")
        self.datasetStepText.setWordWrap(True)

        self.datasetStepTextColumn.addWidget(self.datasetStepText)


        self.datasetStepHeader.addLayout(self.datasetStepTextColumn)


        self.datasetStepLayout.addLayout(self.datasetStepHeader)

        self.datasetBox = QGroupBox(self.datasetStep)
        self.datasetBox.setObjectName(u"datasetBox")
        self.datasetLayout = QVBoxLayout(self.datasetBox)
        self.datasetLayout.setObjectName(u"datasetLayout")
        self.datasetRow = QHBoxLayout()
        self.datasetRow.setObjectName(u"datasetRow")
        self.datasetEdit = QLineEdit(self.datasetBox)
        self.datasetEdit.setObjectName(u"datasetEdit")
        self.datasetEdit.setReadOnly(True)

        self.datasetRow.addWidget(self.datasetEdit)

        self.browseDatasetButton = QPushButton(self.datasetBox)
        self.browseDatasetButton.setObjectName(u"browseDatasetButton")
        self.browseDatasetButton.setIcon(icon1)

        self.datasetRow.addWidget(self.browseDatasetButton)


        self.datasetLayout.addLayout(self.datasetRow)

        self.datasetInfoLabel = QLabel(self.datasetBox)
        self.datasetInfoLabel.setObjectName(u"datasetInfoLabel")
        self.datasetInfoLabel.setWordWrap(True)
        self.datasetInfoLabel.setProperty(u"role", u"muted")

        self.datasetLayout.addWidget(self.datasetInfoLabel)

        self.stemsLabel = QLabel(self.datasetBox)
        self.stemsLabel.setObjectName(u"stemsLabel")

        self.datasetLayout.addWidget(self.stemsLabel)

        self.stemsList = QListWidget(self.datasetBox)
        self.stemsList.setObjectName(u"stemsList")
        self.stemsList.setFlow(QListView.Flow.LeftToRight)
        self.stemsList.setProperty(u"isWrapping", True)
        self.stemsList.setResizeMode(QListView.ResizeMode.Adjust)

        self.datasetLayout.addWidget(self.stemsList)


        self.datasetStepLayout.addWidget(self.datasetBox)

        self.datasetStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.datasetStepLayout.addItem(self.datasetStepSpacer)

        self.stepStack.addWidget(self.datasetStep)
        self.modelsStep = QWidget()
        self.modelsStep.setObjectName(u"modelsStep")
        self.modelsStepOuterLayout = QVBoxLayout(self.modelsStep)
        self.modelsStepOuterLayout.setObjectName(u"modelsStepOuterLayout")
        self.modelsStepOuterLayout.setContentsMargins(0, 0, 0, 0)
        self.modelsStepScroll = QScrollArea(self.modelsStep)
        self.modelsStepScroll.setObjectName(u"modelsStepScroll")
        self.modelsStepScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.modelsStepScroll.setWidgetResizable(True)
        self.modelsStepContents = QWidget()
        self.modelsStepContents.setObjectName(u"modelsStepContents")
        self.modelsStepLayout = QVBoxLayout(self.modelsStepContents)
        self.modelsStepLayout.setSpacing(14)
        self.modelsStepLayout.setObjectName(u"modelsStepLayout")
        self.modelsStepLayout.setContentsMargins(4, 8, 4, 4)
        self.modelsStepHeader = QHBoxLayout()
        self.modelsStepHeader.setSpacing(14)
        self.modelsStepHeader.setObjectName(u"modelsStepHeader")
        self.modelsStepIcon = QLabel(self.modelsStepContents)
        self.modelsStepIcon.setObjectName(u"modelsStepIcon")
        self.modelsStepIcon.setProperty(u"themeIcon", u"layers")
        self.modelsStepIcon.setProperty(u"stepIcon", True)
        self.modelsStepIcon.setProperty(u"themeIconSize", 30)

        self.modelsStepHeader.addWidget(self.modelsStepIcon)

        self.modelsStepTextColumn = QVBoxLayout()
        self.modelsStepTextColumn.setSpacing(2)
        self.modelsStepTextColumn.setObjectName(u"modelsStepTextColumn")
        self.modelsStepTitle = QLabel(self.modelsStepContents)
        self.modelsStepTitle.setObjectName(u"modelsStepTitle")
        self.modelsStepTitle.setProperty(u"stepTitle", True)

        self.modelsStepTextColumn.addWidget(self.modelsStepTitle)

        self.modelsStepText = QLabel(self.modelsStepContents)
        self.modelsStepText.setObjectName(u"modelsStepText")
        self.modelsStepText.setProperty(u"role", u"muted")
        self.modelsStepText.setWordWrap(True)

        self.modelsStepTextColumn.addWidget(self.modelsStepText)


        self.modelsStepHeader.addLayout(self.modelsStepTextColumn)


        self.modelsStepLayout.addLayout(self.modelsStepHeader)

        self.modelsBox = QGroupBox(self.modelsStepContents)
        self.modelsBox.setObjectName(u"modelsBox")
        self.modelsOuterLayout = QVBoxLayout(self.modelsBox)
        self.modelsOuterLayout.setObjectName(u"modelsOuterLayout")
        self.modelsLayout = QVBoxLayout()
        self.modelsLayout.setSpacing(12)
        self.modelsLayout.setObjectName(u"modelsLayout")

        self.modelsOuterLayout.addLayout(self.modelsLayout)

        self.addModelRow = QHBoxLayout()
        self.addModelRow.setObjectName(u"addModelRow")
        self.addModelButton = QPushButton(self.modelsBox)
        self.addModelButton.setObjectName(u"addModelButton")
        icon5 = QIcon()
        iconThemeName = u"plus"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/plus.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.addModelButton.setIcon(icon5)

        self.addModelRow.addWidget(self.addModelButton)

        self.addModelSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.addModelRow.addItem(self.addModelSpacer)


        self.modelsOuterLayout.addLayout(self.addModelRow)


        self.modelsStepLayout.addWidget(self.modelsBox)

        self.modelsStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.modelsStepLayout.addItem(self.modelsStepSpacer)

        self.modelsStepScroll.setWidget(self.modelsStepContents)

        self.modelsStepOuterLayout.addWidget(self.modelsStepScroll)

        self.stepStack.addWidget(self.modelsStep)
        self.runStep = QWidget()
        self.runStep.setObjectName(u"runStep")
        self.runStepLayout = QVBoxLayout(self.runStep)
        self.runStepLayout.setSpacing(14)
        self.runStepLayout.setObjectName(u"runStepLayout")
        self.runStepLayout.setContentsMargins(4, 8, 4, 4)
        self.runStepHeader = QHBoxLayout()
        self.runStepHeader.setSpacing(14)
        self.runStepHeader.setObjectName(u"runStepHeader")
        self.runStepIcon = QLabel(self.runStep)
        self.runStepIcon.setObjectName(u"runStepIcon")
        self.runStepIcon.setProperty(u"themeIcon", u"flask-conical")
        self.runStepIcon.setProperty(u"stepIcon", True)
        self.runStepIcon.setProperty(u"themeIconSize", 30)

        self.runStepHeader.addWidget(self.runStepIcon)

        self.runStepTextColumn = QVBoxLayout()
        self.runStepTextColumn.setSpacing(2)
        self.runStepTextColumn.setObjectName(u"runStepTextColumn")
        self.runStepTitle = QLabel(self.runStep)
        self.runStepTitle.setObjectName(u"runStepTitle")
        self.runStepTitle.setProperty(u"stepTitle", True)

        self.runStepTextColumn.addWidget(self.runStepTitle)

        self.runStepText = QLabel(self.runStep)
        self.runStepText.setObjectName(u"runStepText")
        self.runStepText.setProperty(u"role", u"muted")
        self.runStepText.setWordWrap(True)

        self.runStepTextColumn.addWidget(self.runStepText)


        self.runStepHeader.addLayout(self.runStepTextColumn)


        self.runStepLayout.addLayout(self.runStepHeader)

        self.optionsBox = QGroupBox(self.runStep)
        self.optionsBox.setObjectName(u"optionsBox")
        self.optionsForm = QFormLayout(self.optionsBox)
        self.optionsForm.setObjectName(u"optionsForm")
        self.limitLabel = QLabel(self.optionsBox)
        self.limitLabel.setObjectName(u"limitLabel")

        self.optionsForm.setWidget(0, QFormLayout.ItemRole.LabelRole, self.limitLabel)

        self.limitSpin = QSpinBox(self.optionsBox)
        self.limitSpin.setObjectName(u"limitSpin")
        self.limitSpin.setMaximum(9999)

        self.optionsForm.setWidget(0, QFormLayout.ItemRole.FieldRole, self.limitSpin)

        self.musevalLabel = QLabel(self.optionsBox)
        self.musevalLabel.setObjectName(u"musevalLabel")

        self.optionsForm.setWidget(1, QFormLayout.ItemRole.LabelRole, self.musevalLabel)

        self.musevalCheck = QCheckBox(self.optionsBox)
        self.musevalCheck.setObjectName(u"musevalCheck")

        self.optionsForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.musevalCheck)

        self.runRow = QHBoxLayout()
        self.runRow.setObjectName(u"runRow")
        self.runSummaryLabel = QLabel(self.optionsBox)
        self.runSummaryLabel.setObjectName(u"runSummaryLabel")
        self.runSummaryLabel.setWordWrap(True)
        self.runSummaryLabel.setProperty(u"role", u"muted")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.runSummaryLabel.sizePolicy().hasHeightForWidth())
        self.runSummaryLabel.setSizePolicy(sizePolicy)

        self.runRow.addWidget(self.runSummaryLabel)

        self.runTruthButton = QPushButton(self.optionsBox)
        self.runTruthButton.setObjectName(u"runTruthButton")
        self.runTruthButton.setIcon(icon3)
        self.runTruthButton.setProperty(u"accent", True)

        self.runRow.addWidget(self.runTruthButton)


        self.optionsForm.setLayout(2, QFormLayout.ItemRole.FieldRole, self.runRow)


        self.runStepLayout.addWidget(self.optionsBox)

        self.runStepSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.runStepLayout.addItem(self.runStepSpacer)

        self.stepStack.addWidget(self.runStep)
        self.resultsStep = QWidget()
        self.resultsStep.setObjectName(u"resultsStep")
        self.resultsStepLayout = QVBoxLayout(self.resultsStep)
        self.resultsStepLayout.setObjectName(u"resultsStepLayout")
        self.resultsStepLayout.setContentsMargins(0, 0, 0, 0)
        self.resultsSplitter = QSplitter(self.resultsStep)
        self.resultsSplitter.setObjectName(u"resultsSplitter")
        self.resultsSplitter.setOrientation(Qt.Orientation.Horizontal)
        self.resultsSplitter.setChildrenCollapsible(False)
        self.resultTabs = QTabWidget(self.resultsSplitter)
        self.resultTabs.setObjectName(u"resultTabs")
        self.resultTabs.setProperty(u"pills", True)
        self.compareTab = QWidget()
        self.compareTab.setObjectName(u"compareTab")
        self.compareLayout = QVBoxLayout(self.compareTab)
        self.compareLayout.setObjectName(u"compareLayout")
        self.compareControls = QHBoxLayout()
        self.compareControls.setObjectName(u"compareControls")
        self.compareMetricLabel = QLabel(self.compareTab)
        self.compareMetricLabel.setObjectName(u"compareMetricLabel")

        self.compareControls.addWidget(self.compareMetricLabel)

        self.compareMetricCombo = QComboBox(self.compareTab)
        self.compareMetricCombo.setObjectName(u"compareMetricCombo")

        self.compareControls.addWidget(self.compareMetricCombo)

        self.compareTitleLabel = QLabel(self.compareTab)
        self.compareTitleLabel.setObjectName(u"compareTitleLabel")
        self.compareTitleLabel.setWordWrap(True)
        self.compareTitleLabel.setProperty(u"role", u"muted")
        sizePolicy.setHeightForWidth(self.compareTitleLabel.sizePolicy().hasHeightForWidth())
        self.compareTitleLabel.setSizePolicy(sizePolicy)

        self.compareControls.addWidget(self.compareTitleLabel)


        self.compareLayout.addLayout(self.compareControls)

        self.compareTable = QTableWidget(self.compareTab)
        self.compareTable.setObjectName(u"compareTable")
        self.compareTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.compareTable.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.compareTable.setAlternatingRowColors(True)

        self.compareLayout.addWidget(self.compareTable)

        self.verdictList = QListWidget(self.compareTab)
        self.verdictList.setObjectName(u"verdictList")
        self.verdictList.setMaximumSize(QSize(16777215, 130))
        self.verdictList.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.verdictList.setWordWrap(True)

        self.compareLayout.addWidget(self.verdictList)

        self.resultTabs.addTab(self.compareTab, icon2, "")
        self.chartTab = QWidget()
        self.chartTab.setObjectName(u"chartTab")
        self.chartLayout = QVBoxLayout(self.chartTab)
        self.chartLayout.setObjectName(u"chartLayout")
        self.chartControls = QHBoxLayout()
        self.chartControls.setObjectName(u"chartControls")
        self.chartTypeCombo = QComboBox(self.chartTab)
        self.chartTypeCombo.setObjectName(u"chartTypeCombo")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(2)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.chartTypeCombo.sizePolicy().hasHeightForWidth())
        self.chartTypeCombo.setSizePolicy(sizePolicy1)

        self.chartControls.addWidget(self.chartTypeCombo)

        self.chartMetricCombo = QComboBox(self.chartTab)
        self.chartMetricCombo.setObjectName(u"chartMetricCombo")

        self.chartControls.addWidget(self.chartMetricCombo)

        self.chartModelCombo = QComboBox(self.chartTab)
        self.chartModelCombo.setObjectName(u"chartModelCombo")

        self.chartControls.addWidget(self.chartModelCombo)

        self.saveChartButton = QToolButton(self.chartTab)
        self.saveChartButton.setObjectName(u"saveChartButton")
        icon6 = QIcon()
        iconThemeName = u"image"
        if QIcon.hasThemeIcon(iconThemeName):
            icon6 = QIcon.fromTheme(iconThemeName)
        else:
            icon6.addFile(u":/icons/image.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.saveChartButton.setIcon(icon6)
        self.saveChartButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.chartControls.addWidget(self.saveChartButton)


        self.chartLayout.addLayout(self.chartControls)

        self.chartView = ChartWidget(self.chartTab)
        self.chartView.setObjectName(u"chartView")

        self.chartLayout.addWidget(self.chartView)

        self.resultTabs.addTab(self.chartTab, icon4, "")
        self.resultsSplitter.addWidget(self.resultTabs)
        self.detailBox = QGroupBox(self.resultsSplitter)
        self.detailBox.setObjectName(u"detailBox")
        self.detailLayout = QVBoxLayout(self.detailBox)
        self.detailLayout.setObjectName(u"detailLayout")
        self.modelResultCombo = QComboBox(self.detailBox)
        self.modelResultCombo.setObjectName(u"modelResultCombo")

        self.detailLayout.addWidget(self.modelResultCombo)

        self.detailButtons = QHBoxLayout()
        self.detailButtons.setObjectName(u"detailButtons")
        self.detailQuickButton = QToolButton(self.detailBox)
        self.detailGroup = QButtonGroup(EvaluatePage)
        self.detailGroup.setObjectName(u"detailGroup")
        self.detailGroup.addButton(self.detailQuickButton)
        self.detailQuickButton.setObjectName(u"detailQuickButton")
        icon7 = QIcon()
        iconThemeName = u"gauge"
        if QIcon.hasThemeIcon(iconThemeName):
            icon7 = QIcon.fromTheme(iconThemeName)
        else:
            icon7.addFile(u":/icons/gauge.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.detailQuickButton.setIcon(icon7)
        self.detailQuickButton.setCheckable(True)
        self.detailQuickButton.setChecked(True)
        self.detailQuickButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.detailButtons.addWidget(self.detailQuickButton)

        self.detailTableButton = QToolButton(self.detailBox)
        self.detailGroup.addButton(self.detailTableButton)
        self.detailTableButton.setObjectName(u"detailTableButton")
        icon8 = QIcon()
        iconThemeName = u"table"
        if QIcon.hasThemeIcon(iconThemeName):
            icon8 = QIcon.fromTheme(iconThemeName)
        else:
            icon8.addFile(u":/icons/table.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.detailTableButton.setIcon(icon8)
        self.detailTableButton.setCheckable(True)
        self.detailTableButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.detailButtons.addWidget(self.detailTableButton)

        self.detailRawButton = QToolButton(self.detailBox)
        self.detailGroup.addButton(self.detailRawButton)
        self.detailRawButton.setObjectName(u"detailRawButton")
        icon9 = QIcon()
        iconThemeName = u"file-text"
        if QIcon.hasThemeIcon(iconThemeName):
            icon9 = QIcon.fromTheme(iconThemeName)
        else:
            icon9.addFile(u":/icons/file-text.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.detailRawButton.setIcon(icon9)
        self.detailRawButton.setCheckable(True)
        self.detailRawButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.detailButtons.addWidget(self.detailRawButton)

        self.detailSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.detailButtons.addItem(self.detailSpacer)


        self.detailLayout.addLayout(self.detailButtons)

        self.detailStack = QStackedWidget(self.detailBox)
        self.detailStack.setObjectName(u"detailStack")
        self.quickPage = QWidget()
        self.quickPage.setObjectName(u"quickPage")
        self.quickLayout = QVBoxLayout(self.quickPage)
        self.quickLayout.setObjectName(u"quickLayout")
        self.quickLayout.setContentsMargins(0, 0, 0, 0)
        self.feedbackTable = QTableWidget(self.quickPage)
        self.feedbackTable.setObjectName(u"feedbackTable")
        self.feedbackTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.feedbackTable.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.feedbackTable.setShowGrid(False)

        self.quickLayout.addWidget(self.feedbackTable)

        self.legendLabel = QLabel(self.quickPage)
        self.legendLabel.setObjectName(u"legendLabel")
        self.legendLabel.setWordWrap(True)
        self.legendLabel.setProperty(u"role", u"muted")

        self.quickLayout.addWidget(self.legendLabel)

        self.disclaimerLabel = QLabel(self.quickPage)
        self.disclaimerLabel.setObjectName(u"disclaimerLabel")
        self.disclaimerLabel.setWordWrap(True)
        self.disclaimerLabel.setProperty(u"role", u"muted")

        self.quickLayout.addWidget(self.disclaimerLabel)

        self.detailStack.addWidget(self.quickPage)
        self.tablePage = QWidget()
        self.tablePage.setObjectName(u"tablePage")
        self.tableLayout = QVBoxLayout(self.tablePage)
        self.tableLayout.setObjectName(u"tableLayout")
        self.tableLayout.setContentsMargins(0, 0, 0, 0)
        self.resultTitleLabel = QLabel(self.tablePage)
        self.resultTitleLabel.setObjectName(u"resultTitleLabel")
        self.resultTitleLabel.setWordWrap(True)
        self.resultTitleLabel.setProperty(u"role", u"muted")

        self.tableLayout.addWidget(self.resultTitleLabel)

        self.resultsTable = QTableWidget(self.tablePage)
        self.resultsTable.setObjectName(u"resultsTable")
        self.resultsTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.resultsTable.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.resultsTable.setAlternatingRowColors(True)

        self.tableLayout.addWidget(self.resultsTable)

        self.detailStack.addWidget(self.tablePage)
        self.rawPage = QWidget()
        self.rawPage.setObjectName(u"rawPage")
        self.rawLayout = QVBoxLayout(self.rawPage)
        self.rawLayout.setObjectName(u"rawLayout")
        self.rawLayout.setContentsMargins(0, 0, 0, 0)
        self.rawOutput = QPlainTextEdit(self.rawPage)
        self.rawOutput.setObjectName(u"rawOutput")
        self.rawOutput.setReadOnly(True)
        self.rawOutput.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        self.rawLayout.addWidget(self.rawOutput)

        self.detailStack.addWidget(self.rawPage)

        self.detailLayout.addWidget(self.detailStack)

        self.openFolderButton = QPushButton(self.detailBox)
        self.openFolderButton.setObjectName(u"openFolderButton")
        self.openFolderButton.setEnabled(False)
        self.openFolderButton.setIcon(icon1)

        self.detailLayout.addWidget(self.openFolderButton)

        self.resultsSplitter.addWidget(self.detailBox)

        self.resultsStepLayout.addWidget(self.resultsSplitter)

        self.stepStack.addWidget(self.resultsStep)

        self.evaluateLayout.addWidget(self.stepStack)

        self.navRow = QHBoxLayout()
        self.navRow.setObjectName(u"navRow")
        self.backButton = QPushButton(EvaluatePage)
        self.backButton.setObjectName(u"backButton")
        icon10 = QIcon()
        iconThemeName = u"chevron-left"
        if QIcon.hasThemeIcon(iconThemeName):
            icon10 = QIcon.fromTheme(iconThemeName)
        else:
            icon10.addFile(u":/icons/chevron-left.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.backButton.setIcon(icon10)

        self.navRow.addWidget(self.backButton)

        self.navSpacer = QSpacerItem(40, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.navRow.addItem(self.navSpacer)

        self.nextButton = QPushButton(EvaluatePage)
        self.nextButton.setObjectName(u"nextButton")
        icon11 = QIcon()
        iconThemeName = u"chevron-right"
        if QIcon.hasThemeIcon(iconThemeName):
            icon11 = QIcon.fromTheme(iconThemeName)
        else:
            icon11.addFile(u":/icons/chevron-right.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.nextButton.setIcon(icon11)
        self.nextButton.setProperty(u"accent", True)

        self.navRow.addWidget(self.nextButton)


        self.evaluateLayout.addLayout(self.navRow)


        self.retranslateUi(EvaluatePage)

        self.stepStack.setCurrentIndex(0)
        self.resultTabs.setCurrentIndex(0)
        self.detailStack.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(EvaluatePage)
    # setupUi

    def retranslateUi(self, EvaluatePage):
        EvaluatePage.setWindowTitle(QCoreApplication.translate("EvaluatePage", u"Evaluar separadores", None))
        self.pageTitle.setText(QCoreApplication.translate("EvaluatePage", u"Evaluar separadores", None))
        self.stepHintLabel.setText(QCoreApplication.translate("EvaluatePage", u"Paso 1 de 3 \u00b7 Elige la carpeta con las canciones y sus pistas reales", None))
#if QT_CONFIG(tooltip)
        self.sizeBadge.setToolTip(QCoreApplication.translate("EvaluatePage", u"Espacio en disco que ocupar\u00edan los audios separados si decides guardarlos (los informes se guardan siempre). Al pulsar \u00abEvaluar\u00bb se te pregunta.", None))
#endif // QT_CONFIG(tooltip)
        self.saveInfoLabel.setText(QCoreApplication.translate("EvaluatePage", u"Elige un dataset para saber cu\u00e1nto ocupar\u00e1.", None))
        self.historyButton.setText(QCoreApplication.translate("EvaluatePage", u"Evaluaciones anteriores", None))
#if QT_CONFIG(tooltip)
        self.historyButton.setToolTip(QCoreApplication.translate("EvaluatePage", u"Abre la lista de evaluaciones guardadas para ver o comparar sus resultados sin volver a calcular", None))
#endif // QT_CONFIG(tooltip)
        self.stepDatasetButton.setText(QCoreApplication.translate("EvaluatePage", u"1 \u00b7 Dataset", None))
        self.stepModelsButton.setText(QCoreApplication.translate("EvaluatePage", u"2 \u00b7 Modelos", None))
        self.stepRunButton.setText(QCoreApplication.translate("EvaluatePage", u"3 \u00b7 Evaluar", None))
        self.stepResultsButton.setText(QCoreApplication.translate("EvaluatePage", u"Resultados", None))
        self.datasetStepTitle.setText(QCoreApplication.translate("EvaluatePage", u"\u00bfCon qu\u00e9 canciones comparamos?", None))
        self.datasetStepText.setText(QCoreApplication.translate("EvaluatePage", u"Necesitas un dataset con los stems reales: una carpeta con una subcarpeta por canci\u00f3n (mixture.wav + vocals.wav, drums.wav, bass.wav, other.wav, como MUSDB18; o el formato de Slakh2100).", None))
        self.datasetEdit.setPlaceholderText(QCoreApplication.translate("EvaluatePage", u"Elige la carpeta del dataset\u2026", None))
        self.browseDatasetButton.setText(QCoreApplication.translate("EvaluatePage", u"Examinar\u2026", None))
        self.datasetInfoLabel.setText(QCoreApplication.translate("EvaluatePage", u"Todav\u00eda no has elegido un dataset.", None))
        self.stemsLabel.setText(QCoreApplication.translate("EvaluatePage", u"Pistas que se eval\u00faan (las del dataset)", None))
        self.modelsStepTitle.setText(QCoreApplication.translate("EvaluatePage", u"\u00bfQu\u00e9 modelos quieres probar?", None))
        self.modelsStepText.setText(QCoreApplication.translate("EvaluatePage", u"Cada tarjeta es un modelo. Puede ser un separador solo o varios encadenados, y en cada paso eliges con qu\u00e9 pistas te quedas. Con dos o m\u00e1s modelos ver\u00e1s qui\u00e9n gana en cada pista.", None))
        self.addModelButton.setText(QCoreApplication.translate("EvaluatePage", u"A\u00f1adir modelo a la comparaci\u00f3n", None))
        self.runStepTitle.setText(QCoreApplication.translate("EvaluatePage", u"\u00daltimos ajustes", None))
        self.runStepText.setText(QCoreApplication.translate("EvaluatePage", u"Puedes limitar el n\u00famero de canciones para ir m\u00e1s r\u00e1pido. Al pulsar \u00abEvaluar\u00bb ver\u00e1s cu\u00e1nto tardar\u00e1 y cu\u00e1nto ocupar\u00eda guardar los audios, y decidir\u00e1s si los guardas.", None))
        self.limitLabel.setText(QCoreApplication.translate("EvaluatePage", u"Canciones", None))
        self.limitSpin.setSpecialValueText(QCoreApplication.translate("EvaluatePage", u"Todas", None))
#if QT_CONFIG(tooltip)
        self.limitSpin.setToolTip(QCoreApplication.translate("EvaluatePage", u"Cu\u00e1ntas canciones del dataset se usan (Todas = 0)", None))
#endif // QT_CONFIG(tooltip)
        self.musevalLabel.setText(QCoreApplication.translate("EvaluatePage", u"M\u00e9trica", None))
        self.musevalCheck.setText(QCoreApplication.translate("EvaluatePage", u"Calcular tambi\u00e9n el SDR de museval (el de los art\u00edculos; mucho m\u00e1s lento)", None))
#if QT_CONFIG(tooltip)
        self.musevalCheck.setToolTip(QCoreApplication.translate("EvaluatePage", u"BSS Eval v4: permite un filtro de 512 coeficientes y mide por ventanas de 1 s. Es la cifra que publican los art\u00edculos con MUSDB18. Se instala con pip la primera vez (licencia MIT).", None))
#endif // QT_CONFIG(tooltip)
        self.runSummaryLabel.setText("")
        self.runTruthButton.setText(QCoreApplication.translate("EvaluatePage", u"Evaluar", None))
        self.compareMetricLabel.setText(QCoreApplication.translate("EvaluatePage", u"Medida", None))
        self.compareTitleLabel.setText(QCoreApplication.translate("EvaluatePage", u"Todav\u00eda no hay resultados.", None))
        self.resultTabs.setTabText(self.resultTabs.indexOf(self.compareTab), QCoreApplication.translate("EvaluatePage", u"Comparativa", None))
        self.saveChartButton.setText(QCoreApplication.translate("EvaluatePage", u"Guardar imagen", None))
#if QT_CONFIG(tooltip)
        self.saveChartButton.setToolTip(QCoreApplication.translate("EvaluatePage", u"Guarda el gr\u00e1fico como imagen PNG", None))
#endif // QT_CONFIG(tooltip)
        self.resultTabs.setTabText(self.resultTabs.indexOf(self.chartTab), QCoreApplication.translate("EvaluatePage", u"Gr\u00e1ficos", None))
        self.detailBox.setTitle(QCoreApplication.translate("EvaluatePage", u"Detalle de un modelo", None))
#if QT_CONFIG(tooltip)
        self.modelResultCombo.setToolTip(QCoreApplication.translate("EvaluatePage", u"Modelo del que se ense\u00f1a el detalle", None))
#endif // QT_CONFIG(tooltip)
        self.detailQuickButton.setText(QCoreApplication.translate("EvaluatePage", u"Lectura r\u00e1pida", None))
#if QT_CONFIG(tooltip)
        self.detailQuickButton.setToolTip(QCoreApplication.translate("EvaluatePage", u"Cada medida con su rango normal y un punto de color", None))
#endif // QT_CONFIG(tooltip)
        self.detailTableButton.setText(QCoreApplication.translate("EvaluatePage", u"Tabla", None))
#if QT_CONFIG(tooltip)
        self.detailTableButton.setToolTip(QCoreApplication.translate("EvaluatePage", u"Todas las medidas de cada pista (medianas entre canciones)", None))
#endif // QT_CONFIG(tooltip)
        self.detailRawButton.setText(QCoreApplication.translate("EvaluatePage", u"Informe completo", None))
#if QT_CONFIG(tooltip)
        self.detailRawButton.setToolTip(QCoreApplication.translate("EvaluatePage", u"El informe en texto, tal como lo escribe el motor de la aplicaci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.legendLabel.setText("")
        self.disclaimerLabel.setText(QCoreApplication.translate("EvaluatePage", u"Los rangos son orientativos (modelos actuales sobre m\u00fasica tipo MUSDB18) y los algoritmos pueden necesitar m\u00e1s refinamiento.", None))
        self.resultTitleLabel.setText(QCoreApplication.translate("EvaluatePage", u"Todav\u00eda no hay resultados.", None))
        self.openFolderButton.setText(QCoreApplication.translate("EvaluatePage", u"Abrir carpeta del informe", None))
        self.backButton.setText(QCoreApplication.translate("EvaluatePage", u"Atr\u00e1s", None))
        self.nextButton.setText(QCoreApplication.translate("EvaluatePage", u"Siguiente", None))
    # retranslateUi

