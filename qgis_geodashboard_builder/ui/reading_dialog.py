"""Créer des règles de lecture à partir d'une couche, sans écrire de fichier à la main.

Deux formes de tables : une colonne par statistique, ou des séries numérotées (libellé, valeur, pourcentage,
source). Le formulaire montre au fur et à mesure ce qui serait reconnu sur la couche choisie."""

from __future__ import annotations

import json
import re
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

from qgis.core import QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.cleaning import parse_codes
from ..core.i18n import tr
from ..profiles.profile import build, columns_of, slots_of
from ..profiles.store import ProfileStore, StoreError

TITLE = tr("Nouvelles règles de lecture")
SERIES = re.compile(r"^(?P<prefix>.+?)(?:_(?P<n>\d+))?_(?P<role>[A-Za-z]+)$")
ROLES = (("label", tr("Libellé"), ("LBL", "LABEL", "SDE", "NAME", "LIB")),
         ("count", tr("Valeur (effectif)"), ("COUNT", "SCV", "VALUE", "VAL", "NB")),
         ("percent", "Pourcentage", ("PERCENT", "SPE", "PCT", "PC")),
         ("source", tr("Identifiant de source"), ("SOINF", "SRC", "SRCID")))


def detect_series(names: list[str]) -> tuple[str, list[str]]:
    """Préfixe le plus répété et les suffixes qui l'accompagnent (ITEM_2_LBL → ITEM, LBL)."""
    matches = [m for name in names if (m := SERIES.match(name))]
    numbered = Counter(m["prefix"] for m in matches if m["n"])
    if not numbered:
        return "", []
    prefix = numbered.most_common(1)[0][0]
    return prefix, sorted({m["role"] for m in matches if m["prefix"] == prefix})


class ReadingDialog(QDialog):
    def __init__(self, project: QgsProject, store: ProfileStore, parent=None) -> None:
        super().__init__(parent)
        self.setWindowModality(Qt.WindowModality.WindowModal)       # QGIS reste utilisable
        self.project, self.store = project, store
        self.saved = None                       # profil créé
        self.setWindowTitle(TITLE)
        self.resize(640, 640)
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Décrivez une fois la forme de vos tables statistiques : les couches de même "
                          "forme seront ensuite reconnues et lisibles."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.layer_box = QComboBox()
        self.shape_box = QComboBox()
        self.shape_box.addItem(tr("Une colonne par statistique"), "columns")
        self.shape_box.addItem(tr("Séries numérotées (libellé, valeur, pourcentage…)"), "slots")
        self.area_box = QComboBox()
        self.missing_edit = QLineEdit()
        self.missing_edit.setPlaceholderText("ex. -999999 ; -9999")
        form.addRow(tr("Nom du profil"), self.name_edit)
        form.addRow(tr("Couche modèle"), self.layer_box)
        form.addRow(tr("Forme de la table"), self.shape_box)
        form.addRow(tr("Champ du nom des entités"), self.area_box)
        form.addRow(tr("Codes « valeur absente »"), self.missing_edit)
        layout.addLayout(form)
        self.shapes = QStackedWidget()
        layout.addWidget(self.shapes, 1)

        columns = QWidget()
        inner = QVBoxLayout(columns)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.addWidget(QLabel(tr("Cochez les champs qui sont des statistiques :")))
        self.field_list = QListWidget()
        inner.addWidget(self.field_list, 1)
        self.percent_edit = QLineEdit("_pct, _percent, _pourcent, %")
        row = QFormLayout()
        row.addRow(tr("Fins de nom des pourcentages"), self.percent_edit)
        inner.addLayout(row)
        self.shapes.addWidget(columns)

        series = QWidget()
        inner = QFormLayout(series)
        inner.setContentsMargins(0, 0, 0, 0)
        self.prefix_edit = QLineEdit()
        inner.addRow(tr("Début commun des champs"), self.prefix_edit)
        self.suffix_boxes: dict[str, QComboBox] = {}
        for key, label, _guesses in ROLES:
            box = QComboBox()
            box.setEditable(True)
            inner.addRow(tr("Fin de nom : {0}").format(label.lower()), box)
            self.suffix_boxes[key] = box
        self.shapes.addWidget(series)

        self.result = QLabel()
        self.result.setWordWrap(True)
        layout.addWidget(self.result)
        row = QHBoxLayout()
        row.addStretch(1)
        self.save_button = QPushButton(tr("Créer le profil"))
        close = QPushButton(tr("Annuler"))
        row.addWidget(self.save_button)
        row.addWidget(close)
        layout.addLayout(row)

        for layer in project.mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.isValid():
                self.layer_box.addItem(layer.name(), layer.id())
        self.layer_box.currentIndexChanged.connect(self.layer_changed)
        self.shape_box.currentIndexChanged.connect(self.shape_changed)
        self.field_list.itemChanged.connect(lambda _item: self.refresh())
        for edit in (self.name_edit, self.percent_edit, self.missing_edit, self.prefix_edit):
            edit.textChanged.connect(lambda _text: self.refresh())
        for box in (*self.suffix_boxes.values(), self.area_box):
            box.currentTextChanged.connect(lambda _text: self.refresh())
        self.save_button.clicked.connect(self.save)
        close.clicked.connect(self.reject)
        self.layer_changed()

    def field_names(self) -> list[str]:
        layer = self.project.mapLayer(self.layer_box.currentData() or "")
        return [f.name() for f in layer.fields()] if layer else []

    def layer_changed(self) -> None:
        layer = self.project.mapLayer(self.layer_box.currentData() or "")
        names = self.field_names()
        self.area_box.clear()
        self.area_box.addItems(["", *names])
        guess = next((n for n in names if re.search(r"(?i)name|nom|label|libel", n)), "")
        self.area_box.setCurrentText(guess)
        self.field_list.blockSignals(True)
        self.field_list.clear()
        numeric = {f.name() for f in layer.fields() if f.isNumeric()} if layer else set()
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            wanted = name in numeric and not re.search(r"(?i)^(fid|id|objectid|code)$|_id$", name)
            item.setCheckState(Qt.CheckState.Checked if wanted else Qt.CheckState.Unchecked)
            self.field_list.addItem(item)
        self.field_list.blockSignals(False)
        prefix, suffixes = detect_series(names)
        self.prefix_edit.setText(prefix)
        for key, _label, guesses in ROLES:
            box = self.suffix_boxes[key]
            box.clear()
            box.addItems(["", *suffixes])
            box.setCurrentText(next((s for g in guesses for s in suffixes if s.upper() == g), ""))
        self.shape_box.setCurrentIndex(1 if prefix and len(suffixes) > 1 else 0)
        self.shape_changed()

    def shape_changed(self) -> None:
        self.shapes.setCurrentIndex(self.shape_box.currentIndex())
        self.refresh()

    def checked(self) -> list[str]:
        items = [self.field_list.item(i) for i in range(self.field_list.count())]
        return [i.text() for i in items if i.checkState() == Qt.CheckState.Checked]

    def rules(self) -> dict:
        """Le fichier de règles que décrit le formulaire (format de docs/profils.md)."""
        shape = self.shape_box.currentData()
        area = self.area_box.currentText()
        plain = unicodedata.normalize("NFKD", self.name_edit.text().strip()).encode("ascii", "ignore")
        data: dict = {
            "id": re.sub(r"[^A-Za-z0-9._-]+", "-", plain.decode()).strip("-.") or "profil",
            "layout": shape, "nameFields": [area] if area else [], "collectionField": "",
            "metadataPrefixes": [], "metadataFields": [],
        }
        codes, _rejected = parse_codes(self.missing_edit.text())
        if codes:
            data["missingNumbers"] = list(codes)
        if shape == "columns":
            chosen = self.checked()
            endings = [e.strip() for e in self.percent_edit.text().split(",") if e.strip()]
            data["columns"] = {"include": [f"^{re.escape(n)}$" for n in chosen],
                               "percent": [f"(?i){re.escape(e)}$" for e in endings],
                               "minColumns": max(1, min(3, len(chosen)))}
        else:
            data["slotPrefix"] = self.prefix_edit.text().strip()
            data["slotSuffixes"] = {key: box.currentText().strip()
                                    for key, box in self.suffix_boxes.items() if box.currentText().strip()}
            data["minSlots"] = 1
        return data

    def recognised(self) -> int:
        data, names = self.rules(), tuple(self.field_names())
        profile, _problems = build(data)
        if data["layout"] == "columns":
            return len(columns_of(profile, names)) if data["columns"]["include"] else 0
        return len(slots_of(profile, names)) if data["slotPrefix"] else 0

    def refresh(self) -> None:
        count = self.recognised() if self.layer_box.count() else 0
        what = "statistique(s)" if self.shape_box.currentData() == "columns" else tr("série(s)")
        if not self.layer_box.count():
            self.result.setText(tr("Ajoutez d'abord au projet une couche de la forme à décrire."))
        elif not count:
            self.result.setText(tr("Rien n'est encore reconnu : cochez des champs, ou indiquez le début "
                                   "commun et les fins de nom du libellé et de la valeur."))
        else:
            self.result.setText(tr("Reconnu sur cette couche : {0} {1}.").format(count, what)
                                + ("" if self.name_edit.text().strip() else tr(" Donnez un nom au profil.")))
        self.save_button.setEnabled(bool(count) and bool(self.name_edit.text().strip()))

    def save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "lecture.json"
            path.write_text(json.dumps(self.rules(), ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                self.saved = self.store.save(self.name_edit.text(), tr(
                                        "Règles créées à partir d'une couche."),
                                             files={"reading": path})
            except (StoreError, OSError) as error:
                self.result.setText(tr("Profil non créé : {0}").format(error))
                return
        self.accept()
