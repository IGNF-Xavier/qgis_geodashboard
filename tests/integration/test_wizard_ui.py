import json
import time
from pathlib import Path

import pytest
from qgis.core import QgsApplication, QgsFeature, QgsField, QgsGeometry, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import QMetaType, QPointF, Qt

from qgis_geodashboard_builder.adapters.base import FieldHint, MissingSpec
from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.ui.wizard_dialog import ROLE_LABELS, WizardDialog

FIELDS = ("field=ID:integer&field=NOM:string&field=ZONE:string&field=POP:integer"
          "&field=SUPERFICIE:double&field=TAUX:double")


@pytest.fixture
def project(make_layer):
    project = QgsProject()
    layer = QgsVectorLayer(f"Polygon?crs=EPSG:2154&{FIELDS}", "communes", "memory")
    features = []
    for i in range(40):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([i + 1, f"Commune {i}", "ABCD"[i % 4], 100 + 37 * i, 5.0 + i % 7,
                               round(4 + (i % 9) * 0.7, 2)])
        x = 700000 + 1000 * (i % 8)
        y = 6600000 + 1000 * (i // 8)
        feature.setGeometry(QgsGeometry.fromWkt(
            f"POLYGON(({x} {y},{x + 1000} {y},{x + 1000} {y + 1000},{x} {y + 1000},{x} {y}))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    return project


def read(dialog):
    dialog.read_button.click()
    assert dialog.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert dialog.table is not None


def run_export(dialog):
    """Clique sur Exporter et attend la fin de la tâche d'arrière-plan, comme `read`."""
    dialog.export_button.click()
    if dialog.export_task is not None:
        assert dialog.export_task.waitForFinished(30000)
        QgsApplication.processEvents()
    assert dialog.export_task is None


def check_filter(dialog, name, on=True):
    for i in range(dialog.filter_list.count()):
        item = dialog.filter_list.item(i)
        if item.data(Qt.ItemDataRole.UserRole) == name:
            item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)


def set_role(dialog, name, role):
    box = dialog.role_boxes[name]
    box.setCurrentIndex(list(ROLE_LABELS).index(role))
    dialog.confirm_boxes[name].setChecked(True)


def test_opens_with_the_project_layers_and_blocks_next_until_read(project):
    dialog = WizardDialog(project=project)
    assert dialog.layer_combo.count() == 1 and not dialog.next_button.isEnabled()
    assert "40 entité" in dialog.layer_info.text()
    read(dialog)
    assert dialog.next_button.isEnabled() and dialog.fields_table.rowCount() == 6


def test_empty_project_is_explained():
    dialog = WizardDialog(project=QgsProject())
    assert "Aucune couche" in dialog.layer_info.text() and not dialog.read_button.isEnabled()


def test_unusable_layers_cannot_be_read(make_layer):
    project = QgsProject()
    project.addMapLayer(make_layer("LineString", "field=v:double", [[1.0]], name="lignes"))
    dialog = WizardDialog(project=project)
    assert "error" in dialog.layer_info.text() and not dialog.read_button.isEnabled()


def test_roles_are_proposed_and_identifiers_never_offered_as_variables(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    assert dialog.roles["ID"] is Role.IDENTIFIER
    dialog.go(2)
    offered = [dialog.variable_box.itemData(i) for i in range(dialog.variable_box.count())]
    assert "ID" not in offered and "NOM" not in offered


def test_unconfirmed_variable_blocks_until_the_user_decides(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    risky = next(n for n in dialog.roles if dialog.table.roles[n].needs_confirmation
                 and dialog.roles[n] in (Role.COUNT, Role.MEASURE, Role.RATE, Role.NOMINAL))
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData(risky))
    assert not dialog.next_button.isEnabled() and "Confirmez" in dialog.advice.text()
    dialog.go(1)
    dialog.confirm_boxes[risky].setChecked(True)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData(risky))
    assert dialog.next_button.isEnabled()


def test_denominator_changes_the_advice(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    for name, role in (("POP", Role.COUNT), ("SUPERFICIE", Role.MEASURE)):
        set_role(dialog, name, role)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    assert "déconseillé" in dialog.template_box.itemText(dialog.template_box.currentIndex()) or \
        dialog.template_box.currentData() == "proportional_symbols"
    dialog.denominator_box.setCurrentIndex(dialog.denominator_box.findData("SUPERFICIE"))
    assert dialog.template_box.currentData() == "choropleth"
    assert "recommandé" in dialog.template_box.currentText()
    assert dialog.method_box.isEnabled() and dialog.classes_spin.isEnabled()
    assert not dialog.thresholds_edit.isEnabled()
    dialog.method_box.setCurrentIndex(dialog.method_box.findData("manual"))
    assert dialog.thresholds_edit.isEnabled() and not dialog.classes_spin.isEnabled()
    assert "au moins un seuil" in dialog.map_problem()
    dialog.thresholds_edit.setText("30 ; 10")
    assert "croissants" in dialog.map_problem()
    dialog.thresholds_edit.setText("0,5 ; 2")
    assert dialog.map_problem() == ""
    spec = dialog.build().components[0].options
    choice = dialog.current_choice()
    assert choice.classification == "manual" and choice.thresholds == [0.5, 2.0]
    from qgis_geodashboard_builder.core import config
    again = config.loads(config.dumps(dialog.build()))
    assert again is not None and spec is not None


def test_full_flow_exports_and_saves_in_the_project(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    for name, role in (("POP", Role.COUNT), ("SUPERFICIE", Role.MEASURE), ("ZONE", Role.NOMINAL),
                       ("TAUX", Role.RATE), ("NOM", Role.NAME)):
        set_role(dialog, name, role)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    check_filter(dialog, "ZONE")
    dialog.go(4)
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("bar"))
    dialog.chart_edited()
    dialog.title_edit.setText("Ma synthèse")
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
    assert dialog.open_button.isEnabled() and (target / "index.html").is_file()
    manifest = json.loads((target / "geodashboard-export.json").read_text(encoding="utf-8"))
    assert "ID" not in manifest["fields"] and "TAUX" in manifest["fields"]
    saved = project_store.load_from_project(project)
    assert saved is not None and saved.title == "Ma synthèse"
    assert next(f for f in saved.fields if f.name == "TAUX").confirmed_by_user


def test_export_refuses_missing_or_busy_folders(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(6)
    run_export(dialog)
    assert "Indiquez" in dialog.result_label.text()
    (tmp_path / "x.txt").write_text("à garder", encoding="utf-8")
    dialog.folder_edit.setText(str(tmp_path))
    run_export(dialog)
    assert "Export impossible" in dialog.result_label.text() and not dialog.open_button.isEnabled()
    assert (tmp_path / "x.txt").read_text(encoding="utf-8") == "à garder"
    assert project_store.load_from_project(project) is None


def test_a_registered_adapter_proposes_roles_without_touching_core(tmp_path):
    from qgis_geodashboard_builder.adapters.dummy import DummyAdapter
    from qgis_geodashboard_builder.adapters.registry import default_registry

    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=DUMMY_POP:integer&field=DUMMY_AREA:double",
                           "specifique", "memory")
    features = []
    for i in range(12):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([100 + i, 2.5 + i])
        feature.setGeometry(QgsGeometry.fromWkt("POLYGON((0 0,1 0,1 1,0 0))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    default_registry.register(DummyAdapter())
    try:
        dialog = WizardDialog(project=project)
        read(dialog)
        assert "dummy" in dialog.read_status.text()
        assert dialog.roles["DUMMY_POP"] is Role.COUNT and dialog.roles["DUMMY_AREA"] is Role.MEASURE
        assert dialog.needs_confirmation("DUMMY_POP")
    finally:
        default_registry.unregister("dummy")
    assert default_registry.ids() == []


def test_export_page_shows_the_plan_and_makes_a_zip(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(6)
    plan = dialog.plan_label.text()
    shared, kept = plan.split("Restent")
    assert "TAUX" in shared and "ID" in kept and "ZONE" in kept and "TAUX" not in kept
    dialog.folder_edit.setText(str(tmp_path / "e"))
    dialog.zip_box.setChecked(True)
    run_export(dialog)
    assert "Copie ZIP" in dialog.result_label.text() and (tmp_path / "e.zip").is_file()


def test_codes_and_numeric_text_are_proposed_applied_and_undoable(tmp_path):
    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=VAL:double&field=TXT:string",
                           "brut", "memory")
    features = []
    for i in range(30):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([f"n{i}", -999999.0 if i % 5 == 0 else 10.0 + i, str(100 + 3 * i)])
        x = 700000 + 1000 * i
        ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
        feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    read(dialog)
    assert set(dialog.cleaning_checks) == {-999999.0, "numeric_text"}
    assert all(c.isChecked() for c in dialog.cleaning_checks.values())
    assert dialog.table.columns[1].minimum == 11.0 and dialog.table.columns[1].nulls == 6
    assert dialog.table.columns[2].kind.value == "numeric"
    dialog.cleaning_checks[-999999.0].setChecked(False)
    assert dialog.table.columns[1].minimum == -999999.0
    dialog.cleaning_checks[-999999.0].setChecked(True)
    dialog.confirm_boxes["VAL"].setChecked(True)
    dialog.cleaning_checks["numeric_text"].setChecked(False)
    assert "VAL" in dialog.confirmed and dialog.table.columns[2].kind.value == "text"
    dialog.cleaning_checks["numeric_text"].setChecked(True)
    set_role(dialog, "VAL", Role.MEASURE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("VAL"))
    dialog.go(6)
    dialog.folder_edit.setText(str(tmp_path / "e"))
    run_export(dialog)
    assert "manquante" in dialog.result_label.text(), dialog.result_label.text()
    assert project_store.load_from_project(project).missing_values == [-999999.0]


class CodesAdapter:
    """Adaptateur d'essai : code manquant documenté, libellé de champ, aucun rôle imposé."""

    id = "codes-test"
    version = "0"

    def matches(self, schema):
        return 1.0 if "COLL" in schema.names() else 0.0

    def missing_spec(self, schema):
        return MissingSpec(official=(-32765.0,), suggested=(-998.0,))

    def field_hints(self, schema, columns=None):
        return [FieldHint("VAL", Role.COUNT, None, "valeur de l'adaptateur d'essai", "Habitants")]

    def indicators(self, schema, columns=None):
        return []

    def validate(self, columns):
        return []


def test_adapter_codes_and_manual_codes_reach_the_cleaning(tmp_path):
    from qgis_geodashboard_builder.adapters.registry import default_registry

    default_registry.register(CodesAdapter())
    try:
        project = QgsProject()
        layer = QgsVectorLayer("Polygon?crs=EPSG:2154", "coded", "memory")
        # champs ajoutés ici : cet URI mémoire fait planter QGIS 3.44 (violation d'accès)
        layer.dataProvider().addAttributes([
            QgsField("NOM", QMetaType.Type.QString), QgsField("COLL", QMetaType.Type.QString),
            QgsField("VAL", QMetaType.Type.Double)])
        layer.updateFields()
        features = []
        for i in range(30):
            feature = QgsFeature(layer.fields())
            value = -32765.0 if i % 5 == 0 else (-7.0 if i % 7 == 1 else 10.0 + i)
            feature.setAttributes([f"n{i}", "collection", value])
            x = 700000 + 1000 * i
            ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
            feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        project.addMapLayer(layer)
        dialog = WizardDialog(project=project)
        read(dialog)
        check = dialog.cleaning_checks[-32765.0]
        assert check.isChecked() and "documenté" in check.text()   # code non fait de 9, connu de l'adaptateur
        assert dialog.table.columns[2].nulls == 6
        assert dialog.labels["VAL"] == "Habitants"
        dialog.manual_edit.setText("-7, abc")
        dialog.manual_edit.editingFinished.emit()
        assert dialog.manual_codes == (-7.0,) and "abc" in dialog.manual_note.text()
        assert dialog.table.columns[2].nulls == 10 and -7.0 in dialog.cleaning.missing_values
        dialog.cleaning_checks[-32765.0].setChecked(False)     # n'efface pas la saisie manuelle
        assert dialog.cleaning.missing_values == (-7.0,)
        dialog.cleaning_checks[-32765.0].setChecked(True)
        assert set(dialog.cleaning.missing_values) == {-32765.0, -7.0}
    finally:
        default_registry.unregister("codes-test")


def test_missing_texts_are_proposed_applied_and_completed_by_hand(tmp_path):
    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=CAT:string&field=POP:integer",
                           "texte", "memory")
    features = []
    for i in range(30):
        feature = QgsFeature(layer.fields())
        category = ("noInformation", "No Information", "inconnu", "A", "B", "C")[i % 6]
        feature.setAttributes([f"n{i}", category, 100 + i])
        x = 700000 + 1000 * i
        ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
        feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    read(dialog)
    texts = [key for key in dialog.cleaning_checks if isinstance(key, tuple)]
    assert texts == [("text", "noInformation")]            # les deux graphies forment un seul choix
    assert dialog.cleaning_checks[texts[0]].isChecked()
    assert dialog.table.columns[1].nulls == 10 and dialog.table.columns[1].distinct == 4
    dialog.cleaning_checks[("text", "noInformation")].setChecked(False)
    assert dialog.table.columns[1].nulls == 0
    dialog.cleaning_checks[("text", "noInformation")].setChecked(True)
    dialog.manual_texts_edit.setText("inconnu ; ")
    dialog.manual_texts_edit.editingFinished.emit()
    assert dialog.manual_texts == ("inconnu",) and dialog.table.columns[1].nulls == 15
    assert set(dialog.cleaning.missing_texts) == {"noInformation", "inconnu"}
    dialog.manual_texts_edit.setText("")
    dialog.manual_texts_edit.editingFinished.emit()
    assert dialog.table.columns[1].nulls == 10


def test_two_entity_layer_is_flagged_and_maps_are_discouraged_but_exportable(tmp_path):
    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=POP:integer", "pays", "memory")
    features = []
    for i in range(2):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([f"n{i}", 1000 * (i + 1)])
        x = 700000 + 1000 * i
        feature.setGeometry(QgsGeometry.fromWkt(
            f"POLYGON(({x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    assert "2 entité(s) seulement" in dialog.layer_info.text() and dialog.read_button.isEnabled()
    read(dialog)
    set_role(dialog, "POP", Role.MEASURE)
    dialog.confirm_boxes["POP"].setChecked(True)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    assert dialog.template_box.count() >= 1
    assert all(r.verdict in ("discouraged", "impossible") for r in dialog.recommendation_items)
    assert "n'a rien à comparer" in dialog.advice.text()
    dialog.go(6)
    dialog.folder_edit.setText(str(tmp_path / "e"))
    run_export(dialog)
    assert (tmp_path / "e" / "index.html").is_file(), dialog.result_label.text()


def test_camel_case_labels_are_proposed_applied_and_undoable(tmp_path):
    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=CAT:string&field=POP:integer",
                           "libelles", "memory")
    features = []
    for i in range(30):
        feature = QgsFeature(layer.fields())
        kind = ("manufacturingProcessing", "utilities", "resourceExtraction")[i % 3]
        feature.setAttributes([f"Commune {i}", kind, 100 + i])
        x = 700000 + 1000 * i
        ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
        feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    read(dialog)
    box = dialog.cleaning_checks["humanize"]
    assert box.isChecked() and "→" in box.text() and "1 champ(s)" in box.text()
    assert dialog.proposal.humanize == ("CAT",)                   # les noms de communes restent intacts
    top = dict(dialog.table.columns[1].top_values)
    assert "Manufacturing processing" in top and "manufacturingProcessing" not in top
    box.setChecked(False)
    assert "manufacturingProcessing" in dict(dialog.table.columns[1].top_values)
    box.setChecked(True)
    set_role(dialog, "CAT", Role.NOMINAL)
    dialog.confirm_boxes["CAT"].setChecked(True)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("CAT"))
    dialog.go(6)
    dialog.folder_edit.setText(str(tmp_path / "e"))
    run_export(dialog)
    assert (tmp_path / "e" / "index.html").is_file(), dialog.result_label.text()
    assert project_store.load_from_project(project).humanize == ["CAT"]


def test_sources_notes_and_citation_field_reach_the_dashboard(tmp_path):
    project = QgsProject()
    layer = QgsVectorLayer("Polygon?crs=EPSG:2154&field=NOM:string&field=SRC:string&field=POP:integer",
                           "sources", "memory")
    features = []
    for i in range(12):
        feature = QgsFeature(layer.fields())
        feature.setAttributes([f"n{i}", "Mairie 2026" if i % 2 else "Cadastre", 100 + i])
        x = 700000 + 1000 * i
        ring = f"{x} 6600000,{x + 900} 6600000,{x} 6600900,{x} 6600000"
        feature.setGeometry(QgsGeometry.fromWkt(f"POLYGON(({ring}))"))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    read(dialog)
    assert dialog.citation_box.findData("SRC") >= 0
    dialog.notes_edit.setPlainText("Producteur : mairie\n\n  Édition 2026  ")
    dialog.citation_box.setCurrentIndex(dialog.citation_box.findData("SRC"))
    for name, role in (("POP", Role.COUNT), ("SRC", Role.NOMINAL), ("NOM", Role.NAME)):
        set_role(dialog, name, role)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
    text = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    literal = text.split("JSON.parse(", 1)[1].rsplit(");", 1)[0]
    source = json.loads(json.loads(literal))["sources"][0]
    assert source["notes"] == ["Producteur : mairie", "Édition 2026"]
    assert source["citations"] == ["Cadastre", "Mairie 2026"]


def test_export_runs_in_the_background_and_can_be_cancelled_without_leaving_files(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    for name, role in (("POP", Role.COUNT), ("SUPERFICIE", Role.MEASURE), ("ZONE", Role.NOMINAL),
                       ("TAUX", Role.RATE), ("NOM", Role.NAME)):
        set_role(dialog, name, role)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(6)
    target = tmp_path / "annule"
    dialog.folder_edit.setText(str(target))
    dialog.export_button.click()
    task = dialog.export_task
    assert task is not None                                     # en cours, rendu au fil principal
    assert dialog.cancel_button.isEnabled() and not dialog.export_button.isEnabled()
    assert not dialog.back_button.isEnabled()
    dialog.cancel_export()                                       # annulation avant la fin
    assert task.waitForFinished(30000)
    QgsApplication.processEvents()
    text = dialog.result_label.text()
    assert dialog.export_task is None and dialog.export_button.isEnabled()
    if "annulé" in text:
        assert not target.exists()
        assert project_store.load_from_project(project) is None
        assert not dialog.open_button.isEnabled()
        run_export(dialog)                                       # une relance reste possible
        assert (target / "index.html").is_file(), dialog.result_label.text()
    else:                                                        # l'export a fini avant l'annulation
        assert "Export terminé" in text and (target / "index.html").is_file()


def test_closing_the_dialog_cancels_a_running_export(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(6)
    dialog.folder_edit.setText(str(tmp_path / "ferme"))
    dialog.export_button.click()
    task = dialog.export_task
    assert task is not None
    dialog.close()
    assert task.waitForFinished(30000)
    QgsApplication.processEvents()


def test_page_layout_and_titles_reach_the_dashboard(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    for name, role in (("POP", Role.COUNT), ("SUPERFICIE", Role.MEASURE), ("ZONE", Role.NOMINAL),
                       ("TAUX", Role.RATE), ("NOM", Role.NAME)):
        set_role(dialog, name, role)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    assert [p.id for p in dialog.build().pages] == ["main", "sources"]       # par défaut : une page
    dialog.go(5)                                          # panneau « Dashboard »
    assert not any(row.isVisibleTo(dialog) for row in dialog.page_title_rows.values())   # structure
    dialog.layout_box.setCurrentIndex(dialog.layout_box.findData("tabs"))
    dialog.page_title_edits["sources"].setText("  Références ")
    pages = dialog.build().pages
    assert [p.id for p in pages][0] == "map" and pages[-1].title == "Références"


def test_sections_are_reachable_in_any_order_and_keep_the_choices(project):
    dialog = WizardDialog(project=project)
    assert not dialog.sidebar.item(1).flags() & Qt.ItemFlag.ItemIsEnabled      # rien n'est lu
    read(dialog)
    assert dialog.sidebar.item(1).flags() & Qt.ItemFlag.ItemIsEnabled
    set_role(dialog, "POP", Role.COUNT)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(1)                                   # retour en arrière sans rien perdre
    dialog.go(2)
    assert dialog.variable_box.currentData() == "TAUX"
    read(dialog)                                   # relecture de la même couche
    assert dialog.roles["TAUX"] == Role.RATE and "TAUX" in dialog.confirmed
    dialog.go(2)
    assert dialog.variable_box.currentData() == "TAUX"


def test_changing_a_role_explains_that_the_chosen_variable_is_gone(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    set_role(dialog, "TAUX", Role.IDENTIFIER)
    dialog.go(2)
    assert any("TAUX" in note for note in dialog.map_notes)


def test_a_saved_dashboard_can_be_resumed(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.title_edit.setText("Mon tableau")
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.save_project()
    again = WizardDialog(project=project)
    assert again.resume_button.isVisible() or not again.resume_button.isHidden()
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.title_edit.text() == "Mon tableau"
    assert again.variable_box.currentData() == "TAUX"
    assert again.pages.currentIndex() == 2


def test_preview_exports_to_a_temporary_folder_without_touching_the_project(project, monkeypatch):
    opened = []
    monkeypatch.setattr("qgis_geodashboard_builder.ui.wizard_dialog.QDesktopServices.openUrl",
                        lambda url: opened.append(url.toLocalFile()))
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.preview()
    assert dialog.export_task.waitForFinished(30000)
    QgsApplication.processEvents()
    assert opened and opened[0].endswith("index.html") and Path(opened[0]).is_file()
    folder = dialog.preview_dirs[0]
    dialog.close()
    assert not folder.exists()


def test_cards_are_proposed_edited_and_exported_with_their_presentation(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "POP", Role.COUNT)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(3)
    assert dialog.card_list.count() >= 2 and dialog.cards is None
    dialog.add_card()
    assert dialog.cards is not None and dialog.card_list.currentRow() == dialog.card_list.count() - 1
    dialog.card_title.setText("Population moyenne")
    dialog.card_calc.setCurrentIndex(dialog.card_calc.findData("mean"))
    dialog.card_field.setCurrentIndex(dialog.card_field.findData("POP"))
    dialog.card_unit.setText("hab.")
    dialog.card_decimals.setCurrentIndex(dialog.card_decimals.findData(0))
    dialog.card_subtitle.setText("par commune")
    dialog.card_source.setText("INSEE")
    dialog.card_edited()
    assert "hab." in dialog.card_value.text()
    built = dialog.build()
    card = next(i for i in built.indicators if i.label == "Population moyenne")
    assert (card.type, card.field, card.decimals) == ("mean", "POP", 0)
    assert (card.subtitle, card.source) == ("par commune", "INSEE")
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    run_export(dialog)
    assert (target / "index.html").is_file()


def test_an_invalid_card_blocks_the_export_and_can_be_reset(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(3)
    dialog.add_card()
    dialog.card_title.setText("")
    dialog.card_edited()
    assert "titre" in dialog.map_problem()
    assert not dialog.preview_button.isEnabled()
    dialog.remove_card()
    assert dialog.map_problem() == ""
    dialog.reset_cards()
    assert dialog.cards is None and not dialog.card_reset.isEnabled()


def test_saved_cards_are_restored_when_resuming(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(3)
    dialog.add_card()
    dialog.card_title.setText("Ma carte")
    dialog.card_edited()
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert any(c.label == "Ma carte" for c in again.current_cards())


def test_several_filters_can_be_chosen_and_are_limited(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "POP", Role.COUNT)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    names = [dialog.filter_list.item(i).data(Qt.ItemDataRole.UserRole)
             for i in range(dialog.filter_list.count())]
    assert "ZONE" in names and "POP" in names and "ID" not in names
    check_filter(dialog, "ZONE")
    check_filter(dialog, "POP")
    assert dialog.checked_filters() == ["ZONE", "POP"]
    flt = next(c for c in dialog.build().components if c.type == "filter")
    assert flt.options["fields"] == ["ZONE", "POP"]
    dialog.go(1)
    dialog.go(2)                                   # les cases cochées survivent à la navigation
    assert dialog.checked_filters() == ["ZONE", "POP"]
    set_role(dialog, "POP", Role.IDENTIFIER)       # POP n'est plus filtrable : on le dit
    assert dialog.checked_filters() == ["ZONE"]
    assert any("POP" in note for note in dialog.map_notes)


def test_a_table_without_geometry_builds_a_dashboard_without_map(make_layer, tmp_path):
    project = QgsProject()
    rows = [[f"Classe {i}", "AB"[i % 2], 100 + i, 90 + i] for i in range(9)]
    table = make_layer("None", "field=AGE:string&field=ZONE:string&field=HOMMES:integer&field=FEMMES:integer",
                       rows, name="pyramide")
    project.addMapLayer(table)
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    assert dialog.no_map() and dialog.template_box.count() == 1
    assert dialog.map_problem() == ""
    built = dialog.build()
    assert built.map is None
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    run_export(dialog)
    assert (target / "index.html").is_file(), dialog.result_label.text()


def test_no_map_can_be_chosen_for_a_spatial_layer(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.template_box.setCurrentIndex(dialog.template_box.findData("none"))
    assert dialog.build().map is None and not dialog.denominator_box.isEnabled()


def test_charts_section_builds_a_pyramid_and_a_distribution(make_layer, tmp_path):
    project = QgsProject()
    rows = [[f"{10 * i}-{10 * i + 9}", "AB"[i % 2], 100 + i, 90 + i, 5 + i, 7] for i in range(8)]
    table = make_layer("None", "field=AGE:string&field=ZONE:string&field=H:integer&field=F:integer"
                               "&field=AGRI:integer&field=INDUS:integer", rows, name="pyramide")
    project.addMapLayer(table)
    dialog = WizardDialog(project=project)
    read(dialog)
    for name in ("H", "F", "AGRI", "INDUS"):
        set_role(dialog, name, Role.COUNT)
    set_role(dialog, "AGE", Role.NOMINAL)
    dialog.go(4)
    dialog.add_chart()                                   # proposé : une pyramide
    assert dialog.charts[0]["kind"] == "pyramid" and dialog.chart_problem(dialog.charts[0]) == ""
    dialog.chart_category.setCurrentIndex(dialog.chart_category.findData("AGE"))
    dialog.chart_left.setCurrentIndex(dialog.chart_left.findData("H"))
    dialog.chart_right.setCurrentIndex(dialog.chart_right.findData("F"))
    dialog.chart_percent.setChecked(True)
    dialog.chart_edited()
    assert dialog.charts[0]["percent"] is True and dialog.charts[0]["left"] == "H"
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("fields"))
    for i in range(dialog.chart_series.count()):
        item = dialog.chart_series.item(i)
        on = item.data(Qt.ItemDataRole.UserRole) in ("AGRI", "INDUS")
        item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
    dialog.chart_edited()
    assert [s["field"] for s in dialog.charts[1]["series"]] == ["AGRI", "INDUS"]
    assert "2 catégorie(s)" in dialog.chart_status.text()
    dialog.chart_format.setCurrentIndex(1)               # pyramide « large » sur le 1er graphique
    dialog.chart_list.setCurrentRow(0)
    dialog.chart_format.setCurrentIndex(1)
    dialog.add_band()
    dialog.chart_bands.cellWidget(0, 1).setCurrentIndex(dialog.chart_bands.cellWidget(0, 1).findData("H"))
    dialog.chart_bands.cellWidget(0, 2).setCurrentIndex(dialog.chart_bands.cellWidget(0, 2).findData("F"))
    dialog.chart_edited()
    assert dialog.charts[0]["bands"][0] == {"label": "Classe 1", "left": "H", "right": "F"}
    built = dialog.build()
    assert [c.options["kind"] for c in built.components if c.type == "chart"] == ["pyramid", "fields"]
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    run_export(dialog)
    assert (target / "index.html").is_file(), dialog.result_label.text()
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert [c["kind"] for c in again.charts] == ["pyramid", "fields"]


def test_a_chart_on_a_field_that_lost_its_role_blocks_the_export(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "POP", Role.COUNT)
    dialog.go(4)
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("fields"))
    for i in range(dialog.chart_series.count()):
        item = dialog.chart_series.item(i)
        if item.data(Qt.ItemDataRole.UserRole) == "POP":
            item.setCheckState(Qt.CheckState.Checked)
    dialog.chart_edited()
    assert dialog.map_problem() == ""
    set_role(dialog, "POP", Role.IDENTIFIER)
    assert "POP" in dialog.map_problem() and not dialog.preview_button.isEnabled()


def wait_extra(dialog):
    for task in list(dialog.extra_tasks):
        task.waitForFinished(20000)
    QgsApplication.processEvents()


def test_a_complementary_table_feeds_charts_and_cards_and_is_resumed(project, make_layer, tmp_path):
    rows = [[f"{10 * k}-{10 * k + 9}", zone, 100 + k, 90 + k, "secret"] for k in range(5) for zone in "ABCD"]
    table = make_layer("None", "field=AGE:string&field=Z:string&field=H:integer&field=F:integer"
                               "&field=SECRET:string", rows, name="pyramide")
    project.addMapLayer(table)
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(0)
    dialog.extra_layer.setCurrentIndex(dialog.extra_layer.findData(table.id()))
    dialog.extra_join.setCurrentIndex(dialog.extra_join.findData("Z"))
    dialog.extra_join_to.setCurrentIndex(dialog.extra_join_to.findData("ZONE"))
    dialog.add_extra()
    wait_extra(dialog)
    entry = dialog.extra[0]
    assert entry["table"] is not None and entry["join_field"] == "Z" and entry["id"] == "s2"
    assert [d for d, _ in dialog.datasets()] == [None, "s2"]
    dialog.go(4)
    dialog.add_chart()
    dialog.chart_dataset.setCurrentIndex(dialog.chart_dataset.findData("s2"))
    dialog.chart_dataset_changed()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("pyramid"))
    dialog.chart_format.setCurrentIndex(0)
    dialog.chart_category.setCurrentIndex(dialog.chart_category.findData("AGE"))
    dialog.chart_left.setCurrentIndex(dialog.chart_left.findData("H"))
    dialog.chart_right.setCurrentIndex(dialog.chart_right.findData("F"))
    dialog.chart_edited()
    assert dialog.charts[0]["dataset"] == "s2", dialog.charts[0]
    assert dialog.chart_problem(dialog.charts[0]) == "", dialog.chart_problem(dialog.charts[0])
    assert "5 catégorie(s)" in dialog.chart_status.text()
    dialog.go(3)
    dialog.add_card()
    dialog.card_dataset.setCurrentIndex(dialog.card_dataset.findData("s2"))
    dialog.card_dataset_changed()
    dialog.card_title.setText("Hommes")
    dialog.card_calc.setCurrentIndex(dialog.card_calc.findData("sum"))
    dialog.card_field.setCurrentIndex(dialog.card_field.findData("H"))
    dialog.card_edited()
    assert dialog.map_problem() == "", dialog.map_problem()
    built = dialog.build()
    assert built.sources[1].join_to == "ZONE"
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    assert "pyramide" in dialog.plan_label.text()
    run_export(dialog)
    assert (target / "data" / "tables.js").is_file(), dialog.result_label.text()
    assert "secret" not in (target / "data" / "tables.js").read_text(encoding="utf-8")
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    wait_extra(again)
    assert again.extra and again.extra[0]["table"] is not None
    assert again.charts[0]["dataset"] == "s2" and again.map_problem() == ""


def test_removing_a_table_flags_the_charts_that_used_it(project, make_layer):
    table = make_layer("None", "field=AGE:string&field=H:integer&field=F:integer",
                       [["a", 1, 2], ["b", 3, 4]], name="t")
    project.addMapLayer(table)
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.extra_layer.setCurrentIndex(dialog.extra_layer.findData(table.id()))
    dialog.add_extra()
    wait_extra(dialog)
    dialog.charts = [{"kind": "pyramid", "category": "AGE", "left": "H", "right": "F", "dataset": "s2"}]
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.remove_extra()
    assert "retirée" in dialog.map_problem()


def test_a_model_is_saved_and_applied_to_other_data_listing_what_is_missing(project, make_layer, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.title_edit.setText("Modèle communal")
    dialog.charts = [{"kind": "fields", "title": "Comparaison",
                      "series": [{"label": "Population", "field": "POP"},
                                 {"label": "Taux", "field": "TAUX"}]}]
    assert dialog.map_problem() == "", dialog.map_problem()
    path = tmp_path / "modele.geodashboard.json"
    dialog.save_model(str(path))
    assert path.is_file() and "Modèle enregistré" in dialog.result_label.text()
    other = make_layer("Polygon", "field=ID:integer&field=NOM:string&field=ZONE:string&field=TAUX:double",
                       [[i, f"C{i}", "AB"[i % 2], 1.5 * i] for i in range(12)], name="autre territoire")
    fresh = QgsProject()
    fresh.addMapLayer(other)
    again = WizardDialog(project=fresh)
    read(again)
    again.apply_model(str(path))
    report = again.model_report.text()
    assert "Modèle « Modèle communal » appliqué" in report and "Comparaison" in report and "POP" in report
    assert again.title_edit.text() == "Modèle communal"
    assert again.charts[0]["series"] == [{"label": "Taux", "field": "TAUX"}]
    assert again.map_problem() == "", again.map_problem()
    again.apply_model(str(tmp_path / "absent.json"))
    assert "illisible" in again.model_report.text()


def layout_dialog(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.charts = [{"kind": "bar", "category": "ZONE", "indicator": "n", "title": "Par zone"}]
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.go(5)
    if dialog.shapes_task is not None:
        assert dialog.shapes_task.waitForFinished(20000)
        QgsApplication.processEvents()
    return dialog


def test_the_layout_section_draws_native_tiles_and_moves_them_with_undo(project):
    from qgis_geodashboard_builder.core.model import Frame
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    assert canvas.content is not None and canvas.content.shapes is not None
    assert len(canvas.content.shapes) == 40 and canvas.world is not None
    assert {"map", "chart"} <= set(canvas.tiles)
    canvas.grab()                                     # dessine chaque tuile sans erreur
    before = canvas.tiles["chart"].frame
    canvas.push("chart", before, Frame(0, 12, 6, 6))
    assert canvas.tiles["chart"].frame == Frame(0, 12, 6, 6)
    assert dialog.layout_frames["main"]["chart"] == Frame(0, 12, 6, 6)
    canvas.undo_stack.undo()
    assert canvas.tiles["chart"].frame == before
    canvas.undo_stack.redo()
    built = dialog.build()
    assert built.pages[0].frames["chart"] == Frame(0, 12, 6, 6)
    assert "disposition personnalisée" in dialog.sidebar.item(2).text()


def test_consultation_mode_selects_an_entity_and_the_figures_follow(project):
    from qgis.PyQt.QtCore import QPointF
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    canvas.mode_button.setChecked(True)
    tile = canvas.tiles["map"]
    assert not canvas.editing and not tile.flags() & tile.GraphicsItemFlag.ItemIsSelectable
    scale, dx, dy = tile.map_transform(tile.body())
    first = canvas.content.shapes[0].boundingRect().center()
    canvas.select_at(tile, QPointF(first.x() * scale + dx, -first.y() * scale + dy))
    assert canvas.selected == 0 and canvas.rows() == [0]
    count = next(i for i in canvas.content.dashboard.indicators if i.type == "count")
    assert canvas.indicator_value(count) == 1
    assert sum(v[0] for v in canvas.chart_data(canvas.component("chart").options).values) == 1
    canvas.grab()
    canvas.mode_button.setChecked(False)
    assert canvas.selected is None and canvas.indicator_value(count) == 40


def test_the_layout_is_saved_resumed_and_exported(project, tmp_path):
    from qgis_geodashboard_builder.core.model import Frame
    dialog = layout_dialog(project)
    dialog.layout_canvas.push("map", dialog.layout_canvas.tiles["map"].frame, Frame(0, 0, 12, 10))
    dialog.go(6)
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.layout_frames["main"]["map"] == Frame(0, 0, 12, 10)
    target = tmp_path / "out"
    again.folder_edit.setText(str(target))
    again.go(6)
    run_export(again)
    from qgis_geodashboard_builder.exporters.verify import read_data_file
    descriptor = read_data_file(target / "data" / "dashboard.js")
    assert descriptor["pages"][0]["frames"]["map"] == [0, 0, 12, 10]
    assert descriptor["grid"] == {"columns": 12, "row": 40, "gap": 10}


def test_filters_work_in_consultation_mode_like_the_exported_page(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "POP", Role.COUNT)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    check_filter(dialog, "ZONE")
    check_filter(dialog, "POP")
    dialog.charts = [{"kind": "bar", "category": "ZONE", "indicator": "n", "title": "Par zone"}]
    dialog.go(5)
    if dialog.shapes_task is not None:
        assert dialog.shapes_task.waitForFinished(20000)
        QgsApplication.processEvents()
    canvas = dialog.layout_canvas
    assert [f.name for f in canvas.filters] == ["ZONE", "POP"] and not canvas.filter_bar.isVisible()
    assert canvas.filters[1].kind == "range"
    canvas.mode_button.setChecked(True)
    assert not canvas.filter_bar.isHidden()
    count = next(i for i in canvas.content.dashboard.indicators if i.type == "count")
    canvas.choose("ZONE", ["A", "B"])
    assert canvas.indicator_value(count) == 20 and len(canvas.rows()) == 20
    zone_button = canvas.filter_widgets["ZONE"][1]
    assert zone_button.text() == "ZONE (2)"
    pop_list = canvas.filter_widgets["ZONE"][2]
    assert pop_list.item(0).text().endswith("(10)")
    canvas.set_range("POP", 100, 100 + 37 * 19)
    assert canvas.indicator_value(count) == 10
    assert "(5)" in pop_list.item(0).text()                      # effectifs selon l'autre filtre
    chart = canvas.chart_data(canvas.component("chart").options)
    assert sorted(chart.categories) == ["A", "B"]
    tile = canvas.tiles["map"]
    hidden = next(i for i, on in enumerate(canvas.visible) if not on)
    scale, dx, dy = tile.map_transform(tile.body())
    center = canvas.content.shapes[hidden].boundingRect().center()
    canvas.select_at(tile, QPointF(center.x() * scale + dx, -center.y() * scale + dy))
    assert canvas.selected is None                              # une entité écartée ne se sélectionne pas
    canvas.grab()
    canvas.clear_filters()
    assert canvas.visible is None and canvas.indicator_value(count) == 40
    canvas.choose("ZONE", ["C"])
    canvas.mode_button.setChecked(False)                         # retour à l'édition : tout réapparaît
    assert canvas.visible is None and canvas.filter_bar.isHidden()


def test_several_tiles_are_selected_moved_and_aligned_together(project):
    from qgis_geodashboard_builder.core.model import Frame
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    canvas.select_all_tiles()
    assert len(canvas.selected_tiles()) == len(canvas.tiles) >= 4
    assert canvas.align_button.isEnabled() and canvas.align_actions["spread_x"].isEnabled()
    canvas.scene.clearSelection()
    cards = [cid for cid in canvas.tiles if cid.startswith("indicator")]
    for cid in [*cards, "chart"]:
        canvas.tiles[cid].setSelected(True)
    canvas.anchor = "chart"
    before = {cid: canvas.tiles[cid].frame for cid in [*cards, "chart"]}
    canvas.align_selected("left")
    left = min(f.x for f in before.values())
    assert all(canvas.tiles[c].frame.x == left for c in before)
    canvas.align_selected("width")
    assert all(canvas.tiles[c].frame.w == before["chart"].w for c in before)
    canvas.undo_stack.undo()
    canvas.undo_stack.undo()                                     # chaque alignement s'annule d'un coup
    assert {c: canvas.tiles[c].frame for c in before} == before
    canvas.tiles["chart"].setFocus()
    from qgis.PyQt.QtCore import QEvent
    from qgis.PyQt.QtGui import QKeyEvent
    canvas.tiles["chart"].keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down,
                                                  Qt.KeyboardModifier.NoModifier))
    assert all(canvas.tiles[c].frame.y == before[c].y + 1 for c in before)
    canvas.undo_stack.undo()
    assert {c: canvas.tiles[c].frame for c in before} == before
    canvas.push_many({"map": (canvas.tiles["map"].frame, Frame(0, 0, 6, 12))})
    assert dialog.layout_frames["main"]["map"] == Frame(0, 0, 6, 12)


def test_a_locked_tile_stays_put(project):
    from qgis.PyQt.QtCore import QEvent
    from qgis.PyQt.QtGui import QKeyEvent
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    chart = canvas.tiles["chart"]
    chart.setSelected(True)
    canvas.toggle_lock()
    assert chart.frame.locked and canvas.lock_button.text() == "Déverrouiller"
    assert dialog.build().pages[0].frames["chart"].locked
    before = chart.frame
    chart.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier))
    canvas.select_all_tiles()
    canvas.align_selected("left")
    canvas.reset_page()
    assert canvas.tiles["chart"].frame == before
    canvas.grab()
    canvas.undo_stack.undo()
    canvas.undo_stack.undo()
    canvas.undo_stack.undo()
    assert not canvas.tiles["chart"].frame.locked


def test_title_text_and_image_tiles_are_placed_saved_and_exported(project, tmp_path):
    from qgis.PyQt.QtGui import QColor, QImage
    logo = tmp_path / "logo.png"
    image = QImage(40, 20, QImage.Format.Format_ARGB32)
    image.fill(QColor("#1f4e8c"))
    assert image.save(str(logo))
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    title = canvas.add_decor("text", {"style": "title"})
    assert title == "text-1" and canvas.tiles[title].frame.w == 12
    assert canvas.props.isVisibleTo(dialog) and canvas.prop_text.toPlainText() == "Titre"
    canvas.prop_text.setPlainText("Bilan <b>2026</b>")
    canvas.prop_align.setCurrentIndex(canvas.prop_align.findData("center"))
    canvas.prop_align.activated.emit(canvas.prop_align.currentIndex())
    expected = {"style": "title", "text": "Bilan <b>2026</b>", "align": "center"}
    assert canvas.component(title).options == expected
    text = canvas.add_decor("text", {"style": "text", "text": "Ligne 1\nLigne 2"})
    picture = canvas.add_decor("image", {"file": str(logo)})
    canvas.prop_alt.setText("Logo")
    canvas.prop_alt.textEdited.emit("Logo")
    canvas.grab()
    assert [d["id"] for d in dialog.decor] == [title, text, picture]
    canvas.scene.clearSelection()
    canvas.tiles[text].setSelected(True)
    canvas.remove_decor()
    assert text not in canvas.tiles and [d["id"] for d in dialog.decor] == [title, picture]
    canvas.undo_stack.undo()
    assert text in canvas.tiles and canvas.component(text).options["text"] == "Ligne 1\nLigne 2"
    canvas.undo_stack.redo()
    assert text not in canvas.tiles
    built = dialog.build()
    assert {"text-1", "image-1"} <= set(built.pages[0].components)
    dialog.about_edit.setPlainText("Projet pilote")
    assert [p.id for p in dialog.build().pages][0] == "about"
    dialog.about_title_edit.setText("Présentation")
    assert dialog.build().pages[0].title == "Présentation"
    dialog.about_title_edit.setText("")
    dialog.go(6)
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert [d["options"].get("alt") for d in again.decor if d["type"] == "image"] == ["Logo"]
    assert again.about_edit.toPlainText() == "Projet pilote"
    target = tmp_path / "out"
    again.folder_edit.setText(str(target))
    again.go(6)
    run_export(again)
    assert (target / "assets" / "img" / "1.png").is_file(), again.result_label.text()
    from qgis_geodashboard_builder.exporters.verify import read_data_file
    exported = {c["id"]: c for c in read_data_file(target / "data" / "dashboard.js")["components"]}
    assert exported["image-1"]["options"] == {"src": "assets/img/1.png", "alt": "Logo"}
    assert exported["about-text"]["options"]["text"] == "Projet pilote"
    assert str(tmp_path) not in (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    logo.unlink()
    other = tmp_path / "out2"
    again.folder_edit.setText(str(other))
    run_export(again)
    assert "introuvable" in again.result_label.text() and not other.exists()


def test_pie_and_line_displays_are_edited_drawn_and_built(project):
    dialog = layout_dialog(project)
    dialog.go(4)
    dialog.chart_list.setCurrentRow(0)
    dialog.load_chart(0)
    choices = [dialog.chart_display.itemData(i) for i in range(dialog.chart_display.count())]
    assert choices == ["bars", "pie", "line"]
    for display in ("pie", "line"):
        dialog.chart_display.setCurrentIndex(dialog.chart_display.findData(display))
        assert dialog.chart_from_form().get("display") == display
        dialog.charts[0] = dialog.chart_from_form()
        dialog.go(5)
        dialog.layout_canvas.grab()                     # camembert puis courbe dessinés sans erreur
        assert dialog.build().components[-1].options.get("display") == display or any(
            c.options.get("display") == display for c in dialog.build().components)
        dialog.go(4)
        dialog.load_chart(0)
        assert dialog.chart_display.currentData() == display


def test_free_tabs_with_their_own_elements_and_filters(project, tmp_path):
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    tab = canvas.add_tab("Analyse par zone")
    assert canvas.page_id == tab and canvas.page_box.currentText() == "Analyse par zone"
    canvas.page_box.setCurrentIndex(0)
    canvas.scene.clearSelection()
    canvas.tiles["chart"].setSelected(True)
    canvas.send_tiles(tab)
    assert "chart" not in canvas.tiles
    canvas.page_box.setCurrentIndex(canvas.page_box.findData(tab))
    assert "chart" in canvas.tiles
    flt = canvas.add_decor("filter", {"fields": ["ZONE"]})      # filtre posé dans l'onglet
    assert flt == "filter-1" and canvas.tiles[flt].frame.h == 1 and canvas.props.isVisibleTo(dialog)
    canvas.set_filter_fields(["ZONE", "INCONNU"])
    canvas.set_filter_targets(["chart", "absent"])               # lié au graphique seulement
    assert canvas.component(flt).options == {"fields": ["ZONE"], "targets": ["chart"]}
    canvas.grab()
    canvas.mode_button.setChecked(True)                    # consultation : le filtre agit sur ses cibles
    zones = canvas.filter_widgets[f"{flt}:ZONE"][0]
    first = sorted(zones.keys)[0]
    canvas.choose(f"{flt}:ZONE", [first])
    canvas.scope = "chart"
    assert 0 < len(canvas.rows()) < 40
    canvas.scope = None
    assert len(canvas.rows()) == 40                              # la carte n'est pas filtrée
    canvas.mode_button.setChecked(False)
    canvas.rename_tab("Zones")
    canvas.move_tab(-1)
    built = dialog.build()
    zone = next(p for p in built.pages if p.id == tab)
    assert zone.title == "Zones" and zone.components == ["chart", flt]
    assert [p.id for p in built.pages].index(tab) == 0
    canvas.scene.clearSelection()
    canvas.tiles["chart"].setSelected(True)
    canvas.send_tiles(None)                              # retirée : non placée, pas perdue
    assert [c.id for c in canvas.unplaced()] == ["chart"]
    assert all("chart" not in p.components for p in dialog.build().pages)
    canvas.place_here("chart")
    assert "chart" in canvas.tiles
    dialog.charts.append({"kind": "bar", "category": "ZONE", "indicator": "n", "title": "Nouveau"})
    assert "chart-2" in dialog.build().pages[0].components    # un élément nouveau va dans le premier onglet
    dialog.charts.pop()
    dialog.go(6)
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert next(d for d in again.decor if d["id"] == flt)["options"]["targets"] == ["chart"]
    target = tmp_path / "out"
    again.folder_edit.setText(str(target))
    again.go(6)
    run_export(again)
    from qgis_geodashboard_builder.exporters.verify import read_data_file
    pages = read_data_file(target / "data" / "dashboard.js")["pages"]
    assert flt in next(p for p in pages if p["id"] == tab)["components"], again.result_label.text()
    canvas.page_box.setCurrentIndex(canvas.page_box.findData(tab))
    canvas.remove_tab()
    assert tab not in [p.id for p in dialog.build().pages]
    assert {c.id for c in canvas.unplaced()} == {"chart", flt}


def test_a_tab_shows_a_table_and_a_filter_on_a_complementary_table(project, make_layer, tmp_path):
    rows = [[f"{10 * k}-{10 * k + 9}", zone, 100 + k, "secret"] for k in range(5) for zone in "ABCD"]
    table = make_layer("None", "field=AGE:string&field=Z:string&field=H:integer&field=SECRET:string",
                       rows, name="pyramide")
    project.addMapLayer(table)
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(0)
    dialog.extra_layer.setCurrentIndex(dialog.extra_layer.findData(table.id()))
    dialog.extra_join.setCurrentIndex(dialog.extra_join.findData("Z"))
    dialog.extra_join_to.setCurrentIndex(dialog.extra_join_to.findData("ZONE"))
    dialog.add_extra()
    wait_extra(dialog)
    dialog.go(5)
    if dialog.shapes_task is not None:
        assert dialog.shapes_task.waitForFinished(20000)
        QgsApplication.processEvents()
    canvas = dialog.layout_canvas
    assert [d for d, _ in canvas.datasets()] == [None, "s2"]
    tab = canvas.add_tab("Pyramide")
    grid = canvas.add_decor("table", {"dataset": "s2", "fields": ["AGE", "Z", "H", "INCONNU"]})
    canvas.set_filter_fields(["AGE", "Z", "H"])
    assert canvas.component(grid).options == {"dataset": "s2", "fields": ["AGE", "Z", "H"]}
    flt = canvas.add_decor("filter", {"dataset": "s2", "fields": ["AGE"]})
    canvas.grab()
    canvas.mode_button.setChecked(True)
    ages = canvas.filter_widgets[f"{flt}:AGE"][0]
    canvas.choose(f"{flt}:AGE", [sorted(ages.keys)[0]])
    canvas.scope = grid
    assert len(canvas.rows_of("s2")) == 4                   # une tranche d'âge, 4 zones
    canvas.scope = None
    canvas.mode_button.setChecked(False)
    built = dialog.build()
    assert next(p for p in built.pages if p.id == tab).components == [grid, flt]
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    run_export(dialog)
    text = (target / "data" / "tables.js").read_text(encoding="utf-8")
    assert "AGE" in text and "secret" not in text, dialog.result_label.text()
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    wait_extra(again)
    restored = {d["id"]: d for d in again.decor}
    assert restored[grid]["options"] == {"dataset": "s2", "fields": ["AGE", "Z", "H"]}
    assert restored[flt]["page"] == tab and restored[flt]["options"]["dataset"] == "s2"
    rebuilt = again.build()
    assert next(c for c in rebuilt.components if c.id == grid).options["dataset"] == "s2"


def test_scatter_plot_time_series_and_date_filter(make_layer, tmp_path):
    from qgis.PyQt.QtCore import QDate
    project = QgsProject()
    rows = [[f"Site {i}", "AB"[i % 2], 10.0 + i, 3.0 * i + (i % 3), QDate(2023 + i % 3, 1 + i % 12, 5)]
            for i in range(24)]
    layer = make_layer("None", "field=NOM:string&field=ZONE:string&field=X:double&field=Y:double"
                               "&field=QUAND:date", rows, name="mesures")
    project.addMapLayer(layer)
    dialog = WizardDialog(project=project)
    read(dialog)
    assert dialog.roles["QUAND"] == Role.TEMPORAL
    set_role(dialog, "X", Role.MEASURE)
    set_role(dialog, "Y", Role.MEASURE)
    dialog.go(4)
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("scatter"))
    dialog.chart_edited()
    dialog.load_chart(0)
    dialog.chart_x.setCurrentIndex(dialog.chart_x.findData("X"))
    dialog.chart_y.setCurrentIndex(dialog.chart_y.findData("Y"))
    dialog.chart_point.setCurrentIndex(dialog.chart_point.findData("NOM"))
    dialog.chart_edited()
    assert dialog.charts[0] == {"kind": "scatter", "x": "X", "y": "Y", "label": "NOM"}, dialog.charts[0]
    assert dialog.chart_problem(dialog.charts[0]) == "" and "24 point(s)" in dialog.chart_status.text()
    assert dialog.chart_rows["x"].isVisibleTo(dialog) and not dialog.chart_rows["display"].isVisibleTo(dialog)
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("time"))
    dialog.chart_edited()
    dialog.load_chart(1)
    dialog.chart_period.setCurrentIndex(dialog.chart_period.findData("year"))
    dialog.chart_edited()
    assert dialog.charts[1] == {"kind": "time", "date": "QUAND", "period": "year", "indicator": "n"}, \
        dialog.charts[1]
    assert dialog.chart_problem(dialog.charts[1]) == ""
    dialog.go(5)
    canvas = dialog.layout_canvas
    flt = canvas.add_decor("filter", {"fields": ["QUAND"]})
    canvas.grab()
    canvas.mode_button.setChecked(True)
    f = canvas.filter_widgets[f"{flt}:QUAND"][0]
    assert f.kind == "dates" and (f.first, f.last) == ("2023-01-05", "2025-12-05")
    from qgis.PyQt.QtWidgets import QDateEdit
    start = canvas.filter_widgets[f"{flt}:QUAND"][2].findChildren(QDateEdit)[0]
    start.setDate(QDate(2025, 1, 1))
    assert f.active and f.start == "2025-01-01"
    time_id, time_chart = next((c.id, c.options) for c in canvas.content.dashboard.components
                               if c.options.get("kind") == "time")
    canvas.scope = time_id                               # le graphique suit le filtre de son onglet
    assert canvas.chart_data(time_chart).categories == ["2025"]
    canvas.grab()
    canvas.clear_filters()
    assert not f.active and canvas.chart_data(time_chart).categories == ["2023", "2024", "2025"]
    canvas.scope = None
    canvas.mode_button.setChecked(False)
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    dialog.go(6)
    run_export(dialog)
    text = (target / "data" / "attributes.js").read_text(encoding="utf-8")
    assert "2024-02-05" in text, dialog.result_label.text()


def test_a_group_carries_its_tiles_and_the_print_format_is_kept(project, tmp_path):
    from qgis.PyQt.QtTest import QTest

    from qgis_geodashboard_builder.core.model import Frame
    dialog = layout_dialog(project)
    dialog.show()
    canvas = dialog.layout_canvas
    group = canvas.add_decor("group", {"title": "Indicateurs"})
    assert canvas.tiles[group].zValue() < 0 and canvas.prop_alt.text() == "Indicateurs"
    page = canvas.frames[canvas.page_id]
    card = next(c for c in page if c.startswith("card") or canvas.tiles[c].kind == "indicator")
    canvas.push(group, page[group], Frame(0, 20, 6, 5))
    canvas.push(card, canvas.frames[canvas.page_id][card], Frame(0, 21, 3, 2))
    assert "chevauch" not in canvas.status.text()
    canvas.fit()
    QgsApplication.processEvents()
    view = canvas.view
    start = view.mapFromScene(canvas.tiles[group].scenePos() + QPointF(200, 10))
    end = view.mapFromScene(canvas.tiles[group].scenePos() + QPointF(200, 10 + 2 * 50))
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    from qgis.PyQt.QtCore import QEvent
    from qgis.PyQt.QtGui import QMouseEvent
    move = QMouseEvent(QEvent.Type.MouseMove, QPointF(end), Qt.MouseButton.LeftButton,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QgsApplication.sendEvent(view.viewport(), move)
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
    frames = canvas.frames[canvas.page_id]
    moved = frames[group].y - 20
    assert moved > 0 and frames[card].y == 21 + moved            # la carte de chiffres a suivi
    canvas.undo_stack.undo()
    assert canvas.frames[canvas.page_id][card].y == 21 and canvas.frames[canvas.page_id][group].y == 20
    dialog.go(6)
    dialog.print_size.setCurrentIndex(dialog.print_size.findData("A3"))
    dialog.print_orientation.setCurrentIndex(dialog.print_orientation.findData("landscape"))
    built = dialog.build()
    assert built.metadata["print"] == {"size": "A3", "orientation": "landscape"}
    assert next(c for c in built.components if c.id == group).options == {"title": "Indicateurs"}
    target = tmp_path / "out"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert (target / "index.html").is_file(), dialog.result_label.text()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.print_size.currentData() == "A3" and again.print_orientation.currentData() == "landscape"
    assert any(d["id"] == group and d["options"]["title"] == "Indicateurs" for d in again.decor)


def test_style_of_the_layer_is_offered_drawn_and_exported(project, tmp_path):
    from qgis.core import QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange

    layer = next(iter(project.mapLayers().values()))
    ranges = [QgsRendererRange(0, 800, QgsFillSymbol.createSimple({"color": "#ff0000"}), "bas"),
              QgsRendererRange(800, 5000, QgsFillSymbol.createSimple({"color": "#0000ff"}), "haut")]
    layer.setRenderer(QgsGraduatedSymbolRenderer("POP", ranges))
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    # couche classée par l'utilisateur : son style est le choix proposé d'abord
    assert dialog.template_box.currentData() == "qgis" and not dialog.denominator_box.isEnabled()
    assert dialog.map_problem() == ""
    dialog.go(5)
    assert dialog.layout_canvas.content.map_block["colors"] == ["#FF0000", "#0000FF"]
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    text = (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert "haut" in text and "#0000FF" in text


def test_the_wheel_scrolls_the_preview_and_zooms_a_map_only_with_ctrl(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.template_box.setCurrentIndex(dialog.template_box.findData("choropleth"))
    dialog.go(5)
    canvas = dialog.layout_canvas
    canvas.editing = False
    for _ in range(500):                              # les contours arrivent par une tâche de fond
        if canvas.world is not None:
            break
        QgsApplication.processEvents()
        time.sleep(0.01)
    tile = next(t for t in canvas.tiles.values() if t.kind == "map")

    class Wheel:
        def __init__(self, modifiers):
            self.keys, self.ignored = modifiers, False

        def modifiers(self):
            return self.keys

        def delta(self):
            return 120

        def pos(self):
            return tile.body().center()

        def ignore(self):
            self.ignored = True

        def accept(self):
            self.ignored = False

    plain = Wheel(Qt.KeyboardModifier.NoModifier)
    tile.wheelEvent(plain)
    assert plain.ignored and tile.extent is None
    zoom = Wheel(Qt.KeyboardModifier.ControlModifier)
    tile.wheelEvent(zoom)
    assert not zoom.ignored and tile.extent is not None


def test_a_map_to_compare_is_added_drawn_saved_and_exported(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.template_box.setCurrentIndex(dialog.template_box.findData("choropleth"))
    dialog.go(5)
    canvas = dialog.layout_canvas
    cid = canvas.add_decor("map", {"field": "SUPERFICIE", "denominator": "", "title": "Surface"})
    assert cid == "map-1"
    assert canvas.content.block(cid)["label"] == "Surface"
    # une superficie ne se compare pas à un taux : la carte ajoutée a d'abord sa propre échelle
    assert not canvas.prop_shared.isChecked()
    assert canvas.content.block(cid)["ranges"] != canvas.content.map_block["ranges"]
    canvas.prop_shared.setChecked(True)
    assert canvas.content.block(cid)["ranges"] == canvas.content.map_block["ranges"]
    assert not canvas.view.grab().isNull()                # les deux cartes se dessinent
    canvas.prop_shared.setChecked(False)
    assert canvas.content.block(cid)["ranges"] != canvas.content.map_block["ranges"]
    assert dialog.build().components[-1].options["shared"] is False

    def choose(palette):
        canvas.prop_palette.setCurrentIndex(canvas.prop_palette.findData(palette))
        canvas.prop_palette.activated.emit(canvas.prop_palette.currentIndex())
        return canvas.content.block(cid)["colors"]

    automatic = canvas.content.block(cid)["colors"]
    assert canvas.prop_palette.isEnabled()
    assert choose("diverging") != automatic
    assert dialog.build().components[-1].options["palette"] == "diverging"
    assert choose("") == automatic and "palette" not in dialog.build().components[-1].options
    canvas.prop_shared.setChecked(True)                 # les couleurs sont alors celles de la principale
    assert not canvas.prop_palette.isEnabled()
    canvas.prop_shared.setChecked(False)
    dialog.go(2)
    dialog.go(5)                                        # reconstruit : la carte est toujours là
    assert dialog.layout_canvas.content.block(cid) is not None
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    assert '"map-1"' in (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8").replace(
        "\\", "")


def test_histogram_and_box_plot_are_set_up_drawn_and_exported(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(4)
    for kind in ("histogram", "box"):
        dialog.add_chart()
        dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData(kind))
        dialog.chart_kind.activated.emit(dialog.chart_kind.currentIndex())
        dialog.chart_x.setCurrentIndex(dialog.chart_x.findData("TAUX"))
        if kind == "box":
            dialog.chart_category.setCurrentIndex(dialog.chart_category.findData("ZONE"))
        dialog.chart_edited()
        assert dialog.chart_problem(dialog.charts[-1]) == ""
    assert dialog.charts[-2] == {"kind": "histogram", "x": "TAUX", "bins": 10}
    assert dialog.charts[-1]["category"] == "ZONE" and "4 boîte" in dialog.chart_status.text()
    dialog.go(5)
    assert not dialog.layout_canvas.view.grab().isNull()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    assert "histogram" in (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("template", ["colored_symbols", "pie", "bars", "dots", "bivariate"])
def test_symbol_maps_are_chosen_drawn_and_exported(project, tmp_path, template):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "TAUX", Role.RATE)
    set_role(dialog, "SUPERFICIE", Role.MEASURE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP"))
    dialog.template_box.setCurrentIndex(dialog.template_box.findData(template))
    if template in ("pie", "bars"):
        for i in range(dialog.series_list.count()):
            dialog.series_list.item(i).setCheckState(Qt.CheckState.Checked)
    else:
        dialog.color_box.setCurrentIndex(dialog.color_box.findData("TAUX"))
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.go(5)
    assert dialog.layout_canvas.content.map_block["template"] == template
    deadline = 100
    while dialog.layout_canvas.content.shapes is None and deadline:
        QgsApplication.processEvents()
        if dialog.shapes_task is not None:
            dialog.shapes_task.waitForFinished(20000)
        deadline -= 1
    assert not dialog.layout_canvas.view.grab().isNull()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    assert template in (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")


def test_statistical_charts_are_set_up_drawn_and_exported(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    set_role(dialog, "SUPERFICIE", Role.MEASURE)
    set_role(dialog, "TAUX", Role.MEASURE)
    dialog.go(4)

    def pick(box, name):
        box.setCurrentIndex(box.findData(name))

    for kind in ("ternary", "lorenz", "rank", "pyramid"):
        dialog.add_chart()
        pick(dialog.chart_kind, kind)
        dialog.chart_kind.activated.emit(dialog.chart_kind.currentIndex())
        if kind == "ternary":
            for i in range(dialog.chart_series.count()):
                item = dialog.chart_series.item(i)
                wanted = item.data(Qt.ItemDataRole.UserRole) in ("POP", "SUPERFICIE", "TAUX")
                item.setCheckState(Qt.CheckState.Checked if wanted else Qt.CheckState.Unchecked)
        elif kind == "pyramid":
            pick(dialog.chart_category, "ZONE")
            pick(dialog.chart_left, "POP")
            pick(dialog.chart_right, "SUPERFICIE")
            pick(dialog.chart_left2, "TAUX")
            pick(dialog.chart_right2, "POP")
        else:
            pick(dialog.chart_x, "POP")
        dialog.chart_edited()
        assert dialog.chart_problem(dialog.charts[-1]) == "", (kind, dialog.charts[-1])
    assert dialog.charts[-1]["left2"] == "TAUX"
    dialog.go(5)
    assert not dialog.layout_canvas.view.grab().isNull()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    text = (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert all(kind in text for kind in ("ternary", "lorenz", "rank", "left2"))


def test_flow_charts_read_a_flow_table(project, tmp_path):
    flows = QgsVectorLayer("None?field=ORIGINE:string&field=DESTINATION:string&field=EFFECTIF:integer",
                           "flux", "memory")
    features = []
    for i in range(30):
        feature = QgsFeature(flows.fields())
        feature.setAttributes([f"R{i % 3}", f"R{(i // 3) % 4}", 5 + i])
        features.append(feature)
    flows.dataProvider().addFeatures(features)
    project.addMapLayer(flows)
    dialog = WizardDialog(project=project)
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findText("communes"))
    read(dialog)
    dialog.add_extra(layer=flows, join_field=None)
    dialog.extra[-1]["task"].waitForFinished(20000) if dialog.extra[-1].get("task") else None
    for _ in range(50):
        QgsApplication.processEvents()
    table = dialog.extra[-1]["id"]
    dialog.go(4)
    for kind in ("sankey", "matrix"):
        dialog.add_chart()
        dialog.chart_dataset.setCurrentIndex(dialog.chart_dataset.findData(table))
        dialog.chart_dataset_changed()
        dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData(kind))
        dialog.chart_kind.activated.emit(dialog.chart_kind.currentIndex())
        dialog.chart_origin.setCurrentIndex(dialog.chart_origin.findData("ORIGINE"))
        dialog.chart_destination.setCurrentIndex(dialog.chart_destination.findData("DESTINATION"))
        dialog.chart_value.setCurrentIndex(dialog.chart_value.findData("EFFECTIF"))
        dialog.chart_edited()
        assert dialog.chart_problem(dialog.charts[-1]) == "", dialog.charts[-1]
        label = "Total des flux" if kind == "sankey" else "Total :"
        assert label in dialog.chart_status.text()
    dialog.go(5)
    assert not dialog.layout_canvas.view.grab().isNull()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    text = (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert "sankey" in text and "matrix" in text


def test_home_text_is_prefilled_from_layer_metadata(dialog_with_layer=None):
    from qgis_geodashboard_builder.qgis_io import layer_metadata
    layer = QgsVectorLayer("Point?field=a:integer", "couche", "memory")
    meta = layer.metadata()
    meta.setAbstract("Cartographie des districts.")
    meta.setLicenses(["Licence ouverte"])
    meta.setKeywords({"gmd:MD_Keywords": ["population", "districts"]})
    layer.setMetadata(meta)
    text = layer_metadata.summary(layer)
    assert text.startswith("Cartographie des districts.")
    assert "Licence : Licence ouverte" in text and "Mots-clés : population, districts" in text
    assert "Entités : 0" in text


def test_help_panel_follows_sections_and_remembers_its_state(project):
    from qgis.core import QgsSettings
    dialog = WizardDialog(project=project)
    dialog.show_help(True)
    dialog.help_handle.click()                       # la poignée de droite replie le volet
    assert dialog.help_panel.isHidden() and dialog.help_handle.text().startswith("◂")
    dialog.help_handle.click()
    assert not dialog.help_panel.isHidden() and dialog.help_handle.text().startswith("▸")
    dialog.go(4)
    assert dialog.help_panel.contents.currentText().strip().startswith("5. Graphiques")
    assert "graphique" in dialog.help_panel.text.toPlainText().lower()
    dialog.help_panel.search_edit.setText("pyramide")
    assert "pyramide" in dialog.help_panel.text.toPlainText().lower()
    dialog.help_panel.search_edit.setText("zzzzqq")
    assert "Aucun chapitre" in dialog.help_panel.text.toPlainText()
    dialog.help_panel.search_edit.clear()
    dialog.go(0)
    assert dialog.help_panel.contents.currentText().strip().startswith("1. Données")
    dialog.show_help(False)
    assert dialog.help_panel.isHidden()
    assert QgsSettings().value("geodashboard/help_open", False, type=bool) is False


def test_catalogue_adds_cards_and_keeps_a_personal_entry(project, tmp_path, monkeypatch):
    from qgis_geodashboard_builder.core import catalogue
    from qgis_geodashboard_builder.ui import catalogue_dialog, wizard_dialog
    mine = tmp_path / "catalogue.json"
    monkeypatch.setattr(catalogue_dialog, "user_catalogue_path", lambda: mine)
    monkeypatch.setattr(wizard_dialog, "user_catalogue_path", lambda: mine)
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(3)
    before = len(dialog.current_cards())
    numeric = wizard_dialog.wizard.numeric_fields(dialog.table, dialog.roles)
    picker = catalogue_dialog.CatalogueDialog(numeric, [], {c.id for c in dialog.current_cards()}, path=mine)
    assert picker.entries and picker.tree.topLevelItemCount() >= 3
    picker.tree.topLevelItem(0).child(0).setCheckState(0, Qt.CheckState.Checked)
    assert len(picker.chosen()) == 1
    dialog.card_list.setCurrentRow(0)
    dialog.keep_card()
    kept = catalogue.load_file(mine)
    assert len(kept) == 1 and not kept[0].builtin
    again = catalogue_dialog.CatalogueDialog(numeric, [], set(), path=mine)
    assert any(not e.builtin for e in again.entries)
    assert before >= 1


def test_a_profile_is_saved_from_the_editor_then_chosen_again(project, tmp_path, monkeypatch):
    from qgis_geodashboard_builder.profiles.actions import ProfileActions
    from qgis_geodashboard_builder.ui import profiles_dialog, wizard_dialog
    monkeypatch.setattr(ProfileActions, "user_dir", staticmethod(lambda: tmp_path / "user"))
    monkeypatch.setattr(wizard_dialog, "library_folder", lambda: tmp_path / "lib")
    monkeypatch.setattr(wizard_dialog.QInputDialog, "getText",
                        staticmethod(lambda *a, **k: ("Bilan communal", True)))
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.title_edit.setText("Titre du profil")
    dialog.save_profile_as()
    assert "enregistré" in dialog.status_label.text(), dialog.status_label.text()
    key = dialog.profile_box.currentData()
    assert key.startswith("profil:") and "reconnu" in dialog.profile_box.currentText()
    dialog.title_edit.setText("Titre mis à jour")
    dialog.save_profile()                                  # le profil choisi est mis à jour sans question

    again = WizardDialog(project=project)
    read(again)
    asked, no = [], wizard_dialog.QMessageBox.StandardButton.No
    monkeypatch.setattr(wizard_dialog.QMessageBox, "question",
                        staticmethod(lambda *a: asked.append(a) or no))
    again.choose_profile(again.profile_box.findData(key))
    assert not asked and again.title_edit.text() == "Titre mis à jour"
    again.title_edit.setText("Mon titre")
    again.choose_profile(again.profile_box.findData(key))  # des réglages en cours : on demande d'abord
    assert asked and again.title_edit.text() == "Mon titre"

    manager = profiles_dialog.ProfilesDialog(again.profile_actions.store(tmp_path / "lib"))
    row = next(i for i, e in enumerate(manager.entries) if e.key == key)
    manager.list.setCurrentRow(row)
    assert "présentation" in manager.list.currentItem().text() and manager.delete_button.isEnabled()
    manager.export(str(tmp_path / "bilan.zip"))
    manager.import_files([str(tmp_path / "bilan.zip")])
    assert "Bilan communal (2)" in manager.detail.text()


def label_row(dialog, name):
    for row in range(dialog.fields_table.rowCount()):
        if dialog.fields_table.item(row, 0).text() == name:
            return row
    raise AssertionError(name)


def test_field_labels_are_typed_in_the_fields_step_and_reach_export_and_resume(project, tmp_path):
    layer = next(iter(project.mapLayers().values()))
    layer.setFieldAlias(layer.fields().indexOf("POP"), "Population (alias QGIS)")
    dialog = WizardDialog(project=project)
    read(dialog)
    row = label_row(dialog, "TAUX")
    assert dialog.fields_table.item(label_row(dialog, "POP"), 1).text() == "Population (alias QGIS)"
    assert dialog.fields_table.item(label_row(dialog, "POP"), 2).text() == "Population (alias QGIS)"
    dialog.fields_table.item(row, 2).setText("Taux de chômage")
    assert dialog.effective_labels()["TAUX"] == "Taux de chômage"
    assert dialog.display("TAUX") == "Taux de chômage [TAUX]"
    set_role(dialog, "TAUX", Role.RATE)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert "Export terminé" in dialog.result_label.text(), dialog.result_label.text()
    script = (target / "data" / "dashboard.js").read_text(encoding="utf-8")
    assert "Taux de chômage" in script and "fieldLabels" in script
    saved = project_store.load_from_project(project)
    assert next(f for f in saved.fields if f.name == "TAUX").label == "Taux de chômage"
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QgsApplication.processEvents()
    assert again.effective_labels()["TAUX"] == "Taux de chômage"
    assert again.fields_table.item(label_row(again, "TAUX"), 2).text() == "Taux de chômage"
    again.fields_table.item(label_row(again, "TAUX"), 2).setText("TAUX")      # retour au nom : libellé retiré
    assert "TAUX" not in again.user_labels


def test_a_chart_line_is_unticked_and_charts_are_proposed_from_the_data(project, make_layer):
    flows = make_layer("None", "field=origine:string&field=destination:string&field=n:integer",
                       [["A", "B", 3], ["B", "C", 4]], name="flux")
    years = make_layer("None", "field=annee:integer&field=pib:double",
                       [[2015 + k, 12.5 + 3.1 * k] for k in range(5)], name="annees")
    project.addMapLayer(flows)
    project.addMapLayer(years)
    dialog = WizardDialog(project=project)
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findText("communes"))
    read(dialog)
    dialog.go(4)
    dialog.add_chart()
    dialog.chart_kind.setCurrentIndex(dialog.chart_kind.findData("grouped"))
    dialog.chart_kind.activated.emit(dialog.chart_kind.currentIndex())
    dialog.chart_category.setCurrentIndex(dialog.chart_category.findData("ZONE"))
    dialog.chart_edited()
    lines = [dialog.chart_lines.item(i) for i in range(dialog.chart_lines.count())]
    assert [item.text() for item in lines] == ["A", "B", "C", "D"]
    lines[1].setCheckState(Qt.CheckState.Unchecked)
    assert dialog.charts[-1]["exclude"] == ["B"] and "3 catégorie" in dialog.chart_status.text()
    dialog.load_chart(dialog.chart_list.currentRow())
    assert dialog.chart_lines.item(1).checkState() == Qt.CheckState.Unchecked

    # des années en lignes : une courbe
    series = WizardDialog(project=project)
    series.layer_combo.setCurrentIndex(series.layer_combo.findText("annees"))
    read(series)
    chart = series.default_chart()
    assert (chart.get("display"), chart.get("category")) == ("line", "annee"), chart
    # une table de flux ajoutée : un Sankey, une seule fois
    dialog.go(0)
    dialog.add_extra(layer=flows, join_field=None)
    wait_extra(dialog)
    dataset = dialog.extra[-1]["id"]
    chart = dialog.default_chart()
    assert chart == {"kind": "sankey", "origin": "origine", "destination": "destination", "value": "n",
                     "dataset": dataset}
    dialog.charts.append(chart)
    assert dialog.default_chart()["kind"] != "sankey"
    # des années dans une table complémentaire : une courbe sur cette table
    dialog.add_extra(layer=years, join_field=None)
    dialog.extra_tasks[-1].waitForFinished(20000)        # la première lecture est déjà libérée
    QgsApplication.processEvents()
    chart = dialog.default_chart()
    assert (chart.get("display"), chart.get("category"), chart.get("dataset")) == (
        "line", "annee", dialog.extra[-1]["id"]), chart
    dialog.charts.append(chart)
    assert dialog.default_chart().get("display") != "line"
