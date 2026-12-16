"""Écran d'accueil de la fenêtre et écran des couches statistiques.

Ces deux écrans ne font que présenter et recueillir des choix ; ce qu'ils déclenchent est dans la fenêtre."""

from __future__ import annotations

from qgis.core import QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..profiles.normalise import pick_profile


def _note(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


class HomePage(QWidget):
    """Créer, reprendre, gérer les profils : tous les parcours partent d'ici."""

    from_layer = pyqtSignal()
    from_statistics = pyqtSignal()
    example = pyqtSignal(str)           # « simple » ou « statistiques »
    open_saved = pyqtSignal()
    export_again = pyqtSignal()
    open_other = pyqtSignal()
    manage_profiles = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QHBoxLayout(self)          # une colonne lisible, centrée
        column = QWidget()
        column.setMaximumWidth(860)
        outer.addStretch(1)
        outer.addWidget(column, 10)
        outer.addStretch(1)
        layout = QVBoxLayout(column)
        head = QHBoxLayout()
        title = QLabel("GeoDashboard Builder")
        title.setStyleSheet("font-size: 18pt; font-weight: bold;")
        head.addWidget(title)
        head.addStretch(1)
        self.help_button = QPushButton("Aide")
        head.addWidget(self.help_button)
        layout.addLayout(head)

        create = QGroupBox("Créer un dashboard")
        grid = QGridLayout(create)
        self.layer_button = QPushButton("À partir d'une couche")
        self.statistics_button = QPushButton("À partir de couches statistiques")
        self.simple_button = QPushButton("Essayer : communes fictives")
        self.statistical_button = QPushButton("Essayer : statistiques fictives")
        for row, (button, text) in enumerate((
                (self.layer_button, "Choisissez une couche vectorielle du projet : carte, "
                                    "chiffres, graphiques et tableau."),
                (self.statistics_button, "Des tables dont les colonnes sont des statistiques codées : "
                                         "un profil les reconnaît, un dashboard est proposé."),
                (self.simple_button, "Charge 24 communes inventées et ouvre un dashboard prêt."),
                (self.statistical_button, "Charge un pays imaginaire (4 couches) et propose son "
                                          "dashboard."),
        )):
            button.setMinimumSize(230, 34)
            grid.addWidget(button, row, 0)
            grid.addWidget(_note(text), row, 1)
        grid.setColumnStretch(1, 1)
        layout.addWidget(create)

        resume = QGroupBox("Reprendre")
        inner = QVBoxLayout(resume)
        self.saved_label = _note("")
        inner.addWidget(self.saved_label)
        row = QHBoxLayout()
        self.open_button = QPushButton("Ouvrir")
        self.again_button = QPushButton("Réexporter")
        self.other_button = QPushButton("Ouvrir un dossier de travail…")
        for button in (self.open_button, self.again_button, self.other_button):
            row.addWidget(button)
        row.addStretch(1)
        inner.addLayout(row)
        layout.addWidget(resume)

        profiles = QGroupBox("Profils")
        row = QHBoxLayout(profiles)
        row.addWidget(_note("Règles de lecture, présentations et traductions réutilisables : importer, "
                            "partager, dupliquer, supprimer."), 1)
        self.profiles_button = QPushButton("Gérer les profils…")
        row.addWidget(self.profiles_button)
        layout.addWidget(profiles)
        self.message = _note("")
        layout.addWidget(self.message)
        layout.addStretch(1)

        self.layer_button.clicked.connect(self.from_layer)
        self.statistics_button.clicked.connect(self.from_statistics)
        self.simple_button.clicked.connect(lambda: self.example.emit("simple"))
        self.statistical_button.clicked.connect(lambda: self.example.emit("statistiques"))
        self.open_button.clicked.connect(self.open_saved)
        self.again_button.clicked.connect(self.export_again)
        self.other_button.clicked.connect(self.open_other)
        self.profiles_button.clicked.connect(self.manage_profiles)
        self.set_saved("", False, "")

    def set_saved(self, text: str, can_open: bool, folder: str) -> None:
        """`folder` : dossier du dernier export, s'il peut être remplacé."""
        self.saved_label.setText(text or "Aucun dashboard enregistré dans ce projet. "
                                         "Il l'est à chaque export.")
        self.open_button.setVisible(can_open)
        self.again_button.setVisible(bool(can_open and folder))
        tip = f"Refait l'export dans {folder}, à la place du précédent" if folder else ""
        self.again_button.setToolTip(tip)


class StatisticsPage(QWidget):
    """Couches statistiques : ce que le plugin a compris, puis proposer ou seulement préparer."""

    back = pyqtSignal()
    propose = pyqtSignal(object, str, object)       # [(couche, profil de lecture)], dossier, profil nommé
    prepare = pyqtSignal(object, str)
    manage_profiles = pyqtSignal()

    COLUMNS = ("Couche", "Reconnue par")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rules: dict = {}
        self.rows: list[tuple[str, str]] = []       # (identifiant de couche, identifiant des règles)
        layout = QVBoxLayout(self)
        layout.addWidget(_note("<b>Couches statistiques</b> — cochez les couches à utiliser. Seules celles "
                               "qu'un profil reconnaît peuvent l'être."))
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)
        self.summary = _note("")
        layout.addWidget(self.summary)
        row = QHBoxLayout()
        row.addWidget(QLabel("Profil (titres, onglets, traductions)"))
        self.profile_box = QComboBox()
        row.addWidget(self.profile_box, 1)
        self.profiles_button = QPushButton("Gérer les profils…")
        row.addWidget(self.profiles_button)
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel("Dossier de sortie (vide)"))
        self.folder_edit = QLineEdit()
        row.addWidget(self.folder_edit, 1)
        browse = QPushButton("Parcourir…")
        row.addWidget(browse)
        layout.addLayout(row)
        self.message = _note("")
        layout.addWidget(self.message)
        row = QHBoxLayout()
        self.back_button = QPushButton("Accueil")
        self.prepare_button = QPushButton("Préparer les couches seulement")
        self.prepare_button.setToolTip("Ajoute au projet des couches lisibles (un champ par statistique)")
        self.propose_button = QPushButton("Proposer un dashboard")
        self.propose_button.setDefault(True)
        row.addWidget(self.back_button)
        row.addStretch(1)
        row.addWidget(self.prepare_button)
        row.addWidget(self.propose_button)
        layout.addLayout(row)

        frame = QFrame.Shape.NoFrame
        self.table.setFrameShape(frame)
        browse.clicked.connect(self.browse)
        self.back_button.clicked.connect(self.back)
        self.profiles_button.clicked.connect(self.manage_profiles)
        self.table.itemChanged.connect(lambda _item: self.refresh())
        self.folder_edit.textChanged.connect(lambda _text: self.refresh())
        self.propose_button.clicked.connect(
            lambda: self.propose.emit(self.checked(), self.folder_edit.text().strip(),
                                      self.profile_box.currentData()))
        self.prepare_button.clicked.connect(
            lambda: self.prepare.emit(self.checked(), self.folder_edit.text().strip()))

    def fill(self, project: QgsProject, rules: dict, entries: list, selected: set[str] = frozenset()) -> None:
        """`rules` : règles de lecture ; `entries` : profils nommés proposables."""
        self.project, self.rules, self.rows = project, rules, []
        layers = [layer for layer in project.mapLayers().values()
                  if isinstance(layer, QgsVectorLayer) and layer.isValid()]
        found = [(layer, pick_profile(layer, rules)) for layer in layers]
        found.sort(key=lambda pair: (pair[1] is None, pair[0].name().casefold()))
        self.table.blockSignals(True)
        self.table.setRowCount(len(found))
        for row, (layer, rule) in enumerate(found):
            item = QTableWidgetItem(layer.name())
            self.rows.append((layer.id(), rule.id if rule else ""))
            if rule is None:
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setCheckState(Qt.CheckState.Unchecked)
                understood = "aucun profil (utilisez « À partir d'une couche », ou créez-en un)"
            else:
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                wanted = not selected or layer.id() in selected
                item.setCheckState(Qt.CheckState.Checked if wanted else Qt.CheckState.Unchecked)
                understood = rule.id
            self.table.setItem(row, 0, item)
            self.table.setItem(row, 1, QTableWidgetItem(understood))
        self.table.resizeColumnToContents(0)
        self.table.blockSignals(False)
        keep = self.profile_box.currentData()
        self.profile_box.clear()
        self.profile_box.addItem("Aucun (réglages par défaut)", None)
        for entry in entries:
            self.profile_box.addItem(entry.name, entry)
        if keep is not None:
            index = next((i for i in range(1, self.profile_box.count())
                          if self.profile_box.itemData(i).key == keep.key), 0)
            self.profile_box.setCurrentIndex(index)
        self.message.setText("")
        self.refresh()

    def checked(self) -> list:
        out = []
        for row, (layer_id, rule_id) in enumerate(self.rows):
            layer = self.project.mapLayer(layer_id)
            checked = self.table.item(row, 0).checkState() == Qt.CheckState.Checked
            if layer is not None and rule_id and checked:
                out.append((layer, self.rules[rule_id]))
        return out

    def refresh(self) -> None:
        chosen, ready = self.checked(), bool(self.folder_edit.text().strip())
        if not any(rule for _layer, rule in self.rows):
            self.summary.setText("Aucune couche du projet n'est reconnue. Ajoutez vos couches à QGIS, ou "
                                 "importez le profil qui les décrit.")
        else:
            self.summary.setText(f"{len(chosen)} couche(s) cochée(s)."
                                 + ("" if ready else " Indiquez un dossier de sortie."))
        self.prepare_button.setEnabled(bool(chosen) and ready)
        self.propose_button.setEnabled(bool(chosen) and ready)

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier de sortie")
        if folder:
            self.folder_edit.setText(folder)
