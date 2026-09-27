# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.9.1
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
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMenuBar, QPlainTextEdit, QPushButton, QSizePolicy,
    QSpacerItem, QSplitter, QStatusBar, QTabWidget,
    QVBoxLayout, QWidget)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1100, 700)
        self.central = QWidget(MainWindow)
        self.central.setObjectName(u"central")
        self.vlayout = QVBoxLayout(self.central)
        self.vlayout.setObjectName(u"vlayout")
        self.grpConnection = QGroupBox(self.central)
        self.grpConnection.setObjectName(u"grpConnection")
        self.connLayout = QHBoxLayout(self.grpConnection)
        self.connLayout.setObjectName(u"connLayout")
        self.lblInterface = QLabel(self.grpConnection)
        self.lblInterface.setObjectName(u"lblInterface")

        self.connLayout.addWidget(self.lblInterface)

        self.cbInterface = QComboBox(self.grpConnection)
        self.cbInterface.setObjectName(u"cbInterface")

        self.connLayout.addWidget(self.cbInterface)

        self.paramsFrame = QFrame(self.grpConnection)
        self.paramsFrame.setObjectName(u"paramsFrame")

        self.connLayout.addWidget(self.paramsFrame)

        self.btnConnect = QPushButton(self.grpConnection)
        self.btnConnect.setObjectName(u"btnConnect")

        self.connLayout.addWidget(self.btnConnect)


        self.vlayout.addWidget(self.grpConnection)

        self.mainSplitter = QSplitter(self.central)
        self.mainSplitter.setObjectName(u"mainSplitter")
        self.mainSplitter.setOrientation(Qt.Horizontal)
        self.tabOutputs = QTabWidget(self.mainSplitter)
        self.tabOutputs.setObjectName(u"tabOutputs")
        self.mainSplitter.addWidget(self.tabOutputs)
        self.grpHexInput = QGroupBox(self.mainSplitter)
        self.grpHexInput.setObjectName(u"grpHexInput")
        self.hexInputLayout = QVBoxLayout(self.grpHexInput)
        self.hexInputLayout.setObjectName(u"hexInputLayout")
        self.hexInput = QLineEdit(self.grpHexInput)
        self.hexInput.setObjectName(u"hexInput")

        self.hexInputLayout.addWidget(self.hexInput)

        self.btnSendHex = QPushButton(self.grpHexInput)
        self.btnSendHex.setObjectName(u"btnSendHex")

        self.hexInputLayout.addWidget(self.btnSendHex)

        self.btnSendAscii = QPushButton(self.grpHexInput)
        self.btnSendAscii.setObjectName(u"btnSendAscii")

        self.hexInputLayout.addWidget(self.btnSendAscii)

        self.spacerInput = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.hexInputLayout.addItem(self.spacerInput)

        self.mainSplitter.addWidget(self.grpHexInput)

        self.vlayout.addWidget(self.mainSplitter)

        self.grpLog = QGroupBox(self.central)
        self.grpLog.setObjectName(u"grpLog")
        self.var = (self.grpLog)
        self.var.setObjectName(u"var")
        self.logOutput = QPlainTextEdit(self.grpLog)
        self.logOutput.setObjectName(u"logOutput")
        self.logOutput.setReadOnly(True)
        self.logOutput.setMaximumBlockCount(500)

        self.var.addWidget(self.logOutput)


        self.vlayout.addWidget(self.grpLog)

        MainWindow.setCentralWidget(self.central)
        self.menubar = QMenuBar(MainWindow)
        self.menubar.setObjectName(u"menubar")
        MainWindow.setMenuBar(self.menubar)
        self.statusbar = QStatusBar(MainWindow)
        self.statusbar.setObjectName(u"statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.retranslateUi(MainWindow)

        self.tabOutputs.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"Python Universal Terminal", None))
        self.grpConnection.setTitle(QCoreApplication.translate("MainWindow", u"Connection", None))
        self.lblInterface.setText(QCoreApplication.translate("MainWindow", u"Interface:", None))
        self.btnConnect.setText(QCoreApplication.translate("MainWindow", u"Connect", None))
        self.grpHexInput.setTitle(QCoreApplication.translate("MainWindow", u"Hex Input", None))
        self.hexInput.setPlaceholderText(QCoreApplication.translate("MainWindow", u"e.g. 01 02 FF 0A", None))
        self.btnSendHex.setText(QCoreApplication.translate("MainWindow", u"Send Hex", None))
        self.btnSendAscii.setText(QCoreApplication.translate("MainWindow", u"Send ASCII", None))
        self.grpLog.setTitle(QCoreApplication.translate("MainWindow", u"Log", None))
    # retranslateUi

