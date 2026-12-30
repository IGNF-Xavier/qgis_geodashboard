"""L'éditeur ouvert pendant qu'on travaille dans QGIS : couches ajoutées, modifiées, retirées, projet
fermé. Rien n'est abandonné sans question, aucune erreur sur une couche disparue."""

from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer
from qgis.PyQt.QtWidgets import QMessageBox
from test_computed_editor import schools
from test_wizard_ui import project, read, run_export, set_role  # noqa: F401 - jeu d'essai commun

from qgis_geodashboard_builder.core.model import Computed, Role
from qgis_geodashboard_builder.ui import project_watch
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

BUTTONS = QMessageBox.StandardButton


def opened(project):  # noqa: F811
    dialog = WizardDialog(project=project)
    dialog.show()
    dialog.layer_combo.setCurrentIndex(dialog.layer_combo.findText("communes"))
    read(dialog)
    return dialog


def wait(dialog):
    for task in [dialog.task, *dialog.extra_tasks]:
        try:
            task.waitForFinished(20000)
        except RuntimeError:                              # déjà terminée et détruite
            pass
    QgsApplication.processEvents()


def done(dialog):
    dialog.saved_state = dialog.current_state()
    dialog.close()


def test_a_layer_added_meanwhile_is_offered_without_losing_choices(project):  # noqa: F811
    dialog = opened(project)
    dialog.title_edit.setText("Mon titre")
    read_layer = dialog.layer
    schools(project)
    assert dialog.layer_combo.findText("ecoles") >= 0 and dialog.extra_layer.findText("ecoles") >= 0
    assert dialog.layer is read_layer and dialog.table is not None and dialog.title_edit.text() == "Mon titre"
    done(dialog)


def test_modified_data_is_reported_and_read_again(project):  # noqa: F811
    dialog = opened(project)
    set_role(dialog, "ZONE", Role.NOMINAL)
    dialog.saved_state = dialog.current_state()
    dialog.title_edit.setText("Pas encore enregistré")
    assert dialog.stale_bar.isHidden()
    layer = dialog.layer
    layer.startEditing()
    layer.changeAttributeValue(1, layer.fields().indexOf("POP"), 9999)
    assert not dialog.stale_bar.isHidden()
    layer.commitChanges()
    dialog.reread_button.click()
    wait(dialog)
    assert dialog.stale_bar.isHidden() and 9999 in dialog.columns["POP"]
    assert dialog.roles["ZONE"] is Role.NOMINAL and dialog.title_edit.text() == "Pas encore enregistré"
    assert dialog.current_state() != dialog.saved_state          # relire n'enregistre rien
    done(dialog)


def test_a_removed_related_table_is_dropped_without_error(project, tmp_path):  # noqa: F811
    child = schools(project)
    dialog = opened(project)
    dialog.add_extra(layer=child, join_field="commune", join_to="ID")
    wait(dialog)
    assert dialog.extra[0]["table"] is not None
    project.removeMapLayer(child.id())
    QgsApplication.processEvents()
    assert not dialog.extra and "ecoles" in dialog.extra_note.text()
    assert dialog.extra_layer.findText("ecoles") < 0 and dialog.layer_combo.findText("ecoles") < 0
    dialog.folder_edit.setText(str(tmp_path / "out"))
    run_export(dialog)
    assert (tmp_path / "out" / "index.html").is_file(), dialog.result_label.text()
    done(dialog)


def test_a_removed_table_of_a_total_is_explained(project, tmp_path):  # noqa: F811
    child = schools(project)
    dialog = opened(project)
    dialog.set_computed([Computed("NB", layer="ecoles", key="commune", match="ID", operation="count")])
    set_role(dialog, "NB", Role.COUNT)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("NB"))
    project.removeMapLayer(child.id())
    QgsApplication.processEvents()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.export_button.click()
    assert dialog.export_task is None and "ecoles" in dialog.result_label.text()
    done(dialog)


def test_closing_the_project_offers_to_save_then_closes(project, monkeypatch):  # noqa: F811
    asked, saved = [], []
    dialog = opened(project)
    dialog.title_edit.setText("Non enregistré")
    monkeypatch.setattr(project_watch.QMessageBox, "question",
                        lambda *a: asked.append(a[1]) or BUTTONS.Save)
    monkeypatch.setattr(WizardDialog, "save_workspace",
                        lambda self, path=None: saved.append(len(self.project.mapLayers())))
    project.clear()
    assert asked and saved == [1]                     # les couches étaient encore là
    assert not dialog.isVisible() and dialog.table is None


def test_closing_the_project_with_nothing_to_lose_asks_nothing(project, monkeypatch):  # noqa: F811
    monkeypatch.setattr(project_watch.QMessageBox, "question", lambda *a: 1 / 0)
    dialog = opened(project)
    project.clear()
    assert not dialog.isVisible()
    empty = WizardDialog(project=project)
    empty.show()
    project.clear()
    assert empty.isVisible()                          # rien de lu : l'éditeur reste, ses listes suivent
    layer = QgsVectorLayer("Point?field=a:integer", "nouvelle", "memory")
    layer.dataProvider().addFeatures([QgsFeature(layer.fields())])
    project.addMapLayer(layer)
    assert empty.layer_combo.findText("nouvelle") >= 0 and empty.read_button.isEnabled()
    empty.close()


def test_a_closed_editor_no_longer_listens(project):  # noqa: F811
    dialog = opened(project)
    done(dialog)
    schools(project)
    project.clear()                                   # aucun appel sur la fenêtre fermée
    assert dialog.layer_combo.findText("ecoles") < 0
