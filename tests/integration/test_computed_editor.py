"""Champs calculés dans l'éditeur : ajout, usage sur la carte, retrait, reprise et dossier de travail."""

import json

import pytest
from qgis.core import QgsApplication, QgsFeature, QgsRelation, QgsRelationContext, QgsVectorLayer
from test_wizard_ui import project, read, run_export, set_role  # noqa: F401 - jeu d'essai commun

from qgis_geodashboard_builder.core.model import Computed, Role
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.ui.computed_dialog import ExpressionForm, TotalForm
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

DENSITY = Computed("DENSITE", '"POP" / "SUPERFICIE"')


def schools(project):  # noqa: F811
    child = QgsVectorLayer("NoGeometry?field=commune:integer&field=eleves:integer", "ecoles", "memory")
    features = []
    for k in range(90):
        feature = QgsFeature(child.fields())
        feature.setAttributes([1 + k % 30, 10 + k % 7])
        features.append(feature)
    child.dataProvider().addFeatures(features)
    project.addMapLayer(child)
    return child


def relation(project, child):  # noqa: F811
    parent = project.mapLayersByName("communes")[0]
    link = QgsRelation(QgsRelationContext(project))
    link.setId("r")
    link.setName("écoles de la commune")
    link.setReferencingLayer(child.id())
    link.setReferencedLayer(parent.id())
    link.addFieldPair("commune", "ID")
    return link, parent


def opened(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findText("communes"))
    read(dialog)
    return dialog


def test_an_expression_becomes_a_field_like_the_others(project, tmp_path):  # noqa: F811
    dialog = opened(project)
    dialog.set_computed([DENSITY])
    assert dialog.fields_table.rowCount() == 7 and "DENSITE" in dialog.role_boxes
    assert "DENSITE" in dialog.computed_label.text()
    assert dialog.columns["DENSITE"][0] == pytest.approx(100 / 5)
    set_role(dialog, "DENSITE", Role.RATE)
    assert dialog.variable_box.findData("DENSITE") >= 0
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("DENSITE"))
    built = dialog.build()
    assert built.computed == [DENSITY] and built.map.field == "DENSITE"
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    assert (tmp_path / "out" / "index.html").is_file(), dialog.result_label.text()
    assert "DENSITE" in (tmp_path / "out" / "data" / "attributes.js").read_text(encoding="utf-8")
    assert dialog.layer.fields().indexOf("DENSITE") < 0                  # la couche n'est pas modifiée


def test_the_project_relation_prefills_the_total(project):  # noqa: F811
    child = schools(project)
    link, _parent = relation(project, child)
    project.relationManager().addRelation(link)
    dialog = opened(project)
    listing = dialog.open_computed(show=False)
    form = listing.form(TotalForm)
    assert form.relation_box.currentText() == "écoles de la commune"
    assert (form.key_box.currentText(), form.match_box.currentText()) == ("commune", "ID")
    form.operation_box.setCurrentIndex(form.operation_box.findData("sum"))
    form.field_box.setCurrentText("eleves")
    form.name_edit.setText("ELEVES")
    form.accept()
    assert form.spec == Computed("ELEVES", layer="ecoles", key="commune", match="ID", operation="sum",
                                 field="eleves")
    listing.keep(form.spec)
    dialog.set_computed(listing.specs)
    assert sum(dialog.columns["ELEVES"]) == sum(10 + k % 7 for k in range(90))
    assert dialog.columns["ELEVES"][35] == 0                               # commune sans école


def test_a_sum_never_proposes_a_key(project):  # noqa: F811
    child = QgsVectorLayer("NoGeometry?field=fid:integer&field=commune:integer&field=code_insee:integer"
                           "&field=eleves:integer", "cantines", "memory")
    feature = QgsFeature(child.fields())
    feature.setAttributes([1, 1, 75056, 12])
    child.dataProvider().addFeatures([feature])
    project.addMapLayer(child)
    keys = QgsVectorLayer("NoGeometry?field=id:integer&field=commune:integer", "liens", "memory")
    project.addMapLayer(keys)
    dialog = opened(project)
    listing = dialog.open_computed(show=False)
    form = listing.form(TotalForm)
    form.operation_box.setCurrentIndex(form.operation_box.findData("sum"))
    form.layer_box.setCurrentIndex(form.layer_box.findData(child.id()))
    form.key_box.setCurrentText("commune")
    assert form.field_box.currentText() == "eleves"
    form.field_box.setCurrentText("fid")                 # choisi à la main : respecté
    form.name_edit.setText("N")
    form.accept()
    assert form.spec.field == "fid"
    listing.keep(form.spec)
    assert listing.form(TotalForm, 0).field_box.currentText() == "fid"
    form = listing.form(TotalForm)
    form.operation_box.setCurrentIndex(form.operation_box.findData("sum"))
    form.layer_box.setCurrentIndex(form.layer_box.findData(keys.id()))
    form.key_box.setCurrentText("commune")               # reste « id » : rien à sommer
    form.name_edit.setText("M")
    form.accept()
    assert form.field_box.currentIndex() == -1 and "Choisissez le champ" in form.status.text()


def test_a_form_explains_what_is_wrong(project):  # noqa: F811
    dialog = opened(project)
    listing = dialog.open_computed(show=False)
    form = listing.form(ExpressionForm)
    form.expression_edit.setPlainText('"POP" *')
    form.accept()
    assert form.spec is None and "nom" in form.status.text()
    form.name_edit.setText("pop")
    form.accept()
    assert "déjà pris" in form.status.text()
    form.name_edit.setText("X")
    form.accept()
    assert form.spec is None and "invalide" in form.status.text()


def test_choices_are_kept_and_a_removed_field_leaves_the_dashboard(project):  # noqa: F811
    dialog = opened(project)
    set_role(dialog, "ZONE", Role.NOMINAL)
    dialog.title_edit.setText("Mon titre")
    dialog.saved_state = dialog.current_state()
    dialog.set_computed([DENSITY])
    assert dialog.title_edit.text() == "Mon titre" and dialog.roles["ZONE"] is Role.NOMINAL
    assert dialog.current_state() != dialog.saved_state                   # à enregistrer
    set_role(dialog, "DENSITE", Role.RATE)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("DENSITE"))
    dialog.set_computed([])
    built = dialog.build()
    assert not built.computed and "DENSITE" not in dialog.columns
    assert "DENSITE" not in json.dumps([c.options for c in built.components])
    assert built.map is None or built.map.field != "DENSITE"
    assert dialog.title_edit.text() == "Mon titre" and dialog.roles["ZONE"] is Role.NOMINAL


def test_a_resumed_dashboard_gets_its_fields_back(project):  # noqa: F811
    dialog = opened(project)
    dialog.set_computed([DENSITY])
    set_role(dialog, "DENSITE", Role.RATE)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("DENSITE"))
    project_store.save_to_project(dialog.build(), project)
    again = WizardDialog(project=project)
    again.saved_dashboard = project_store.load_from_project(project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.computed == [DENSITY] and "DENSITE" in again.columns
    assert again.build().map.field == "DENSITE"


def test_the_working_folder_brings_the_field_and_its_table_back(project, tmp_path):  # noqa: F811
    schools(project)
    dialog = opened(project)
    total = Computed("NB", layer="ecoles", key="commune", match="ID", operation="count")
    dialog.set_computed([total])
    dialog.save_workspace(str(tmp_path / "travail"))
    assert (tmp_path / "travail" / "travail.json").is_file(), dialog.result_label.text()
    project.clear()
    again = WizardDialog(project=project)
    again.open_workspace(str(tmp_path / "travail" / "travail.json"))
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.computed == [total] and sum(again.columns["NB"]) == 90, again.computed_problems
