"""Champs de la couche, à glisser sur l'aperçu pour en faire un chiffre, un graphique ou un filtre.

Au clavier : Entrée sur un champ ouvre le même menu que le dépôt.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import QMimeData, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.i18n import tr
from .layout_canvas import FIELD_MIME


class _Draggable(QListWidget):
    def mimeTypes(self) -> list[str]:  # noqa: N802 - nom imposé par Qt
        return [FIELD_MIME]

    def mimeData(self, items) -> QMimeData:  # noqa: N802 - nom imposé par Qt
        data = QMimeData()
        if items:
            data.setData(FIELD_MIME, items[0].data(Qt.ItemDataRole.UserRole).encode("utf-8"))
        return data


class FieldList(QWidget):
    chosen = pyqtSignal(str, object)          # champ choisi au clavier ou par double-clic, position à l'écran

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.toggle = QToolButton()
        self.toggle.setText(tr("Champs à glisser sur l'aperçu"))
        self.toggle.setCheckable(True)
        self.toggle.setChecked(True)
        self.toggle.setAutoRaise(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.toggled.connect(self._opened)
        layout.addWidget(self.toggle)
        self.list = _Draggable()
        self.list.setDragEnabled(True)
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.list.setMaximumHeight(150)
        self.list.setAccessibleName(tr("Champs à glisser sur l'aperçu"))
        self.list.setToolTip(tr("Glissez un champ sur l'aperçu, ou appuyez sur Entrée, pour en faire un "
                                "chiffre, un graphique ou un filtre."))
        self.list.itemActivated.connect(self._activated)
        layout.addWidget(self.list)
        self.shown: list[tuple[str, str]] = []
        self._opened(True)

    def _opened(self, on: bool) -> None:
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)
        self.list.setVisible(on)

    def fill(self, fields: list[tuple[str, str]]) -> None:
        """`fields` : (nom du champ, libellé affiché)."""
        if fields == self.shown:
            return
        self.shown = list(fields)
        self.list.clear()
        for name, label in fields:
            item = QListWidgetItem(label, self.list)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setToolTip(name)

    def _activated(self, item: QListWidgetItem) -> None:
        corner = self.list.viewport().mapToGlobal(self.list.visualItemRect(item).bottomLeft())
        self.chosen.emit(item.data(Qt.ItemDataRole.UserRole), corner)
