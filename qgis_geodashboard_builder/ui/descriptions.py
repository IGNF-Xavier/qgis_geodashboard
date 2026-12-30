"""Description des données dans l'assistant : projet QGIS et fichiers SDMX, ISO 19110 ou Data Package.

Tout est facultatif. Ce qui est reconnu sert de proposition : libellés, unités, codes traduits, valeurs
« sans information », rôles, tables liées et rattachements entre niveaux. Ce que la personne a réglé
à la main l'emporte toujours.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from qgis.core import Qgis, QgsProviderRegistry, QgsVectorLayer
from qgis.PyQt import sip
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.cleaning import Cleaning, apply_cleaning, parse_number
from ..core.describe.files import FILE_FILTER, read_file
from ..core.describe.model import (
    DIMENSION,
    IDENTIFIER,
    MEASURE,
    NAME,
    QGIS,
    TIME,
    Description,
    DescriptionError,
    Plan,
    Relation,
    fold,
    plan,
)
from ..core.forms import is_year_column
from ..core.i18n import colon, tr
from ..core.model import Role
from ..core.profiler import Kind, profile_table
from ..qgis_io.describe_project import describe_project
from ..qgis_io.layer_reader import field_aliases, field_names

TEXT_ROLES = {DIMENSION: Role.NOMINAL, IDENTIFIER: Role.IDENTIFIER, NAME: Role.NAME, TIME: Role.TEMPORAL}
NUMERIC_ROLES = {Role.COUNT, Role.RATE, Role.MEASURE}
ID_WORDS = ("code", "id", "insee", "key", "cle")
SHOWN_LINKS = 6


def table_names(layer: QgsVectorLayer) -> list[str]:
    """Noms sous lesquels une description peut désigner la couche."""
    names = [layer.id(), layer.name()]
    if layer.providerType() in ("ogr", "delimitedtext"):
        parts = QgsProviderRegistry.instance().decodeUri(layer.providerType(), layer.source())
        path = str(parts.get("path") or "")
        names += [str(parts.get("layerName") or ""), Path(path).stem if path else ""]
    return [n for n in dict.fromkeys(names) if n]


def gone(layer) -> bool:
    """La couche a été retirée du projet : l'objet QGIS n'existe plus."""
    return layer is None or sip.isdeleted(layer)


def _has_surface(layer: QgsVectorLayer) -> bool:
    return layer.geometryType() == Qgis.GeometryType.Polygon


class DescriptionActions:
    def _description_box(self) -> QWidget:
        self.description_files: list[tuple[str, Description]] = []
        self.project_description = Description(QGIS)
        self.data_plan = Plan()
        self.value_labels: dict[str, dict[str, str]] = {}
        self.saved_value_labels: dict[str, dict[str, str]] = {}      # ceux d'un dashboard repris
        self.cached_labels: dict[str, str] = {}
        self.cached_units: dict[str, str] = {}
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("<b>Description des données</b> (facultatif) : les alias, listes de valeurs "
                          "et relations du projet QGIS sont repris. Un fichier SDMX, ISO 19110 ou "
                          "datapackage.json les complète."))
        title.setWordWrap(True)
        layout.addWidget(title)
        row = QHBoxLayout()
        self.description_add = QPushButton(tr("Ajouter une description…"))
        self.description_clear = QPushButton(tr("Retirer les fichiers"))
        self.description_tables = QPushButton(tr("Ajouter les tables liées"))
        for button in (self.description_add, self.description_clear, self.description_tables):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        self.description_translate = QCheckBox(tr("Afficher les libellés à la place des codes"))
        self.description_translate.setChecked(True)
        self.description_translate.setVisible(False)
        layout.addWidget(self.description_translate)
        self.description_note = QLabel()
        self.description_note.setWordWrap(True)
        layout.addWidget(self.description_note)
        self.description_add.clicked.connect(lambda: self.add_description())
        self.description_clear.clicked.connect(self.clear_descriptions)
        self.description_tables.clicked.connect(self.add_linked_tables)
        self.description_translate.toggled.connect(lambda _on: self.descriptions_changed())
        self.description_clear.setEnabled(False)
        self.description_tables.setEnabled(False)
        return holder

    # ---- les sources
    def add_description(self, path: str | None = None) -> None:
        if path is None:
            path, _filter = QFileDialog.getOpenFileName(self, tr("Description des données"), "", FILE_FILTER)
            if not path:
                return
        try:
            description = read_file(path)
        except DescriptionError as exc:
            self.description_note.setText(f"« {Path(path).name} »{colon()}{exc}")
            return
        self.description_files = [f for f in self.description_files if f[0] != path] + [(path, description)]
        self.description_clear.setEnabled(True)
        self.descriptions_changed()

    def clear_descriptions(self) -> None:
        self.description_files = []
        self.description_clear.setEnabled(False)
        self.descriptions_changed()

    def descriptions(self) -> list[Description]:
        return [self.project_description, *[d for _path, d in self.description_files]]

    def descriptions_changed(self) -> None:
        """Après un ajout ou un retrait : la couche déjà lue est relue avec la nouvelle description."""
        if self.layer is None or not getattr(self, "raw_columns", None):
            found = ", ".join(tr("{0} ({1}, {2} table(s))").format(
                                  Path(p).name,
                                  d.source,
                                  len(d.tables))
                              for p, d in self.description_files)
            text = tr("Chargé : {0}. Appliqué à la lecture des données.").format(found) if found else ""
            self.description_note.setText(text)
            return
        self.data_read(self.layer, self.raw_columns)

    def plan_for(self, layer: QgsVectorLayer, columns) -> Plan:
        return Plan() if gone(layer) else plan(self.descriptions(), table_names(layer), list(columns))

    @staticmethod
    def split_missing(values: list[str]) -> tuple[tuple[float, ...], tuple[str, ...]]:
        """Valeurs « sans information » déclarées : (codes numériques, textes)."""
        codes = tuple(dict.fromkeys(n for n in map(parse_number, values) if n is not None))
        return codes, tuple(v for v in values if parse_number(v) is None)

    def read_descriptions(self, layer: QgsVectorLayer, columns) -> Plan:
        self.project_description = describe_project(self.project)
        self.data_plan = self.plan_for(layer, columns)
        return self.data_plan

    # ---- ce que le plugin en reprend
    def protected_fields(self) -> set[str]:
        """Champs qui servent de clés (jointures, niveaux) : leurs codes restent tels quels."""
        keys = {e[k] for e in self.extra for k in ("join_field", "join_to") if e[k]}
        for relation in self.linked_relations():
            keys.update(relation.fields, relation.ref_fields)
        for row in self.level_rows:
            keys.update(str(w.currentData()) for w in row["widgets"][3:] if hasattr(w, "currentData"))
        return keys

    def refresh_description_values(self) -> None:
        """Libellés, unités et codes traduits de la couche et des tables complémentaires (en mémoire)."""
        plans = [self.data_plan, *[self.plan_for(e["layer"], e["raw"] or ()) for e in self.extra]]
        labels, units, values = {}, {}, {}
        for found in reversed(plans):                 # la couche principale l'emporte
            labels.update(found.labels)
            units.update(found.units)
            values.update(found.value_labels)
        self.cached_labels, self.cached_units = labels, units
        values = {**values, **self.saved_value_labels}
        self.description_translate.setVisible(bool(values))
        if not self.description_translate.isChecked():
            values = {}
        protected = self.protected_fields()
        self.value_labels = {n: p for n, p in values.items() if n not in protected}

    def effective_cleaning(self) -> Cleaning | None:
        if self.cleaning is None:
            return None
        return replace(self.cleaning, value_labels=self.value_labels)

    def effective_units(self) -> dict[str, str]:
        return {**self.cached_units, **self.user_units}

    def apply_description_roles(self, table, plan_: Plan, kept) -> None:
        """Rôles que la description permet d'affirmer ; les champs confirmés ne sont pas revus."""
        numeric = {c.name for c in table.columns if c.kind is Kind.NUMERIC}
        for name, wanted in [*plan_.roles.items(), *[(n, "rate") for n in plan_.rates]]:
            if name in kept or name not in table.roles:
                continue
            proposal = table.roles[name]
            role = None
            if name in plan_.rates or wanted == "rate":
                role = Role.RATE if name in numeric else None
            elif wanted == MEASURE:
                role = proposal.role if proposal.role in NUMERIC_ROLES else Role.MEASURE
                role = role if name in numeric else None
            else:
                role = TEXT_ROLES.get(wanted)
            if role is None:
                continue
            source = ", ".join(plan_.sources)
            table.roles[name] = replace(proposal, role=role, confidence="high",
                                        reasons=(tr("d'après la description ({0})").format(source),))

    # ---- relations
    def _layer_named(self, name: str) -> QgsVectorLayer | None:
        direct = self.project.mapLayer(name)
        if direct is not None:
            return direct
        wanted = {fold(name)}
        for description in self.descriptions():
            for table in description.tables:
                if fold(table.name) == fold(name):
                    wanted.update(fold(a) for a in (table.label, *table.aliases) if a)
        layers = (x for x in self.project.mapLayers().values() if isinstance(x, QgsVectorLayer))
        return next((x for x in layers if wanted & {fold(n) for n in table_names(x)}), None)

    def linked_relations(self) -> list[Relation]:
        """Relations dont les deux tables sont des couches du projet, désignées par leur identifiant."""
        out, seen = [], set()
        for description in self.descriptions():
            for relation in description.relations:
                child, parent = self._layer_named(relation.table), self._layer_named(relation.ref_table)
                if child is None or parent is None or child is parent:
                    continue
                fields, ref_fields = relation.fields, relation.ref_fields
                if not fields:
                    shared = self._shared_key(child, parent)
                    if not shared:
                        continue
                    fields, ref_fields = [shared[0]], [shared[1]]
                pair = frozenset([(child.id(), tuple(fields)), (parent.id(), tuple(ref_fields))])
                if pair not in seen:
                    seen.add(pair)
                    out.append(replace(relation, table=child.id(), ref_table=parent.id(), fields=list(fields),
                                       ref_fields=list(ref_fields)))
        return out

    @staticmethod
    def _shared_key(child: QgsVectorLayer, parent: QgsVectorLayer) -> tuple[str, str] | None:
        """Sans clés déclarées : le seul champ de même nom, de préférence un identifiant."""
        theirs = {fold(n): n for n in field_names(parent)}
        shared = [(n, theirs[fold(n)]) for n in field_names(child) if fold(n) in theirs]
        keys = [p for p in shared if any(w in fold(p[0]) for w in ID_WORDS)]
        found = keys if len(keys) == 1 else shared
        return found[0] if len(found) == 1 else None

    def linked_tables(self) -> list[tuple[QgsVectorLayer, str, str]]:
        """Tables sans surfaces liées à la couche lue : (couche, son champ, champ de la couche lue)."""
        if gone(self.layer):
            return []
        used = {e["layer"].id() for e in self.extra if not gone(e["layer"])} | {self.layer.id()}
        out = []
        for relation in self.linked_relations():
            if len(relation.fields) != 1:
                continue
            if relation.table == self.layer.id():
                other, theirs, ours = relation.ref_table, relation.ref_fields[0], relation.fields[0]
            elif relation.ref_table == self.layer.id():
                other, theirs, ours = relation.table, relation.fields[0], relation.ref_fields[0]
            else:
                continue
            layer = self.project.mapLayer(other)
            if layer is not None and other not in used and not _has_surface(layer):
                used.add(other)
                out.append((layer, theirs, ours))
        return out

    def add_linked_tables(self) -> None:
        for layer, theirs, ours in self.linked_tables():
            self.add_extra(layer=layer, join_field=theirs, join_to=ours)
        self.refresh_description()

    def relation_field(self, child_id: str, parent_id: str) -> tuple[str, str] | None:
        """(champ de l'enfant, champ du parent) d'une relation déclarée entre deux couches."""
        for relation in self.linked_relations():
            if relation.table == child_id and relation.ref_table == parent_id and len(relation.fields) == 1:
                return relation.fields[0], relation.ref_fields[0]
        return None

    # ---- ce qu'on en dit
    def refresh_description(self) -> None:
        pending = self.linked_tables()
        self.description_tables.setEnabled(bool(pending))
        found = self.data_plan
        lines = []
        if not found.is_empty():
            parts = [tr("{0} libellé(s)").format(len(found.labels))]
            if found.units:
                parts.append(tr("{0} unité(s)").format(len(found.units)))
            if found.roles:
                parts.append(tr("{0} rôle(s)").format(len(found.roles)))
            if self.value_labels:
                parts.append(tr("{0} champ(s) aux codes traduits").format(len(self.value_labels)))
            if found.missing or found.suggested:
                parts.append(tr("{0} valeur(s) « sans information »").format(
                                 len(found.missing) + len(found.suggested)))
            lines.append(tr("Couche reconnue par : {0}. Repris : {1}.").format(
                             ', '.join(found.sources),
                             ', '.join(parts)))
        elif self.description_files and self.layer is not None:
            lines.append(tr("Aucun fichier ne décrit cette couche (ni par son nom, ni par ses champs)."))
        if pending:
            links = [f"{layer.name()} ({theirs} = {ours})" for layer, theirs, ours in pending[:SHOWN_LINKS]]
            lines.append(tr("Tables liées : ") + ", ".join(links) + ".")
        for name, codes in found.totals.items():
            shown = ", ".join(codes)
            lines.append(tr("Le champ « {0} » contient un code de total ({1}) : filtrez la couche avant "
                            "d'additionner, sinon le total est compté deux fois.").format(
                             name,
                             shown))
        for description in self.descriptions():
            lines += description.notes
        self.description_note.setText("\n".join(lines))

    def profile_extra(self, entry: dict) -> None:
        """Nettoie, traduit et profile une table complémentaire lue."""
        cleaned = entry["raw"]
        if self.cleaning is not None:
            cleaned, _report = apply_cleaning(cleaned, self.effective_cleaning())
        entry["columns"] = cleaned
        entry["table"] = table = profile_table(cleaned, labels=field_aliases(entry["layer"]))
        self.apply_description_roles(table, self.plan_for(entry["layer"], list(cleaned)), ())
        roles = {name: proposal.role for name, proposal in table.roles.items()}
        for column in table.columns:          # pas de confirmation ici : tout nombre est une mesure
            if column.kind is Kind.NUMERIC and is_year_column(column.name, cleaned.get(column.name, [])):
                roles[column.name] = Role.NOMINAL    # sauf des années : elles servent d'axe
            elif column.kind is Kind.NUMERIC and roles.get(column.name) not in NUMERIC_ROLES:
                roles[column.name] = Role.MEASURE
        entry["roles"] = roles
