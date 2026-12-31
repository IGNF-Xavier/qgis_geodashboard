"""Champs calculés de la couche : la liste, les deux formulaires, et leur effet sur l'éditeur.

`ComputedActions` est mêlée à `WizardDialog`."""

from __future__ import annotations

from dataclasses import replace

from qgis.core import QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureRequest, QgsVectorLayer
from qgis.gui import QgsExpressionBuilderDialog
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core import reuse, wizard
from ..core.computed import MAX_COMPUTED, MAX_NAME, OPERATIONS, describe, is_total
from ..core.i18n import tr
from ..core.model import Computed
from ..core.profiler import names_a_key
from ..qgis_io import workspace
from ..qgis_io.computed import columns_for, evaluate, field_info, related_layer
from ..qgis_io.layer_reader import field_names


def _buttons(dialog: QDialog) -> QDialogButtonBox:
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    box.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Annuler"))
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class _Form(QDialog):
    """Un champ calculé : son nom, ce qu'il calcule, et un essai sur la couche avant d'accepter."""

    def __init__(self, layer: QgsVectorLayer, project, taken: set[str], parent=None, related=None) -> None:
        super().__init__(parent)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.layer, self.project, self.related = layer, project, related
        self.taken = {name.casefold() for name in [*taken, *layer.fields().names()]}
        self.spec: Computed | None = None
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(MAX_NAME)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.form = QFormLayout()
        self.form.addRow(tr("Nom du champ"), self.name_edit)
        outer = QVBoxLayout(self)
        outer.addLayout(self.form)
        outer.addWidget(self.status)
        outer.addWidget(_buttons(self))
        self.resize(560, 0)

    def built(self) -> Computed:
        raise NotImplementedError

    def accept(self) -> None:
        spec = self.built()
        if not spec.name:
            self.status.setText(tr("Donnez un nom au champ."))
            return
        if spec.name.casefold() in self.taken:
            self.status.setText(tr("Ce nom est déjà pris par un champ de la couche ou un autre champ "
                                   "calculé."))
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            _values, problems = evaluate(self.layer, [spec], self.related, self.project)
        finally:
            QApplication.restoreOverrideCursor()
        if problems:
            self.status.setText(problems[0])
            return
        self.spec = spec
        super().accept()


class ExpressionForm(_Form):
    def __init__(self, layer, project, taken, spec: Computed | None = None, parent=None,
                 related=None) -> None:
        super().__init__(layer, project, taken, parent, related)
        self.setWindowTitle(tr("Champ calculé"))
        self.expression_edit = QPlainTextEdit()
        self.expression_edit.setPlaceholderText('"actifs" / "population" * 100')
        self.expression_edit.setMaximumHeight(90)
        self.builder_button = QPushButton(tr("Constructeur d'expression de QGIS…"))
        self.builder_button.clicked.connect(lambda: self.open_builder())
        self.form.addRow(tr("Expression"), self.expression_edit)
        self.form.addRow("", self.builder_button)
        if spec is not None:
            self.name_edit.setText(spec.name)
            self.expression_edit.setPlainText(spec.expression)

    def open_builder(self) -> None:
        context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(self.layer))
        builder = QgsExpressionBuilderDialog(self.layer, self.expression_edit.toPlainText(), self,
                                             "geodashboard", context)
        builder.setWindowModality(Qt.WindowModality.WindowModal)
        if builder.exec():
            self.expression_edit.setPlainText(builder.expressionText())

    def built(self) -> Computed:
        return Computed(self.name_edit.text().strip(), self.expression_edit.toPlainText().strip())


class TotalForm(_Form):
    """Total d'une table liée (1-N) : nombre de lignes, somme, moyenne… par entité de la couche."""

    def __init__(self, layer, project, taken, spec: Computed | None = None, parent=None,
                 related=None) -> None:
        super().__init__(layer, project, taken, parent, related)
        self.setWindowTitle(tr("Total d'une table liée"))
        self.layers = [x for x in project.mapLayers().values()
                       if isinstance(x, QgsVectorLayer) and x.isValid() and x.id() != layer.id()]
        self.layers.sort(key=lambda x: x.name().casefold())
        self.relation_box = QComboBox()
        self.relation_box.addItem(tr("(à la main)"), None)
        for relation in project.relationManager().relations().values():
            pairs = relation.fieldPairs()                # {champ de la table liée : champ de la couche}
            child = relation.referencingLayer()
            if relation.referencedLayerId() == layer.id() and child is not None and len(pairs) == 1:
                key, match = next(iter(pairs.items()))
                self.relation_box.addItem(relation.name() or relation.id(), (child.id(), key, match))
        self.layer_box, self.operation_box, self.field_box = QComboBox(), QComboBox(), QComboBox()
        self.key_box, self.match_box = QComboBox(), QComboBox()
        for table in self.layers:
            self.layer_box.addItem(table.name(), table.id())
        for key, label in OPERATIONS.items():
            self.operation_box.addItem(label, key)
        self.match_box.addItems(field_names(layer))
        if self.relation_box.count() > 1:
            self.form.addRow(tr("Relation du projet"), self.relation_box)
        self.form.addRow(tr("Table liée"), self.layer_box)
        self.form.addRow(tr("Calcul"), self.operation_box)
        self.form.addRow(tr("Champ totalisé"), self.field_box)
        self.form.addRow(tr("Champ de la table liée"), self.key_box)
        self.form.addRow(tr("désigne le champ de la couche"), self.match_box)
        self.layer_box.currentIndexChanged.connect(lambda _i: self.fill_fields())
        self.operation_box.currentIndexChanged.connect(lambda _i: self.operation_changed())
        self.relation_box.currentIndexChanged.connect(lambda _i: self.relation_chosen())
        self.key_box.currentIndexChanged.connect(lambda _i: self.pick_field())
        self.fill_fields()
        if spec is None:
            if self.relation_box.count() > 1:
                self.relation_box.setCurrentIndex(1)
        else:
            self.name_edit.setText(spec.name)
            self.layer_box.setCurrentIndex(max(0, self.layer_box.findText(spec.layer)))
            self.operation_box.setCurrentIndex(max(0, self.operation_box.findData(spec.operation)))
            self.key_box.setCurrentText(spec.key)
            self.field_box.setCurrentText(spec.field)
            self.match_box.setCurrentText(spec.match)
        self.operation_changed()

    def child(self) -> QgsVectorLayer | None:
        return next((x for x in self.layers if x.id() == self.layer_box.currentData()), None)

    def fill_fields(self) -> None:
        child = self.child()
        for box in (self.field_box, self.key_box):
            box.clear()
        if child is None:
            return
        self.field_box.addItems([f.name() for f in child.fields() if f.isNumeric()])
        self.key_box.addItems(field_names(child))
        self.field_box.setCurrentIndex(-1)
        self.pick_field()

    def pick_field(self) -> None:
        """Proposer un champ qu'on peut totaliser : ni identifiant, ni code, ni la clé de la liaison.
        Faute d'en trouver un, rien n'est proposé."""
        child = self.child()
        if child is None:
            return
        keys = {child.fields()[i].name() for i in child.primaryKeyAttributes()} | {self.key_box.currentText()}

        def fits(name: str) -> bool:
            return name not in keys and not names_a_key(name)

        if fits(self.field_box.currentText()) and self.field_box.currentIndex() >= 0:
            return
        self.field_box.setCurrentIndex(next(
            (i for i in range(self.field_box.count()) if fits(self.field_box.itemText(i))), -1))

    def operation_changed(self) -> None:
        self.field_box.setEnabled(self.operation_box.currentData() != "count")

    def relation_chosen(self) -> None:
        chosen = self.relation_box.currentData()
        if chosen:
            child, key, match = chosen
            self.layer_box.setCurrentIndex(max(0, self.layer_box.findData(child)))
            self.key_box.setCurrentText(key)
            self.match_box.setCurrentText(match)

    def built(self) -> Computed:
        child, operation = self.child(), self.operation_box.currentData()
        return Computed(self.name_edit.text().strip(), layer=child.name() if child else "",
                        key=self.key_box.currentText(), match=self.match_box.currentText(),
                        operation=operation,
                        field="" if operation == "count" else self.field_box.currentText())

    def accept(self) -> None:
        if self.child() is None:
            self.status.setText(tr("Ajoutez d'abord la table liée au projet."))
            return
        if self.operation_box.currentData() != "count" and self.field_box.currentIndex() < 0:
            self.status.setText(tr("Choisissez le champ à totaliser."))
            return
        super().accept()


class ComputedDialog(QDialog):
    """La liste des champs calculés de la couche ; `specs` à l'acceptation."""

    def __init__(self, layer, specs, project, parent=None, related=None) -> None:
        super().__init__(parent)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.layer, self.project, self.related = layer, project, related
        self.specs: list[Computed] = list(specs)
        self.setWindowTitle(tr("Champs calculés"))
        outer = QVBoxLayout(self)
        intro = QLabel(tr("Un champ calculé s'utilise comme un champ de la couche : carte, chiffres, "
                          "graphiques, filtres. La couche n'est pas modifiée : les valeurs sont "
                          "calculées à chaque lecture et à chaque export."))
        intro.setWordWrap(True)
        outer.addWidget(intro)
        self.listing = QListWidget()
        outer.addWidget(self.listing)
        row = QHBoxLayout()
        self.add_button = QPushButton(tr("Ajouter une expression…"))
        self.total_button = QPushButton(tr("Ajouter un total d'une table liée…"))
        self.edit_button, self.remove_button = QPushButton(tr("Modifier…")), QPushButton(tr("Retirer"))
        for button in (self.add_button, self.total_button, self.edit_button, self.remove_button):
            row.addWidget(button)
        outer.addLayout(row)
        outer.addWidget(_buttons(self))
        self.add_button.clicked.connect(lambda: self.open_form(ExpressionForm))
        self.total_button.clicked.connect(lambda: self.open_form(TotalForm))
        self.edit_button.clicked.connect(lambda: self.edit())
        self.listing.itemDoubleClicked.connect(lambda _item: self.edit())
        self.listing.currentRowChanged.connect(lambda _row: self.update_buttons())
        self.remove_button.clicked.connect(lambda: self.remove())
        self.resize(640, 360)
        self.fill()

    def fill(self, row: int = -1) -> None:
        self.listing.clear()
        self.listing.addItems([f"{s.name} = {describe(s)}" for s in self.specs])
        self.listing.setCurrentRow(row)
        self.update_buttons()

    def update_buttons(self) -> None:
        selected = 0 <= self.listing.currentRow() < len(self.specs)
        self.edit_button.setEnabled(selected)
        self.remove_button.setEnabled(selected)
        for button in (self.add_button, self.total_button):
            button.setEnabled(len(self.specs) < MAX_COMPUTED)

    def form(self, kind: type[_Form], row: int = -1) -> _Form:
        """Formulaire d'un nouveau champ, ou de celui de la ligne `row`."""
        spec = self.specs[row] if row >= 0 else None
        taken = {s.name for k, s in enumerate(self.specs) if k != row}
        return kind(self.layer, self.project, taken, spec, self, self.related)

    def keep(self, spec: Computed, row: int = -1) -> None:
        if row >= 0:
            self.specs[row] = spec
        else:
            self.specs.append(spec)
            row = len(self.specs) - 1
        self.fill(row)

    def open_form(self, kind: type[_Form], row: int = -1) -> None:
        form = self.form(kind, row)
        if form.exec():
            self.keep(form.spec, row)

    def edit(self) -> None:
        row = self.listing.currentRow()
        if 0 <= row < len(self.specs):
            self.open_form(TotalForm if is_total(self.specs[row]) else ExpressionForm, row)

    def remove(self) -> None:
        row = self.listing.currentRow()
        if 0 <= row < len(self.specs):
            del self.specs[row]
            self.fill(min(row, len(self.specs) - 1))


class ComputedActions:
    """Dans l'éditeur : `self.computed` (définitions) et les colonnes qu'elles ajoutent aux données lues."""

    def _computed_row(self) -> QWidget:
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0)
        self.computed_label = QLabel()
        self.computed_label.setWordWrap(True)
        line.addWidget(self.computed_label, 1)
        self.computed_button = QPushButton(tr("Champs calculés…"))
        self.computed_button.setToolTip(tr("Ajouter un champ par une expression QGIS, ou le total d'une "
                                           "table liée (1-N)."))
        self.computed_button.clicked.connect(lambda: self.open_computed())
        line.addWidget(self.computed_button)
        return holder

    def fill_computed_row(self) -> None:
        names = [s.name for s in self.computed]
        text = tr("Champs calculés : {0}").format(", ".join(names)) if names else ""
        if self.computed_problems:
            text += "\n" + "\n".join(self.computed_problems)
        self.computed_label.setText(text)

    def computed_layers(self, dashboard) -> dict[str, QgsVectorLayer]:
        """Tables liées à garder dans le dossier de travail, sous la clé qu'il attend."""
        found = {}
        for k, name in enumerate(workspace.related_names(dashboard)):
            spec = next(c for c in dashboard.computed if c.layer == name)
            layer = related_layer(spec, self.related_opened, self.project)
            if layer is not None:
                found[f"computed-{k}"] = layer
        return found

    def with_computed(self, layer: QgsVectorLayer, columns: dict) -> tuple[dict, list]:
        """Les colonnes lues et les champs calculés ; aussi la description de ceux-ci."""
        self.computed_added, self.computed_problems = set(), []
        if not self.computed:
            return columns, []
        values, self.computed_problems = evaluate(layer, self.computed, self.related_opened, self.project)
        fids = self.read_fids
        if len(fids) != len(next(iter(columns.values()), fids)):
            request = QgsFeatureRequest().setNoAttributes()
            fids = self.read_fids = [f.id() for f in layer.getFeatures(request)]
        self.computed_added = set(values)
        return ({**columns, **columns_for(values, fids)},
                [field_info(name, found) for name, found in values.items()])

    def open_computed(self, *, show: bool = True) -> ComputedDialog | None:
        if self.layer is None or self.table is None:
            return None
        dialog = ComputedDialog(self.layer, self.computed, self.project, self, self.related_opened)
        if show and dialog.exec():
            self.set_computed(dialog.specs)
        return dialog

    def set_computed(self, specs: list[Computed]) -> None:
        """Remplace les champs calculés : les choix faits restent, ce qui utilisait un champ retiré
        s'en va et est signalé."""
        if self.layer is None or self.table is None or specs == self.computed:
            return
        removed = self.computed_added - {s.name for s in specs}
        before = wizard.restore(self.build()) if removed else None
        saved_state, snapshot = self.saved_state, self.snapshot
        base = {n: v for n, v in self.raw_columns.items() if n not in self.computed_added}
        for spec in specs:                  # un champ redéfini reçoit un rôle proposé à neuf
            if spec not in self.computed:
                self.table.roles.pop(spec.name, None)
        self.computed = list(specs)
        self.data_read(self.layer, base)
        gaps = []
        if before is not None:
            available: dict = {None: set(self.raw_columns)}
            for table in before.tables:
                layer = self.table_layer(table)
                available[table["id"]] = None if layer is None else set(field_names(layer))
            adapted, gaps = reuse.adapt(replace(before, computed=list(specs)), available)
            self.apply_saved(adapted)
        self.saved_state, self.snapshot = saved_state, snapshot     # à enregistrer
        if gaps:
            self.read_status.setText(reuse.summary(gaps))
        self.update_buttons()
