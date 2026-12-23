"""Écran d'accueil de la fenêtre et écran des couches statistiques.

Ces deux écrans ne font que présenter et recueillir des choix ; ce qu'ils déclenchent est dans la fenêtre."""

from __future__ import annotations

from pathlib import Path

from qgis.core import QgsProject, QgsSettings, QgsVectorLayer
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import i18n
from ..core.i18n import tr
from ..profiles.normalise import pick_profile


def _note(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    return label


THUMBS = Path(__file__).with_name("thumbs")

# couleurs posées explicitement : l'accueil reste lisible quel que soit le thème de QGIS
STYLE = """
#home { background: #f3f5f9; }
#band { background: #1f4e8c; border-radius: 10px; }
#band QLabel { color: white; background: transparent; }
#band QPushButton { color: white; background: transparent; border: 1px solid #9db5d8;
    border-radius: 6px; padding: 5px 16px; }
#band QPushButton:hover { background: #2d62a6; }
#section { color: #1f2a3a; font-weight: bold; }
QPushButton#card { background: white; border: 1px solid #d5dce7; border-radius: 10px; text-align: left; }
QPushButton#card:hover { border: 2px solid #2f6db5; background: #f8fbff; }
QPushButton#card:focus { border: 2px solid #2f6db5; }
#panel { background: white; border: 1px solid #d5dce7; border-radius: 10px; }
#panel QLabel { color: #3a4350; background: transparent; }
#panel QLabel#section { color: #1f2a3a; }
#panel QPushButton { color: #1f2a3a; background: #f3f5f9; border: 1px solid #c3ccda; border-radius: 6px;
    padding: 5px 14px; }
#panel QPushButton:hover { background: #e3ebf7; border-color: #2f6db5; }
#cardTitle { color: #1f2a3a; font-weight: bold; background: transparent; }
#cardText { color: #55606f; background: transparent; }
#cardPicture { background: transparent; }
"""


class Card(QPushButton):
    """Un parcours : vignette, titre et explication ; toute la carte est cliquable."""

    def __init__(self, title: str, text: str, picture: str) -> None:
        super().__init__()
        self.setObjectName("card")
        self.setAccessibleName(title)
        self.setAccessibleDescription(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(108)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(14)
        image = QLabel()
        image.setObjectName("cardPicture")
        image.setPixmap(QPixmap(str(THUMBS / picture)).scaled(
            104, 80, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        row.addWidget(image)
        column = QVBoxLayout()
        column.setSpacing(4)
        column.addStretch(1)
        for name, content in (("cardTitle", title), ("cardText", text)):
            label = _note(content)
            label.setObjectName(name)
            column.addWidget(label)
        column.addStretch(1)
        row.addLayout(column, 1)
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def _panel(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    head = QLabel(title)
    head.setObjectName("section")
    layout.addWidget(head)
    return frame, layout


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
        self.setObjectName("home")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(STYLE)
        outer = QHBoxLayout(self)          # une colonne lisible, centrée dans les deux sens
        column = QWidget()
        column.setMaximumWidth(940)
        outer.addStretch(1)
        outer.addWidget(column, 10)
        outer.addStretch(1)
        layout = QVBoxLayout(column)
        layout.setSpacing(12)
        layout.addStretch(1)

        band = QFrame()
        band.setObjectName("band")
        head = QHBoxLayout(band)
        head.setContentsMargins(22, 18, 22, 18)
        texts = QVBoxLayout()
        title = QLabel("GeoDashboard Builder")
        title.setStyleSheet("font-size: 20pt; font-weight: bold;")
        texts.addWidget(title)
        texts.addWidget(QLabel(tr("De vos couches QGIS à un tableau de bord web, qui s'ouvre hors ligne.")))
        head.addLayout(texts)
        head.addStretch(1)
        language_label = QLabel(tr("Langue"))
        self.language = QComboBox()
        for label, code in ((tr("Automatique (QGIS)"), ""), ("Français", "fr"), ("English", "en")):
            self.language.addItem(label, code)
        self.language.setCurrentIndex(max(0, self.language.findData(
            QgsSettings().value(i18n.SETTING, "", type=str))))
        language_label.setBuddy(self.language)
        head.addWidget(language_label, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.language, 0, Qt.AlignmentFlag.AlignVCenter)
        self.help_button = QPushButton(tr("Aide"))
        head.addWidget(self.help_button, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(band)

        self.layer_button = Card(tr("À partir d'une couche"),
                                 tr("Une couche du projet : carte, chiffres, graphiques et tableau."),
                                 "choropleth.png")
        self.statistics_button = Card(tr("À partir de couches statistiques"),
                                      tr("Des colonnes de statistiques codées, reconnues par un profil."),
                                      "stacked.png")
        self.simple_button = Card(tr("Essayer : communes fictives"),
                                  tr("24 communes inventées, un dashboard prêt à modifier."),
                                  "categorical.png")
        self.statistical_button = Card(tr("Essayer : statistiques fictives"),
                                       tr("Un pays imaginaire en 4 couches, un dashboard proposé."),
                                       "pie.png")
        for heading, cards in ((tr("Créer un dashboard"), (self.layer_button, self.statistics_button)),
                               (tr("Découvrir avec des données inventées"),
                                (self.simple_button, self.statistical_button))):
            label = QLabel(heading)
            label.setObjectName("section")
            layout.addWidget(label)
            grid = QGridLayout()
            grid.setSpacing(12)
            for n, card in enumerate(cards):
                grid.addWidget(card, 0, n)
                grid.setColumnStretch(n, 1)
            layout.addLayout(grid)

        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        resume, inner = _panel(tr("Reprendre"))
        self.saved_label = _note("")
        inner.addWidget(self.saved_label)
        inner.addStretch(1)
        row = QHBoxLayout()
        self.open_button = QPushButton(tr("Ouvrir"))
        self.again_button = QPushButton(tr("Réexporter"))
        self.other_button = QPushButton(tr("Ouvrir un dossier de travail…"))
        for button in (self.open_button, self.again_button, self.other_button):
            row.addWidget(button)
        row.addStretch(1)
        inner.addLayout(row)
        profiles, inner = _panel(tr("Profils"))
        inner.addWidget(_note(tr("Règles de lecture, présentations et traductions réutilisables.")))
        inner.addStretch(1)
        row = QHBoxLayout()
        self.profiles_button = QPushButton(tr("Gérer les profils…"))
        row.addWidget(self.profiles_button)
        row.addStretch(1)
        inner.addLayout(row)
        bottom.addWidget(resume, 1)
        bottom.addWidget(profiles, 1)
        layout.addSpacing(6)
        layout.addLayout(bottom)
        self.message = _note("")
        layout.addWidget(self.message)
        self.language.activated.connect(self.choose_language)
        layout.addStretch(2)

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
        self.saved_label.setText(text or tr("Aucun dashboard enregistré dans ce projet. Il l'est à "
                                            "chaque export."))
        self.open_button.setVisible(can_open)
        self.again_button.setVisible(bool(can_open and folder))
        tip = tr("Refait l'export dans {0}, à la place du précédent").format(folder) if folder else ""
        self.again_button.setToolTip(tip)

    def choose_language(self) -> None:
        """Enregistre la langue ; les libellés déjà lus ne changent qu'au prochain démarrage."""
        QgsSettings().setValue(i18n.SETTING, self.language.currentData())
        self.message.setText("Redémarrez QGIS pour changer de langue. / Restart QGIS to change the language.")


class StatisticsPage(QWidget):
    """Couches statistiques : ce que le plugin a compris, puis proposer ou seulement préparer."""

    back = pyqtSignal()
    propose = pyqtSignal(object, str, object)       # [(couche, profil de lecture)], dossier, profil nommé
    prepare = pyqtSignal(object, str)
    manage_profiles = pyqtSignal()

    COLUMNS = (tr("Couche"), tr("Reconnue par"))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rules: dict = {}
        self.rows: list[tuple[str, str]] = []       # (identifiant de couche, identifiant des règles)
        layout = QVBoxLayout(self)
        layout.addWidget(_note(tr("<b>Couches statistiques</b> — cochez les couches à utiliser. Seules "
                                  "celles qu'un profil reconnaît peuvent l'être.")))
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)
        self.summary = _note("")
        layout.addWidget(self.summary)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Profil (titres, onglets, traductions)")))
        self.profile_box = QComboBox()
        row.addWidget(self.profile_box, 1)
        self.profiles_button = QPushButton(tr("Gérer les profils…"))
        row.addWidget(self.profiles_button)
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Dossier de sortie (vide)")))
        self.folder_edit = QLineEdit()
        row.addWidget(self.folder_edit, 1)
        browse = QPushButton(tr("Parcourir…"))
        row.addWidget(browse)
        layout.addLayout(row)
        self.message = _note("")
        layout.addWidget(self.message)
        row = QHBoxLayout()
        self.back_button = QPushButton(tr("Accueil"))
        self.prepare_button = QPushButton(tr("Préparer les couches seulement"))
        self.prepare_button.setToolTip(tr("Ajoute au projet des couches lisibles (un champ par "
                                          "statistique)"))
        self.propose_button = QPushButton(tr("Proposer un dashboard"))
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
                understood = tr("aucun profil (utilisez « À partir d'une couche », ou créez-en un)")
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
        self.profile_box.addItem(tr("Aucun (réglages par défaut)"), None)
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
            self.summary.setText(tr("Aucune couche du projet n'est reconnue. Ajoutez vos couches à "
                                    "QGIS, ou importez le profil qui les décrit."))
        else:
            self.summary.setText(tr("{0} couche(s) cochée(s).").format(len(chosen))
                                 + ("" if ready else tr(" Indiquez un dossier de sortie.")))
        self.prepare_button.setEnabled(bool(chosen) and ready)
        self.propose_button.setEnabled(bool(chosen) and ready)

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("Dossier de sortie"))
        if folder:
            self.folder_edit.setText(folder)
