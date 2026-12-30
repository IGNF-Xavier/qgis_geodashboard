"""Catalogue d'indicateurs : choisir des cartes de chiffres toutes prêtes, ou garder les siennes."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from ..core import catalogue
from ..core.i18n import tr


def user_catalogue_path() -> Path:
    return Path(QgsApplication.qgisSettingsDirPath()) / "geodashboard" / "catalogue.json"


class CatalogueDialog(QDialog):
    """Entrées intégrées (selon vos champs) et entrées de l'auteur ; `chosen()` rend les cochées."""

    def __init__(self, numeric: list[str], counts: list[str], taken: set[str], parent=None,
                 path: Path | None = None) -> None:
        super().__init__(parent)
        self.setWindowModality(Qt.WindowModality.WindowModal)       # QGIS reste utilisable
        self.setWindowTitle(tr("Catalogue d'indicateurs"))
        self.resize(560, 520)
        self.numeric, self.taken = numeric, taken
        self.path = path or user_catalogue_path()
        self.problem = ""
        try:
            self.mine = catalogue.load_file(self.path)
        except (catalogue.CatalogueError, OSError) as error:
            self.mine, self.problem = [], tr("Catalogue personnel illisible, ignoré : {0}").format(
                                              error)
        self.entries = [*catalogue.suggest(numeric, counts), *[e for e in self.mine
                                                                if catalogue.applicable(e, numeric)]]
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Cochez les indicateurs à ajouter aux cartes. Les entrées intégrées sont "
                          "proposées d'après vos champs ; « Mes indicateurs » vient de votre catalogue "
                          "personnel (seules celles dont les champs existent ici sont listées)."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        layout.addWidget(self.tree, 1)
        families: dict[str, QTreeWidgetItem] = {}
        for number, entry in enumerate(self.entries):
            parent_item = families.get(entry.family)
            if parent_item is None:
                parent_item = families[entry.family] = QTreeWidgetItem(self.tree, [entry.family])
                parent_item.setExpanded(True)
            item = QTreeWidgetItem(parent_item, [entry.label])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setData(0, Qt.ItemDataRole.UserRole, number)
        self.detail = QLabel(self.problem)
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)
        self.tree.currentItemChanged.connect(self.show_detail)
        row = QHBoxLayout()
        self.add_button = QPushButton(tr("Ajouter les cartes cochées"))
        self.cancel_button = QPushButton(tr("Annuler"))
        row.addStretch(1)
        row.addWidget(self.add_button)
        row.addWidget(self.cancel_button)
        layout.addLayout(row)
        self.add_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

    def show_detail(self, item, _previous=None) -> None:
        number = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if number is None:
            return
        entry = self.entries[number]
        origin = tr("intégré") if entry.builtin else tr("catalogue personnel")
        self.detail.setText(f"<b>{entry.label}</b> ({origin})<br>{entry.description}")

    def chosen(self) -> list[catalogue.Entry]:
        out = []
        for family in range(self.tree.topLevelItemCount()):
            parent_item = self.tree.topLevelItem(family)
            for child in range(parent_item.childCount()):
                item = parent_item.child(child)
                if item.checkState(0) == Qt.CheckState.Checked:
                    out.append(self.entries[item.data(0, Qt.ItemDataRole.UserRole)])
        return out
