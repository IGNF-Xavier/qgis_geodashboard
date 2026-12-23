"""Niveaux géographiques : de la déclaration dans l'éditeur au dossier exporté, et reprise."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from qgis.core import QgsField, QgsProject
from qgis.PyQt.QtCore import QCoreApplication, QMetaType

from qgis_geodashboard_builder.core.hierarchy import GEOMETRY
from qgis_geodashboard_builder.core.model import Indicator, MapSpec, Role, Source
from qgis_geodashboard_builder.core.templates import territorial_dashboard
from qgis_geodashboard_builder.exporters.verify import read_data_file, verify_export
from qgis_geodashboard_builder.qgis_io.exporter import export_dashboard
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import make_hierarchy_example as example  # noqa: E402
from test_wizard_ui import read, run_export, set_role  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from test_pyramid_render import BROWSERS, NODES  # noqa: E402


def declared(dialog, layers):
    spec = example.declaration()
    for path_index, path in enumerate(spec["paths"]):
        for step in path["steps"]:
            level = next(x for x in spec["levels"] if x["id"] == step["level"])
            dialog.add_level(layers[level["layerName"]], path=path_index, label=level["label"], code="code",
                             name="nom", parent=step.get("parent", ""))
    for box, value in ((dialog.finest_name, "NOM"), (dialog.finest_parents[0], "code_departement"),
                       (dialog.finest_parents[1], "code_epci")):
        box.setCurrentIndex(box.findData(value))
    dialog.root_label.setText("Pays fictif")
    dialog.finest_label.setText("Commune")


def test_levels_are_declared_checked_exported_and_resumed(tmp_path):
    project = QgsProject()
    layers = example.layers()
    dialog_project = [layers["communes"]]
    project.addMapLayers(dialog_project)
    dialog = WizardDialog(project=project)
    read(dialog)
    project.addMapLayers([layers[n] for n in ("regions", "departements", "intercommunalites")])
    set_role(dialog, "POP_2024", Role.COUNT)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP_2024"))
    declared(dialog, layers)
    assert dialog.map_problem() == "", dialog.map_problem()
    dialog.check_levels()
    assert "Codes cohérents" in dialog.levels_status.text() and "4 unité(s)" in dialog.levels_status.text()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.go(6)
    run_export(dialog)
    target = tmp_path / "out"
    assert verify_export(target) == [], dialog.result_label.text()
    block = read_data_file(target / "data" / "dashboard.js")["hierarchy"]
    assert block["rootLabel"] == "Pays fictif" and [p["steps"] for p in block["paths"]] == [["l1", "l2"],
                                                                                           ["l3"]]
    assert len(block["levels"]["l1"]["names"]) == 4 and len(block["levels"]["l3"]["names"]) == 5
    departments = block["levels"]["l2"]["map"]["values"]
    assert sum(departments) == sum(block["levels"]["l1"]["map"]["values"]) == 67105
    assert "code_departement" not in (target / "data" / "attributes.js").read_text(encoding="utf-8")
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QCoreApplication.processEvents()
    assert again.hierarchy_spec() == dialog.hierarchy_spec()
    again.remove_level(0)
    assert len(again.hierarchy_spec()["levels"]) == 2 and not again.hierarchy_problem()


def test_the_exported_dashboard_goes_down_and_up(tmp_path):
    """Dans un navigateur sans fenêtre ; ignoré sans Node.js ni navigateur."""
    node = shutil.which("node") or next((n for n in NODES if Path(n).is_file()), None)
    browser = next((b for b in BROWSERS if b and Path(b).is_file()), None)
    if not node or not browser:
        pytest.skip("Node.js ou navigateur introuvable")
    layers = example.layers()
    d = territorial_dashboard(
        "Niveaux", Source("s1", "communes"),
        MapSpec("choropleth", field="POP_2024", classification="quantile", classes=3, palette="sequential"),
        [Indicator("pop", "Population", "sum", field="POP_2024"),
         Indicator("med", "Revenu", "median", field="REVENU_MEDIAN")], table_fields=["NOM"])
    d.hierarchy = example.declaration()
    export_dashboard(d, layers["communes"], tmp_path / "out",
                     levels={"region": layers["regions"], "departement": layers["departements"],
                             "epci": layers["intercommunalites"]})
    script = Path(__file__).resolve().parents[1] / "e2e" / "levels.mjs"
    run = subprocess.run([node, "--experimental-websocket", str(script), browser, str(tmp_path / "out")],
                         capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert run.returncode == 0, run.stderr
    seen = json.loads(run.stdout.strip().splitlines()[-1])
    assert seen["root"]["status"].startswith("24 / 24") and seen["root"]["cards"][1] == "—"
    assert seen["first"]["status"].startswith("6 / 24") and seen["first"]["cards"][1] != "—"
    assert seen["second"]["status"].startswith("3 / 24") and seen["second"]["drawn"] == 3
    assert seen["back"]["cards"] == seen["first"]["cards"]
    # une liste par niveau (région, département, commune), chacune restreinte par le choix au-dessus
    assert [x["choices"] for x in seen["lists"]] == [4, 8, 24] and not any(x["off"] for x in seen["lists"])
    assert seen["unit"]["status"].startswith("1 / 24") and seen["unit"]["drawn"] == 1
    assert all(x["chosen"] for x in seen["unitLists"])
    assert [x["choices"] for x in seen["unitLists"]][1:] == [2, 3]
    assert seen["above"]["status"].startswith("6 / 24")
    # la fiche : aucune à la racine, puis celle du territoire choisi, classé parmi ceux de son niveau
    assert seen["rootSheet"] is None
    for name, peers in (("firstSheet", 4), ("secondSheet", 8), ("unitSheet", 24), ("clickedSheet", 24)):
        rows = seen[name]["rows"]
        assert seen[name]["title"] and rows and all(len(row) == 4 for row in rows)
        assert rows[0][3].endswith(f"sur {peers}"), (name, rows[0])
    assert [row[1] for row in seen["firstSheet"]["rows"]] == seen["first"]["cards"]      # comme les cartes
    assert " × " in seen["firstSheet"]["about"] and " × " not in seen["unitSheet"]["about"]


def test_the_assistant_proposes_checks_and_fills_the_declaration(tmp_path):
    project = QgsProject()
    layers = example.layers()
    project.addMapLayers([layers["communes"]])
    dialog = WizardDialog(project=project)
    read(dialog)
    project.addMapLayers([layers[n] for n in ("regions", "departements", "intercommunalites")])
    set_role(dialog, "POP_2024", Role.COUNT)
    wizard = dialog.open_level_wizard(show=False)
    assert [(c["label"], c["path"], c["use"]) for c in wizard.choices] == [
        ("Intercommunalites", 1, True), ("Regions", 0, True), ("Departements", 0, True)]
    wizard.restart()
    wizard.next()                                             # rattachements proposés
    links = {(k if isinstance(k, tuple) else wizard.layer(k).name()): v for k, v in wizard.links.items()}
    assert links["departements"]["parent"] == "code_region"
    assert links[("finest", 0)]["parent"] == "code_departement" and links[("finest", 0)]["name"] == "NOM"
    assert links[("finest", 1)]["parent"] == "code_epci"
    assert wizard.link_table.item(1, 5).text() == "8 / 8"
    wizard.next()
    assert "REVENU_MEDIAN" in wizard.not_aggregable() and "POP_2024" not in wizard.not_aggregable()
    wizard.next()
    assert wizard.ok and "Exemple : " in wizard.report.text(), wizard.report.text()
    wizard.accept()
    assert [p["finestParent"] for p in dialog.hierarchy_spec()["paths"]] == ["code_departement", "code_epci"]
    assert "Codes cohérents" in dialog.levels_status.text()
    by_field = dialog.level_tree(dialog.hierarchy_spec(), dialog.level_layers())

    # sans aucun champ parent : la géométrie retrouve les mêmes rattachements
    wizard = dialog.open_level_wizard(show=False)
    wizard.restart()
    wizard.next()
    for key, entry in list(wizard.links.items()):
        if entry.get("parent"):
            wizard.set_link(key, "parent", GEOMETRY)
    wizard.next()
    wizard.next()
    assert wizard.ok, wizard.report.text()
    wizard.accept()
    spec = dialog.hierarchy_spec()
    assert [p["finestParent"] for p in spec["paths"]] == [GEOMETRY, GEOMETRY]
    tree = dialog.level_tree(spec, dialog.level_layers())
    assert tree.rows[0] == by_field.rows[0] and not tree.errors

    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP_2024"))
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.go(6)
    run_export(dialog)
    block = read_data_file(tmp_path / "out" / "data" / "dashboard.js")["hierarchy"]
    assert block["paths"][0]["rows"] == by_field.rows[0]


def test_the_region_code_of_the_finest_layer_is_enough(tmp_path):
    """La couche des départements ne dit pas sa région ; les communes, si."""
    layers = example.layers()
    communes, departments = layers["communes"], layers["departements"]
    region_of = {f["code"]: f["code_region"] for f in departments.getFeatures()}
    communes.dataProvider().addAttributes([QgsField("code_region", QMetaType.Type.QString)])
    communes.updateFields()
    column = communes.fields().indexOf("code_region")
    communes.dataProvider().changeAttributeValues(
        {f.id(): {column: region_of[f["code_departement"]]} for f in communes.getFeatures()})
    departments.dataProvider().deleteAttributes([departments.fields().indexOf("code_region")])
    departments.updateFields()

    project = QgsProject()
    project.addMapLayers([communes])
    dialog = WizardDialog(project=project)
    read(dialog)
    project.addMapLayers([layers[n] for n in ("regions", "departements", "intercommunalites")])
    wizard = dialog.open_level_wizard(show=False)
    wizard.restart()
    wizard.next()
    links = {(k if isinstance(k, tuple) else wizard.layer(k).name()): v for k, v in wizard.links.items()}
    assert links["departements"]["parent"] == "@finest:code_region", links
    assert wizard.link_table.item(1, 5).text() == "24 / 24 « Communes »"
    wizard.next()
    wizard.next()
    assert wizard.ok and "plusieurs" not in wizard.report.text(), wizard.report.text()
    wizard.accept()
    spec = dialog.hierarchy_spec()
    assert spec["paths"][0]["steps"][1]["parent"] == "@finest:code_region"
    tree = dialog.level_tree(spec, dialog.level_layers())
    assert not tree.errors and len(tree.levels["l1"].names) == 4      # aucune « Sans région »
    set_role(dialog, "POP_2024", Role.COUNT)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("POP_2024"))
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.go(6)
    run_export(dialog)
    target = tmp_path / "out"
    assert verify_export(target) == [], dialog.result_label.text()
    block = read_data_file(target / "data" / "dashboard.js")["hierarchy"]
    assert sum(block["levels"]["l1"]["map"]["values"]) == 67105
    dialog.save_project()
    again = WizardDialog(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QCoreApplication.processEvents()
    assert again.hierarchy_spec() == spec
