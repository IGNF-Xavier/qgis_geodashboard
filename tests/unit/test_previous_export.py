import json

from qgis_geodashboard_builder.exporters.html_folder import MANIFEST_NAME, is_previous_export


def test_only_an_untouched_export_folder_can_be_replaced(tmp_path):
    folder = tmp_path / "export"
    (folder / "data").mkdir(parents=True)
    assert not is_previous_export(folder)
    (folder / "data" / "a.js").write_text("x", encoding="utf-8")
    (folder / MANIFEST_NAME).write_text(json.dumps({"format": "geodashboard-export", "files": ["data/a.js"]}),
                                        encoding="utf-8")
    assert is_previous_export(folder)
    (folder / "mes-notes.txt").write_text("à garder", encoding="utf-8")
    assert not is_previous_export(folder)


def test_tabs_keep_their_elements_when_a_proposed_dashboard_is_resumed():
    from qgis_geodashboard_builder.core import wizard
    from qgis_geodashboard_builder.core.model import Component, Dashboard, Indicator, Page

    dashboard = Dashboard(title="t")
    dashboard.indicators = [Indicator("a", "A", "count"), Indicator("b", "B", "count")]
    dashboard.components = [Component("card-2-1", "indicator", {"indicator": "a"}),
                            Component("card-1-1", "indicator", {"indicator": "b"}),
                            Component("g-7", "chart", {"category": "x"})]
    dashboard.pages = [Page("one", "Un", ["card-1-1", "g-7"]), Page("two", "Deux", ["card-2-1"])]
    saved = wizard.restore(dashboard)
    assert [t["components"] for t in saved.tabs] == [["indicator-2", "chart"], ["indicator-1"]]
