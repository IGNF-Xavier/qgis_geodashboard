"""Déclaration des niveaux géographiques (étape « Données »), mêlée à `WizardDialog`.

La couche lue est le niveau le plus fin. Chaque ligne du tableau ajoute une couche au-dessus, du plus grand au
plus petit, dans le chemin principal ou dans un second chemin (intercommunalités, par exemple).
"""

from __future__ import annotations

from qgis.core import QgsVectorLayer
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.hierarchy import (
    FINEST,
    GEOMETRY,
    MAX_LEVELS,
    build_tree,
    check,
    finest_field,
    geometry_links,
    level_fields,
    main_fields,
)
from ..core.i18n import tr
from ..exporters.hierarchy import TEMPLATES
from ..qgis_io.layer_reader import feature_source, read_features_from
from ..qgis_io.spatial_parents import add_geometry_parents
from .level_wizard import FINEST_TEXT, GEOMETRY_TEXT, LevelWizard

PATH_LABELS = (tr("Principal"), tr("Second chemin"))
COLUMNS = (tr("Chemin"), tr("Couche"), tr("Nom du niveau"), tr("Champ code"), tr("Champ nom"), tr(
                                        "Champ parent"))
PATH, LAYER, LABEL, CODE, NAME, PARENT = range(6)


def _guess(names: list[str], words: tuple[str, ...]) -> str:
    return next((n for w in words for n in names if w in n.lower()), "")


class LevelActions:
    def _levels_box(self) -> QWidget:
        holder = QWidget()
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        caption = QLabel(tr("Descendre du pays à la commune (ou tout autre emboîtement) :"))
        caption.setWordWrap(True)
        line.addWidget(caption, 1)
        self.level_wizard_button = QPushButton(tr("Assistant des niveaux géographiques…"))
        line.addWidget(self.level_wizard_button)
        outer.addLayout(line)
        self.level_wizard_button.clicked.connect(lambda: self.open_level_wizard())
        box = QgsCollapsibleGroupBox(tr("Niveaux géographiques (filtre imbriqué)"))
        box.setSaveCollapsedState(False)
        box.setCollapsed(True)
        self.levels_box = box
        layout = QVBoxLayout(box)
        intro = QLabel(tr("Facultatif : pays, région, département, commune… La couche lue est le niveau "
                          "le plus fin. Ajoutez au-dessus une couche par niveau, du plus grand au plus "
                          "petit ; chaque unité désigne son parent par un code. Voir l'aide, « Niveaux "
                          "géographiques »."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.levels_table = QTableWidget(0, len(COLUMNS))
        self.levels_table.setHorizontalHeaderLabels(list(COLUMNS))
        self.levels_table.verticalHeader().setVisible(False)
        self.levels_table.setMinimumHeight(110)
        self.levels_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.levels_table)
        row = QHBoxLayout()
        self.level_add, self.level_remove = QPushButton(tr("Ajouter un niveau")), QPushButton(tr(
                                        "Retirer le niveau"))
        self.level_check = QPushButton(tr("Vérifier les codes"))
        for button in (self.level_add, self.level_remove, self.level_check):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        self.root_label, self.finest_label = QLineEdit(), QLineEdit()
        self.root_label.setPlaceholderText(tr("Nom de l'ensemble (nom du pays, de la région…)"))
        self.finest_label.setPlaceholderText(tr("Nom du niveau le plus fin (Commune…)"))
        self.finest_name = QComboBox()
        self.finest_parents = [QComboBox(), QComboBox()]
        for label, widget in ((tr("Ensemble"), self.root_label), (tr("Niveau de la couche lue"),
                                        self.finest_label),
                              (tr("Son champ nom"), self.finest_name),
                              (tr("Son champ parent (chemin principal)"), self.finest_parents[0]),
                              (tr("Son champ parent (second chemin)"), self.finest_parents[1])):
            line = QHBoxLayout()
            line.addWidget(QLabel(label))
            line.addWidget(widget, 1)
            layout.addLayout(line)
        layout.addWidget(QLabel(tr("Valeurs à ne pas additionner (médianes, taux officiels) : elles "
                                   "sont lues dans la couche du niveau, sous le même nom de champ, "
                                   "sinon absentes.")))
        self.not_aggregable = QListWidget()
        self.not_aggregable.setMaximumHeight(80)
        layout.addWidget(self.not_aggregable)
        self.levels_status = QLabel()
        self.levels_status.setWordWrap(True)
        layout.addWidget(self.levels_status)
        self.level_rows: list[dict] = []
        self.level_add.clicked.connect(lambda: self.add_level())
        self.level_remove.clicked.connect(lambda: self.remove_level())
        self.level_check.clicked.connect(lambda: self.check_levels())
        for widget in (self.root_label, self.finest_label):
            widget.textEdited.connect(lambda _t: self.levels_changed())
        for widget in (self.finest_name, *self.finest_parents):
            widget.activated.connect(lambda _i: self.levels_changed())
        self.not_aggregable.itemChanged.connect(lambda _i: self.levels_changed())
        outer.addWidget(box)
        return holder

    def open_level_wizard(self, *, show: bool = True) -> LevelWizard | None:
        if self.layer is None:
            self.levels_box.setCollapsed(False)
            self.levels_status.setText(tr("Lisez d'abord la couche la plus fine (les communes, par "
                                          "exemple)."))
            return None
        self.fill_level_fields()
        wizard = LevelWizard(self)
        if not wizard.choices:
            self.levels_box.setCollapsed(False)
            self.levels_status.setText(tr("Ajoutez au projet une couche de surfaces par niveau "
                                          "supérieur (départements, régions…), puis relancez "
                                          "l'assistant."))
            return None
        if show:
            wizard.exec()
        return wizard

    def apply_levels(self, spec: dict, layers: dict) -> None:
        """Remplit la déclaration d'après l'assistant, puis la vérifie."""
        self._fill_declaration(spec, layers)
        self.levels_changed()
        self.check_levels()

    # ---- tableau
    def fill_level_fields(self) -> None:
        """Champs de la couche lue, proposés pour le nom, les parents et les valeurs à ne pas additionner."""
        names = [] if self.layer is None else [f.name() for f in self.layer.fields() if f.name() != "fid"]
        for box, words in ((self.finest_name, ("nom", "name", "libel")),
                           (self.finest_parents[0], ("dep", "parent", "code_")),
                           (self.finest_parents[1], ("epci", "interco"))):
            current = box.currentData() or _guess(names, words)
            box.clear()
            box.addItem(tr("(aucun)"), "")
            if box in self.finest_parents:
                box.addItem(GEOMETRY_TEXT, GEOMETRY)
            for name in names:
                box.addItem(name, name)
            box.setCurrentIndex(max(0, box.findData(current)))
        checked = self._checked_not_aggregable()
        self.not_aggregable.blockSignals(True)
        self.not_aggregable.clear()
        for name in names:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in checked else Qt.CheckState.Unchecked)
            self.not_aggregable.addItem(item)
        self.not_aggregable.blockSignals(False)
        for entry in getattr(self, "level_rows", []):           # la couche lue a pu changer
            box = entry["widgets"][PARENT]
            current = box.currentData()
            for index in reversed(range(box.count())):
                if finest_field(box.itemData(index)):
                    box.removeItem(index)
            for name in names:
                box.addItem(FINEST_TEXT.format(name), FINEST + name)
            box.setCurrentIndex(max(0, box.findData(current)))

    def _checked_not_aggregable(self) -> list[str]:
        return [self.not_aggregable.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.not_aggregable.count())
                if self.not_aggregable.item(i).checkState() == Qt.CheckState.Checked]

    def add_level(self, layer: QgsVectorLayer | None = None, *, path: int = 0, label: str = "",
                  code: str = "", name: str = "", parent: str = "") -> None:
        if len(self.level_rows) >= MAX_LEVELS:
            return
        used = {self.layer.id() if self.layer is not None else ""}
        layers = [x for x in self.project.mapLayers().values()
                  if isinstance(x, QgsVectorLayer) and x.isValid() and x.id() not in used]
        if layer is None:
            taken = {r["widgets"][LAYER].currentData() for r in self.level_rows}
            layer = next((x for x in sorted(layers, key=lambda x: x.name().casefold())
                          if x.id() not in taken), None)
        if layer is None:
            self.levels_status.setText(tr("Ajoutez d'abord au projet une couche pour ce niveau."))
            return
        row = self.levels_table.rowCount()
        self.levels_table.insertRow(row)
        widgets = [QComboBox(), QComboBox(), QLineEdit(), QComboBox(), QComboBox(), QComboBox()]
        for k, text in enumerate(PATH_LABELS):
            widgets[PATH].addItem(text, k)
        widgets[PATH].setCurrentIndex(path)
        for item in sorted(layers, key=lambda x: x.name().casefold()):
            widgets[LAYER].addItem(item.name(), item.id())
        widgets[LAYER].setCurrentIndex(max(0, widgets[LAYER].findData(layer.id())))
        widgets[LABEL].setText(label or layer.name())
        entry = {"widgets": widgets}
        self.level_rows.append(entry)
        for column, widget in enumerate(widgets):
            self.levels_table.setCellWidget(row, column, widget)
        self._fill_level_row(entry, code, name, parent)
        widgets[LAYER].activated.connect(lambda _i, e=entry: (self._fill_level_row(e), self.levels_changed()))
        widgets[LABEL].textEdited.connect(lambda _t: self.levels_changed())
        for column in (PATH, CODE, NAME, PARENT):
            widgets[column].activated.connect(lambda _i: self.levels_changed())
        self.levels_changed()

    def _fill_level_row(self, entry: dict, code: str = "", name: str = "", parent: str = "") -> None:
        layer = self.project.mapLayer(entry["widgets"][LAYER].currentData() or "")
        names = [] if layer is None else [f.name() for f in layer.fields() if f.name() != "fid"]
        for column, wanted, words in ((CODE, code, ("code", "insee", "id")),
                                      (NAME, name, ("nom", "name", "libel")),
                                      (PARENT, parent, ("code_", "parent"))):
            box = entry["widgets"][column]
            box.clear()
            box.addItem(tr("(aucun)"), "")
            if column == PARENT:
                box.addItem(GEOMETRY_TEXT, GEOMETRY)
            for field_name in names:
                box.addItem(field_name, field_name)
            if column == PARENT and self.layer is not None:     # codes portés par la couche lue
                for field_name in (f.name() for f in self.layer.fields() if f.name() != "fid"):
                    box.addItem(FINEST_TEXT.format(field_name), FINEST + field_name)
            box.setCurrentIndex(max(0, box.findData(wanted or _guess(names, words))))

    def remove_level(self, row: int | None = None) -> None:
        row = self.levels_table.currentRow() if row is None else row
        if row < 0:
            row = len(self.level_rows) - 1
        if 0 <= row < len(self.level_rows):
            self.levels_table.removeRow(row)
            del self.level_rows[row]
            self.levels_changed()

    def clear_levels(self) -> None:
        self.levels_table.setRowCount(0)
        self.level_rows = []
        self.levels_status.setText("")

    def levels_changed(self) -> None:
        self.levels_status.setText("")
        self.update_buttons()

    # ---- vers le dashboard
    def hierarchy_spec(self) -> dict | None:
        """La déclaration telle qu'elle est saisie (None sans niveau)."""
        if not self.level_rows:
            return None
        levels, chains = [], [[], []]
        for number, entry in enumerate(self.level_rows, start=1):
            widgets = entry["widgets"]
            layer = self.project.mapLayer(widgets[LAYER].currentData() or "")
            identifier = f"l{number}"
            levels.append({"id": identifier, "label": widgets[LABEL].text().strip(),
                           "layerName": layer.name() if layer else "", "code": widgets[CODE].currentData(),
                           "name": widgets[NAME].currentData()})
            chain = chains[widgets[PATH].currentData()]
            step = {"level": identifier}
            if chain:
                step["parent"] = widgets[PARENT].currentData()
            chain.append(step)
        labels = {x["id"]: x["label"] for x in levels}
        paths = [{"id": f"p{k + 1}", "label": " > ".join(labels[s["level"]] for s in chain), "steps": chain,
                  "finestParent": self.finest_parents[k].currentData()}
                 for k, chain in enumerate(chains) if chain]
        spec = {"rootLabel": self.root_label.text().strip() or tr("Ensemble"),
                "finest": {"label": self.finest_label.text().strip() or tr("Unité"),
                           "name": self.finest_name.currentData()},
                "levels": levels, "paths": paths}
        kept = self._checked_not_aggregable()
        if kept:
            spec["notAggregable"] = kept
        return spec

    def level_layers(self) -> dict[str, QgsVectorLayer]:
        out = {}
        for number, entry in enumerate(self.level_rows, start=1):
            layer = self.project.mapLayer(entry["widgets"][LAYER].currentData() or "")
            if layer is not None:
                out[f"l{number}"] = layer
        return out

    def hierarchy_problem(self) -> str:
        spec = self.hierarchy_spec()
        if spec is None:
            return ""
        if check(spec):
            return (tr("Niveaux géographiques incomplets (étape Données) : pour chaque niveau, couche, "
                       "nom, champs code, nom et parent ; et le champ parent de la couche lue."))
        if not self.no_map() and self.template_box.currentData() not in TEMPLATES:
            return (tr("Avec des niveaux géographiques, la carte est un aplat de couleurs, des "
                       "catégories ou des cercles proportionnels."))
        return ""

    def check_levels(self) -> None:
        """Lit les couches et signale les codes en double, vides ou introuvables."""
        spec = self.hierarchy_spec()
        if spec is None or check(spec) or self.layer is None:
            self.levels_status.setText(self.hierarchy_problem() or tr("Aucun niveau déclaré."))
            return
        tree = self.level_tree(spec, self.level_layers())
        if tree.errors:
            text = tr("<b>À corriger avant l'export</b> : ") + " ; ".join(tree.errors)
        else:
            counts = ", ".join(f"{sum(f >= 0 for f in tree.levels[x['id']].features)} × {x['label']}"
                               for x in spec["levels"])
            text = tr("Codes cohérents : {0}.").format(counts)
        if tree.warnings:
            text += "<br>" + "<br>".join(tree.warnings)
        self.levels_status.setText(text)

    def level_tree(self, spec: dict, layers: dict):
        """Lit les couches (et leurs contours si un rattachement se fait par la géométrie)."""
        links = geometry_links(spec)
        drawn = {name for pair in links for name in pair}
        columns, outlines = {}, {}
        for level in spec["levels"]:
            layer = layers[level["id"]]
            columns[level["id"]], shapes = read_features_from(
                feature_source(layer), layer.fields(), level_fields(spec, level["id"]),
                with_geometry=level["id"] in drawn)
            outlines[level["id"]] = (shapes, layer.crs())
        main, shapes = read_features_from(feature_source(self.layer), self.layer.fields(), main_fields(spec),
                                          with_geometry=None in drawn)
        add_geometry_parents(spec, columns, main, outlines, (shapes, self.layer.crs()))
        return build_tree(spec, columns, main)

    def restore_levels(self, spec: dict | None) -> list[str]:
        """Reprise d'un dashboard : chaque couche retrouvée (dossier de travail, sinon par son nom)."""
        self.clear_levels()
        if not spec:
            return []
        self.fill_level_fields()
        layers, missing = {}, []
        for level in spec["levels"]:
            layer = self.opened_layers.get(f"level-{level['id']}") or next(
                iter(self.project.mapLayersByName(level["layerName"])), None)
            if layer is None:
                missing.append(level["layerName"])
            else:
                layers[level["id"]] = layer
        self._fill_declaration(spec, layers)
        return missing

    def _fill_declaration(self, spec: dict, layers: dict) -> None:
        self.clear_levels()
        self.fill_level_fields()
        where = {s["level"]: (k, s.get("parent", ""))
                 for k, p in enumerate(spec["paths"]) for s in p["steps"]}
        for level in spec["levels"]:
            layer = layers.get(level["id"])
            if layer is None:
                continue
            path, parent = where.get(level["id"], (0, ""))
            self.add_level(layer, path=path, label=level["label"], code=level["code"], name=level["name"],
                           parent=parent)
        self.root_label.setText(spec.get("rootLabel", ""))
        self.finest_label.setText(spec["finest"]["label"])
        self.finest_name.setCurrentIndex(max(0, self.finest_name.findData(spec["finest"]["name"])))
        for k, path in enumerate(spec["paths"][:2]):
            box = self.finest_parents[k]
            box.setCurrentIndex(max(0, box.findData(path["finestParent"])))
        for i in range(self.not_aggregable.count()):
            item = self.not_aggregable.item(i)
            on = item.data(Qt.ItemDataRole.UserRole) in spec.get("notAggregable", [])
            item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.levels_box.setCollapsed(False)
