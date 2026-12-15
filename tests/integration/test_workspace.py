import json

import pytest
from qgis.core import QgsApplication, QgsProject, QgsVectorLayer
from test_wizard_ui import check_filter, project, read, run_export, set_role  # noqa: F401 - fixture

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.qgis_io import workspace
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog


def settle(dialog):
    def wait(task):
        try:
            task.waitForFinished(20000)
        except RuntimeError:                     # tâche déjà libérée par Qt
            pass
        QgsApplication.processEvents()

    wait(dialog.task)
    for task in list(dialog.extra_tasks):       # créées à la fin de la lecture principale
        wait(task)
    assert dialog.table is not None and all(e["columns"] is not None for e in dialog.extra)


def prepared(project):  # noqa: F811
    """Un dashboard avec carte, filtre, graphiques, table jointe et champ « fid » d'origine."""
    zones = QgsVectorLayer("None?field=ZONE:string&field=fid:integer&field=EMPLOIS:integer", "emplois",
                           "memory")
    from qgis.core import QgsFeature
    rows = []
    for i, zone in enumerate("ABCD"):
        feature = QgsFeature(zones.fields())
        feature.setAttributes([zone, 7, 100 * (i + 1)])       # « fid » non unique : une donnée
        rows.append(feature)
    zones.dataProvider().addFeatures(rows)
    project.addMapLayer(zones)
    dialog = WizardDialog(project=project)
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findText("communes"))
    read(dialog)
    for name, role in (("POP", Role.COUNT), ("ZONE", Role.NOMINAL), ("TAUX", Role.RATE), ("NOM", Role.NAME)):
        set_role(dialog, name, role)
    dialog.add_extra(layer=zones, join_field="ZONE", join_to="ZONE")
    settle(dialog)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    check_filter(dialog, "ZONE")
    dialog.go(4)
    dialog.add_chart()
    dialog.title_edit.setText("Communes à rouvrir")
    return dialog


def reopen(folder):
    other = QgsProject()
    dialog = WizardDialog(project=other)
    dialog.open_workspace(str(folder / workspace.MANIFEST))
    settle(dialog)
    return dialog, other


def test_saved_folder_reopens_with_data_and_configuration(project, tmp_path):  # noqa: F811
    dialog = prepared(project)
    before = config.to_dict(dialog.build())
    folder = tmp_path / "travail"
    dialog.save_workspace(str(folder))
    assert "enregistré" in dialog.result_label.text()
    assert {p.name for p in folder.iterdir()} == {workspace.CONFIG, workspace.DATA, workspace.MANIFEST,
                                                   "styles"}

    again, other = reopen(folder)
    assert len(other.mapLayers()) == 2 and again.layer.featureCount() == 40
    assert "gdb_fid" not in again.raw_columns and "gdb_fid" not in again.extra[0]["columns"]
    assert again.extra[0]["columns"]["fid"] == [7, 7, 7, 7]
    assert again.title_edit.text() == "Communes à rouvrir" and again.pages.currentIndex() == 2
    assert config.to_dict(again.build()) == before

    target = tmp_path / "export"
    again.go(6)
    again.folder_edit.setText(str(target))
    run_export(again)
    assert (target / "index.html").is_file()


def test_customised_table_columns_and_many_charts_survive_reopening(project, tmp_path):  # noqa: F811
    dialog = prepared(project)
    dialog.table_columns = ["NOM", "ZONE", "SUPERFICIE", "TAUX"]
    for _ in range(9):
        dialog.add_chart()
    before = config.to_dict(dialog.build())
    dialog.save_workspace(str(tmp_path / "travail"))
    again, _other = reopen(tmp_path / "travail")
    assert len(again.charts) == 10
    assert config.to_dict(again.build()) == before


def test_modifications_are_saved_in_place(project, tmp_path):  # noqa: F811
    folder = tmp_path / "travail"
    prepared(project).save_workspace(str(folder))
    again, _other = reopen(folder)
    stamp = (folder / workspace.DATA).stat().st_size
    again.title_edit.setText("Titre modifié")
    again.save_workspace(str(folder))
    assert "enregistré" in again.result_label.text(), again.result_label.text()
    saved = json.loads((folder / workspace.CONFIG).read_text(encoding="utf-8"))
    assert "Titre modifié" in json.dumps(saved, ensure_ascii=False)
    assert (folder / workspace.DATA).stat().st_size == stamp        # données non réécrites
    third, _ = reopen(folder)
    assert third.title_edit.text() == "Titre modifié" and third.layer.featureCount() == 40


def test_a_folder_with_other_files_is_never_overwritten(project, tmp_path):  # noqa: F811
    (tmp_path / "important.txt").write_text("à garder", encoding="utf-8")
    dialog = prepared(project)
    dialog.save_workspace(str(tmp_path))
    assert "non enregistré" in dialog.result_label.text()
    assert [p.name for p in tmp_path.iterdir()] == ["important.txt"]


def test_a_broken_folder_is_explained(tmp_path):
    (tmp_path / workspace.MANIFEST).write_text("{", encoding="utf-8")
    dialog = WizardDialog(project=QgsProject())
    dialog.open_workspace(str(tmp_path / workspace.MANIFEST))
    assert "Ouverture impossible" in dialog.model_report.text()
    with pytest.raises(workspace.WorkspaceError):
        workspace.load(tmp_path / "absent", QgsProject())


def test_reopening_twice_does_not_duplicate_layers(project, tmp_path):  # noqa: F811
    folder = tmp_path / "travail"
    prepared(project).save_workspace(str(folder))
    again, other = reopen(folder)
    again.open_workspace(str(folder / workspace.MANIFEST))
    settle(again)
    assert len(other.mapLayers()) == 2 and len(again.extra) == 1


def test_layer_style_and_images_travel_with_the_folder(project, tmp_path):  # noqa: F811
    from qgis.core import QgsGraduatedSymbolRenderer, QgsRendererRange, QgsSymbol
    from qgis.PyQt.QtGui import QImage

    layer = next(iter(project.mapLayers().values()))
    ranges = [QgsRendererRange(low, high, QgsSymbol.defaultSymbol(layer.geometryType()), name)
              for low, high, name in ((0, 7, "bas"), (7, 20, "haut"))]
    layer.setRenderer(QgsGraduatedSymbolRenderer("TAUX", ranges))
    logo = tmp_path / "logo.png"
    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(0)
    assert image.save(str(logo))

    dialog = prepared(project)
    dialog.decor.append({"id": "image-1", "type": "image", "page": None, "options": {"file": str(logo)}})
    folder = tmp_path / "travail"
    dialog.save_workspace(str(folder))
    logo.unlink()                                       # le dossier se suffit à lui-même
    again, _other = reopen(folder)
    assert again.layer.renderer().type() == "graduatedSymbol"
    assert [r.label() for r in again.layer.renderer().ranges()] == ["bas", "haut"]
    assert again.decor[0]["options"]["file"] == str((folder / "images" / "logo.png").resolve())
