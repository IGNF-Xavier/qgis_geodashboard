"""Couches posées par-dessus la carte (camps sur des gouvernorats…), réglées avec la carte.

Mêlé à `WizardDialog`. Chaque entrée : la couche, sa couleur, son nom en légende, le champ montré au survol et
les valeurs qui l'accompagnent ; seuls ces champs sont exportés.
"""

from __future__ import annotations

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeatureRequest,
    QgsGeometry,
    QgsVectorLayer,
)
from qgis.gui import QgsColorButton
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.config import MAX_OVERLAYS
from ..core.i18n import tr
from ..core.model import Overlay
from .layout_canvas import shape_of

COLORS = ("#d62728", "#1f1f1f", "#9467bd", "#e377c2", "#17becf")
MAX_VALUE_FIELDS = 6


class OverlayActions:
    overlays: list[dict]

    def _overlay_widget(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.overlay_source = QComboBox()
        self.overlay_source.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.overlay_source.setMinimumContentsLength(10)
        self.overlay_add = QPushButton(tr("Superposer"))
        row.addWidget(self.overlay_source, 1)
        row.addWidget(self.overlay_add)
        layout.addLayout(row)
        self.overlay_list = QListWidget()
        self.overlay_list.setMaximumHeight(70)
        layout.addWidget(self.overlay_list)
        self.overlay_form = QWidget()
        form = QVBoxLayout(self.overlay_form)
        form.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        self.overlay_color = QgsColorButton()
        self.overlay_label = QLineEdit()
        self.overlay_label.setPlaceholderText(tr("Nom dans la légende"))
        self.overlay_remove = QPushButton(tr("Retirer"))
        head.addWidget(self.overlay_color)
        head.addWidget(self.overlay_label, 1)
        head.addWidget(self.overlay_remove)
        form.addLayout(head)
        form.addWidget(QLabel(tr("Nom affiché au survol")))
        self.overlay_name = QComboBox()
        form.addWidget(self.overlay_name)
        form.addWidget(QLabel(tr("Valeurs affichées au survol ({0} au plus) — diffusées").format(
                                  MAX_VALUE_FIELDS)))
        self.overlay_values = QListWidget()
        self.overlay_values.setMaximumHeight(90)
        form.addWidget(self.overlay_values)
        layout.addWidget(self.overlay_form)
        self.overlays = []
        self.overlay_add.clicked.connect(lambda: self.add_overlay())
        self.overlay_remove.clicked.connect(self.remove_overlay)
        self.overlay_list.currentRowChanged.connect(self.load_overlay)
        self.overlay_color.colorChanged.connect(lambda _c: self.overlay_edited())
        self.overlay_label.textEdited.connect(lambda _t: self.overlay_edited())
        self.overlay_name.activated.connect(lambda _i: self.overlay_edited())
        self.overlay_values.itemChanged.connect(lambda _i: self.overlay_edited())
        self.overlay_form.setVisible(False)
        self.overlay_list.setVisible(False)
        return box

    def overlay_layers_available(self) -> list[QgsVectorLayer]:
        used = {entry["layer"].id() for entry in self.overlays}
        main = self.layer.id() if self.layer is not None else ""
        return [layer for layer in self.project.mapLayers().values()
                if isinstance(layer, QgsVectorLayer) and layer.isValid() and layer.isSpatial()
                and layer.id() != main and layer.id() not in used]

    def fill_overlays(self, select: int = 0) -> None:
        self.overlay_source.clear()
        for layer in sorted(self.overlay_layers_available(), key=lambda x: x.name().casefold()):
            self.overlay_source.addItem(layer.name(), layer.id())
        self.overlay_add.setEnabled(self.overlay_source.count() > 0 and len(self.overlays) < MAX_OVERLAYS)
        self.overlay_list.blockSignals(True)
        self.overlay_list.clear()
        for entry in self.overlays:
            self.overlay_list.addItem(entry["label"] or entry["layer"].name())
        self.overlay_list.blockSignals(False)
        self.overlay_list.setVisible(bool(self.overlays))
        row = min(select, len(self.overlays) - 1)
        self.overlay_list.setCurrentRow(row)
        self.load_overlay(row)

    def add_overlay(self, layer: QgsVectorLayer | None = None) -> None:
        layer = layer or self.project.mapLayer(self.overlay_source.currentData() or "")
        if layer is None or len(self.overlays) >= MAX_OVERLAYS:
            return
        names = [f.name() for f in layer.fields() if f.name().lower() != "fid"]
        name = next((n for n in names if any(w in n.lower() for w in ("nom", "name", "libel"))), "")
        used = {entry["id"] for entry in self.overlays}
        key = next(f"o{n}" for n in range(1, 100) if f"o{n}" not in used)
        self.overlays.append({"id": key, "layer": layer, "label": layer.name(),
                              "color": COLORS[len(self.overlays) % len(COLORS)], "name_field": name,
                              "fields": []})
        self.fill_overlays(len(self.overlays) - 1)
        self.live.start()

    def remove_overlay(self) -> None:
        row = self.overlay_list.currentRow()
        if 0 <= row < len(self.overlays):
            del self.overlays[row]
            self.fill_overlays(row)
            self.live.start()

    def load_overlay(self, row: int) -> None:
        enabled = 0 <= row < len(self.overlays)
        self.overlay_form.setVisible(enabled)
        if not enabled:
            return
        entry = self.overlays[row]
        widgets = (self.overlay_color, self.overlay_name, self.overlay_values)
        for widget in widgets:
            widget.blockSignals(True)
        self.overlay_color.setColor(QColor(entry["color"]))
        self.overlay_label.setText(entry["label"])
        names = [f.name() for f in entry["layer"].fields() if f.name().lower() != "fid"]
        self.overlay_name.clear()
        self.overlay_name.addItem(tr("(aucun)"), "")
        for name in names:
            self.overlay_name.addItem(name, name)
        self.overlay_name.setCurrentIndex(max(0, self.overlay_name.findData(entry["name_field"])))
        self.overlay_values.clear()
        for name in names:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in entry["fields"] else Qt.CheckState.Unchecked)
            self.overlay_values.addItem(item)
        for widget in widgets:
            widget.blockSignals(False)

    def overlay_edited(self) -> None:
        row = self.overlay_list.currentRow()
        if not 0 <= row < len(self.overlays):
            return
        checked = [self.overlay_values.item(i).data(Qt.ItemDataRole.UserRole)
                   for i in range(self.overlay_values.count())
                   if self.overlay_values.item(i).checkState() == Qt.CheckState.Checked]
        self.overlays[row].update(color=self.overlay_color.color().name(),
                                  label=self.overlay_label.text().strip()[:120],
                                  name_field=self.overlay_name.currentData() or "",
                                  fields=checked[:MAX_VALUE_FIELDS])
        self.overlay_list.item(row).setText(self.overlays[row]["label"] or self.overlays[row]["layer"].name())
        self.live.start()

    # ---- vers le dashboard, et retour
    def overlay_specs(self) -> list[Overlay]:
        return [Overlay(e["id"], e["layer"].name(), e["color"], e["label"], e["name_field"],
                        list(e["fields"])) for e in self.overlays]

    def overlay_map(self) -> dict[str, QgsVectorLayer]:
        return {e["id"]: e["layer"] for e in self.overlays}

    def restore_overlays(self, saved: list[Overlay]) -> list[str]:
        """Retrouve chaque couche (celle du dossier de travail, sinon par son nom) ; rend les manquantes."""
        self.overlays, missing = [], []
        for spec in saved:
            layer = self.opened_layers.get(spec.id) or next(iter(self.project.mapLayersByName(
                spec.layer_name)), None)
            if not isinstance(layer, QgsVectorLayer) or not layer.isValid() or not layer.isSpatial():
                missing.append(spec.layer_name)
                continue
            names = layer.fields().names()
            self.overlays.append({"id": spec.id, "layer": layer, "label": spec.label, "color": spec.color,
                                  "name_field": spec.name_field if spec.name_field in names else "",
                                  "fields": [f for f in spec.fields if f in names]})
        self.fill_overlays()
        return missing

    def overlay_shapes(self) -> list[tuple[str, str, list]]:
        """Pour l'aperçu : (couleur, nom, formes en Web Mercator). Les couches superposées sont légères."""
        out = []
        for entry in self.overlays:
            layer = entry["layer"]
            move = QgsCoordinateTransform(layer.crs(), QgsCoordinateReferenceSystem("EPSG:3857"),
                                          self.project)
            shapes = []
            for feature in layer.getFeatures(QgsFeatureRequest().setNoAttributes().setLimit(2000)):
                geometry = QgsGeometry(feature.geometry())
                if not geometry.isNull():
                    geometry.transform(move)
                    shapes.append(shape_of(geometry))
            out.append((entry["color"], entry["label"], [s for s in shapes if s is not None]))
        return out
