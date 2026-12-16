import pytest

from qgis_geodashboard_builder.core import config, palettes
from qgis_geodashboard_builder.core.indicators import row_values
from qgis_geodashboard_builder.core.model import Indicator, MapSpec, Source
from qgis_geodashboard_builder.core.templates import required_fields, territorial_dashboard

POP = Indicator("pop", "Population", "sum", field="POP", unit="hab.")
RATE = Indicator("rate", "Taux", "ratio", numerator="CH", denominator="ACT")


def build(**extra):
    options = dict(filter_field="ZONE", chart_category="ZONE", chart_indicator="pop",
                   table_fields=["NOM", "POP"])
    options.update(extra)
    return territorial_dashboard(
        "Essai", Source("s1", "communes"), MapSpec("choropleth", indicator="pop",
                                                  classification="quantile", classes=4,
                                                  palette="sequential"),
        [POP, RATE], **options)


def test_palettes_have_the_requested_size_and_valid_colors():
    for kind in ("sequential", "diverging"):
        for count in (1, 2, 5, 9):
            result = palettes.colors(kind, count)
            assert len(result) == count and all(c.startswith("#") and len(c) == 7 for c in result)
    nine = palettes.colors("sequential", 9)
    assert nine[0] == "#440154" and nine[-1] == "#FDE725"
    assert len(set(palettes.colors("qualitative", 12))) == 12


@pytest.mark.parametrize("kind, count", [("sequential", 0), ("magique", 3), ("qualitative", 13)])
def test_palette_errors(kind, count):
    with pytest.raises(ValueError):
        palettes.colors(kind, count)


def test_template_is_a_valid_configuration():
    dashboard = build()
    assert config.validate(config.to_dict(dashboard)) == []
    assert config.loads(config.dumps(dashboard)) == dashboard


def test_template_wires_map_selection_and_filter():
    dashboard = build()
    pairs = {(i.source, i.event): i.targets for i in dashboard.interactions}
    assert set(pairs) == {("map", "select"), ("filter", "filter")}
    assert "indicator-1" in pairs[("map", "select")] and "table" in pairs[("map", "select")]
    assert "chart" in pairs[("filter", "filter")]


def test_optional_components_are_left_out():
    dashboard = build(filter_field=None, chart_category=None, table_fields=[])
    assert {c.type for c in dashboard.components} == {"map", "indicator", "legend", "sources"}
    assert [(i.source, i.event) for i in dashboard.interactions] == [("map", "select")]


def test_template_refuses_too_many_indicators_and_orphan_chart():
    with pytest.raises(ValueError):
        territorial_dashboard("x", Source("s1", "c"), MapSpec("choropleth"), [POP] * 201)
    with pytest.raises(ValueError):
        territorial_dashboard("x", Source("s1", "c"), MapSpec("choropleth"), [POP], cards=["POP"] * 121)
    with pytest.raises(ValueError):
        territorial_dashboard("x", Source("s1", "c"), MapSpec("choropleth"), [POP], cards=["inconnu"])
    with pytest.raises(ValueError):
        build(chart_indicator="inconnu")


def test_required_fields_lists_only_what_components_use():
    assert required_fields(build()) == ["POP", "CH", "ACT", "ZONE", "NOM"]


def test_row_values():
    columns = {"POP": [1, None, 3.5, "x", True], "CH": [1, 2, 3, 4, 5], "ACT": [2, 0, None, 4, 5]}
    assert row_values(POP, columns) == [1.0, None, 3.5, None, None]
    assert row_values(RATE, columns) == [0.5, None, None, 1.0, 1.0]
    with pytest.raises(ValueError):
        row_values(Indicator("n", "Nombre", "count"), columns)


def test_thresholds_validation():
    raw = config.to_dict(build())
    raw["map"].update(classification="manual", thresholds=None)
    assert any(i.code == "missing" for i in config.validate(raw))
    raw["map"]["thresholds"] = [1, "a"]
    assert any(i.code == "bad_value" for i in config.validate(raw))
    raw["map"]["thresholds"] = [10, 20]
    assert config.validate(raw) == []
    raw["map"]["palette"] = "arc-en-ciel"
    assert config.validate(raw)


def test_single_layout_puts_everything_on_one_page_plus_sources():
    dashboard = build()
    assert [p.id for p in dashboard.pages] == ["main", "sources"]
    main = dashboard.pages[0].components
    assert "map" in main and "chart" in main and "table" in main and "legend" in main
    assert "filter" not in main and "sources" not in main          # le filtre est global
    assert dashboard.pages[1].components == ["sources"]
    assert config.validate(config.to_dict(dashboard)) == []


def test_tabs_layout_splits_map_analysis_and_sources_with_custom_titles():
    dashboard = build(layout="tabs", page_titles={"map": " Géographie ", "analysis": ""})
    assert [(p.id, p.title) for p in dashboard.pages] == [
        ("map", "Géographie"), ("analysis", "Analyse"), ("sources", "Sources")]
    assert dashboard.pages[1].components == ["chart", "table"]
    assert "map" in dashboard.pages[0].components and "indicator-1" in dashboard.pages[0].components
    placed = [c for p in dashboard.pages for c in p.components]
    assert len(placed) == len(set(placed))
    assert config.validate(config.to_dict(dashboard)) == []


def test_tabs_layout_without_chart_or_table_has_no_analysis_page():
    dashboard = build(layout="tabs", chart_category=None, chart_indicator=None, table_fields=[])
    assert [p.id for p in dashboard.pages] == ["map", "sources"]


def test_unknown_layout_is_refused():
    with pytest.raises(ValueError, match="disposition"):
        build(layout="grille")
