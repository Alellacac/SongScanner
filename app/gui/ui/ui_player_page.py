# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'player_page.ui'
##
## Created by: Qt User Interface Compiler version 6.9.3
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QDockWidget, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QScrollArea, QSizePolicy,
    QSlider, QSpacerItem, QToolBar, QToolButton,
    QVBoxLayout, QWidget)

from app.gui.widgets.piano_roll import PianoRollWidget
from . import resources_rc

class Ui_PlayerPage(object):
    def setupUi(self, PlayerPage):
        if not PlayerPage.objectName():
            PlayerPage.setObjectName(u"PlayerPage")
        PlayerPage.resize(1551, 678)
        PlayerPage.setDockNestingEnabled(True)
        PlayerPage.setDockOptions(QMainWindow.DockOption.AllowNestedDocks|QMainWindow.DockOption.AllowTabbedDocks)
        self.actionCloseSong = QAction(PlayerPage)
        self.actionCloseSong.setObjectName(u"actionCloseSong")
        icon = QIcon()
        iconThemeName = u"x"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/x.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionCloseSong.setIcon(icon)
        self.actionResetLayout = QAction(PlayerPage)
        self.actionResetLayout.setObjectName(u"actionResetLayout")
        icon1 = QIcon()
        iconThemeName = u"layout-panel-top"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/layout-panel-top.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionResetLayout.setIcon(icon1)
        self.actionTranscribe = QAction(PlayerPage)
        self.actionTranscribe.setObjectName(u"actionTranscribe")
        icon2 = QIcon()
        iconThemeName = u"wand-sparkles"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/wand-sparkles.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionTranscribe.setIcon(icon2)
        self.actionFollowAll = QAction(PlayerPage)
        self.actionFollowAll.setObjectName(u"actionFollowAll")
        icon3 = QIcon()
        iconThemeName = u"locate-fixed"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/locate-fixed.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionFollowAll.setIcon(icon3)
        self.actionExportMidi = QAction(PlayerPage)
        self.actionExportMidi.setObjectName(u"actionExportMidi")
        icon4 = QIcon()
        iconThemeName = u"file-music"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/file-music.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionExportMidi.setIcon(icon4)
        self.actionExportRolls = QAction(PlayerPage)
        self.actionExportRolls.setObjectName(u"actionExportRolls")
        icon5 = QIcon()
        iconThemeName = u"upload"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/upload.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionExportRolls.setIcon(icon5)
        self.actionExportMix = QAction(PlayerPage)
        self.actionExportMix.setObjectName(u"actionExportMix")
        icon6 = QIcon()
        iconThemeName = u"file-audio"
        if QIcon.hasThemeIcon(iconThemeName):
            icon6 = QIcon.fromTheme(iconThemeName)
        else:
            icon6.addFile(u":/icons/file-audio.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionExportMix.setIcon(icon6)
        self.actionKeep = QAction(PlayerPage)
        self.actionKeep.setObjectName(u"actionKeep")
        icon7 = QIcon()
        iconThemeName = u"save"
        if QIcon.hasThemeIcon(iconThemeName):
            icon7 = QIcon.fromTheme(iconThemeName)
        else:
            icon7.addFile(u":/icons/save.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionKeep.setIcon(icon7)
        self.actionShowFullRoll = QAction(PlayerPage)
        self.actionShowFullRoll.setObjectName(u"actionShowFullRoll")
        icon8 = QIcon()
        iconThemeName = u"piano"
        if QIcon.hasThemeIcon(iconThemeName):
            icon8 = QIcon.fromTheme(iconThemeName)
        else:
            icon8.addFile(u":/icons/piano.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionShowFullRoll.setIcon(icon8)
        self.actionSpacer = QAction(PlayerPage)
        self.actionSpacer.setObjectName(u"actionSpacer")
        self.actionSpacer.setText(u"\u27f7 espacio")
#if QT_CONFIG(tooltip)
        self.actionSpacer.setToolTip(u"Hueco que se estira (widgets/toolbar_spacers.py): lo que va detr\u00e1s queda a la derecha")
#endif // QT_CONFIG(tooltip)
        self.actionShowMixer = QAction(PlayerPage)
        self.actionShowMixer.setObjectName(u"actionShowMixer")
        icon9 = QIcon()
        iconThemeName = u"sliders-horizontal"
        if QIcon.hasThemeIcon(iconThemeName):
            icon9 = QIcon.fromTheme(iconThemeName)
        else:
            icon9.addFile(u":/icons/sliders-horizontal.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.actionShowMixer.setIcon(icon9)
        self.actionSpacer2 = QAction(PlayerPage)
        self.actionSpacer2.setObjectName(u"actionSpacer2")
        self.actionSpacer2.setMenuRole(QAction.MenuRole.NoRole)
        self.actionSpacer3 = QAction(PlayerPage)
        self.actionSpacer3.setObjectName(u"actionSpacer3")
        self.actionSpacer3.setMenuRole(QAction.MenuRole.NoRole)
        self.playerCentral = QWidget(PlayerPage)
        self.playerCentral.setObjectName(u"playerCentral")
        self.centralLayout = QVBoxLayout(self.playerCentral)
        self.centralLayout.setSpacing(6)
        self.centralLayout.setObjectName(u"centralLayout")
        self.centralLayout.setContentsMargins(12, 8, 12, 4)
        self.songTitleLabel = QLabel(self.playerCentral)
        self.songTitleLabel.setObjectName(u"songTitleLabel")
        self.songTitleLabel.setStyleSheet(u"font-size: 15pt; font-weight: 600;")

        self.centralLayout.addWidget(self.songTitleLabel)

        self.songInfoLabel = QLabel(self.playerCentral)
        self.songInfoLabel.setObjectName(u"songInfoLabel")
        self.songInfoLabel.setProperty(u"role", u"accent")

        self.centralLayout.addWidget(self.songInfoLabel)

        self.tracksScroll = QScrollArea(self.playerCentral)
        self.tracksScroll.setObjectName(u"tracksScroll")
        self.tracksScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.tracksScroll.setWidgetResizable(True)
        self.tracksContents = QWidget()
        self.tracksContents.setObjectName(u"tracksContents")
        self.tracksContents.setGeometry(QRect(0, 0, 1147, 503))
        self.tracksLayout = QVBoxLayout(self.tracksContents)
        self.tracksLayout.setObjectName(u"tracksLayout")
        self.tracksLayout.setContentsMargins(0, 0, 0, 0)
        self.tracksScroll.setWidget(self.tracksContents)

        self.centralLayout.addWidget(self.tracksScroll)

        PlayerPage.setCentralWidget(self.playerCentral)
        self.playerToolBar = QToolBar(PlayerPage)
        self.playerToolBar.setObjectName(u"playerToolBar")
        self.playerToolBar.setMovable(False)
        self.playerToolBar.setIconSize(QSize(18, 18))
        self.playerToolBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        PlayerPage.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.playerToolBar)
        self.transportDock = QDockWidget(PlayerPage)
        self.transportDock.setObjectName(u"transportDock")
        self.transportDock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetFloatable|QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.transportContents = QWidget()
        self.transportContents.setObjectName(u"transportContents")
        self.transportLayout = QHBoxLayout(self.transportContents)
        self.transportLayout.setSpacing(8)
        self.transportLayout.setObjectName(u"transportLayout")
        self.stopButton = QToolButton(self.transportContents)
        self.stopButton.setObjectName(u"stopButton")
        icon10 = QIcon()
        iconThemeName = u"skip-back"
        if QIcon.hasThemeIcon(iconThemeName):
            icon10 = QIcon.fromTheme(iconThemeName)
        else:
            icon10.addFile(u":/icons/skip-back.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.stopButton.setIcon(icon10)
        self.stopButton.setIconSize(QSize(22, 22))

        self.transportLayout.addWidget(self.stopButton)

        self.playButton = QToolButton(self.transportContents)
        self.playButton.setObjectName(u"playButton")
        icon11 = QIcon()
        iconThemeName = u"play"
        if QIcon.hasThemeIcon(iconThemeName):
            icon11 = QIcon.fromTheme(iconThemeName)
        else:
            icon11.addFile(u":/icons/play.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.playButton.setIcon(icon11)
        self.playButton.setIconSize(QSize(28, 28))

        self.transportLayout.addWidget(self.playButton)

        self.timeLabel = QLabel(self.transportContents)
        self.timeLabel.setObjectName(u"timeLabel")
        self.timeLabel.setMinimumSize(QSize(96, 0))

        self.transportLayout.addWidget(self.timeLabel)

        self.positionSlider = QSlider(self.transportContents)
        self.positionSlider.setObjectName(u"positionSlider")
        self.positionSlider.setMaximum(1000)
        self.positionSlider.setOrientation(Qt.Orientation.Horizontal)

        self.transportLayout.addWidget(self.positionSlider)

        self.masterIcon = QLabel(self.transportContents)
        self.masterIcon.setObjectName(u"masterIcon")
        self.masterIcon.setProperty(u"themeIcon", u"volume-2")

        self.transportLayout.addWidget(self.masterIcon)

        self.masterVolumeSlider = QSlider(self.transportContents)
        self.masterVolumeSlider.setObjectName(u"masterVolumeSlider")
        self.masterVolumeSlider.setMaximumSize(QSize(140, 16777215))
        self.masterVolumeSlider.setMaximum(100)
        self.masterVolumeSlider.setValue(100)
        self.masterVolumeSlider.setOrientation(Qt.Orientation.Horizontal)

        self.transportLayout.addWidget(self.masterVolumeSlider)

        self.transportDock.setWidget(self.transportContents)
        PlayerPage.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.transportDock)
        self.mixerDock = QDockWidget(PlayerPage)
        self.mixerDock.setObjectName(u"mixerDock")
        self.mixerContents = QWidget()
        self.mixerContents.setObjectName(u"mixerContents")
        self.mixerOuterLayout = QVBoxLayout(self.mixerContents)
        self.mixerOuterLayout.setObjectName(u"mixerOuterLayout")
        self.mixerHelp = QLabel(self.mixerContents)
        self.mixerHelp.setObjectName(u"mixerHelp")
        self.mixerHelp.setWordWrap(True)
        self.mixerHelp.setProperty(u"role", u"muted")

        self.mixerOuterLayout.addWidget(self.mixerHelp)

        self.mixerLayout = QVBoxLayout()
        self.mixerLayout.setObjectName(u"mixerLayout")

        self.mixerOuterLayout.addLayout(self.mixerLayout)

        self.mixerSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.mixerOuterLayout.addItem(self.mixerSpacer)

        self.mixerDock.setWidget(self.mixerContents)
        PlayerPage.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.mixerDock)
        self.fullRollDock = QDockWidget(PlayerPage)
        self.fullRollDock.setObjectName(u"fullRollDock")
        self.fullRollContents = QWidget()
        self.fullRollContents.setObjectName(u"fullRollContents")
        self.fullRollLayout = QVBoxLayout(self.fullRollContents)
        self.fullRollLayout.setSpacing(4)
        self.fullRollLayout.setObjectName(u"fullRollLayout")
        self.fullRollLayout.setContentsMargins(6, 4, 6, 6)
        self.fullRollTools = QHBoxLayout()
        self.fullRollTools.setObjectName(u"fullRollTools")
        self.fullRollHelp = QLabel(self.fullRollContents)
        self.fullRollHelp.setObjectName(u"fullRollHelp")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.fullRollHelp.sizePolicy().hasHeightForWidth())
        self.fullRollHelp.setSizePolicy(sizePolicy)
        self.fullRollHelp.setWordWrap(True)
        self.fullRollHelp.setProperty(u"role", u"muted")

        self.fullRollTools.addWidget(self.fullRollHelp)

        self.fullRollZoomOutButton = QToolButton(self.fullRollContents)
        self.fullRollZoomOutButton.setObjectName(u"fullRollZoomOutButton")
        icon12 = QIcon()
        iconThemeName = u"zoom-out"
        if QIcon.hasThemeIcon(iconThemeName):
            icon12 = QIcon.fromTheme(iconThemeName)
        else:
            icon12.addFile(u":/icons/zoom-out.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.fullRollZoomOutButton.setIcon(icon12)

        self.fullRollTools.addWidget(self.fullRollZoomOutButton)

        self.fullRollZoomInButton = QToolButton(self.fullRollContents)
        self.fullRollZoomInButton.setObjectName(u"fullRollZoomInButton")
        icon13 = QIcon()
        iconThemeName = u"zoom-in"
        if QIcon.hasThemeIcon(iconThemeName):
            icon13 = QIcon.fromTheme(iconThemeName)
        else:
            icon13.addFile(u":/icons/zoom-in.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.fullRollZoomInButton.setIcon(icon13)

        self.fullRollTools.addWidget(self.fullRollZoomInButton)

        self.fullRollFollowButton = QToolButton(self.fullRollContents)
        self.fullRollFollowButton.setObjectName(u"fullRollFollowButton")
        self.fullRollFollowButton.setIcon(icon3)
        self.fullRollFollowButton.setCheckable(True)
        self.fullRollFollowButton.setChecked(True)
        self.fullRollFollowButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.fullRollTools.addWidget(self.fullRollFollowButton)


        self.fullRollLayout.addLayout(self.fullRollTools)

        self.fullRoll = PianoRollWidget(self.fullRollContents)
        self.fullRoll.setObjectName(u"fullRoll")

        self.fullRollLayout.addWidget(self.fullRoll)

        self.fullRollDock.setWidget(self.fullRollContents)
        PlayerPage.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.fullRollDock)

        self.playerToolBar.addAction(self.actionCloseSong)
        self.playerToolBar.addAction(self.actionSpacer)
        self.playerToolBar.addAction(self.actionResetLayout)
        self.playerToolBar.addSeparator()
        self.playerToolBar.addAction(self.actionTranscribe)
        self.playerToolBar.addSeparator()
        self.playerToolBar.addAction(self.actionFollowAll)
        self.playerToolBar.addAction(self.actionSpacer2)
        self.playerToolBar.addAction(self.actionShowMixer)
        self.playerToolBar.addSeparator()
        self.playerToolBar.addAction(self.actionShowFullRoll)
        self.playerToolBar.addAction(self.actionSpacer3)
        self.playerToolBar.addAction(self.actionExportMidi)
        self.playerToolBar.addSeparator()
        self.playerToolBar.addAction(self.actionExportRolls)
        self.playerToolBar.addSeparator()
        self.playerToolBar.addAction(self.actionExportMix)
        self.playerToolBar.addAction(self.actionKeep)
        self.playerToolBar.addSeparator()

        self.retranslateUi(PlayerPage)

        QMetaObject.connectSlotsByName(PlayerPage)
    # setupUi

    def retranslateUi(self, PlayerPage):
        PlayerPage.setWindowTitle(QCoreApplication.translate("PlayerPage", u"Reproductor", None))
        self.actionCloseSong.setText(QCoreApplication.translate("PlayerPage", u"Salir de la canci\u00f3n", None))
#if QT_CONFIG(tooltip)
        self.actionCloseSong.setToolTip(QCoreApplication.translate("PlayerPage", u"Para la m\u00fasica, cierra esta canci\u00f3n y vuelve a la lista de la biblioteca", None))
#endif // QT_CONFIG(tooltip)
        self.actionResetLayout.setText(QCoreApplication.translate("PlayerPage", u"Restablecer layout", None))
#if QT_CONFIG(tooltip)
        self.actionResetLayout.setToolTip(QCoreApplication.translate("PlayerPage", u"Vuelve a colocar todas las ventanas como al abrir la canci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.actionTranscribe.setText(QCoreApplication.translate("PlayerPage", u"Transcribir", None))
#if QT_CONFIG(tooltip)
        self.actionTranscribe.setToolTip(QCoreApplication.translate("PlayerPage", u"Transcribe a MIDI todas las pistas de esta canci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.actionFollowAll.setText(QCoreApplication.translate("PlayerPage", u"Seguir en todas", None))
#if QT_CONFIG(tooltip)
        self.actionFollowAll.setToolTip(QCoreApplication.translate("PlayerPage", u"Todos los piano rolls vuelven a seguir la canci\u00f3n", None))
#endif // QT_CONFIG(tooltip)
        self.actionExportMidi.setText(QCoreApplication.translate("PlayerPage", u"Exportar MIDI", None))
#if QT_CONFIG(tooltip)
        self.actionExportMidi.setToolTip(QCoreApplication.translate("PlayerPage", u"Guarda los MIDI de todas las pistas en la carpeta y con el nombre que elijas", None))
#endif // QT_CONFIG(tooltip)
        self.actionExportRolls.setText(QCoreApplication.translate("PlayerPage", u"Exportar piano rolls", None))
#if QT_CONFIG(tooltip)
        self.actionExportRolls.setToolTip(QCoreApplication.translate("PlayerPage", u"Copia las im\u00e1genes de piano roll (todas las pistas juntas y cada una por separado) a la carpeta que elijas", None))
#endif // QT_CONFIG(tooltip)
        self.actionExportMix.setText(QCoreApplication.translate("PlayerPage", u"Exportar mezcla", None))
#if QT_CONFIG(tooltip)
        self.actionExportMix.setToolTip(QCoreApplication.translate("PlayerPage", u"Guarda en un WAV la mezcla de las pistas que elijas (por ejemplo, bater\u00eda + guitarra)", None))
#endif // QT_CONFIG(tooltip)
        self.actionKeep.setText(QCoreApplication.translate("PlayerPage", u"Guardar en la biblioteca", None))
#if QT_CONFIG(tooltip)
        self.actionKeep.setToolTip(QCoreApplication.translate("PlayerPage", u"Esta canci\u00f3n se proces\u00f3 sin guardar: p\u00falsalo para conservarla en la biblioteca", None))
#endif // QT_CONFIG(tooltip)
        self.actionShowFullRoll.setText(QCoreApplication.translate("PlayerPage", u"Piano roll completo", None))
        self.actionShowMixer.setText(QCoreApplication.translate("PlayerPage", u"Pistas", None))
        self.actionSpacer2.setText(QCoreApplication.translate("PlayerPage", u"actionSpacer2", None))
        self.actionSpacer3.setText(QCoreApplication.translate("PlayerPage", u"actionSpacer3", None))
        self.songTitleLabel.setText(QCoreApplication.translate("PlayerPage", u"Ninguna canci\u00f3n cargada", None))
        self.songInfoLabel.setText(QCoreApplication.translate("PlayerPage", u"Abre una canci\u00f3n desde la Biblioteca.", None))
        self.playerToolBar.setWindowTitle(QCoreApplication.translate("PlayerPage", u"Opciones", None))
        self.transportDock.setWindowTitle(QCoreApplication.translate("PlayerPage", u"Reproducci\u00f3n", None))
#if QT_CONFIG(tooltip)
        self.stopButton.setToolTip(QCoreApplication.translate("PlayerPage", u"Volver al principio", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.playButton.setToolTip(QCoreApplication.translate("PlayerPage", u"Reproducir / pausar (Espacio)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(shortcut)
        self.playButton.setShortcut(QCoreApplication.translate("PlayerPage", u"Space", None))
#endif // QT_CONFIG(shortcut)
        self.timeLabel.setText(QCoreApplication.translate("PlayerPage", u"00:00 / 00:00", None))
        self.mixerDock.setWindowTitle(QCoreApplication.translate("PlayerPage", u"Pistas que escuchas", None))
        self.mixerHelp.setText(QCoreApplication.translate("PlayerPage", u"Marca las pistas que quieres o\u00edr. \u00abSolo\u00bb deja sonar \u00fanicamente esa.", None))
        self.fullRollDock.setWindowTitle(QCoreApplication.translate("PlayerPage", u"Piano roll de todas las pistas", None))
        self.fullRollHelp.setText(QCoreApplication.translate("PlayerPage", u"Cada pista de un color. Las silenciadas no se dibujan.", None))
#if QT_CONFIG(tooltip)
        self.fullRollZoomOutButton.setToolTip(QCoreApplication.translate("PlayerPage", u"Alejar (Ctrl + rueda)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.fullRollZoomInButton.setToolTip(QCoreApplication.translate("PlayerPage", u"Acercar (Ctrl + rueda)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.fullRollFollowButton.setToolTip(QCoreApplication.translate("PlayerPage", u"Seguir la canci\u00f3n: la vista avanza con la reproducci\u00f3n. Se desactiva si mueves la vista a mano; p\u00falsalo para volver a seguirla.", None))
#endif // QT_CONFIG(tooltip)
        self.fullRollFollowButton.setText(QCoreApplication.translate("PlayerPage", u"Seguir", None))
    # retranslateUi

