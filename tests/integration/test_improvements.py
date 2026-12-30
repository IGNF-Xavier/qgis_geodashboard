"""Évolution d'un chiffre, champ posé sur l'aperçu et génération en série, dans QGIS."""

# ruff: noqa: F811 - la fixture `project` est reprise de test_wizard_ui
import json

from qgis.core import QgsApplication, QgsProject

from qgis_geodashboard_builder.core import config
from qgis_geodashboard_builder.core.model import Role
from qgis_geodashboard_builder.profiles.actions import ProfileActions
from qgis_geodashboard_builder.ui.wizard_dialog import EXPORT, LAYOUT, WizardDialog
from tests.integration.test_wizard_ui import project, read, run_export, set_role  # noqa: F401


def ready(project):
    dialog = WizardDialog(project=project)
    read(dialog)
    dialog.go(2)
    dialog.variable_box.setCurrentIndex(dialog.variable_box.findData("TAUX"))
    dialog.confirm_boxes["TAUX"].setChecked(True)
    set_role(dialog, "POP", Role.COUNT)
    dialog.go(LAYOUT)
    dialog.shapes_task and dialog.shapes_task.waitForFinished(20000)
    QgsApplication.processEvents()
    return dialog


def payload(folder):
    text = (folder / "data" / "dashboard.js").read_text(encoding="utf-8")
    return json.loads(json.loads(text[text.index("JSON.parse(") + 11:text.rindex(");")]))


def test_a_dropped_field_makes_an_element_at_the_drop_cell(project):
    dialog = ready(project)
    kinds = [kind for _title, kind, _content in dialog.field_choices("POP")]
    assert kinds[0] == "card" and "chart" in kinds
    assert "POP" in [name for name, _label in dialog.field_list.shown]
    charts = len(dialog.charts)
    histogram = {"kind": "histogram", "x": "POP"}
    cid = dialog.add_from_field("POP", "chart", histogram, (5, 40))
    assert len(dialog.charts) == charts + 1 and not dialog.charts_problem()
    canvas = dialog.layout_canvas
    frame = canvas.frames[canvas.page_id][cid]
    assert frame.y == 40 and frame.x + frame.w <= 12
    assert not canvas.undo_stack.canUndo()      # « Annuler » ne doit pas seulement déplacer l'ajout

    filtered = dialog.add_from_field("ZONE", "filter", None, (2, 50))
    assert canvas.frames[canvas.page_id][filtered].y == 50 and canvas.undo_stack.count() == 1
    canvas.undo_stack.undo()
    assert filtered not in canvas.frames[canvas.page_id]
    canvas.undo_stack.redo()
    assert canvas.frames[canvas.page_id][filtered].y == 50


def test_an_added_filter_goes_to_the_top_and_one_undo_puts_everything_back(project):
    dialog = ready(project)
    canvas = dialog.layout_canvas
    before = dict(canvas.frames[canvas.page_id])
    added = canvas.add_decor("filter", {"fields": ["ZONE"]})
    frames = canvas.frames[canvas.page_id]
    assert frames[added].y == 0
    assert not any(c != added and f.y < frames[added].h and f.x < frames[added].w for c, f in frames.items())
    canvas.undo_stack.undo()
    assert canvas.frames[canvas.page_id] == before


def test_series_writes_one_folder_per_value_and_only_its_rows(project, tmp_path):
    dialog = ready(project)
    dialog.go(EXPORT)
    assert dialog.series_box.findData("ZONE") > 0
    assert dialog.series_box.findData("NOM") < 0 and dialog.series_box.findData("POP") < 0
    dialog.series_box.setCurrentIndex(dialog.series_box.findData("ZONE"))
    dialog.series_chosen()
    target = tmp_path / "serie"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    folders = sorted(p.name for p in target.iterdir() if p.is_dir())
    assert folders == ["A", "B", "C", "D"], dialog.result_label.text()
    assert all(payload(target / name)["count"] == 10 for name in folders)
    assert 'href="A/index.html"' in (target / "index.html").read_text(encoding="utf-8")
    assert not dialog.replace_box.isHidden()             # la série peut être régénérée au même endroit
    dialog.replace_box.setChecked(True)
    run_export(dialog)
    assert sorted(p.name for p in target.iterdir() if p.is_dir()) == folders


def test_the_evolution_reaches_the_exported_page(project, tmp_path):
    dialog = ready(project)
    cards = list(dialog.current_cards())
    cards[1].previous = "SUPERFICIE"                     # n'importe quel champ numérique fait l'affaire ici
    dialog.cards = cards
    set_role(dialog, "SUPERFICIE", Role.MEASURE)
    dialog.go(EXPORT)
    target = tmp_path / "export"
    dialog.folder_edit.setText(str(target))
    run_export(dialog)
    data = payload(target)
    card = next(i for i in data["indicators"] if i["id"] == cards[1].id)
    assert card["previous"] == "SUPERFICIE" and card["points"] is False
    attributes = (target / "data" / "attributes.js").read_text(encoding="utf-8")
    assert "SUPERFICIE" in attributes                    # la page a de quoi refaire le calcul


def example(dialog, button):
    """Clique sur un des exemples de l'accueil et attend les lectures."""
    dialog.home_button.click()
    getattr(dialog.home, button).click()
    assert dialog.task.waitForFinished(30000)
    QgsApplication.processEvents()
    for task in dialog.extra_tasks[-1:]:
        try:
            task.waitForFinished(30000)
        except RuntimeError:                     # tâche terminée, déjà détruite par QGIS
            pass
    QgsApplication.processEvents()
    dialog.go(LAYOUT)
    if dialog.shapes_task is not None:
        dialog.shapes_task.waitForFinished(30000)
    QgsApplication.processEvents()


def content(dialog):
    """Le dashboard à l'écran, sans les identifiants de couche qui changent d'une ouverture à l'autre."""
    data = config.to_dict(dialog.build())
    return {key: data.get(key) for key in ("title", "indicators", "components", "interactions", "pages")}


def test_an_example_opened_after_another_keeps_nothing_of_it(tmp_path, monkeypatch):
    monkeypatch.setattr(ProfileActions, "user_dir", staticmethod(lambda: tmp_path / "user"))
    fresh = WizardDialog(project=QgsProject())
    example(fresh, "simple_button")
    used = WizardDialog(project=QgsProject())
    example(used, "statistical_button")
    example(used, "simple_button")
    assert not used.cards_problem() and not used.charts_problem()
    assert used.layout_canvas.content is not None
    assert content(used) == content(fresh)


def test_a_field_is_never_compared_with_itself(project):
    dialog = ready(project)
    set_role(dialog, "SUPERFICIE", Role.MEASURE)
    dialog.go(LAYOUT)
    row = next(k for k, c in enumerate(dialog.current_cards()) if c.field == "POP")
    dialog.fill_cards(row)
    offered = [dialog.card_previous.itemData(k) for k in range(dialog.card_previous.count())]
    assert "POP" not in offered and "SUPERFICIE" in offered
    dialog.card_field.setCurrentIndex(dialog.card_field.findData("SUPERFICIE"))
    dialog.card_field.activated.emit(dialog.card_field.currentIndex())
    offered = [dialog.card_previous.itemData(k) for k in range(dialog.card_previous.count())]
    assert "SUPERFICIE" not in offered and "POP" in offered
