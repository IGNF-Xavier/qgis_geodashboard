"""Structure de l'éditeur : un seul endroit pour ajouter, dupliquer, déplacer, supprimer et régler."""

import pytest
from test_wizard_ui import layout_dialog, project, run_export  # noqa: F401 - fixture partagée

from qgis_geodashboard_builder.ui.editor_actions import ELEMENT_PANEL, sex_pair


def kinds(dialog):
    return [c.type for c in dialog.build().components]


def test_adding_needs_no_dialog_and_shows_the_settings_of_the_new_element(project, monkeypatch):  # noqa: F811
    from qgis.PyQt.QtWidgets import QInputDialog
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: pytest.fail("boîte de dialogue"))
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: pytest.fail("boîte de dialogue"))
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    panels = {"card": 3, "chart": 4, "filter": ELEMENT_PANEL, "table": ELEMENT_PANEL, "title": ELEMENT_PANEL,
              "text": ELEMENT_PANEL, "group": ELEMENT_PANEL, "map": ELEMENT_PANEL}
    for kind, panel in panels.items():
        cid = dialog.add_element(kind)
        assert cid, kind
        assert dialog.selected_cids() == [cid] and dialog.pages.currentIndex() == panel, kind
        assert ("tile", canvas.page_id, cid) in dialog.structure.keys(), kind
    for component in canvas.content.dashboard.components:           # jamais d'identifiant technique
        assert "fid" not in str(component.options.get("fields", "")) + str(component.options.get("field", ""))
    dialog.go(5)
    assert dialog.pages.currentIndex() == 5 and not dialog.selected_cids()


def test_new_elements_go_to_the_chosen_tab(project):  # noqa: F811
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    tab = dialog.add_element("tab")
    assert dialog.pages.currentIndex() == ELEMENT_PANEL and dialog.tab_name.text() == "Nouvel onglet"
    dialog.tab_name.setText("Analyse")
    dialog.tab_name.textEdited.emit("Analyse")
    card, chart = dialog.add_element("card"), dialog.add_element("chart")
    title = dialog.add_element("title")
    page = next(p for p in dialog.build().pages if p.id == tab)
    assert page.title == "Analyse" and set(page.components) == {card, chart, title}
    assert canvas.page_id == tab


def test_duplicate_and_delete_work_the_same_for_every_kind(project):  # noqa: F811
    dialog = layout_dialog(project)
    before = sorted(kinds(dialog))
    for kind in ("card", "chart", "title", "filter", "map"):
        cid = dialog.add_element(kind)
        dialog.structure_action("duplicate")
        copy = dialog.selected_cids()
        assert copy and copy != [cid], kind
        dialog.structure_action("delete")
        last = [c.id for c in dialog.layout_canvas.content.dashboard.components
                if c.id.split("-")[0] == cid.split("-")[0]][-1]
        dialog.delete_elements([last])
        assert sorted(kinds(dialog)) == before, kind


def test_deleting_a_card_keeps_the_others_in_their_tab(project):  # noqa: F811
    dialog = layout_dialog(project)
    first = [c.id for c in dialog.build().components if c.type == "indicator"]
    tab = dialog.add_element("tab")
    moved = dialog.add_element("card")
    label = dialog.current_cards()[-1].label
    dialog.show_tab(dialog.build().pages[0].id)
    dialog.delete_elements([first[0]])
    built = dialog.build()
    page = next(p for p in built.pages if p.id == tab)
    assert len(page.components) == 1 and page.components[0] != moved      # renuméroté, resté là
    component = next(c for c in built.components if c.id == page.components[0])
    assert next(i for i in built.indicators if i.id == component.options["indicator"]).label == label


def test_tabs_are_renamed_moved_duplicated_and_removed_from_the_structure(project):  # noqa: F811
    dialog = layout_dialog(project)
    canvas = dialog.layout_canvas
    tab = dialog.add_element("tab")
    dialog.add_element("title")
    assert dialog.structure.select(("tab", tab))
    dialog.structure_action("duplicate")
    pages = dialog.build().pages
    copy = next(p for p in pages if p.title == "Nouvel onglet (copie)")
    assert len(copy.components) == 1
    dialog.structure.select(("tab", tab))
    dialog.structure_action("up")
    assert [p.id for p in dialog.build().pages].index(tab) == 0
    dialog.structure_action("delete")
    assert tab not in [p.id for p in dialog.build().pages]
    assert canvas.unplaced()                          # rien n'est perdu : « Hors des onglets »


def test_an_unplaced_element_comes_back_from_the_structure(project):  # noqa: F811
    dialog = layout_dialog(project)
    chart = "chart"
    dialog.select_tiles([chart])
    dialog.move_selection("")
    assert [c.id for c in dialog.layout_canvas.unplaced()] == [chart]
    assert dialog.structure.select(("loose", chart))
    dialog.move_selection("main")
    assert chart in next(p for p in dialog.build().pages if p.id == "main").components


def test_the_header_filters_and_dashboard_settings_show_without_selection(project):  # noqa: F811
    dialog = layout_dialog(project)
    assert dialog.filter_list.isVisibleTo(dialog) and dialog.title_edit.isVisibleTo(dialog)
    dialog.add_element("title")
    assert not dialog.title_edit.isVisibleTo(dialog)
    dialog.structure.select(("root",))
    assert dialog.title_edit.isVisibleTo(dialog)


@pytest.mark.parametrize(("names", "pair"), [
    (["AGRI", "H", "F"], ("H", "F")), (["POP_H", "POP_F"], ("POP_H", "POP_F")),
    (["Male", "Female"], ("Male", "Female")), (["AGRI", "INDUS"], None)])
def test_a_pyramid_is_only_proposed_for_two_sides(names, pair):
    assert sex_pair(names) == pair




def test_the_logo_and_brand_reach_the_preview_the_export_and_a_resume(project, tmp_path):  # noqa: F811
    from qgis.PyQt.QtCore import QCoreApplication
    from qgis.PyQt.QtGui import QColor, QImage

    logo = tmp_path / "logo.png"
    image = QImage(80, 30, QImage.Format.Format_ARGB32)
    image.fill(QColor("#cc0000"))
    assert image.save(str(logo))
    big = tmp_path / "big.png"
    big.write_bytes(b"x" * 600_000)
    dialog = layout_dialog(project)
    dialog.choose_logo(str(big))
    assert "trop lourd" in dialog.logo_label.text() and not dialog.header_settings()
    dialog.choose_logo(str(logo))
    dialog.brand_edit.setText("Ville d'essai")
    dialog.logo_alt.setText("Armoiries")
    dialog.refresh_if_changed()
    canvas = dialog.layout_canvas
    assert not canvas.header.isHidden() and canvas.header_brand.text() == "Ville d'essai"
    assert not canvas.header_logo.isHidden()
    dialog.go(6)
    dialog.save_project()
    again = type(dialog)(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QCoreApplication.processEvents()
    assert again.header_settings() == {"logo": str(logo), "brand": "Ville d'essai", "alt": "Armoiries"}
    again.folder_edit.setText(str(tmp_path / "out"))
    again.go(6)
    run_export(again)
    assert (tmp_path / "out" / "assets" / "img" / "1.png").is_file(), again.result_label.text()


def test_units_are_typed_with_the_fields_and_totals_are_flagged(make_layer, tmp_path):
    from qgis.core import QgsProject
    from qgis.PyQt.QtCore import Qt
    from test_wizard_ui import read, set_role

    from qgis_geodashboard_builder.core.model import Role
    from qgis_geodashboard_builder.ui.wizard_dialog import WizardDialog

    rows = [[f"z{k}", k + 1, 2 * k + 3, 3 * k + 4] for k in range(8)]
    layer = make_layer("Polygon", "field=NOM:string&field=HOMMES:integer&field=FEMMES:integer"
                                  "&field=ENS:integer", rows, name="zones")
    other = QgsProject()
    other.addMapLayer(layer)
    dialog = WizardDialog(project=other)
    read(dialog)
    for name in ("HOMMES", "FEMMES", "ENS"):
        set_role(dialog, name, Role.COUNT)
    dialog.go(1)
    dialog.fill_fields_page()
    row = next(r for r in range(dialog.fields_table.rowCount())
               if dialog.fields_table.item(r, 0).text() == "ENS")
    assert "Total de" in dialog.fields_table.item(row, 6).text()
    dialog.fields_table.item(row, 7).setText("hab.")
    dialog.fields_table.item(row, 8).setText("2024")
    assert dialog.user_units == {"ENS": "hab."} and dialog.user_years == {"ENS": "2024"}
    dialog.go(5)
    assert "ENS" not in str(dialog.default_chart())
    dialog.charts = [{"kind": "fields", "series": [{"label": n, "field": n}
                                                  for n in ("HOMMES", "FEMMES", "ENS")]}]
    dialog.fill_charts(0)
    assert "Total mélangé" in dialog.chart_total_note.text()
    assert len(dialog.charts[0]["series"]) == 3                     # rien n'est retiré d'office
    dialog.drop_chart_totals()
    assert [s["field"] for s in dialog.charts[0]["series"]] == ["HOMMES", "FEMMES"]
    assert dialog.build().fields and Qt


def test_the_quality_report_opens_in_one_click_and_is_exported(project, tmp_path):  # noqa: F811
    dialog = layout_dialog(project)
    report = dialog.show_quality_report(show=False)
    assert report.table.rowCount() == len(report.findings) > 0
    report.save("csv", str(tmp_path / "q.csv"))
    report.save("html", str(tmp_path / "q.html"))
    assert (tmp_path / "q.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    assert "Qualité des données" in (tmp_path / "q.html").read_text(encoding="utf-8")


def test_a_layer_drawn_over_the_map_is_saved_exported_and_resumed(project, make_layer, tmp_path):  # noqa: F811
    from qgis.PyQt.QtCore import QCoreApplication

    from qgis_geodashboard_builder.exporters.verify import read_data_file

    camps = make_layer("Point", "field=nom:string&field=places:integer&field=SECRET:string",
                       [["Camp A", 120, "x"], ["Camp B", 45, "y"]], name="camps")
    dialog = layout_dialog(project)
    project.addMapLayer(camps)
    dialog.add_overlay(camps)
    dialog.overlays[0]["fields"] = ["places"]
    assert dialog.overlays[0]["name_field"] == "nom"
    dialog.refresh_layout()
    assert dialog.layout_canvas.content.overlays[0][2]
    dialog.layout_canvas.grab()
    dialog.go(6)
    dialog.save_project()
    again = type(dialog)(project=project)
    again.resume()
    assert again.task.waitForFinished(20000)
    QCoreApplication.processEvents()
    assert [e["fields"] for e in again.overlays] == [["places"]]
    again.folder_edit.setText(str(tmp_path / "out"))
    again.go(6)
    run_export(again)
    data = read_data_file(tmp_path / "out" / "data" / "dashboard.js")
    assert data["overlays"][0]["names"] == ["Camp A", "Camp B"], again.result_label.text()
    assert data["overlays"][0]["values"] == [[120], [45]]
    assert "SECRET" not in (tmp_path / "out" / "data" / "dashboard.js").read_text(encoding="utf-8")
    work = tmp_path / "work"
    again.save_workspace(str(work))
    assert (work / "styles" / "o1.qml").is_file(), again.result_label.text()
