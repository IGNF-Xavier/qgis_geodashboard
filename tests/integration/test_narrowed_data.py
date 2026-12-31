"""Un filtre de couche ne laisse qu'une zone : le dashboard déjà composé se dessine et s'exporte toujours."""

from qgis.core import QgsApplication
from test_project_watch import done, opened, wait
from test_wizard_ui import check_filter, project, run_export  # noqa: F401 - jeu d'essai commun

from qgis_geodashboard_builder.core.model import Computed, Role
from qgis_geodashboard_builder.qgis_io import project_store
from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

ONE_ZONE = "\"ZONE\" = 'A'"                     # 10 communes sur 40
# répété quatre fois sur la couche entière, toutes les valeurs différentes dans une seule zone
LEVEL = Computed("NIVEAU", 'floor(("ID" - 1) / 4)')
CHART = {"kind": "grouped", "category": "ZONE", "series": [{"label": "NIVEAU", "field": "NIVEAU"}]}


def composed(project):  # noqa: F811
    dialog = opened(project)
    dialog.set_computed([LEVEL])
    dialog.charts = [dict(CHART)]
    dialog.fill_charts()
    check_filter(dialog, "ZONE")
    assert dialog.roles["NIVEAU"] is Role.MEASURE and not dialog.map_problem(), dialog.map_problem()
    return dialog


def check(dialog, folder):
    assert dialog.roles["NIVEAU"] is Role.MEASURE                  # le rôle ne change pas en route
    assert not dialog.chart_problem(dialog.charts[0]) and not dialog.map_problem(), dialog.map_problem()
    assert "ZONE" in dialog.checked_filters()
    dialog.fill_charts()
    assert dialog.chart_category.currentData() == "ZONE"          # les réglages montrent le champ choisi
    assert dialog.charts[0]["category"] == "ZONE"
    dialog.folder_edit.setText(str(folder))
    run_export(dialog)
    assert (folder / "index.html").is_file(), dialog.result_label.text()


def reread(dialog, subset):
    dialog.layer.setSubsetString(subset)
    dialog.reread_button.click()
    wait(dialog)


def test_reading_again_one_zone_keeps_the_dashboard(project, tmp_path):  # noqa: F811
    dialog = composed(project)
    reread(dialog, ONE_ZONE)
    assert len(dialog.columns["ID"]) == 10
    check(dialog, tmp_path / "zone")
    reread(dialog, "")                                            # le filtre levé, rien n'a été perdu
    assert len(dialog.columns["ID"]) == 40
    check(dialog, tmp_path / "tout")
    done(dialog)


def test_resuming_on_one_zone_keeps_the_dashboard(project, tmp_path):  # noqa: F811
    dialog = composed(project)
    project_store.save_to_project(dialog.build(), project)
    done(dialog)
    project.mapLayersByName("communes")[0].setSubsetString(ONE_ZONE)
    again = WizardDialog(project=project)
    again.saved_dashboard = project_store.load_from_project(project)
    again.resume()
    wait(again)
    QgsApplication.processEvents()
    check(again, tmp_path / "reprise")
    done(again)


def test_a_constant_field_is_still_not_proposed(project):  # noqa: F811
    project.mapLayersByName("communes")[0].setSubsetString(ONE_ZONE)
    dialog = opened(project)
    assert "ZONE" not in [dialog.filter_list.item(i).text() for i in range(dialog.filter_list.count())]
    assert not [c for c in dialog.charts if c.get("category") == "ZONE"]
    done(dialog)
