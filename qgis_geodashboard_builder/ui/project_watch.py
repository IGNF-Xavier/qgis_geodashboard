"""L'éditeur reste ouvert pendant qu'on travaille dans QGIS : il suit ce que devient le projet.

`ProjectWatch` est mêlée à `WizardDialog`. Couches ajoutées : les listes suivent. Couches retirées : ce qui
en dépend est retiré, sans erreur. Couches modifiées : un bandeau propose de relire. Projet fermé ou
remplacé : un travail non enregistré peut encore l'être, ses couches étant là, puis l'éditeur se ferme."""

from __future__ import annotations

from contextlib import suppress

from qgis.core import QgsVectorLayer
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QWidget

from ..core.i18n import tr
from .descriptions import gone

CHANGES = ("layerModified", "editingStopped", "dataChanged", "subsetStringChanged", "updatedFields")


class ProjectWatch:
    def watch_project(self) -> None:
        self.watched: list[QgsVectorLayer] = []
        self.project.layersAdded.connect(self.layers_joining)
        self.project.layersWillBeRemoved.connect(self.layers_leaving)
        self.project.aboutToBeCleared.connect(self.project_closing)

    def unwatch_project(self) -> None:
        for signal, slot in ((self.project.layersAdded, self.layers_joining),
                             (self.project.layersWillBeRemoved, self.layers_leaving),
                             (self.project.aboutToBeCleared, self.project_closing)):
            with suppress(TypeError, RuntimeError):      # déjà détaché, ou projet détruit
                signal.disconnect(slot)
        self.unwatch_layers()

    # ---- données modifiées depuis la lecture
    def _stale_bar(self) -> QWidget:
        self.stale_bar = QFrame()
        self.stale_bar.setFrameShape(QFrame.Shape.StyledPanel)
        row = QHBoxLayout(self.stale_bar)
        label = QLabel(tr("Les données ont changé dans QGIS depuis leur lecture : l'aperçu montre les "
                          "anciennes. L'export, lui, relit les couches."))
        label.setWordWrap(True)
        row.addWidget(label, 1)
        self.reread_button = QPushButton(tr("Relire les données"))
        self.reread_button.clicked.connect(lambda: self.reread())
        row.addWidget(self.reread_button)
        self.stale_bar.hide()
        return self.stale_bar

    def watch_layers(self) -> None:
        """Après une lecture : suivre les couches lues."""
        self.unwatch_layers()
        self.stale_bar.hide()
        layers = [self.layer, *(entry["layer"] for entry in self.extra), *self.related_opened.values()]
        layers += [self.project.mapLayersByName(c.layer)[0] for c in self.computed
                   if c.layer and self.project.mapLayersByName(c.layer)]
        for layer in layers:
            if isinstance(layer, QgsVectorLayer) and not gone(layer) and layer not in self.watched:
                for name in CHANGES:
                    getattr(layer, name).connect(self.data_changed)
                self.watched.append(layer)

    def unwatch_layers(self) -> None:
        for layer in self.watched:
            for name in CHANGES:
                with suppress(TypeError, RuntimeError):
                    getattr(layer, name).disconnect(self.data_changed)
        self.watched = []

    def data_changed(self, *_args) -> None:
        if self.table is not None:
            self.stale_bar.show()

    def reread(self) -> None:
        """Relit la couche et les tables ; les choix faits restent."""
        if self.layer is None or self.reading:
            return
        self.stale_bar.hide()
        for entry in self.extra:
            self.read_extra(entry)
        self.read_data()

    # ---- couches ajoutées, retirées
    def refresh_layer_choices(self) -> None:
        """Les listes de couches suivent le projet, sans toucher à ce qui est lu."""
        chosen = self.layer_combo.currentData()
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        for layer in self.project.mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.isValid():
                self.layer_combo.addItem(layer.name(), layer.id())
        index = self.layer_combo.findData(chosen)
        self.layer_combo.setCurrentIndex(max(0, index))
        self.layer_combo.blockSignals(False)
        if index < 0:
            self.on_layer_changed()
        if self.table is not None:
            self.fill_extra_choices()
            self.fill_overlays(max(0, self.overlay_list.currentRow()))

    def layers_joining(self, _layers) -> None:
        self.refresh_layer_choices()

    def layers_leaving(self, ids: list[str]) -> None:
        """Des couches quittent le projet (vous, une autre extension, un script) : l'éditeur retire ce qui
        s'appuyait dessus, sans erreur."""
        leaving = set(ids)

        def left(layer) -> bool:
            return layer is not None and (gone(layer) or layer.id() in leaving)

        self.unwatch_layers()
        self.opened_layers = {k: v for k, v in self.opened_layers.items() if not left(v)}
        self.related_opened = {k: v for k, v in self.related_opened.items() if not left(v)}
        if left(self.saved_layer):
            self.saved_layer = None
        if left(self.layer):                        # la couche lue : on repart des données
            self.table, self.layer = None, None
            self.stale_bar.hide()
            self.go(0)
            self.update_buttons()
            QTimer.singleShot(0, self.layer_gone)
            return
        lost = [entry for entry in self.extra if left(entry["layer"])]
        if lost:
            self.extra = [entry for entry in self.extra if entry not in lost]
            self.extra_note.setText(tr("« {0} » retirée. Les graphiques et cartes qui l'utilisaient "
                                       "sont à corriger.").format(", ".join(e["name"] for e in lost)))
            self.fill_extra_list()
            self.refresh_extra_users()
        self.overlays = [entry for entry in self.overlays if not left(entry["layer"])]
        QTimer.singleShot(0, self.after_removal)

    def after_removal(self) -> None:
        self.refresh_layer_choices()
        if self.table is not None:
            self.watch_layers()
            self.update_buttons()

    def layer_gone(self) -> None:
        self.fill_layers()
        self.read_status.setText(tr("La couche lue a été retirée du projet. Choisissez une couche puis "
                                    "relisez les données."))

    # ---- projet fermé ou remplacé, QGIS quitté
    def bring_forward(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def project_closing(self) -> None:
        """Les couches sont encore là : dernière occasion d'enregistrer."""
        if self.table is None:
            return                                   # rien à perdre : les listes suivront
        if self.isVisible() and self.current_state() != self.saved_state:
            self.bring_forward()
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, tr("Le projet QGIS se ferme"),
                tr("Le dashboard en cours d'édition n'est pas enregistré. L'enregistrer dans un dossier "
                   "de travail, avec ses données, avant que ses couches soient retirées ?"),
                buttons.Save | buttons.Discard, buttons.Save)
            if answer == buttons.Save:
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.save_workspace()
        self.stale_bar.hide()
        self.unwatch_layers()
        self.table, self.layer = None, None
        self.close()
