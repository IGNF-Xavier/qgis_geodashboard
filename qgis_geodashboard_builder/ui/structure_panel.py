"""Structure du dashboard, à gauche de l'éditeur : onglets puis tuiles.

C'est le seul endroit d'où l'on ajoute, duplique, déplace et supprime, de la même façon pour tous les
types d'éléments ; les réglages de l'élément choisi s'affichent à droite.
"""

from __future__ import annotations

from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.i18n import tr

# (clé, libellé) ; None : séparateur
ADD_CHOICES = (("map", tr("Carte")), ("card", tr("Chiffre clé")), ("catalogue", tr("Chiffre du catalogue…")),
               ("chart", tr("Graphique")), ("filter", tr("Filtre")), ("table", tr("Tableau")), None,
               ("title", tr("Titre")), ("text", tr("Texte")), ("image", tr("Image ou logo…")),
               ("group", tr("Groupe (cadre titré)")), None, ("data", tr("Données : une table de plus")))
ROOT = ("root",)


class StructurePanel(QWidget):
    add = pyqtSignal(str)             # clé de ADD_CHOICES, ou "tab"
    # ("root",), ("tab", onglet), ("tile", onglet, élément) ou ("loose", élément)
    chosen = pyqtSignal(object)
    act = pyqtSignal(str)             # "duplicate", "delete", "up", "down"
    move_to = pyqtSignal(str)         # onglet de destination ; "" : retirer de tout onglet

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.add_button = QToolButton()
        self.add_button.setText(tr("＋ Ajouter"))
        self.add_button.setToolTip(tr("Ajouter un élément dans l'onglet choisi"))
        self.add_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.add_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.add_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        menu = QMenu(self.add_button)
        self.add_actions = {}
        for choice in ADD_CHOICES:
            if choice is None:
                menu.addSeparator()
                continue
            key, label = choice
            action = menu.addAction(label)
            action.triggered.connect(lambda _checked=False, k=key: self.add.emit(k))
            self.add_actions[key] = action
        self.add_button.setMenu(menu)
        self.tab_button = QPushButton(tr("＋ Onglet"))
        self.tab_button.setToolTip(tr("Ajouter un onglet au dashboard"))
        self.tab_button.clicked.connect(lambda: self.add.emit("tab"))
        top.addWidget(self.add_button, 1)
        top.addWidget(self.tab_button)
        layout.addLayout(top)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.itemSelectionChanged.connect(self._selection_changed)
        layout.addWidget(self.tree, 1)
        row = QHBoxLayout()
        self.duplicate_button = QPushButton(tr("Dupliquer"))
        self.delete_button = QPushButton(tr("Supprimer"))
        self.up_button, self.down_button = QPushButton("▲"), QPushButton("▼")
        self.up_button.setToolTip(tr("Onglet : le déplacer vers la gauche"))
        self.down_button.setToolTip(tr("Onglet : le déplacer vers la droite"))
        for button, key in ((self.duplicate_button, "duplicate"), (self.delete_button, "delete"),
                            (self.up_button, "up"), (self.down_button, "down")):
            button.clicked.connect(lambda _checked=False, k=key: self.act.emit(k))
        for button in (self.up_button, self.down_button):
            button.setFixedWidth(30)
        row.addWidget(self.duplicate_button)
        row.addWidget(self.delete_button)
        row.addWidget(self.up_button)
        row.addWidget(self.down_button)
        layout.addLayout(row)
        self.move_button = QToolButton()
        self.move_button.setText(tr("Déplacer vers un onglet"))
        self.move_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.move_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.move_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.move_menu = QMenu(self.move_button)
        self.move_button.setMenu(self.move_menu)
        layout.addWidget(self.move_button)
        self.tabs: list[tuple[str, str]] = []

    # ---- contenu
    def fill(self, tabs: list[tuple[str, str, list[tuple[str, str]]]], loose: list[tuple[str, str]],
             selected: list[tuple]) -> None:
        """`tabs` : (onglet, titre, [(élément, libellé)]) ; `selected` : clés à surligner."""
        self.tabs = [(pid, title) for pid, title, _items in tabs]
        self.tree.blockSignals(True)
        self.tree.clear()

        def node(parent, text: str, key: tuple) -> QTreeWidgetItem:
            item = QTreeWidgetItem(parent, [text])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            item.setToolTip(0, text)
            if key in selected:
                item.setSelected(True)
                self.tree.setCurrentItem(item, 0)
                item.setSelected(True)
            return item

        node(self.tree, tr("Réglages du dashboard"), ROOT)
        for pid, title, items in tabs:
            tab = node(self.tree, title, ("tab", pid))
            font = tab.font(0)
            font.setBold(True)
            tab.setFont(0, font)
            for cid, label in items:
                node(tab, label, ("tile", pid, cid))
            tab.setExpanded(True)
        if loose:
            group = QTreeWidgetItem(self.tree, [tr("Hors des onglets")])
            group.setFlags(Qt.ItemFlag.ItemIsEnabled)
            for cid, label in loose:
                node(group, label, ("loose", cid))
            group.setExpanded(True)
        for item in self.tree.selectedItems():
            self.tree.scrollToItem(item)
        self.tree.blockSignals(False)
        self.update_buttons()

    def keys(self) -> list[tuple]:
        return [tuple(item.data(0, Qt.ItemDataRole.UserRole)) for item in self.tree.selectedItems()]

    def select(self, key: tuple) -> bool:
        """Choisit une entrée comme le ferait un clic (utile aussi aux tests)."""
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            data = item.data(0, Qt.ItemDataRole.UserRole)
            if data is not None and tuple(data) == key:
                self.tree.clearSelection()
                self.tree.setCurrentItem(item, 0)
                return True
            stack += [item.child(i) for i in range(item.childCount())]
        return False

    def _selection_changed(self) -> None:
        self.update_buttons()
        keys = self.keys()
        if keys:
            current = self.tree.currentItem()
            key = tuple(current.data(0, Qt.ItemDataRole.UserRole) or ()) if current else ()
            self.chosen.emit(key if key in keys else keys[0])

    def update_buttons(self) -> None:
        keys = self.keys()
        kinds = {k[0] for k in keys}
        tiles = bool(kinds) and kinds <= {"tile", "loose"}
        tab = len(keys) == 1 and kinds == {"tab"}
        order = [pid for pid, _title in self.tabs]
        index = order.index(keys[0][1]) if tab and keys[0][1] in order else -1
        self.duplicate_button.setEnabled(len(keys) == 1 and kinds != {"root"})
        self.delete_button.setEnabled(tiles or (tab and len(order) > 1))
        self.up_button.setEnabled(index > 0)
        self.down_button.setEnabled(0 <= index < len(order) - 1)
        self.move_button.setEnabled(tiles)
        self.move_menu.clear()
        here = {k[1] for k in keys if k[0] == "tile"}
        for pid, title in self.tabs:
            if tiles and here != {pid}:
                self.move_menu.addAction(title, lambda p=pid: self.move_to.emit(p))
        if "tile" in kinds:
            self.move_menu.addSeparator()
            self.move_menu.addAction(tr("Retirer de l'onglet (sans supprimer)"),
                                     lambda: self.move_to.emit(""))

    def _context_menu(self, position) -> None:
        item = self.tree.itemAt(position)
        if item is None:
            return
        if not item.isSelected():
            self.tree.clearSelection()
            self.tree.setCurrentItem(item, 0)
        menu = QMenu(self.tree)
        for button, key in ((self.duplicate_button, "duplicate"), (self.delete_button, "delete"),
                            (self.up_button, "up"), (self.down_button, "down")):
            names = {"up": tr("Déplacer vers la gauche"), "down": tr("Déplacer vers la droite")}
            text = names.get(key, button.text())
            action = menu.addAction(text, lambda k=key: self.act.emit(k))
            action.setEnabled(button.isEnabled())
        if self.move_button.isEnabled():
            sub = menu.addMenu(tr("Déplacer vers un onglet"))
            sub.addActions(self.move_menu.actions())
        menu.exec(self.tree.viewport().mapToGlobal(position))
