"""Reprendre le dashboard du projet : jamais sur une autre couche que la sienne."""

import json

from qgis.core import QgsApplication, QgsVectorLayer
from test_wizard_ui import project, read  # noqa: F401 - projet de quarante communes

from qgis_geodashboard_builder.core.model import Dashboard, Source
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog


def saved(layers, name):
    project_store.save_to_project(Dashboard("Gardé", sources=[Source("s1", name)]), layers)


def test_an_unreadable_layer_is_reported_and_nothing_else_is_used(project, tmp_path):  # noqa: F811
    gone = QgsVectorLayer(str(tmp_path / "disparu.gpkg"), "perdue", "ogr")
    assert not gone.isValid()
    project.addMapLayer(gone)
    saved(project, "perdue")
    dialog = WizardDialog(project=project)
    assert "perdue" in dialog.saved_label.text() and dialog.resume_button.isHidden()
    dialog.resume()                                      # même appelé, rien n'est lu
    assert dialog.table is None and dialog.task is None


def test_two_layers_of_that_name_resume_on_one_of_them(project):  # noqa: F811
    first = next(iter(project.mapLayers().values()))
    other = QgsVectorLayer("Point?field=x:integer", "autre", "memory")
    twin = QgsVectorLayer("Point?field=x:integer", "communes", "memory")
    project.addMapLayers([other, twin])
    saved(project, "communes")
    dialog = WizardDialog(project=project)
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findData(other.id()))
    dialog.resume()
    assert dialog.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert dialog.layer.id() in (first.id(), twin.id())


def test_settings_from_a_newer_version_are_named_not_silently_dropped(project, tmp_path):  # noqa: F811
    path = tmp_path / "recent.geodashboard.json"
    path.write_text(json.dumps({"format": "geodashboard", "formatVersion": 1, "title": "t",
                                "sources": [{"id": "s1", "layerName": "communes"}],
                                "nouveaute": {"a": 1}}), encoding="utf-8")
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.apply_model(str(path))
    assert "nouveaute" in dialog.model_report.text()
