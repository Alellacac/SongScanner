# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'video_player.ui'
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
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
    QSizePolicy, QSlider, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget)
from . import resources_rc

class Ui_VideoPlayer(object):
    def setupUi(self, VideoPlayer):
        if not VideoPlayer.objectName():
            VideoPlayer.setObjectName(u"VideoPlayer")
        self.videoPlayerLayout = QVBoxLayout(VideoPlayer)
        self.videoPlayerLayout.setSpacing(10)
        self.videoPlayerLayout.setObjectName(u"videoPlayerLayout")
        self.videoPlayerLayout.setContentsMargins(0, 0, 0, 0)
        self.videoStack = QStackedWidget(VideoPlayer)
        self.videoStack.setObjectName(u"videoStack")
        self.emptyPage = QWidget()
        self.emptyPage.setObjectName(u"emptyPage")
        self.emptyLayout = QVBoxLayout(self.emptyPage)
        self.emptyLayout.setObjectName(u"emptyLayout")
        self.emptyIcon = QLabel(self.emptyPage)
        self.emptyIcon.setObjectName(u"emptyIcon")
        self.emptyIcon.setProperty(u"themeIcon", u"video-off")
        self.emptyIcon.setProperty(u"themeIconSize", 48)
        self.emptyIcon.setAlignment(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignBottom)

        self.emptyLayout.addWidget(self.emptyIcon)

        self.emptyLabel = QLabel(self.emptyPage)
        self.emptyLabel.setObjectName(u"emptyLabel")
        self.emptyLabel.setAlignment(Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop)
        self.emptyLabel.setWordWrap(True)
        self.emptyLabel.setProperty(u"role", u"muted")

        self.emptyLayout.addWidget(self.emptyLabel)

        self.videoStack.addWidget(self.emptyPage)
        self.videoPage = QWidget()
        self.videoPage.setObjectName(u"videoPage")
        self.videoPageLayout = QVBoxLayout(self.videoPage)
        self.videoPageLayout.setObjectName(u"videoPageLayout")
        self.videoPageLayout.setContentsMargins(0, 0, 0, 0)
        self.videoSurface = QVideoWidget(self.videoPage)
        self.videoSurface.setObjectName(u"videoSurface")

        self.videoPageLayout.addWidget(self.videoSurface)

        self.videoStack.addWidget(self.videoPage)

        self.videoPlayerLayout.addWidget(self.videoStack)

        self.videoControls = QFrame(VideoPlayer)
        self.videoControls.setObjectName(u"videoControls")
        self.videoControlsLayout = QHBoxLayout(self.videoControls)
        self.videoControlsLayout.setSpacing(8)
        self.videoControlsLayout.setObjectName(u"videoControlsLayout")
        self.videoControlsLayout.setContentsMargins(0, 0, 0, 0)
        self.backButton = QToolButton(self.videoControls)
        self.backButton.setObjectName(u"backButton")
        icon = QIcon()
        iconThemeName = u"rotate-ccw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon = QIcon.fromTheme(iconThemeName)
        else:
            icon.addFile(u":/icons/rotate-ccw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.backButton.setIcon(icon)

        self.videoControlsLayout.addWidget(self.backButton)

        self.playButton = QToolButton(self.videoControls)
        self.playButton.setObjectName(u"playButton")
        icon1 = QIcon()
        iconThemeName = u"play"
        if QIcon.hasThemeIcon(iconThemeName):
            icon1 = QIcon.fromTheme(iconThemeName)
        else:
            icon1.addFile(u":/icons/play.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.playButton.setIcon(icon1)
        self.playButton.setIconSize(QSize(22, 22))

        self.videoControlsLayout.addWidget(self.playButton)

        self.forwardButton = QToolButton(self.videoControls)
        self.forwardButton.setObjectName(u"forwardButton")
        icon2 = QIcon()
        iconThemeName = u"rotate-cw"
        if QIcon.hasThemeIcon(iconThemeName):
            icon2 = QIcon.fromTheme(iconThemeName)
        else:
            icon2.addFile(u":/icons/rotate-cw.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.forwardButton.setIcon(icon2)

        self.videoControlsLayout.addWidget(self.forwardButton)

        self.timeLabel = QLabel(self.videoControls)
        self.timeLabel.setObjectName(u"timeLabel")
        self.timeLabel.setText(u"00:00 / 00:00")

        self.videoControlsLayout.addWidget(self.timeLabel)

        self.positionSlider = QSlider(self.videoControls)
        self.positionSlider.setObjectName(u"positionSlider")
        self.positionSlider.setOrientation(Qt.Orientation.Horizontal)
        self.positionSlider.setMaximum(0)

        self.videoControlsLayout.addWidget(self.positionSlider)

        self.muteButton = QToolButton(self.videoControls)
        self.muteButton.setObjectName(u"muteButton")
        icon3 = QIcon()
        iconThemeName = u"volume-2"
        if QIcon.hasThemeIcon(iconThemeName):
            icon3 = QIcon.fromTheme(iconThemeName)
        else:
            icon3.addFile(u":/icons/volume-2.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.muteButton.setIcon(icon3)
        self.muteButton.setCheckable(True)

        self.videoControlsLayout.addWidget(self.muteButton)

        self.volumeSlider = QSlider(self.videoControls)
        self.volumeSlider.setObjectName(u"volumeSlider")
        self.volumeSlider.setMaximumSize(QSize(110, 16777215))
        self.volumeSlider.setMaximum(100)
        self.volumeSlider.setValue(80)
        self.volumeSlider.setOrientation(Qt.Orientation.Horizontal)

        self.videoControlsLayout.addWidget(self.volumeSlider)

        self.fullscreenButton = QToolButton(self.videoControls)
        self.fullscreenButton.setObjectName(u"fullscreenButton")
        icon4 = QIcon()
        iconThemeName = u"maximize"
        if QIcon.hasThemeIcon(iconThemeName):
            icon4 = QIcon.fromTheme(iconThemeName)
        else:
            icon4.addFile(u":/icons/maximize.svg", QSize(), QIcon.Mode.Normal, QIcon.State.Off)

        self.fullscreenButton.setIcon(icon4)

        self.videoControlsLayout.addWidget(self.fullscreenButton)


        self.videoPlayerLayout.addWidget(self.videoControls)


        self.retranslateUi(VideoPlayer)

        self.videoStack.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(VideoPlayer)
    # setupUi

    def retranslateUi(self, VideoPlayer):
        VideoPlayer.setWindowTitle(QCoreApplication.translate("VideoPlayer", u"V\u00eddeo", None))
        self.emptyLabel.setText(QCoreApplication.translate("VideoPlayer", u"El v\u00eddeo explicativo estar\u00e1 aqu\u00ed muy pronto.", None))
#if QT_CONFIG(tooltip)
        self.videoSurface.setToolTip(QCoreApplication.translate("VideoPlayer", u"Doble clic: pantalla completa", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.backButton.setToolTip(QCoreApplication.translate("VideoPlayer", u"Atr\u00e1s 10 s (\u2190)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.playButton.setToolTip(QCoreApplication.translate("VideoPlayer", u"Reproducir / pausa (Espacio)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.forwardButton.setToolTip(QCoreApplication.translate("VideoPlayer", u"Adelante 10 s (\u2192)", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.muteButton.setToolTip(QCoreApplication.translate("VideoPlayer", u"Silenciar", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.volumeSlider.setToolTip(QCoreApplication.translate("VideoPlayer", u"Volumen del v\u00eddeo", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.fullscreenButton.setToolTip(QCoreApplication.translate("VideoPlayer", u"Pantalla completa (F) \u00b7 Esc para salir", None))
#endif // QT_CONFIG(tooltip)
    # retranslateUi

