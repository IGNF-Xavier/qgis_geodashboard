"""Assistant des niveaux géographiques : quatre écrans qui remplissent la déclaration de l'étape « Données ».

1. les couches et leur ordre ; 2. les rattachements, proposés et comptés ; 3. les valeurs à ne pas
additionner ; 4. la vérification, avec un exemple de descente.
"""

from __future__ import annotations

from qgis.core import QgsCoordinateTransform, QgsVectorLayer, QgsWkbTypes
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
    QTableWidgetItem,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)

from ..core.hierarchy import FINEST as FROM_FINEST
from ..core.hierarchy import GEOMETRY, MAX_LEVELS, check, finest_field
from ..core.i18n import tr
from ..core.level_guess import (
    guess_code,
    guess_finest_parent,
    guess_name,
    guess_parent,
    looks_like_a_rate,
    match,
)
from ..qgis_io.layer_reader import feature_source, read_features_from
from ..qgis_io.spatial_parents import parent_codes

GEOMETRY_TEXT = tr("(d'après la géométrie)")
FINEST_TEXT = tr("{} (de la couche lue)")
FINEST = "finest"
PATHS = (tr("Principal"), tr("Second chemin"))
LAYERS, LINKS, VALUES, CHECK = range(4)


def _field_names(layer: QgsVectorLayer) -> list[str]:
    return [f.name() for f in layer.fields() if f.name() != "fid"]


def _covers(layer: QgsVectorLayer, main: QgsVectorLayer, project) -> bool:
    """La couche recouvre au moins la moitié de l'emprise de la couche lue : un découpage plausible."""
    extent = layer.extent()
    if layer.crs() != main.crs():
        extent = QgsCoordinateTransform(layer.crs(), main.crs(), project).transformBoundingBox(extent)
    reference = main.extent()
    if reference.isEmpty() or not extent.intersects(reference):
        return False
    return extent.intersect(reference).area() >= 0.5 * reference.area()


class _Page(QWizardPage):
    def __init__(self, title: str, explanation: str) -> None:
        super().__init__()
        self.setTitle(title)
        self.layout_ = QVBoxLayout(self)
        label = QLabel(explanation)
        label.setWordWrap(True)
        self.layout_.addWidget(label)
        self.complete = lambda: True

    def isComplete(self) -> bool:                  # noqa: N802 (nom imposé par Qt)
        return self.complete()


def _table(headers: tuple[str, ...]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(list(headers))
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


class LevelWizard(QWizard):
    def __init__(self, dialog) -> None:
        super().__init__(dialog)
        self.setWindowModality(Qt.WindowModality.WindowModal)       # QGIS reste utilisable
        self.setWindowTitle(tr("Assistant des niveaux géographiques"))
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.resize(860, 520)
        self.dialog, self.project, self.main = dialog, dialog.project, dialog.layer
        self._data: dict[str, tuple[dict, list]] = {}       # couche -> (colonnes, contours)
        self._spatial: dict[tuple, int] = {}                # (enfant, parent, code) -> unités retrouvées
        self.links: dict = {}                               # couche, ou (FINEST, chemin) -> champs
        for name, text in (("BackButton", tr("‹ Précédent")), ("NextButton", tr("Suivant ›")),
                           ("FinishButton", tr("Appliquer")), ("CancelButton", tr("Annuler"))):
            self.setButtonText(getattr(QWizard.WizardButton, name), text)
        self._start_choices()
        self._build_pages()
        self.currentIdChanged.connect(self._enter)

    # ---- données
    def layer(self, identifier: str) -> QgsVectorLayer:
        return self.project.mapLayer(identifier)

    def data(self, identifier: str) -> tuple[dict, list]:
        if identifier not in self._data:
            layer = self.layer(identifier)
            self._data[identifier] = read_features_from(feature_source(layer), layer.fields(),
                                                        _field_names(layer), int(layer.featureCount()))
        return self._data[identifier]

    def columns(self, identifier: str) -> dict:
        return self.data(identifier)[0]

    # ---- écran 1 : les couches
    def _start_choices(self) -> None:
        """Couches de surfaces du projet, de la moins nombreuse (le plus grand niveau) à la plus nombreuse."""
        declared = {e["widgets"][1].currentData(): e for e in self.dialog.level_rows}
        layers = [x for x in self.project.mapLayers().values()
                  if isinstance(x, QgsVectorLayer) and x.isValid() and x.id() != self.main.id()
                  and x.geometryType() == QgsWkbTypes.GeometryType.PolygonGeometry]
        self.choices = []
        for layer in sorted(layers, key=lambda x: (x.featureCount(), x.name().casefold())):
            entry = declared.get(layer.id())
            name = layer.name()
            path = 1 if any(w in name.lower() for w in ("epci", "interco")) else 0
            use = bool(layer.featureCount() < self.main.featureCount()
                       and _covers(layer, self.main, self.project))
            choice = {"id": layer.id(), "use": use, "path": path, "label": name[:1].upper() + name[1:]}
            if declared:
                choice["use"] = entry is not None
            if entry is not None:
                widgets = entry["widgets"]
                choice.update(path=widgets[0].currentData(), label=widgets[2].text())
                self.links[layer.id()] = {"code": widgets[3].currentData(), "name": widgets[4].currentData(),
                                          "parent": widgets[5].currentData()}
            self.choices.append(choice)
        if declared:                                        # l'ordre déjà choisi est gardé
            order = list(declared)
            self.choices.sort(key=lambda c: order.index(c["id"]) if c["id"] in order else len(order))
            for k in range(2):
                self.links[(FINEST, k)] = {"parent": self.dialog.finest_parents[k].currentData()}

    def _build_pages(self) -> None:
        page = _Page(tr("1. Les couches"), tr("Cochez une couche par niveau au-dessus de « {0} », puis "
                                          "rangez-les du plus grand au plus petit. Le « second chemin » "
                                          "sert à un autre découpage des mêmes unités "
                                          "(intercommunalités, par exemple).").format(
                                           self.main.name()))
        self.layer_table = _table((tr("Niveau"), tr("Couche"), tr("Entités"), tr("Découpage"), tr(
                                        "Nom du niveau")))
        page.layout_.addWidget(self.layer_table)
        row = QHBoxLayout()
        self.up, self.down = QPushButton(tr("Monter")), QPushButton(tr("Descendre"))
        row.addWidget(self.up)
        row.addWidget(self.down)
        row.addStretch(1)
        page.layout_.addLayout(row)
        self.root_edit = QLineEdit(self.dialog.root_label.text())
        self.root_edit.setPlaceholderText(tr("Nom du pays, de la région…"))
        self.finest_edit = QLineEdit(self.dialog.finest_label.text()
                                     or self.main.name()[:1].upper() + self.main.name()[1:])
        for label, edit in ((tr("Nom de l'ensemble"), self.root_edit),
                            (tr("Nom du niveau de « {0} »").format(self.main.name()), self.finest_edit)):
            line = QHBoxLayout()
            line.addWidget(QLabel(label))
            line.addWidget(edit, 1)
            page.layout_.addLayout(line)
        page.complete = lambda: 0 < len(self.used()) <= MAX_LEVELS
        self.up.clicked.connect(lambda: self.move(-1))
        self.down.clicked.connect(lambda: self.move(1))
        self.setPage(LAYERS, page)
        self._fill_layers()

        page = _Page(tr("2. Les rattachements"), tr("Pour chaque niveau : le champ qui l'identifie, celui "
                                                "qui le nomme, et le champ qui désigne le niveau "
                                                "au-dessus. Les champs sont proposés d'après leurs "
                                                "valeurs, dans la couche du niveau ou dans la couche "
                                                "lue ; à défaut, le rattachement se fait par la "
                                                "géométrie."))
        self.link_table = _table((tr("Niveau"), tr("Champ code"), tr("Champ nom"), tr("Rattaché à"), tr(
                                        "Par le champ"),
                                  tr("Retrouvées")))
        page.layout_.addWidget(self.link_table)
        self.link_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        page.complete = lambda: all(self.links.get(c["id"], {}).get("code")
                                    and self.links[c["id"]].get("name") for c in self.used()) and bool(
            self.links.get((FINEST, 0), {}).get("name"))
        self.setPage(LINKS, page)

        page = _Page(tr("3. Les valeurs à ne pas additionner"), tr("Cochez les médianes, taux et indices : "
                                                               "leur valeur à un niveau supérieur ne se "
                                                               "calcule pas depuis les unités. Elle est "
                                                               "lue dans la couche du niveau, sous le "
                                                               "même nom de champ, sinon laissée vide. "
                                                               "Les comptes (population, logements…) "
                                                               "restent décochés."))
        self.value_list = QListWidget()
        page.layout_.addWidget(self.value_list)
        self.setPage(VALUES, page)
        self._fill_values()

        page = _Page(tr("4. Vérification"), tr("Les codes sont lus dans les couches. « Appliquer » remplit "
                                           "la déclaration ; rien n'est modifié dans vos couches."))
        self.report = QLabel()
        self.report.setWordWrap(True)
        self.report.setTextFormat(Qt.TextFormat.RichText)
        self.report.setAlignment(Qt.AlignmentFlag.AlignTop)
        page.layout_.addWidget(self.report, 1)
        self.ok = False
        page.complete = lambda: self.ok
        self.setPage(CHECK, page)

    def used(self) -> list[dict]:
        return [c for c in self.choices if c["use"]]

    def chain(self, path: int) -> list[dict]:
        return [c for c in self.used() if c["path"] == path]

    def _fill_layers(self, current: int = -1) -> None:
        table = self.layer_table
        table.blockSignals(True)
        table.setRowCount(len(self.choices))
        for row, choice in enumerate(self.choices):
            layer = self.layer(choice["id"])
            use = QTableWidgetItem(tr("Niveau {0}").format(self._rank(choice)) if choice["use"] else "non")
            use.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
                         | Qt.ItemFlag.ItemIsSelectable)
            use.setCheckState(Qt.CheckState.Checked if choice["use"] else Qt.CheckState.Unchecked)
            table.setItem(row, 0, use)
            for column, text in ((1, layer.name()), (2, str(layer.featureCount()))):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                table.setItem(row, column, item)
            path = QComboBox()
            for k, text in enumerate(PATHS):
                path.addItem(text, k)
            path.setCurrentIndex(choice["path"])
            path.activated.connect(lambda _i, c=choice, box=path: self.set_path(c, box.currentData()))
            table.setCellWidget(row, 3, path)
            label = QLineEdit(choice["label"])
            label.textEdited.connect(lambda text, c=choice: c.update(label=text))
            table.setCellWidget(row, 4, label)
        table.blockSignals(False)
        try:
            table.itemChanged.disconnect()
        except TypeError:
            pass
        table.itemChanged.connect(self._layer_checked)
        if current >= 0:
            table.selectRow(current)
        self.page(LAYERS).completeChanged.emit()

    def _rank(self, choice: dict) -> int:
        return self.chain(choice["path"]).index(choice) + 1

    def _layer_checked(self, item: QTableWidgetItem) -> None:
        if item.column() == 0:
            self.choices[item.row()]["use"] = item.checkState() == Qt.CheckState.Checked
            self._fill_layers(item.row())

    def set_path(self, choice: dict, path: int) -> None:
        choice["path"] = path
        self._fill_layers(self.choices.index(choice))

    def move(self, step: int) -> None:
        row = self.layer_table.currentRow()
        other = row + step
        if row >= 0 and 0 <= other < len(self.choices):
            self.choices[row], self.choices[other] = self.choices[other], self.choices[row]
            self._fill_layers(other)

    # ---- écran 2 : les rattachements
    def propose(self) -> None:
        """Complète les champs non encore choisis ; ce que la personne a réglé n'est pas revu."""
        for path in (0, 1):                  # une relation déclarée donne le code du niveau parent
            chain = self.chain(path)
            children = [*chain[1:], {"id": self.main.id()}]
            for above, choice in zip(chain, children):
                link = self.dialog.relation_field(choice["id"], above["id"])
                if link and link[1] in self.columns(above["id"]):
                    self.links.setdefault(above["id"], {}).setdefault("code", link[1])
        for choice in self.used():
            columns = self.columns(choice["id"])
            entry = self.links.setdefault(choice["id"], {})
            entry.setdefault("code", guess_code(columns))
            entry.setdefault("name", guess_name(columns))
        main = self.columns(self.main.id())
        for path in (0, 1):
            chain = self.chain(path)
            for above, choice in zip(chain, chain[1:]):
                entry = self.links[choice["id"]]
                if entry.get("above") != above["id"]:       # nouvel ordre : le parent est à retrouver
                    keep = "above" not in entry and entry.get("parent")
                    entry["parent"] = entry["parent"] if keep else self._guess_parent(choice["id"], above)
                    entry["above"] = above["id"]
            if chain:
                entry = self.links.setdefault((FINEST, path), {})
                if path == 0:
                    entry.setdefault("name", self.dialog.finest_name.currentData() or guess_name(main))
                if entry.get("above") != chain[-1]["id"]:
                    keep = "above" not in entry and entry.get("parent")
                    entry["parent"] = entry["parent"] if keep else self._guess_parent(self.main.id(),
                                                                                       chain[-1])
                    entry["above"] = chain[-1]["id"]

    def _guess_parent(self, child: str, above: dict) -> str:
        columns = self.columns(child)
        parents = self.columns(above["id"]).get(self.links[above["id"]]["code"], [])
        own = self.links.get(child, {}) if child != self.main.id() else {}
        hints = (above["label"], self.layer(above["id"]).name())
        link = self.dialog.relation_field(child, above["id"])
        if link and link[0] in columns and link[1] == self.links[above["id"]]["code"]:
            return link[0]
        found = guess_parent(columns, parents, exclude=(own.get("code", ""), own.get("name", "")),
                             hints=hints)
        if found != GEOMETRY or child == self.main.id():
            return found
        # pas de champ dans la couche du niveau : la couche lue porte peut-être son code
        used = [self.dialog.finest_name.currentData(),
                *[self.links.get((FINEST, k), {}).get("parent") for k in (0, 1)]]
        field = guess_finest_parent(self.columns(self.main.id()), parents, exclude=used, hints=hints)
        return FROM_FINEST + field if field else found

    def found(self, child: str, above: str, field: str) -> str:
        """« 24 / 24 » : unités du niveau dont le parent est retrouvé."""
        code = self.links[above].get("code")
        codes = self.columns(above).get(code, [])
        total = int(self.layer(child).featureCount())
        if finest_field(field):                             # compté sur les unités fines
            values = self.columns(self.main.id()).get(finest_field(field), [])
            return f"{match(values, codes)} / {len(values)} « {self.finest_edit.text() or tr('Unité')} »"
        if field == GEOMETRY:
            key = (child, above, code)
            if key not in self._spatial:
                got = parent_codes(self.data(child)[1], self.layer(child).crs(), self.data(above)[1], codes,
                                   self.layer(above).crs())
                self._spatial[key] = sum(v is not None for v in got)
            return f"{self._spatial[key]} / {total}"
        return f"{match(self.columns(child).get(field, []), codes)} / {total}"

    def _combo(self, fields: list[str], value: str, key, what: str, geometry: bool = False) -> QComboBox:
        box = QComboBox()
        box.addItem(tr("(aucun)"), "")
        if geometry:
            box.addItem(GEOMETRY_TEXT, GEOMETRY)
        for name in fields:
            box.addItem(name, name)
        if geometry and not isinstance(key, tuple):         # un niveau : codes portés par la couche lue
            for name in _field_names(self.main):
                box.addItem(FINEST_TEXT.format(name), FROM_FINEST + name)
        box.setCurrentIndex(max(0, box.findData(value)))
        box.activated.connect(lambda _i: self.set_link(key, what, box.currentData()))
        return box

    def set_link(self, key, what: str, value: str) -> None:
        self.links.setdefault(key, {})[what] = value
        self._fill_links()

    def _fill_links(self) -> None:
        rows = []
        for path in (0, 1):
            chain = self.chain(path)
            for k, choice in enumerate(chain):
                rows.append((choice["id"], choice["id"], choice["label"], chain[k - 1] if k else None, path))
            if chain:
                rows.append(((FINEST, path), self.main.id(), self.finest_edit.text() or tr("Unité"),
                             chain[-1],
                             path))
        table = self.link_table
        table.setRowCount(0)
        table.setRowCount(len(rows))
        for row, (key, identifier, label, above, path) in enumerate(rows):
            fields = _field_names(self.layer(identifier))
            entry = self.links.get(key, {})
            finest = isinstance(key, tuple)
            text = label if path == 0 else tr("{0} (second chemin)").format(label)
            table.setItem(row, 0, QTableWidgetItem(text))
            if not finest:
                table.setCellWidget(row, 1, self._combo(fields, entry.get("code", ""), key, "code"))
            if not finest or path == 0:
                table.setCellWidget(row, 2, self._combo(fields, entry.get("name", ""), key, "name"))
            table.setItem(row, 3, QTableWidgetItem(above["label"] if above else tr("(premier niveau)")))
            if above:
                table.setCellWidget(row, 4, self._combo(fields, entry.get("parent", ""), key, "parent", True))
                parent = entry.get("parent")
                table.setItem(row, 5, QTableWidgetItem(
                    self.found(identifier, above["id"], parent) if parent else "—"))
        self.page(LINKS).completeChanged.emit()

    # ---- écran 3
    def _fill_values(self) -> None:
        kept = set(self.dialog._checked_not_aggregable())
        first = not self.dialog.level_rows
        self.value_list.clear()
        for field in self.main.fields():
            if not field.isNumeric() or field.name() == "fid":
                continue
            item = QListWidgetItem(field.name())
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            on = field.name() in kept or first and looks_like_a_rate(field.name())
            item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self.value_list.addItem(item)

    def not_aggregable(self) -> list[str]:
        return [self.value_list.item(i).text() for i in range(self.value_list.count())
                if self.value_list.item(i).checkState() == Qt.CheckState.Checked]

    # ---- écran 4
    def spec(self) -> tuple[dict, dict]:
        """La déclaration et, par niveau, sa couche."""
        levels, layers, paths = [], {}, []
        for path in (0, 1):
            steps = []
            for choice in self.chain(path):
                identifier = f"l{len(levels) + 1}"
                entry = self.links.get(choice["id"], {})
                levels.append({"id": identifier, "label": choice["label"].strip(),
                               "layerName": self.layer(choice["id"]).name(), "code": entry.get("code"),
                               "name": entry.get("name")})
                layers[identifier] = self.layer(choice["id"])
                step = {"level": identifier}
                if steps:
                    step["parent"] = entry.get("parent")
                steps.append(step)
            if steps:
                labels = {x["id"]: x["label"] for x in levels}
                paths.append({"id": f"p{path + 1}", "label": " > ".join(labels[s["level"]] for s in steps),
                              "steps": steps,
                              "finestParent": self.links.get((FINEST, path), {}).get("parent")})
        spec = {"rootLabel": self.root_edit.text().strip() or tr("Ensemble"),
                "finest": {"label": self.finest_edit.text().strip() or tr("Unité"),
                           "name": self.links.get((FINEST, 0), {}).get("name")},
                "levels": levels, "paths": paths}
        if self.not_aggregable():
            spec["notAggregable"] = self.not_aggregable()
        return spec, layers

    def verify(self) -> None:
        spec, layers = self.spec()
        if check(spec):
            self.ok, text = False, (tr("<b>Déclaration incomplète.</b> Revenez à l'écran 2 : chaque "
                                       "niveau demande un champ code, un champ nom et un rattachement."))
        else:
            tree = self.dialog.level_tree(spec, layers)
            self.ok = not tree.errors
            if tree.errors:
                text = tr("<b>À corriger avant d'appliquer</b> :<br>") + "<br>".join(tree.errors)
            else:
                text = tr("<b>Les niveaux se lisent.</b><br>") + "<br>".join(self.example(spec, tree))
            if tree.warnings:
                text += tr("<br><br><b>À savoir</b> :<br>") + "<br>".join(tree.warnings)
        self.report.setText(text)
        self.page(CHECK).completeChanged.emit()

    def example(self, spec: dict, tree) -> list[str]:
        """Par chemin : les effectifs de chaque niveau, puis une descente prise en exemple."""
        labels = {x["id"]: x["label"] for x in spec["levels"]}
        finest = spec["finest"]["label"]
        lines = []
        for p, path in enumerate(spec["paths"]):
            steps = [s["level"] for s in path["steps"]]
            counts = ", ".join(f"{sum(f >= 0 for f in tree.levels[s].features)} × {labels[s]}" for s in steps)
            rows = tree.rows[p]
            # l'exemple évite, s'il se peut, les unités « Sans … »
            complete = [i for i in range(len(rows[0]))
                        if all(tree.levels[s].features[rows[k][i]] >= 0 for k, s in enumerate(steps))]
            chosen, names = complete or list(range(len(rows[0]))), [spec["rootLabel"]]
            for k, level in enumerate(steps):
                if not chosen:
                    break
                unit = rows[k][chosen[0]]
                names.append(tree.levels[level].names[unit])
                chosen = [i for i in chosen if rows[k][i] == unit]
            lines.append(tr("<br>{0}, {1} × {2}.<br>Exemple : ").format(
                             counts,
                             len(rows[0]),
                             finest)
                         + " › ".join(names) + f" › {len(chosen)} × {finest}")
        return lines

    def _enter(self, identifier: int) -> None:
        if identifier == LINKS:
            self.propose()
            self._fill_links()
        elif identifier == CHECK:
            self.verify()

    def accept(self) -> None:
        spec, layers = self.spec()
        self.dialog.apply_levels(spec, layers)
        super().accept()
