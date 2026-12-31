# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'options_page.ui'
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
    QFormLayout, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QSpacerItem, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget)
from . import resources_rc

class Ui_OptionsPage(object):
    def setupUi(self, OptionsPage):
        if not OptionsPage.objectName():
            OptionsPage.setObjectName(u"OptionsPage")
        self.optionsLayout = QVBoxLayout(OptionsPage)
        self.optionsLayout.setSpacing(14)
        self.optionsLayout.setObjectName(u"optionsLayout")
        self.optionsLayout.setContentsMargins(28, 24, 28, 20)
        self.titleColumn = QVBoxLayout()
        self.titleColumn.setSpacing(2)
        self.titleColumn.setObjectName(u"titleColumn")
        self.pageTitle = QLabel(OptionsPage)
        self.pageTitle.setObjectName(u"pageTitle")

        self.titleColumn.addWidget(self.pageTitle)

        self.optionsSubtitle = QLabel(OptionsPage)
        self.optionsSubtitle.setObjectName(u"optionsSubtitle")
        self.optionsSubtitle.setProperty(u"role", u"accent")
        self.optionsSubtitle.setWordWrap(True)

        self.titleColumn.addWidget(self.optionsSubtitle)


        self.optionsLayout.addLayout(self.titleColumn)

        self.optionsBody = QHBoxLayout()
        self.optionsBody.setSpacing(18)
        self.optionsBody.setObjectName(u"optionsBody")
        self.sectionNav = QFrame(OptionsPage)
        self.sectionNav.setObjectName(u"sectionNav")
        self.sectionNav.setMinimumSize(QSize(210, 0))
        self.sectionNav.setMaximumSize(QSize(240, 16777215))
        self.sectionNavLayout = QVBoxLayout(self.sectionNav)
        self.sectionNavLayout.setSpacing(6)
        self.sectionNavLayout.setObjectName(u"sectionNavLayout")
        self.sectionNavLayout.setContentsMargins(8, 8, 8, 8)
        self.languageButton = QToolButton(self.sectionNav)
        self.sectionGroup = QButtonGroup(OptionsPage)
        self.sectionGroup.setObjectName(u"sectionGroup")
        self.sectionGroup.addButton(self.languageButton)
        self.languageButton.setObjectName(u"languageButton")
        icon = QIcon()
        iconThemeName = u"languages"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/languages.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.languageButton.setIcon(icon)
        self.languageButton.setCheckable(True)
        self.languageButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.languageButton.setProperty(u"stepButton", True)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.languageButton.sizePolicy().hasHeightForWidth())
        self.languageButton.setSizePolicy(sizePolicy)
        self.languageButton.setChecked(True)

        self.sectionNavLayout.addWidget(self.languageButton)

        self.appearanceButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.appearanceButton)
        self.appearanceButton.setObjectName(u"appearanceButton")
        icon1 = QIcon()
        iconThemeName = u"palette"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/palette.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.appearanceButton.setIcon(icon1)
        self.appearanceButton.setCheckable(True)
        self.appearanceButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.appearanceButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.appearanceButton.sizePolicy().hasHeightForWidth())
        self.appearanceButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.appearanceButton)

        self.colorsButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.colorsButton)
        self.colorsButton.setObjectName(u"colorsButton")
        icon2 = QIcon()
        iconThemeName = u"swatch-book"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/swatch-book.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.colorsButton.setIcon(icon2)
        self.colorsButton.setCheckable(True)
        self.colorsButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.colorsButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.colorsButton.sizePolicy().hasHeightForWidth())
        self.colorsButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.colorsButton)

        self.audioButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.audioButton)
        self.audioButton.setObjectName(u"audioButton")
        icon3 = QIcon()
        iconThemeName = u"volume-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/volume-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.audioButton.setIcon(icon3)
        self.audioButton.setCheckable(True)
        self.audioButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.audioButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.audioButton.sizePolicy().hasHeightForWidth())
        self.audioButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.audioButton)

        self.componentsButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.componentsButton)
        self.componentsButton.setObjectName(u"componentsButton")
        icon4 = QIcon()
        iconThemeName = u"package"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/package.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.componentsButton.setIcon(icon4)
        self.componentsButton.setCheckable(True)
        self.componentsButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.componentsButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.componentsButton.sizePolicy().hasHeightForWidth())
        self.componentsButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.componentsButton)

        self.advancedButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.advancedButton)
        self.advancedButton.setObjectName(u"advancedButton")
        icon5 = QIcon()
        iconThemeName = u"settings"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/settings.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.advancedButton.setIcon(icon5)
        self.advancedButton.setCheckable(True)
        self.advancedButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advancedButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.advancedButton.sizePolicy().hasHeightForWidth())
        self.advancedButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.advancedButton)

        self.sectionNavSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.sectionNavLayout.addItem(self.sectionNavSpacer)

        self.aboutButton = QToolButton(self.sectionNav)
        self.sectionGroup.addButton(self.aboutButton)
        self.aboutButton.setObjectName(u"aboutButton")
        icon6 = QIcon()
        iconThemeName = u"info"
        if QIcon.hasThemeIcon(iconThemeName):
            icon6 = QIcon.fromTheme(iconThemeName)
        else:
            icon6.addFile(u":/icons/info.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.aboutButton.setIcon(icon6)
        self.aboutButton.setCheckable(True)
        self.aboutButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.aboutButton.setProperty(u"stepButton", True)
        sizePolicy.setHeightForWidth(self.aboutButton.sizePolicy().hasHeightForWidth())
        self.aboutButton.setSizePolicy(sizePolicy)

        self.sectionNavLayout.addWidget(self.aboutButton)


        self.optionsBody.addWidget(self.sectionNav)

        self.sectionStack = QStackedWidget(OptionsPage)
        self.sectionStack.setObjectName(u"sectionStack")
        self.languagePage = QWidget()
        self.languagePage.setObjectName(u"languagePage")
        self.languagePageLayout = QVBoxLayout(self.languagePage)
        self.languagePageLayout.setSpacing(14)
        self.languagePageLayout.setObjectName(u"languagePageLayout")
        self.languagePageLayout.setContentsMargins(8, 4, 4, 4)
        self.languagePageHeader = QHBoxLayout()
        self.languagePageHeader.setSpacing(14)
        self.languagePageHeader.setObjectName(u"languagePageHeader")
        self.languagePageIcon = QLabel(self.languagePage)
        self.languagePageIcon.setObjectName(u"languagePageIcon")
        self.languagePageIcon.setProperty(u"themeIcon", u"languages")
        self.languagePageIcon.setProperty(u"stepIcon", True)
        self.languagePageIcon.setProperty(u"themeIconSize", 30)

        self.languagePageHeader.addWidget(self.languagePageIcon)

        self.languagePageTextColumn = QVBoxLayout()
        self.languagePageTextColumn.setSpacing(2)
        self.languagePageTextColumn.setObjectName(u"languagePageTextColumn")
        self.languagePageTitle = QLabel(self.languagePage)
        self.languagePageTitle.setObjectName(u"languagePageTitle")
        self.languagePageTitle.setProperty(u"stepTitle", True)

        self.languagePageTextColumn.addWidget(self.languagePageTitle)

        self.languagePageText = QLabel(self.languagePage)
        self.languagePageText.setObjectName(u"languagePageText")
        self.languagePageText.setProperty(u"role", u"muted")
        self.languagePageText.setWordWrap(True)

        self.languagePageTextColumn.addWidget(self.languagePageText)


        self.languagePageHeader.addLayout(self.languagePageTextColumn)


        self.languagePageLayout.addLayout(self.languagePageHeader)

        self.languageBox = QGroupBox(self.languagePage)
        self.languageBox.setObjectName(u"languageBox")
        self.languageForm = QFormLayout(self.languageBox)
        self.languageForm.setObjectName(u"languageForm")
        self.languageLabel = QLabel(self.languageBox)
        self.languageLabel.setObjectName(u"languageLabel")

        self.languageForm.setWidget(0, QFormLayout.ItemRole.LabelRole, self.languageLabel)

        self.languageCombo = QComboBox(self.languageBox)
        self.languageCombo.setObjectName(u"languageCombo")

        self.languageForm.setWidget(0, QFormLayout.ItemRole.FieldRole, self.languageCombo)

        self.languageHelp = QLabel(self.languageBox)
        self.languageHelp.setObjectName(u"languageHelp")
        self.languageHelp.setWordWrap(True)
        self.languageHelp.setProperty(u"role", u"muted")

        self.languageForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.languageHelp)


        self.languagePageLayout.addWidget(self.languageBox)

        self.languagePageSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.languagePageLayout.addItem(self.languagePageSpacer)

        self.sectionStack.addWidget(self.languagePage)
        self.appearancePage = QWidget()
        self.appearancePage.setObjectName(u"appearancePage")
        self.appearancePageLayout = QVBoxLayout(self.appearancePage)
        self.appearancePageLayout.setSpacing(14)
        self.appearancePageLayout.setObjectName(u"appearancePageLayout")
        self.appearancePageLayout.setContentsMargins(8, 4, 4, 4)
        self.appearancePageHeader = QHBoxLayout()
        self.appearancePageHeader.setSpacing(14)
        self.appearancePageHeader.setObjectName(u"appearancePageHeader")
        self.appearancePageIcon = QLabel(self.appearancePage)
        self.appearancePageIcon.setObjectName(u"appearancePageIcon")
        self.appearancePageIcon.setProperty(u"themeIcon", u"palette")
        self.appearancePageIcon.setProperty(u"stepIcon", True)
        self.appearancePageIcon.setProperty(u"themeIconSize", 30)

        self.appearancePageHeader.addWidget(self.appearancePageIcon)

        self.appearancePageTextColumn = QVBoxLayout()
        self.appearancePageTextColumn.setSpacing(2)
        self.appearancePageTextColumn.setObjectName(u"appearancePageTextColumn")
        self.appearancePageTitle = QLabel(self.appearancePage)
        self.appearancePageTitle.setObjectName(u"appearancePageTitle")
        self.appearancePageTitle.setProperty(u"stepTitle", True)

        self.appearancePageTextColumn.addWidget(self.appearancePageTitle)

        self.appearancePageText = QLabel(self.appearancePage)
        self.appearancePageText.setObjectName(u"appearancePageText")
        self.appearancePageText.setProperty(u"role", u"muted")
        self.appearancePageText.setWordWrap(True)

        self.appearancePageTextColumn.addWidget(self.appearancePageText)


        self.appearancePageHeader.addLayout(self.appearancePageTextColumn)


        self.appearancePageLayout.addLayout(self.appearancePageHeader)

        self.modeBox = QGroupBox(self.appearancePage)
        self.modeBox.setObjectName(u"modeBox")
        self.modeForm = QFormLayout(self.modeBox)
        self.modeForm.setObjectName(u"modeForm")
        self.modeForm.setVerticalSpacing(10)
        self.modeForm.setLabelAlignment(Qt.AlignmentFlag.AlignLeading|Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
        self.modeLabel = QLabel(self.modeBox)
        self.modeLabel.setObjectName(u"modeLabel")

        self.modeForm.setWidget(0, QFormLayout.ItemRole.LabelRole, self.modeLabel)

        self.modeCombo = QComboBox(self.modeBox)
        self.modeCombo.setObjectName(u"modeCombo")

        self.modeForm.setWidget(0, QFormLayout.ItemRole.FieldRole, self.modeCombo)

        self.densityLabel = QLabel(self.modeBox)
        self.densityLabel.setObjectName(u"densityLabel")

        self.modeForm.setWidget(1, QFormLayout.ItemRole.LabelRole, self.densityLabel)

        self.densityCombo = QComboBox(self.modeBox)
        self.densityCombo.setObjectName(u"densityCombo")

        self.modeForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.densityCombo)

        self.backgroundLabel = QLabel(self.modeBox)
        self.backgroundLabel.setObjectName(u"backgroundLabel")

        self.modeForm.setWidget(2, QFormLayout.ItemRole.LabelRole, self.backgroundLabel)

        self.backgroundCheck = QCheckBox(self.modeBox)
        self.backgroundCheck.setObjectName(u"backgroundCheck")

        self.modeForm.setWidget(2, QFormLayout.ItemRole.FieldRole, self.backgroundCheck)


        self.appearancePageLayout.addWidget(self.modeBox)

        self.appearancePageSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.appearancePageLayout.addItem(self.appearancePageSpacer)

        self.sectionStack.addWidget(self.appearancePage)
        self.colorsPage = QWidget()
        self.colorsPage.setObjectName(u"colorsPage")
        self.colorsPageLayout = QVBoxLayout(self.colorsPage)
        self.colorsPageLayout.setSpacing(14)
        self.colorsPageLayout.setObjectName(u"colorsPageLayout")
        self.colorsPageLayout.setContentsMargins(8, 4, 4, 4)
        self.colorsPageHeader = QHBoxLayout()
        self.colorsPageHeader.setSpacing(14)
        self.colorsPageHeader.setObjectName(u"colorsPageHeader")
        self.colorsPageIcon = QLabel(self.colorsPage)
        self.colorsPageIcon.setObjectName(u"colorsPageIcon")
        self.colorsPageIcon.setProperty(u"themeIcon", u"swatch-book")
        self.colorsPageIcon.setProperty(u"stepIcon", True)
        self.colorsPageIcon.setProperty(u"themeIconSize", 30)

        self.colorsPageHeader.addWidget(self.colorsPageIcon)

        self.colorsPageTextColumn = QVBoxLayout()
        self.colorsPageTextColumn.setSpacing(2)
        self.colorsPageTextColumn.setObjectName(u"colorsPageTextColumn")
        self.colorsPageTitle = QLabel(self.colorsPage)
        self.colorsPageTitle.setObjectName(u"colorsPageTitle")
        self.colorsPageTitle.setProperty(u"stepTitle", True)

        self.colorsPageTextColumn.addWidget(self.colorsPageTitle)

        self.colorsPageText = QLabel(self.colorsPage)
        self.colorsPageText.setObjectName(u"colorsPageText")
        self.colorsPageText.setProperty(u"role", u"muted")
        self.colorsPageText.setWordWrap(True)

        self.colorsPageTextColumn.addWidget(self.colorsPageText)


        self.colorsPageHeader.addLayout(self.colorsPageTextColumn)


        self.colorsPageLayout.addLayout(self.colorsPageHeader)

        self.colorsBox = QGroupBox(self.colorsPage)
        self.colorsBox.setObjectName(u"colorsBox")
        self.colorsBoxLayout = QVBoxLayout(self.colorsBox)
        self.colorsBoxLayout.setObjectName(u"colorsBoxLayout")
        self.colorsHelp = QLabel(self.colorsBox)
        self.colorsHelp.setObjectName(u"colorsHelp")
        self.colorsHelp.setWordWrap(True)
        self.colorsHelp.setProperty(u"role", u"muted")

        self.colorsBoxLayout.addWidget(self.colorsHelp)

        self.colorsGrid = QGridLayout()
        self.colorsGrid.setObjectName(u"colorsGrid")
        self.colorsGrid.setHorizontalSpacing(16)

        self.colorsBoxLayout.addLayout(self.colorsGrid)

        self.colorsButtons = QHBoxLayout()
        self.colorsButtons.setObjectName(u"colorsButtons")
        self.colorsSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.colorsButtons.addItem(self.colorsSpacer)

        self.resetColorsButton = QPushButton(self.colorsBox)
        self.resetColorsButton.setObjectName(u"resetColorsButton")
        icon7 = QIcon()
        iconThemeName = u"rotate-ccw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon7 = QIcon.fromTheme(iconThemeName)
        else:
            icon7.addFile(u":/icons/rotate-ccw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.resetColorsButton.setIcon(icon7)

        self.colorsButtons.addWidget(self.resetColorsButton)


        self.colorsBoxLayout.addLayout(self.colorsButtons)


        self.colorsPageLayout.addWidget(self.colorsBox)

        self.colorsPageSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.colorsPageLayout.addItem(self.colorsPageSpacer)

        self.sectionStack.addWidget(self.colorsPage)
        self.audioPage = QWidget()
        self.audioPage.setObjectName(u"audioPage")
        self.audioPageLayout = QVBoxLayout(self.audioPage)
        self.audioPageLayout.setSpacing(14)
        self.audioPageLayout.setObjectName(u"audioPageLayout")
        self.audioPageLayout.setContentsMargins(8, 4, 4, 4)
        self.audioPageHeader = QHBoxLayout()
        self.audioPageHeader.setSpacing(14)
        self.audioPageHeader.setObjectName(u"audioPageHeader")
        self.audioPageIcon = QLabel(self.audioPage)
        self.audioPageIcon.setObjectName(u"audioPageIcon")
        self.audioPageIcon.setProperty(u"themeIcon", u"volume-2")
        self.audioPageIcon.setProperty(u"stepIcon", True)
        self.audioPageIcon.setProperty(u"themeIconSize", 30)

        self.audioPageHeader.addWidget(self.audioPageIcon)

        self.audioPageTextColumn = QVBoxLayout()
        self.audioPageTextColumn.setSpacing(2)
        self.audioPageTextColumn.setObjectName(u"audioPageTextColumn")
        self.audioPageTitle = QLabel(self.audioPage)
        self.audioPageTitle.setObjectName(u"audioPageTitle")
        self.audioPageTitle.setProperty(u"stepTitle", True)

        self.audioPageTextColumn.addWidget(self.audioPageTitle)

        self.audioPageText = QLabel(self.audioPage)
        self.audioPageText.setObjectName(u"audioPageText")
        self.audioPageText.setProperty(u"role", u"muted")
        self.audioPageText.setWordWrap(True)

        self.audioPageTextColumn.addWidget(self.audioPageText)


        self.audioPageHeader.addLayout(self.audioPageTextColumn)


        self.audioPageLayout.addLayout(self.audioPageHeader)

        self.audioBox = QGroupBox(self.audioPage)
        self.audioBox.setObjectName(u"audioBox")
        self.audioForm = QFormLayout(self.audioBox)
        self.audioForm.setSpacing(10)
        self.audioForm.setObjectName(u"audioForm")
        self.outputLabel = QLabel(self.audioBox)
        self.outputLabel.setObjectName(u"outputLabel")

        self.audioForm.setWidget(0, QFormLayout.ItemRole.LabelRole, self.outputLabel)

        self.outputRow = QHBoxLayout()
        self.outputRow.setSpacing(8)
        self.outputRow.setObjectName(u"outputRow")
        self.outputCombo = QComboBox(self.audioBox)
        self.outputCombo.setObjectName(u"outputCombo")

        self.outputRow.addWidget(self.outputCombo)

        self.refreshOutputsButton = QPushButton(self.audioBox)
        self.refreshOutputsButton.setObjectName(u"refreshOutputsButton")
        icon8 = QIcon()
        iconThemeName = u"refresh-cw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon8 = QIcon.fromTheme(iconThemeName)
        else:
            icon8.addFile(u":/icons/refresh-cw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.refreshOutputsButton.setIcon(icon8)

        self.outputRow.addWidget(self.refreshOutputsButton)


        self.audioForm.setLayout(0, QFormLayout.ItemRole.FieldRole, self.outputRow)

        self.outputInfoLabel = QLabel(self.audioBox)
        self.outputInfoLabel.setObjectName(u"outputInfoLabel")
        self.outputInfoLabel.setProperty(u"role", u"muted")
        self.outputInfoLabel.setWordWrap(True)

        self.audioForm.setWidget(1, QFormLayout.ItemRole.FieldRole, self.outputInfoLabel)


        self.audioPageLayout.addWidget(self.audioBox)

        self.audioPageSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.audioPageLayout.addItem(self.audioPageSpacer)

        self.sectionStack.addWidget(self.audioPage)
        self.componentsPage = QWidget()
        self.componentsPage.setObjectName(u"componentsPage")
        self.componentsPageLayout = QVBoxLayout(self.componentsPage)
        self.componentsPageLayout.setSpacing(14)
        self.componentsPageLayout.setObjectName(u"componentsPageLayout")
        self.componentsPageLayout.setContentsMargins(8, 4, 4, 4)
        self.componentsPageHeader = QHBoxLayout()
        self.componentsPageHeader.setSpacing(14)
        self.componentsPageHeader.setObjectName(u"componentsPageHeader")
        self.componentsPageIcon = QLabel(self.componentsPage)
        self.componentsPageIcon.setObjectName(u"componentsPageIcon")
        self.componentsPageIcon.setProperty(u"themeIcon", u"package")
        self.componentsPageIcon.setProperty(u"stepIcon", True)
        self.componentsPageIcon.setProperty(u"themeIconSize", 30)

        self.componentsPageHeader.addWidget(self.componentsPageIcon)

        self.componentsPageTextColumn = QVBoxLayout()
        self.componentsPageTextColumn.setSpacing(2)
        self.componentsPageTextColumn.setObjectName(u"componentsPageTextColumn")
        self.componentsPageTitle = QLabel(self.componentsPage)
        self.componentsPageTitle.setObjectName(u"componentsPageTitle")
        self.componentsPageTitle.setProperty(u"stepTitle", True)

        self.componentsPageTextColumn.addWidget(self.componentsPageTitle)

        self.componentsPageText = QLabel(self.componentsPage)
        self.componentsPageText.setObjectName(u"componentsPageText")
        self.componentsPageText.setProperty(u"role", u"muted")
        self.componentsPageText.setWordWrap(True)

        self.componentsPageTextColumn.addWidget(self.componentsPageText)


        self.componentsPageHeader.addLayout(self.componentsPageTextColumn)


        self.componentsPageLayout.addLayout(self.componentsPageHeader)

        self.downloadsBox = QGroupBox(self.componentsPage)
        self.downloadsBox.setObjectName(u"downloadsBox")
        self.downloadsBoxLayout = QVBoxLayout(self.downloadsBox)
        self.downloadsBoxLayout.setObjectName(u"downloadsBoxLayout")
        self.downloadsScroll = QScrollArea(self.downloadsBox)
        self.downloadsScroll.setObjectName(u"downloadsScroll")
        self.downloadsScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.downloadsScroll.setWidgetResizable(True)
        self.downloadsContents = QWidget()
        self.downloadsContents.setObjectName(u"downloadsContents")
        self.downloadsContents.setGeometry(QRect(0, 0, 700, 300))
        self.downloadsGrid = QGridLayout(self.downloadsContents)
        self.downloadsGrid.setObjectName(u"downloadsGrid")
        self.downloadsGrid.setHorizontalSpacing(14)
        self.downloadsGrid.setVerticalSpacing(8)
        self.downloadsScroll.setWidget(self.downloadsContents)

        self.downloadsBoxLayout.addWidget(self.downloadsScroll)

        self.downloadsNote = QLabel(self.downloadsBox)
        self.downloadsNote.setObjectName(u"downloadsNote")
        self.downloadsNote.setProperty(u"role", u"muted")
        self.downloadsNote.setWordWrap(True)

        self.downloadsBoxLayout.addWidget(self.downloadsNote)


        self.componentsPageLayout.addWidget(self.downloadsBox)

        self.uninstallBox = QGroupBox(self.componentsPage)
        self.uninstallBox.setObjectName(u"uninstallBox")
        self.uninstallBoxLayout = QHBoxLayout(self.uninstallBox)
        self.uninstallBoxLayout.setSpacing(14)
        self.uninstallBoxLayout.setObjectName(u"uninstallBoxLayout")
        self.uninstallText = QLabel(self.uninstallBox)
        self.uninstallText.setObjectName(u"uninstallText")
        self.uninstallText.setWordWrap(True)

        self.uninstallBoxLayout.addWidget(self.uninstallText)

        self.uninstallButton = QPushButton(self.uninstallBox)
        self.uninstallButton.setObjectName(u"uninstallButton")
        icon9 = QIcon()
        iconThemeName = u"trash-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon9 = QIcon.fromTheme(iconThemeName)
        else:
            icon9.addFile(u":/icons/trash-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.uninstallButton.setIcon(icon9)
        self.uninstallButton.setProperty(u"class", u"danger")

        self.uninstallBoxLayout.addWidget(self.uninstallButton)

        self.uninstallBoxLayout.setStretch(0, 1)

        self.componentsPageLayout.addWidget(self.uninstallBox)

        self.sectionStack.addWidget(self.componentsPage)
        self.advancedPage = QWidget()
        self.advancedPage.setObjectName(u"advancedPage")
        self.advancedPageLayout = QVBoxLayout(self.advancedPage)
        self.advancedPageLayout.setSpacing(14)
        self.advancedPageLayout.setObjectName(u"advancedPageLayout")
        self.advancedPageLayout.setContentsMargins(8, 4, 4, 4)
        self.advancedPageHeader = QHBoxLayout()
        self.advancedPageHeader.setSpacing(14)
        self.advancedPageHeader.setObjectName(u"advancedPageHeader")
        self.advancedPageIcon = QLabel(self.advancedPage)
        self.advancedPageIcon.setObjectName(u"advancedPageIcon")
        self.advancedPageIcon.setProperty(u"themeIcon", u"settings")
        self.advancedPageIcon.setProperty(u"stepIcon", True)
        self.advancedPageIcon.setProperty(u"themeIconSize", 30)

        self.advancedPageHeader.addWidget(self.advancedPageIcon)

        self.advancedPageTextColumn = QVBoxLayout()
        self.advancedPageTextColumn.setSpacing(2)
        self.advancedPageTextColumn.setObjectName(u"advancedPageTextColumn")
        self.advancedPageTitle = QLabel(self.advancedPage)
        self.advancedPageTitle.setObjectName(u"advancedPageTitle")
        self.advancedPageTitle.setProperty(u"stepTitle", True)

        self.advancedPageTextColumn.addWidget(self.advancedPageTitle)

        self.advancedPageText = QLabel(self.advancedPage)
        self.advancedPageText.setObjectName(u"advancedPageText")
        self.advancedPageText.setProperty(u"role", u"muted")
        self.advancedPageText.setWordWrap(True)

        self.advancedPageTextColumn.addWidget(self.advancedPageText)


        self.advancedPageHeader.addLayout(self.advancedPageTextColumn)


        self.advancedPageLayout.addLayout(self.advancedPageHeader)

        self.envPathLabel = QLabel(self.advancedPage)
        self.envPathLabel.setObjectName(u"envPathLabel")
        self.envPathLabel.setWordWrap(True)
        self.envPathLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.envPathLabel.setProperty(u"role", u"muted")

        self.advancedPageLayout.addWidget(self.envPathLabel)

        self.envScroll = QScrollArea(self.advancedPage)
        self.envScroll.setObjectName(u"envScroll")
        self.envScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.envScroll.setWidgetResizable(True)
        self.envContents = QWidget()
        self.envContents.setObjectName(u"envContents")
        self.envContents.setGeometry(QRect(0, 0, 800, 400))
        self.envLayout = QVBoxLayout(self.envContents)
        self.envLayout.setObjectName(u"envLayout")
        self.envScroll.setWidget(self.envContents)

        self.advancedPageLayout.addWidget(self.envScroll)

        self.envButtons = QHBoxLayout()
        self.envButtons.setObjectName(u"envButtons")
        self.resetEnvButton = QPushButton(self.advancedPage)
        self.resetEnvButton.setObjectName(u"resetEnvButton")
        self.resetEnvButton.setIcon(icon7)
        self.resetEnvButton.setProperty(u"class", u"danger")

        self.envButtons.addWidget(self.resetEnvButton)

        self.openEnvFolderButton = QPushButton(self.advancedPage)
        self.openEnvFolderButton.setObjectName(u"openEnvFolderButton")
        icon10 = QIcon()
        iconThemeName = u"folder-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon10 = QIcon.fromTheme(iconThemeName)
        else:
            icon10.addFile(u":/icons/folder-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.openEnvFolderButton.setIcon(icon10)

        self.envButtons.addWidget(self.openEnvFolderButton)

        self.envSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.envButtons.addItem(self.envSpacer)

        self.reloadEnvButton = QPushButton(self.advancedPage)
        self.reloadEnvButton.setObjectName(u"reloadEnvButton")
        self.reloadEnvButton.setIcon(icon8)

        self.envButtons.addWidget(self.reloadEnvButton)

        self.saveEnvButton = QPushButton(self.advancedPage)
        self.saveEnvButton.setObjectName(u"saveEnvButton")
        icon11 = QIcon()
        iconThemeName = u"save"
        if QIcon.hasThemeIcon(iconThemeName):
            icon11 = QIcon.fromTheme(iconThemeName)
        else:
            icon11.addFile(u":/icons/save.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.saveEnvButton.setIcon(icon11)
        self.saveEnvButton.setProperty(u"accent", True)

        self.envButtons.addWidget(self.saveEnvButton)


        self.advancedPageLayout.addLayout(self.envButtons)

        self.sectionStack.addWidget(self.advancedPage)
        self.aboutPage = QWidget()
        self.aboutPage.setObjectName(u"aboutPage")
        self.aboutPageLayout = QVBoxLayout(self.aboutPage)
        self.aboutPageLayout.setSpacing(14)
        self.aboutPageLayout.setObjectName(u"aboutPageLayout")
        self.aboutPageLayout.setContentsMargins(8, 4, 4, 4)
        self.aboutPageHeader = QHBoxLayout()
        self.aboutPageHeader.setSpacing(14)
        self.aboutPageHeader.setObjectName(u"aboutPageHeader")
        self.aboutPageIcon = QLabel(self.aboutPage)
        self.aboutPageIcon.setObjectName(u"aboutPageIcon")
        self.aboutPageIcon.setProperty(u"themeIcon", u"info")
        self.aboutPageIcon.setProperty(u"stepIcon", True)
        self.aboutPageIcon.setProperty(u"themeIconSize", 30)

        self.aboutPageHeader.addWidget(self.aboutPageIcon)

        self.aboutPageTextColumn = QVBoxLayout()
        self.aboutPageTextColumn.setSpacing(2)
        self.aboutPageTextColumn.setObjectName(u"aboutPageTextColumn")
        self.aboutPageTitle = QLabel(self.aboutPage)
        self.aboutPageTitle.setObjectName(u"aboutPageTitle")
        self.aboutPageTitle.setProperty(u"stepTitle", True)

        self.aboutPageTextColumn.addWidget(self.aboutPageTitle)

        self.versionLabel = QLabel(self.aboutPage)
        self.versionLabel.setObjectName(u"versionLabel")
        self.versionLabel.setText(u"SongScanner")
        self.versionLabel.setProperty(u"role", u"muted")
        self.versionLabel.setWordWrap(True)

        self.aboutPageTextColumn.addWidget(self.versionLabel)


        self.aboutPageHeader.addLayout(self.aboutPageTextColumn)


        self.aboutPageLayout.addLayout(self.aboutPageHeader)

        self.licenseBox = QGroupBox(self.aboutPage)
        self.licenseBox.setObjectName(u"licenseBox")
        self.licenseBoxLayout = QVBoxLayout(self.licenseBox)
        self.licenseBoxLayout.setSpacing(10)
        self.licenseBoxLayout.setObjectName(u"licenseBoxLayout")
        self.licenseText = QLabel(self.licenseBox)
        self.licenseText.setObjectName(u"licenseText")
        self.licenseText.setWordWrap(True)
        self.licenseText.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)

        self.licenseBoxLayout.addWidget(self.licenseText)

        self.thirdPartyText = QLabel(self.licenseBox)
        self.thirdPartyText.setObjectName(u"thirdPartyText")
        self.thirdPartyText.setProperty(u"role", u"muted")
        self.thirdPartyText.setWordWrap(True)
        self.thirdPartyText.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)

        self.licenseBoxLayout.addWidget(self.thirdPartyText)

        self.weightsText = QLabel(self.licenseBox)
        self.weightsText.setObjectName(u"weightsText")
        self.weightsText.setProperty(u"role", u"muted")
        self.weightsText.setWordWrap(True)
        self.weightsText.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)

        self.licenseBoxLayout.addWidget(self.weightsText)

        self.licenseButtons = QHBoxLayout()
        self.licenseButtons.setSpacing(8)
        self.licenseButtons.setObjectName(u"licenseButtons")
        self.thirdPartyButton = QPushButton(self.licenseBox)
        self.thirdPartyButton.setObjectName(u"thirdPartyButton")
        icon12 = QIcon()
        iconThemeName = u"file-text"
        if QIcon.hasThemeIcon(iconThemeName):
            icon12 = QIcon.fromTheme(iconThemeName)
        else:
            icon12.addFile(u":/icons/file-text.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.thirdPartyButton.setIcon(icon12)

        self.licenseButtons.addWidget(self.thirdPartyButton)

        self.licenseButton = QPushButton(self.licenseBox)
        self.licenseButton.setObjectName(u"licenseButton")
        icon13 = QIcon()
        iconThemeName = u"book-open"
        if QIcon.hasThemeIcon(iconThemeName):
            icon13 = QIcon.fromTheme(iconThemeName)
        else:
            icon13.addFile(u":/icons/book-open.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.licenseButton.setIcon(icon13)

        self.licenseButtons.addWidget(self.licenseButton)

        self.openLicensesButton = QPushButton(self.licenseBox)
        self.openLicensesButton.setObjectName(u"openLicensesButton")
        self.openLicensesButton.setIcon(icon10)

        self.licenseButtons.addWidget(self.openLicensesButton)

        self.licenseButtonsSpacer = QSpacerItem(10, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.licenseButtons.addItem(self.licenseButtonsSpacer)


        self.licenseBoxLayout.addLayout(self.licenseButtons)


        self.aboutPageLayout.addWidget(self.licenseBox)

        self.componentsBox = QGroupBox(self.aboutPage)
        self.componentsBox.setObjectName(u"componentsBox")
        self.componentsBoxLayout = QVBoxLayout(self.componentsBox)
        self.componentsBoxLayout.setObjectName(u"componentsBoxLayout")
        self.componentsLabel = QLabel(self.componentsBox)
        self.componentsLabel.setObjectName(u"componentsLabel")
        self.componentsLabel.setText(u"\u2014")
        self.componentsLabel.setWordWrap(True)
        self.componentsLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)

        self.componentsBoxLayout.addWidget(self.componentsLabel)


        self.aboutPageLayout.addWidget(self.componentsBox)

        self.aboutPageSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.aboutPageLayout.addItem(self.aboutPageSpacer)

        self.sectionStack.addWidget(self.aboutPage)

        self.optionsBody.addWidget(self.sectionStack)


        self.optionsLayout.addLayout(self.optionsBody)


        self.retranslateUi(OptionsPage)

        QMetaObject.connectSlotsByName(OptionsPage)
    # setupUi

    def retranslateUi(self, OptionsPage):
        OptionsPage.setWindowTitle(QCoreApplication.translate("OptionsPage", u"Opciones", None))
        self.pageTitle.setText(QCoreApplication.translate("OptionsPage", u"Opciones", None))
        self.optionsSubtitle.setText(QCoreApplication.translate("OptionsPage", u"Elige una secci\u00f3n a la izquierda. Los cambios de idioma, tema y colores se ven al momento.", None))
        self.languageButton.setText(QCoreApplication.translate("OptionsPage", u"Idioma", None))
        self.appearanceButton.setText(QCoreApplication.translate("OptionsPage", u"Apariencia", None))
        self.colorsButton.setText(QCoreApplication.translate("OptionsPage", u"Colores", None))
        self.audioButton.setText(QCoreApplication.translate("OptionsPage", u"Audio", None))
        self.componentsButton.setText(QCoreApplication.translate("OptionsPage", u"Componentes", None))
        self.advancedButton.setText(QCoreApplication.translate("OptionsPage", u"Avanzado (.env)", None))
        self.aboutButton.setText(QCoreApplication.translate("OptionsPage", u"Acerca de", None))
        self.languagePageTitle.setText(QCoreApplication.translate("OptionsPage", u"Idioma", None))
        self.languagePageText.setText(QCoreApplication.translate("OptionsPage", u"El idioma de men\u00fas y botones. \u00abAutom\u00e1tico\u00bb usa el del sistema si est\u00e1 disponible.", None))
        self.languageLabel.setText(QCoreApplication.translate("OptionsPage", u"Idioma de la interfaz", None))
        self.languageHelp.setText(QCoreApplication.translate("OptionsPage", u"Se aplica al momento y se guarda en el .env (SONGSCANNER_LANGUAGE). Algunos mensajes que vienen del motor de la aplicaci\u00f3n (progreso, informes) siguen en espa\u00f1ol.", None))
        self.appearancePageTitle.setText(QCoreApplication.translate("OptionsPage", u"Apariencia", None))
        self.appearancePageText.setText(QCoreApplication.translate("OptionsPage", u"Modo claro u oscuro, lo apretado que va todo y el fondo animado.", None))
        self.modeLabel.setText(QCoreApplication.translate("OptionsPage", u"Modo", None))
        self.densityLabel.setText(QCoreApplication.translate("OptionsPage", u"Densidad", None))
        self.backgroundLabel.setText(QCoreApplication.translate("OptionsPage", u"Fondo", None))
        self.backgroundCheck.setText(QCoreApplication.translate("OptionsPage", u"Fondo animado (puntos que se conectan al acercar el rat\u00f3n)", None))
#if QT_CONFIG(tooltip)
        self.backgroundCheck.setToolTip(QCoreApplication.translate("OptionsPage", u"Se detiene solo en el reproductor y cuando la ventana no est\u00e1 activa.", None))
#endif // QT_CONFIG(tooltip)
        self.colorsPageTitle.setText(QCoreApplication.translate("OptionsPage", u"Colores", None))
        self.colorsPageText.setText(QCoreApplication.translate("OptionsPage", u"Cada modo (claro y oscuro) guarda sus colores. Pulsa uno para cambiarlo; \u00abRestaurar colores\u00bb vuelve a los de serie.", None))
        self.colorsHelp.setText(QCoreApplication.translate("OptionsPage", u"Pulsa un color para cambiarlo. Los cambios se ven al momento y se guardan para este modo. Los colores por defecto est\u00e1n en app/gui/theme_config.py.", None))
        self.resetColorsButton.setText(QCoreApplication.translate("OptionsPage", u"Restaurar colores", None))
        self.audioPageTitle.setText(QCoreApplication.translate("OptionsPage", u"Audio", None))
        self.audioPageText.setText(QCoreApplication.translate("OptionsPage", u"Por d\u00f3nde suena la m\u00fasica. \u00abPredeterminada del sistema\u00bb sigue al dispositivo que tengas elegido en Windows.", None))
        self.outputLabel.setText(QCoreApplication.translate("OptionsPage", u"Salida", None))
#if QT_CONFIG(tooltip)
        self.outputCombo.setToolTip(QCoreApplication.translate("OptionsPage", u"Altavoces, auriculares o tarjeta de sonido por donde suena la m\u00fasica", None))
#endif // QT_CONFIG(tooltip)
        self.refreshOutputsButton.setText(QCoreApplication.translate("OptionsPage", u"Actualizar", None))
#if QT_CONFIG(tooltip)
        self.refreshOutputsButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Vuelve a buscar dispositivos (por ejemplo, si acabas de conectar unos auriculares)", None))
#endif // QT_CONFIG(tooltip)
        self.outputInfoLabel.setText(QCoreApplication.translate("OptionsPage", u"El cambio se aplica al momento, tambi\u00e9n si est\u00e1 sonando.", None))
        self.componentsPageTitle.setText(QCoreApplication.translate("OptionsPage", u"Componentes", None))
        self.componentsPageText.setText(QCoreApplication.translate("OptionsPage", u"Modelos y archivos que SongScanner descarga cuando hacen falta. Desc\u00e1rgalos ahora para usarlos sin conexi\u00f3n, o b\u00f3rralos para liberar espacio: se volver\u00e1n a pedir al usarlos.", None))
        self.downloadsBox.setTitle(QCoreApplication.translate("OptionsPage", u"Descargas bajo demanda", None))
        self.downloadsNote.setText(QCoreApplication.translate("OptionsPage", u"Lo que se instala con SongScanner (Basic Pitch y su modelo, PyTorch, music21\u2026) forma parte de la aplicaci\u00f3n y no aparece aqu\u00ed.", None))
        self.uninstallBox.setTitle(QCoreApplication.translate("OptionsPage", u"Desinstalar SongScanner", None))
        self.uninstallText.setText(QCoreApplication.translate("OptionsPage", u"Borra la carpeta de SongScanner con todo lo que contiene: la aplicaci\u00f3n, los modelos y las canciones guardadas. Antes podr\u00e1s exportar tus canciones.", None))
        self.uninstallButton.setText(QCoreApplication.translate("OptionsPage", u"Desinstalar\u2026", None))
        self.advancedPageTitle.setText(QCoreApplication.translate("OptionsPage", u"Avanzado", None))
        self.advancedPageText.setText(QCoreApplication.translate("OptionsPage", u"Configuraci\u00f3n del archivo .env (carpetas, modelos, registro\u2026). Pensado para quien sabe lo que toca: los cambios se aplican al reiniciar.", None))
        self.envPathLabel.setText("")
#if QT_CONFIG(tooltip)
        self.resetEnvButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Sustituye el .env por una copia de .env.example", None))
#endif // QT_CONFIG(tooltip)
        self.resetEnvButton.setText(QCoreApplication.translate("OptionsPage", u"Restablecer (.env.example)", None))
        self.openEnvFolderButton.setText(QCoreApplication.translate("OptionsPage", u"Abrir carpeta", None))
#if QT_CONFIG(tooltip)
        self.reloadEnvButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Descarta los cambios sin guardar", None))
#endif // QT_CONFIG(tooltip)
        self.reloadEnvButton.setText(QCoreApplication.translate("OptionsPage", u"Descartar cambios", None))
        self.saveEnvButton.setText(QCoreApplication.translate("OptionsPage", u"Guardar", None))
        self.aboutPageTitle.setText(QCoreApplication.translate("OptionsPage", u"Acerca de SongScanner", None))
        self.licenseBox.setTitle(QCoreApplication.translate("OptionsPage", u"Licencia", None))
        self.licenseText.setText(QCoreApplication.translate("OptionsPage", u"SongScanner es software libre bajo la licencia Apache 2.0. \u00a9 2026 \u00c0lex Llamas C\u00e1ceres.", None))
        self.thirdPartyText.setText(QCoreApplication.translate("OptionsPage", u"Usa componentes de otras personas (Qt y PySide6, FFmpeg, Basic Pitch, PyTorch, los iconos Lucide\u2026), cada uno con su licencia. La lista completa, con lo que se hace para cumplir cada una, est\u00e1 en \u00abLicencias de terceros\u00bb.", None))
        self.weightsText.setText(QCoreApplication.translate("OptionsPage", u"Los modelos de los separadores, FluidSynth y el SoundFont no vienen con el programa: se descargan de su web oficial la primera vez que los usas (siempre se pregunta antes) y tienen sus propias condiciones.", None))
        self.thirdPartyButton.setText(QCoreApplication.translate("OptionsPage", u"Licencias de terceros", None))
#if QT_CONFIG(tooltip)
        self.thirdPartyButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Abre la lista de componentes de terceros y sus licencias", None))
#endif // QT_CONFIG(tooltip)
        self.licenseButton.setText(QCoreApplication.translate("OptionsPage", u"Licencia de SongScanner", None))
#if QT_CONFIG(tooltip)
        self.licenseButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Abre el texto de la licencia Apache 2.0", None))
#endif // QT_CONFIG(tooltip)
        self.openLicensesButton.setText(QCoreApplication.translate("OptionsPage", u"Abrir carpeta de licencias", None))
#if QT_CONFIG(tooltip)
        self.openLicensesButton.setToolTip(QCoreApplication.translate("OptionsPage", u"Abre la carpeta con el texto completo de todas las licencias", None))
#endif // QT_CONFIG(tooltip)
        self.componentsBox.setTitle(QCoreApplication.translate("OptionsPage", u"Qu\u00e9 incluye esta versi\u00f3n", None))
    # retranslateUi

