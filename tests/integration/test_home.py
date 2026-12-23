"""Accueil : les parcours partent de là, et le réexport remplace l'export précédent sans rien détruire."""

# ruff: noqa: F811 - la fixture `project` est reprise de test_wizard_ui
import pytest
from qgis.core import QgsApplication, QgsProject, QgsVectorLayer

from qgis_geodashboard_builder.profiles.actions import ProfileActions
from qgis_geodashboard_builder.ui.reading_dialog import ReadingDialog
from qgis_geodashboard_builder.ui.wizard_dialog import EDITOR, HOME, LAYOUT, STATISTICS, WizardDialog
from tests.integration.test_wizard_ui import project, read, run_export  # noqa: F401


@pytest.fixture(autouse=True)
def user_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(ProfileActions, "user_dir", staticmethod(lambda: tmp_path / "user"))


def settle(dialog, attribute="task"):
    task = getattr(dialog, attribute)
    assert task.waitForFinished(30000)
    QgsApplication.processEvents()


def test_opens_on_home_and_goes_to_the_editor(project):
    dialog = WizardDialog(project=project)
    assert dialog.screens.currentIndex() == HOME and dialog.home.again_button.isHidden()
    dialog.home.layer_button.click()
    assert dialog.screens.currentIndex() == EDITOR
    dialog.home_button.click()
    assert dialog.screens.currentIndex() == HOME


def test_export_again_replaces_the_previous_export_only(project, tmp_path):
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.confirm_boxes["TAUX"].setChecked(True)
    dialog.title_edit.setText("Avant")
    dialog.go(6)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    assert (target / "index.html").is_file() and not dialog.replace_box.isHidden()
    run_export(dialog)                                   # sans cocher : rien n'est écrasé
    assert "Remplacer" in dialog.result_label.text()

    again = WizardDialog(project=project)
    assert not again.home.again_button.isHidden()
    again.home.again_button.click()
    settle(again)
    if again.export_task is not None:
        settle(again, "export_task")
    assert "Export terminé" in again.result_label.text(), again.result_label.text()
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("export")] == ["export"]

    (target / "mes-notes.txt").write_text("à garder", encoding="utf-8")
    third = WizardDialog(project=project)
    assert third.home.again_button.isHidden()


def test_fictional_communes_open_a_ready_dashboard():
    dialog = WizardDialog(project=QgsProject())
    dialog.home.simple_button.click()
    settle(dialog)
    assert dialog.screens.currentIndex() == EDITOR and dialog.pages.currentIndex() == LAYOUT
    assert not dialog.map_problem() and dialog.project.count() == 1


def test_fictional_statistics_open_a_proposal():
    mine = QgsProject()
    dialog = WizardDialog(project=mine)
    dialog.home.statistical_button.click()
    assert dialog.home.message.text() == ""
    settle(dialog)
    for _ in range(100):
        QgsApplication.processEvents()
        if all(e["table"] is not None for e in dialog.extra):
            break
        dialog.extra_tasks[-1].waitForFinished(20000)
    assert dialog.screens.currentIndex() == EDITOR and dialog.table is not None
    # l'aperçu et la structure sont dessinés une fois les tables complémentaires lues
    assert not dialog.map_problem() and dialog.layout_canvas.content is not None
    assert dialog.structure.tree.topLevelItemCount() > 1


def test_statistics_screen_says_what_it_understood(project):
    dialog = WizardDialog(project=project)
    dialog.home.statistics_button.click()
    assert dialog.screens.currentIndex() == STATISTICS
    assert not dialog.statistics.propose_button.isEnabled()
    assert "Aucune couche" in dialog.statistics.summary.text()



def test_work_screen_thumbnails_confirmation_palette_and_tile_click(project):
    dialog = WizardDialog(project=project)
    dialog.home.layer_button.click()
    read(dialog)                                         # la proposition s'affiche aussitôt
    assert dialog.pages.currentIndex() == 2 and not dialog.layout_canvas.isHidden()
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    assert not dialog.confirm_variable_button.isHidden()
    dialog.confirm_variable_button.click()
    assert "TAUX" in dialog.confirmed and not dialog.map_problem()
    assert dialog.template_grid.count() == dialog.template_box.count() > 2
    dialog.template_grid.setCurrentRow(1)
    assert dialog.template_box.currentIndex() == 1
    dialog.refresh_if_changed()                          # l'aperçu suit le choix
    assert dialog.rendered == dialog.current_state()
    before = len(dialog.charts)
    dialog.structure.add_actions["chart"].trigger()
    assert len(dialog.charts) == before + 1 and dialog.pages.currentIndex() == 4
    dialog.structure.add_actions["text"].trigger()
    assert any(d["type"] == "text" for d in dialog.decor)
    dialog.go(2)
    canvas = dialog.layout_canvas
    canvas.scene.clearSelection()                        # un clic remplace la sélection
    canvas.tiles["indicator-2"].setSelected(True)
    assert dialog.pages.currentIndex() == 3 and dialog.card_list.currentRow() == 1


def test_reading_rules_are_created_from_a_layer(tmp_path):
    layer = QgsVectorLayer("None?field=AREA_NAME:string&field=ITEM_LBL:string&field=ITEM_COUNT:integer"
                           "&field=ITEM_2_LBL:string&field=ITEM_2_COUNT:integer", "series", "memory")
    wide = QgsVectorLayer("None?field=nom:string&field=hommes:integer&field=femmes:integer"
                          "&field=part_pct:double",
                          "colonnes", "memory")
    mine = QgsProject()
    mine.addMapLayers([layer, wide])
    actions = ProfileActions()
    for chosen, shape, expected in ((layer, "slots", 2), (wide, "columns", 3)):
        dialog = ReadingDialog(mine, actions.store())
        dialog.layer_box.setCurrentIndex(dialog.layer_box.findData(chosen.id()))
        assert dialog.shape_box.currentData() == shape and dialog.recognised() == expected
        assert not dialog.save_button.isEnabled()                # il manque le nom
        dialog.name_edit.setText(f"Règles {shape}")
        dialog.save_button.click()
        assert dialog.saved.parts == ["lecture des données"]
        assert actions.recognised_layers(project=mine), dialog.rules()
    found = {layer.name(): rule.id for layer, rule in actions.recognised_layers(project=mine)}
    assert found == {"series": "Regles-slots", "colonnes": "Regles-columns"}
