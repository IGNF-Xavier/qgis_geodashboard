"""L'éditeur ouvert pendant qu'on travaille dans QGIS : couches ajoutées, modifiées, retirées, projet
fermé. Rien n'est abandonné sans question, aucune erreur sur une couche disparue."""

from qgis.core import QgsApplication, QgsFeature, QgsVectorLayer
from qgis.PyQt.QtWidgets import QMessageBox
from test_computed_editor import schools
from test_wizard_ui import project, read, run_export, set_role  # noqa: F401 - jeu d'essai commun

from qgis_geodashboard_builder.core.model import Computed, Role
from qgis_geodashboard_builder.ui import project_watch, wizard_dialog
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
    assert not dialog.gone_bar.isHidden()                 # dit avant l'export, avec le champ touché
    assert "ecoles" in dialog.gone_label.text() and "NB" in dialog.gone_label.text()
    dialog.folder_edit.setText(str(tmp_path / "out"))
    dialog.export_button.click()
    assert dialog.export_task is None and "ecoles" in dialog.result_label.text()
    schools(project)                                      # la table revient : bandeau levé, à relire
    assert dialog.gone_bar.isHidden() and not dialog.stale_bar.isHidden()
    dialog.reread_button.click()
    wait(dialog)
    assert dialog.gone_bar.isHidden() and sum(dialog.columns["NB"]) == 90
    done(dialog)


def test_removing_another_layer_keeps_the_stale_data_notice(project):  # noqa: F811
    child = schools(project)
    dialog = opened(project)
    dialog.data_changed()
    project.removeMapLayer(child.id())
    QgsApplication.processEvents()
    assert not dialog.stale_bar.isHidden() and dialog.gone_bar.isHidden()
    done(dialog)


def closing(monkeypatch, answers, folders):
    """Réponses à la question de fermeture et au choix du dossier ; rend les messages affichés."""
    shown = []
    monkeypatch.setattr(project_watch.QMessageBox, "question",
                        lambda *a: shown.append(a[2]) or answers.pop(0))
    monkeypatch.setattr(project_watch.QMessageBox, "information", lambda *a: shown.append(a[2]))
    monkeypatch.setattr(wizard_dialog.QFileDialog, "getExistingDirectory", lambda *a: folders.pop(0))
    return shown


def test_a_cancelled_or_failed_save_at_closing_asks_again(project, monkeypatch, tmp_path):  # noqa: F811
    dialog = opened(project)
    dialog.title_edit.setText("Non enregistré")
    (tmp_path / "plein").mkdir()
    (tmp_path / "plein" / "autre.txt").write_text("x", encoding="utf-8")
    shown = closing(monkeypatch, [BUTTONS.Save] * 3,
                    ["", str(tmp_path / "plein"), str(tmp_path / "travail")])
    project.clear()
    assert len(shown) == 3 and "vide" in shown[2]          # la raison du refus est redite
    assert (tmp_path / "travail" / "travail.json").is_file() and not dialog.isVisible()


def test_work_is_dropped_at_closing_only_when_asked(project, monkeypatch):  # noqa: F811
    dialog = opened(project)
    dialog.title_edit.setText("Non enregistré")
    shown = closing(monkeypatch, [BUTTONS.Save, BUTTONS.Discard], [""])
    project.clear()
    assert len(shown) == 2 and not dialog.isVisible()


def test_work_is_saved_at_closing_without_a_removed_table(project, monkeypatch, tmp_path):  # noqa: F811
    child = schools(project)
    dialog = opened(project)
    dialog.set_computed([Computed("NB", layer="ecoles", key="commune", match="ID", operation="count")])
    project.removeMapLayer(child.id())
    QgsApplication.processEvents()
    shown = closing(monkeypatch, [BUTTONS.Save], [str(tmp_path / "travail")])
    project.clear()
    assert len(shown) == 2 and "ecoles" in shown[1]        # la question, puis ce qui manque
    assert (tmp_path / "travail" / "travail.json").is_file() and not dialog.isVisible()


def test_saving_again_keeps_the_table_the_folder_had(project, tmp_path):  # noqa: F811
    schools(project)
    dialog = opened(project)
    total = Computed("NB", layer="ecoles", key="commune", match="ID", operation="count")
    dialog.set_computed([total])
    assert dialog.save_workspace(str(tmp_path / "travail")) == []
    done(dialog)
    project.clear()
    again = WizardDialog(project=project)
    again.show()
    again.open_workspace(str(tmp_path / "travail" / "travail.json"))
    wait(again)
    project.removeMapLayer(project.mapLayersByName("ecoles")[0].id())
    QgsApplication.processEvents()
    assert again.save_workspace(str(tmp_path / "travail"), partial=True) == ["ecoles"]
    done(again)
    project.clear()
    third = WizardDialog(project=project)
    third.open_workspace(str(tmp_path / "travail" / "travail.json"))
    wait(third)
    assert sum(third.columns["NB"]) == 90, third.computed_problems


def test_closing_the_project_offers_to_save_then_closes(project, monkeypatch):  # noqa: F811
    asked, saved = [], []
    dialog = opened(project)
    dialog.title_edit.setText("Non enregistré")
    monkeypatch.setattr(project_watch.QMessageBox, "question",
                        lambda *a: asked.append(a[1]) or BUTTONS.Save)
    monkeypatch.setattr(WizardDialog, "save_workspace",       # [] : tout est écrit
                        lambda self, **_options: saved.append(len(self.project.mapLayers())) or [])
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
