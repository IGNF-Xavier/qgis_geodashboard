"""Descriptions de données dans l'assistant : projet QGIS, Data Package et SDMX, jusqu'au dossier exporté."""

import json
import sqlite3

import pytest
from osgeo import ogr
from qgis.core import (
    QgsApplication,
    QgsEditorWidgetSetup,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsRelation,
    QgsVectorLayer,
)
from test_wizard_ui import check_filter, read, run_export

from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.exporters.verify import read_data_file, verify_export
from qgis_geodashboard_builder.qgis_io.describe_project import describe_project
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog


def memory(name, fields, rows, geometry="Polygon"):
    layer = QgsVectorLayer(f"{geometry}?crs=EPSG:2154&{fields}", name, "memory")
    features = []
    for i, row in enumerate(rows):
        feature = QgsFeature(layer.fields())
        feature.setAttributes(list(row))
        if geometry != "None":
            x, y = 700000 + 1000 * (i % 4), 6600000 + 1000 * (i // 4)
            feature.setGeometry(QgsGeometry.fromWkt(
                f"POLYGON(({x} {y},{x + 900} {y},{x + 900} {y + 900},{x} {y + 900},{x} {y}))"))
        features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    return layer


def related(project, child, parent, child_field, parent_field):
    relation = QgsRelation()
    relation.setId(f"{child.name()}_{parent.name()}")
    relation.setName(relation.id())
    relation.setReferencingLayer(child.id())
    relation.setReferencedLayer(parent.id())
    relation.addFieldPair(child_field, parent_field)
    assert relation.isValid(), relation.validationError()
    project.relationManager().addRelation(relation)


PACKAGE = {"resources": [{"name": "communes", "title": "Communes d'essai", "description": "Huit communes.",
                          "schema": {"missingValues": ["-999999"], "primaryKey": "INSEE", "fields": [
                              {"name": "POP", "type": "integer", "title": "Population", "unit": "hab.",
                               "additive": True},
                              {"name": "PART", "type": "number", "title": "Part des résidences",
                               "unit": "%"},
                              {"name": "INSEE", "type": "string", "title": "Code INSEE"}]}}]}


@pytest.fixture
def project():
    project = QgsProject.instance()          # les relations ne valent que dans le projet courant
    project.removeAllMapLayers()
    communes = memory("communes", "field=INSEE:string&field=DEP:string&field=KIND:integer"
                      "&field=POP:integer&field=PART:double",
                      [(f"C{i}", "D1" if i < 4 else "D2", 1 + i % 2, -999999 if i == 7 else 100 + i, 10.0 + i)
                       for i in range(8)])
    values = QgsEditorWidgetSetup("ValueMap", {"map": [{"Urbaine": "1"}, {"Rurale": "2"}]})
    communes.setEditorWidgetSetup(communes.fields().indexOf("KIND"), values)
    communes.setFieldAlias(communes.fields().indexOf("KIND"), "Type de commune")
    departements = memory("departements", "field=code:string&field=nom:string", [("D1", "Nord"), ("D2",
        "Sud")])
    for row, feature in enumerate(departements.getFeatures()):          # chacun couvre ses quatre communes
        x, y = 700000, 6600000 + 1000 * row
        outline = QgsGeometry.fromWkt(
            f"POLYGON(({x} {y},{x + 3900} {y},{x + 3900} {y + 900},{x} {y + 900},{x} {y}))")
        assert departements.dataProvider().changeGeometryValues({feature.id(): outline})
    ages = memory("ages", "field=commune:string&field=age:string&field=effectif:integer",
                  [(f"C{i}", band, 10 * (i + 1)) for i in range(8) for band in ("0-19", "20-64")], "None")
    project.addMapLayers([communes, departements, ages])
    related(project, communes, departements, "DEP", "code")
    related(project, ages, communes, "commune", "INSEE")
    yield project
    project.relationManager().clear()
    project.removeAllMapLayers()


def chosen(dialog, project, name="communes"):
    layer = project.mapLayersByName(name)[0]
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findData(layer.id()))


def test_qgis_project_and_data_package_feed_the_wizard(project, tmp_path):
    path = tmp_path / "datapackage.json"
    path.write_text(json.dumps(PACKAGE), encoding="utf-8")
    dialog = WizardDialog(project=project)
    chosen(dialog, project)
    dialog.add_description(str(path))
    assert "Appliqué à la lecture" in dialog.description_note.text()
    read(dialog)

    note = dialog.description_note.text()
    assert "QGIS, Data Package" in note and "ages (commune = INSEE)" in note, note
    assert dialog.effective_labels()["POP"] == "Population"
    assert dialog.effective_labels()["KIND"] == "Type de commune"
    assert dialog.effective_units() == {"POP": "hab.", "PART": "%"}
    assert dialog.columns["KIND"][:2] == ["Urbaine", "Rurale"] and dialog.columns["POP"][7] is None
    assert dialog.roles["PART"] is Role.RATE and dialog.roles["INSEE"] is Role.IDENTIFIER
    assert dialog.roles["KIND"] is Role.NOMINAL
    assert "DEP" not in dialog.value_labels

    dialog.description_translate.setChecked(False)
    assert dialog.columns["KIND"][:2] == [1, 2]
    dialog.description_translate.setChecked(True)

    dialog.description_tables.click()
    added = [(e["name"], e["join_field"], e["join_to"]) for e in dialog.extra]
    assert added == [("ages", "commune", "INSEE")]
    assert dialog.extra_tasks[-1].waitForFinished(20000)
    QgsApplication.processEvents()
    assert dialog.extra[0]["table"] is not None and not dialog.description_tables.isEnabled()

    wizard = dialog.open_level_wizard(show=False)
    wizard.restart()
    wizard.next()
    departements = project.mapLayersByName("departements")[0]
    assert wizard.links[departements.id()]["code"] == "code"
    assert wizard.links[("finest", 0)]["parent"] == "DEP"
    wizard.reject()

    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    check_filter(dialog, "KIND")
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.go(6)
    run_export(dialog)
    target = tmp_path / "out"
    assert verify_export(target) == [], dialog.result_label.text()
    attributes = (target / "data" / "attributes.js").read_text(encoding="utf-8")
    exported = json.dumps(read_data_file(target / "data" / "dashboard.js"), ensure_ascii=False)
    assert "Urbaine" in attributes + exported and "-999999" not in attributes
    assert dialog.build().value_labels == {"KIND": {"1": "Urbaine", "2": "Rurale"}}

    dialog.save_project()
    again = WizardDialog(project=project)          # à la reprise : sans le fichier de description
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.columns["KIND"][:2] == ["Urbaine", "Rurale"]
    assert again.effective_units() == {"POP": "hab.", "PART": "%"}
    again.description_translate.setChecked(False)
    assert again.columns["KIND"][:2] == [1, 2]


def test_removing_layers_while_the_assistant_is_open_raises_nothing(project):
    dialog = WizardDialog(project=project)
    chosen(dialog, project)
    read(dialog)
    dialog.description_tables.click()
    assert dialog.extra_tasks[-1].waitForFinished(20000)
    QgsApplication.processEvents()
    dialog.go(2)
    project.removeAllMapLayers()
    dialog.refresh_if_changed()            # l'aperçu en direct
    dialog.recompute()                     # une case de nettoyage cochée après coup
    assert dialog.linked_tables() == []


def test_a_wrong_file_is_refused_with_a_message(project, tmp_path):
    path = tmp_path / "notes.json"
    path.write_text("[1]", encoding="utf-8")
    dialog = WizardDialog(project=project)
    dialog.add_description(str(path))
    assert "notes.json" in dialog.description_note.text() and not dialog.description_files


def test_geopackage_alias_domain_and_relationship_are_read(tmp_path):
    path = str(tmp_path / "base.gpkg")
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    assert ds.AddFieldDomain(ogr.CreateCodedFieldDomain("kinds", "", ogr.OFTInteger, ogr.OFSTNone,
                                                        {1: "Urbaine", 2: "Rurale"}))
    parent = ds.CreateLayer("departements", geom_type=ogr.wkbNone)
    parent.CreateField(ogr.FieldDefn("code", ogr.OFTString))
    child = ds.CreateLayer("communes", geom_type=ogr.wkbNone)
    child.CreateField(ogr.FieldDefn("dep", ogr.OFTString))
    kind = ogr.FieldDefn("kind", ogr.OFTInteger)
    kind.SetDomainName("kinds")
    kind.SetAlternativeName("Type de commune")
    child.CreateField(kind)
    ds = parent = child = None
    with sqlite3.connect(path) as database:      # « un à plusieurs » : une clé étrangère SQL
        database.execute("CREATE TABLE logements (fid INTEGER PRIMARY KEY AUTOINCREMENT, "
                         "dep TEXT REFERENCES departements(code))")
        database.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier) "
                         "VALUES ('logements', 'attributes', 'logements')")
    database.close()

    project = QgsProject()
    layers = [QgsVectorLayer(f"{path}|layername={n}", n, "ogr") for n in ("departements", "communes",
        "logements")]
    project.addMapLayers(layers)
    description = describe_project(project)
    table, = [t for t in description.tables if "communes" in t.aliases]
    assert table.fields["kind"].codes == {"1": "Urbaine", "2": "Rurale"}
    assert table.fields["kind"].label == "Type de commune"
    relation, = description.relations
    assert (relation.table, relation.ref_table) == (layers[2].id(), layers[0].id())
    assert (relation.fields, relation.ref_fields) == (["dep"], ["code"])
