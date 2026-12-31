# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'track_panel.ui'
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
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFrame,
    QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
    QSlider, QSpacerItem, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget)

from app.gui.widgets.piano_roll import PianoRollWidget
from app.gui.widgets.waveform import WaveformWidget
from . import resources_rc

class Ui_TrackPanel(object):
    def setupUi(self, TrackPanel):
        if not TrackPanel.objectName():
            TrackPanel.setObjectName(u"TrackPanel")
        TrackPanel.resize(900, 210)
        TrackPanel.setMinimumSize(QSize(0, 190))
        self.trackLayout = QHBoxLayout(TrackPanel)
        self.trackLayout.setSpacing(0)
        self.trackLayout.setObjectName(u"trackLayout")
        self.trackLayout.setContentsMargins(0, 0, 0, 0)
        self.trackControls = QFrame(TrackPanel)
        self.trackControls.setObjectName(u"trackControls")
        self.trackControls.setMinimumSize(QSize(250, 0))
        self.trackControls.setMaximumSize(QSize(250, 16777215))
        self.controlsLayout = QVBoxLayout(self.trackControls)
        self.controlsLayout.setSpacing(6)
        self.controlsLayout.setObjectName(u"controlsLayout")
        self.nameRow = QHBoxLayout()
        self.nameRow.setObjectName(u"nameRow")
        self.trackIcon = QLabel(self.trackControls)
        self.trackIcon.setObjectName(u"trackIcon")
        self.trackIcon.setProperty(u"themeIcon", u"music")

        self.nameRow.addWidget(self.trackIcon)

        self.trackName = QLabel(self.trackControls)
        self.trackName.setObjectName(u"trackName")

        self.nameRow.addWidget(self.trackName)

        self.nameSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.nameRow.addItem(self.nameSpacer)

        self.muteButton = QToolButton(self.trackControls)
        self.muteButton.setObjectName(u"muteButton")
        icon = QIcon()
        iconThemeName = u"volume-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/volume-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.muteButton.setIcon(icon)
        self.muteButton.setCheckable(True)

        self.nameRow.addWidget(self.muteButton)

        self.soloButton = QToolButton(self.trackControls)
        self.soloButton.setObjectName(u"soloButton")
        icon1 = QIcon()
        iconThemeName = u"headphones"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/headphones.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.soloButton.setIcon(icon1)
        self.soloButton.setCheckable(True)

        self.nameRow.addWidget(self.soloButton)

        self.duplicateButton = QToolButton(self.trackControls)
        self.duplicateButton.setObjectName(u"duplicateButton")
        icon2 = QIcon()
        iconThemeName = u"copy"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/copy.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.duplicateButton.setIcon(icon2)

        self.nameRow.addWidget(self.duplicateButton)

        self.removeCopyButton = QToolButton(self.trackControls)
        self.removeCopyButton.setObjectName(u"removeCopyButton")
        icon3 = QIcon()
        iconThemeName = u"x"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/x.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.removeCopyButton.setIcon(icon3)

        self.nameRow.addWidget(self.removeCopyButton)


        self.controlsLayout.addLayout(self.nameRow)

        self.volumeSlider = QSlider(self.trackControls)
        self.volumeSlider.setObjectName(u"volumeSlider")
        self.volumeSlider.setMaximum(100)
        self.volumeSlider.setValue(100)
        self.volumeSlider.setOrientation(Qt.Orientation.Horizontal)

        self.controlsLayout.addWidget(self.volumeSlider)

        self.sourceRow = QHBoxLayout()
        self.sourceRow.setSpacing(0)
        self.sourceRow.setObjectName(u"sourceRow")
        self.originalButton = QToolButton(self.trackControls)
        self.sourceGroup = QButtonGroup(TrackPanel)
        self.sourceGroup.setObjectName(u"sourceGroup")
        self.sourceGroup.addButton(self.originalButton)
        self.originalButton.setObjectName(u"originalButton")
        self.originalButton.setCheckable(True)
        self.originalButton.setChecked(True)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.originalButton.sizePolicy().hasHeightForWidth())
        self.originalButton.setSizePolicy(sizePolicy)

        self.sourceRow.addWidget(self.originalButton)

        self.synthButton = QToolButton(self.trackControls)
        self.sourceGroup.addButton(self.synthButton)
        self.synthButton.setObjectName(u"synthButton")
        self.synthButton.setCheckable(True)
        sizePolicy.setHeightForWidth(self.synthButton.sizePolicy().hasHeightForWidth())
        self.synthButton.setSizePolicy(sizePolicy)

        self.sourceRow.addWidget(self.synthButton)


        self.controlsLayout.addLayout(self.sourceRow)

        self.instrumentCombo = QComboBox(self.trackControls)
        self.instrumentCombo.setObjectName(u"instrumentCombo")
        self.instrumentCombo.setEnabled(False)

        self.controlsLayout.addWidget(self.instrumentCombo)

        self.statusLabel = QLabel(self.trackControls)
        self.statusLabel.setObjectName(u"statusLabel")
        self.statusLabel.setWordWrap(True)
        self.statusLabel.setProperty(u"role", u"muted")

        self.controlsLayout.addWidget(self.statusLabel)

        self.controlsSpacer = QSpacerItem(10, 10, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.controlsLayout.addItem(self.controlsSpacer)


        self.trackLayout.addWidget(self.trackControls)

        self.viewLayout = QVBoxLayout()
        self.viewLayout.setSpacing(4)
        self.viewLayout.setObjectName(u"viewLayout")
        self.viewLayout.setContentsMargins(6, 4, 6, 4)
        self.viewButtons = QHBoxLayout()
        self.viewButtons.setObjectName(u"viewButtons")
        self.waveButton = QToolButton(TrackPanel)
        self.viewGroup = QButtonGroup(TrackPanel)
        self.viewGroup.setObjectName(u"viewGroup")
        self.viewGroup.addButton(self.waveButton)
        self.waveButton.setObjectName(u"waveButton")
        icon4 = QIcon()
        iconThemeName = u"audio-waveform"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/audio-waveform.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.waveButton.setIcon(icon4)
        self.waveButton.setCheckable(True)
        self.waveButton.setChecked(True)
        self.waveButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.viewButtons.addWidget(self.waveButton)

        self.rollButton = QToolButton(TrackPanel)
        self.viewGroup.addButton(self.rollButton)
        self.rollButton.setObjectName(u"rollButton")
        icon5 = QIcon()
        iconThemeName = u"piano"
        if QIcon.hasThemeIcon(iconThemeName):
            icon5 = QIcon.fromTheme(iconThemeName)
        else:
            icon5.addFile(u":/icons/piano.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.rollButton.setIcon(icon5)
        self.rollButton.setCheckable(True)
        self.rollButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.viewButtons.addWidget(self.rollButton)

        self.scoreButton = QToolButton(TrackPanel)
        self.viewGroup.addButton(self.scoreButton)
        self.scoreButton.setObjectName(u"scoreButton")
        icon6 = QIcon()
        iconThemeName = u"file-music"
        if QIcon.hasThemeIcon(iconThemeName):
            icon6 = QIcon.fromTheme(iconThemeName)
        else:
            icon6.addFile(u":/icons/file-music.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.scoreButton.setIcon(icon6)
        self.scoreButton.setCheckable(True)
        self.scoreButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.viewButtons.addWidget(self.scoreButton)

        self.viewSpacer = QSpacerItem(40, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.viewButtons.addItem(self.viewSpacer)

        self.zoomFitButton = QToolButton(TrackPanel)
        self.zoomFitButton.setObjectName(u"zoomFitButton")
        self.zoomFitButton.setText(u"100 %")
        self.zoomFitButton.setMinimumSize(QSize(58, 0))

        self.viewButtons.addWidget(self.zoomFitButton)

        self.zoomOutButton = QToolButton(TrackPanel)
        self.zoomOutButton.setObjectName(u"zoomOutButton")
        icon7 = QIcon()
        iconThemeName = u"zoom-out"
        if QIcon.hasThemeIcon(iconThemeName):
            icon7 = QIcon.fromTheme(iconThemeName)
        else:
            icon7.addFile(u":/icons/zoom-out.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.zoomOutButton.setIcon(icon7)

        self.viewButtons.addWidget(self.zoomOutButton)

        self.zoomInButton = QToolButton(TrackPanel)
        self.zoomInButton.setObjectName(u"zoomInButton")
        icon8 = QIcon()
        iconThemeName = u"zoom-in"
        if QIcon.hasThemeIcon(iconThemeName):
            icon8 = QIcon.fromTheme(iconThemeName)
        else:
            icon8.addFile(u":/icons/zoom-in.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.zoomInButton.setIcon(icon8)

        self.viewButtons.addWidget(self.zoomInButton)

        self.followButton = QToolButton(TrackPanel)
        self.followButton.setObjectName(u"followButton")
        icon9 = QIcon()
        iconThemeName = u"locate-fixed"
        if QIcon.hasThemeIcon(iconThemeName):
            icon9 = QIcon.fromTheme(iconThemeName)
        else:
            icon9.addFile(u":/icons/locate-fixed.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.followButton.setIcon(icon9)
        self.followButton.setCheckable(True)
        self.followButton.setChecked(True)
        self.followButton.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.viewButtons.addWidget(self.followButton)


        self.viewLayout.addLayout(self.viewButtons)

        self.viewStack = QStackedWidget(TrackPanel)
        self.viewStack.setObjectName(u"viewStack")
        self.waveform = WaveformWidget()
        self.waveform.setObjectName(u"waveform")
        self.viewStack.addWidget(self.waveform)
        self.pianoRoll = PianoRollWidget()
        self.pianoRoll.setObjectName(u"pianoRoll")
        self.viewStack.addWidget(self.pianoRoll)
        self.scoreScroll = QScrollArea()
        self.scoreScroll.setObjectName(u"scoreScroll")
        self.scoreScroll.setWidgetResizable(True)
        self.scoreContents = QWidget()
        self.scoreContents.setObjectName(u"scoreContents")
        self.scoreContents.setGeometry(QRect(0, 0, 600, 160))
        self.scoreLayout = QVBoxLayout(self.scoreContents)
        self.scoreLayout.setObjectName(u"scoreLayout")
        self.scoreLabel = QLabel(self.scoreContents)
        self.scoreLabel.setObjectName(u"scoreLabel")
        self.scoreLabel.setAlignment(Qt.AlignmentFlag.AlignLeading|Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignTop)

        self.scoreLayout.addWidget(self.scoreLabel)

        self.scoreScroll.setWidget(self.scoreContents)
        self.viewStack.addWidget(self.scoreScroll)
        self.noMidiPage = QWidget()
        self.noMidiPage.setObjectName(u"noMidiPage")
        self.noMidiLayout = QVBoxLayout(self.noMidiPage)
        self.noMidiLayout.setObjectName(u"noMidiLayout")
        self.noMidiLabel = QLabel(self.noMidiPage)
        self.noMidiLabel.setObjectName(u"noMidiLabel")
        self.noMidiLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.noMidiLabel.setWordWrap(True)

        self.noMidiLayout.addWidget(self.noMidiLabel)

        self.viewStack.addWidget(self.noMidiPage)

        self.viewLayout.addWidget(self.viewStack)


        self.trackLayout.addLayout(self.viewLayout)


        self.retranslateUi(TrackPanel)

        self.viewStack.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(TrackPanel)
    # setupUi

    def retranslateUi(self, TrackPanel):
        self.trackName.setText(QCoreApplication.translate("TrackPanel", u"Pista", None))
#if QT_CONFIG(tooltip)
        self.muteButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Silenciar esta pista", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.soloButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Solo: escuchar \u00fanicamente esta pista", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.duplicateButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Duplicar pista: una copia para escucharla con otro instrumento sintetizado (no ocupa disco)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.removeCopyButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Quitar esta copia", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.volumeSlider.setToolTip(QCoreApplication.translate("TrackPanel", u"Volumen de la pista", None))
#endif // QT_CONFIG(tooltip)
        self.originalButton.setText(QCoreApplication.translate("TrackPanel", u"Original", None))
#if QT_CONFIG(tooltip)
        self.synthButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Escuchar las notas transcritas con un instrumento virtual", None))
#endif // QT_CONFIG(tooltip)
        self.synthButton.setText(QCoreApplication.translate("TrackPanel", u"Sintetizado", None))
#if QT_CONFIG(tooltip)
        self.instrumentCombo.setToolTip(QCoreApplication.translate("TrackPanel", u"Instrumento de la versi\u00f3n sintetizada", None))
#endif // QT_CONFIG(tooltip)
        self.statusLabel.setText("")
        self.waveButton.setText(QCoreApplication.translate("TrackPanel", u"Ondas", None))
        self.rollButton.setText(QCoreApplication.translate("TrackPanel", u"Piano roll", None))
        self.scoreButton.setText(QCoreApplication.translate("TrackPanel", u"Partitura", None))
#if QT_CONFIG(tooltip)
        self.zoomFitButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Tama\u00f1o de la partitura. P\u00falsalo para ajustarla al ancho de la pista.", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.zoomOutButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Alejar (Ctrl + rueda)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.zoomInButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Acercar (Ctrl + rueda)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.followButton.setToolTip(QCoreApplication.translate("TrackPanel", u"Seguir la canci\u00f3n: la vista avanza con la reproducci\u00f3n. Se desactiva si mueves la vista a mano; p\u00falsalo para volver a seguirla.", None))
#endif // QT_CONFIG(tooltip)
        self.followButton.setText(QCoreApplication.translate("TrackPanel", u"Seguir", None))
        self.scoreLabel.setText("")
        self.noMidiLabel.setText(QCoreApplication.translate("TrackPanel", u"Esta pista a\u00fan no est\u00e1 transcrita. Pulsa \u00abTranscribir\u00bb en la barra de arriba.", None))
        pass
    # retranslateUi

