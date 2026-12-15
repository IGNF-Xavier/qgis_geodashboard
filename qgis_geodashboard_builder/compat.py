"""Seul module autorisé à tester la version de QGIS ou de Qt."""

from qgis.core import Qgis
from qgis.PyQt import QtCore

QGIS_MAJOR = int(Qgis.QGIS_VERSION_INT) // 10000
QT_MAJOR = int(QtCore.QT_VERSION_STR.split(".")[0])


def exec_dialog(dialog):
    """`exec()` existe sur Qt 5 comme sur Qt 6 ; `exec_()` n'existe plus en Qt 6."""
    return dialog.exec()
