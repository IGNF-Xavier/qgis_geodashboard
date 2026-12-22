"""Formes proposées, lignes écartées, cartes comparables et par niveau géographique."""

from test_hierarchy import SPEC

from qgis_geodashboard_builder.core.charts import check_options, compute_chart
from qgis_geodashboard_builder.core.classification import ClassificationResult
from qgis_geodashboard_builder.core.forms import (
    display_for,
    flow_fields,
    is_whole,
    is_year_column,
    is_years,
)
from qgis_geodashboard_builder.core.hierarchy import build_tree
from qgis_geodashboard_builder.core.maps import comparable, same_quantity
from qgis_geodashboard_builder.core.model import Component, Dashboard, Indicator, MapSpec, Source
from qgis_geodashboard_builder.exporters.hierarchy import hierarchy_block, shared_fields
from qgis_geodashboard_builder.exporters.manifest import SHARED_NOTE, build_payload


def test_a_pie_needs_a_visible_whole():
    assert is_whole([60.0, 39.8], percent=True)
    assert not is_whole([30.0, 20.0], percent=True)                  # les premiers d'une liste
    assert is_whole([30, 70], totals=[100]) and not is_whole([30, 70])
    assert not is_whole([10.0] * 10, percent=True)                   # trop de parts
    assert not is_whole([100.0, None], percent=True) and not is_whole([120.0, -20.0], percent=True)
    assert display_for(["a", "b"], [50.0, 50.0], percent=True) == "pie"
    assert display_for(["2019", "2015", "2017", "2021"], [1, 2, 3, 4]) == "line"
    assert display_for(["a", "b"], [1, 2]) == "bars"
    assert not is_years(["2019", "2020"]) and not is_years(["2019", "2019", "2020", "2021"])


def test_a_year_column_needs_both_the_name_and_the_values():
    years = [2015, 2016, 2017, 2018, 2015, None]
    assert is_year_column("Année", years) and is_year_column("year_ref", years)
    assert not is_year_column("POPULATION", years) and not is_year_column("annee", [12, 13, 14, 15])


def test_flows_are_recognised_by_the_column_names():
    found = flow_fields(["région_origine", "region_destination", "n"])
    assert found == ("région_origine", "region_destination")
    assert flow_fields(["From", "To"]) == ("From", "To")
    assert flow_fields(["total", "origine"]) is None


def test_excluded_rows_are_not_drawn():
    columns = {"C": ["a", "b", "c", None], "V": [1, 2, 3, 4], "D": ["x", "a", "y", "z"]}
    options = {"kind": "grouped", "category": "C", "series": [{"label": "V", "field": "V"}],
               "exclude": ["a", "(vide)"]}
    assert compute_chart(options, columns).categories == ["b", "c"]
    flows = {"kind": "sankey", "origin": "C", "destination": "D", "value": "V", "exclude": ["a"]}
    assert compute_chart(flows, columns).categories == ["c"]        # « a » écartée des deux côtés
    years = {"A": [2015.0, 2016.0], "V": [1, 2]}
    assert compute_chart({**options, "category": "A", "exclude": ["2015"]}, years).values == [[2]]
    assert not check_options(options, set())
    assert check_options({**options, "exclude": "a"}, set())[0][0] == "exclude"


def test_a_year_line_runs_in_year_order_and_a_pie_takes_one_series():
    columns = {"A": ["2018", "2015", "2017", "2016"], "V": [4, 1, 3, 2]}
    line = {"kind": "grouped", "category": "A", "series": [{"label": "V", "field": "V"}], "display": "line"}
    data = compute_chart(line, columns)
    assert data.categories == ["2015", "2016", "2017", "2018"] and data.values == [[1], [2], [3], [4]]
    pie = {**line, "display": "pie"}
    assert not check_options(pie, set())
    two = {**pie, "series": [*pie["series"], {"label": "W", "field": "V"}]}
    assert check_options(two, set())[0][0] == "display"


def test_only_comparable_variables_share_a_scale():
    assert same_quantity("POP_2009", "pop_2019") and same_quantity("Chômage (2015)", "chomage 2024")
    assert not same_quantity("taux_activite", "taux_chomage")
    d = Dashboard("t", sources=[Source("s1", "c")], map=MapSpec("choropleth", field="POP_2009"))
    assert comparable(d, {"field": "POP_2019"}, {})
    assert not comparable(d, {"field": "SURF"}, {})
    assert not comparable(d, {"field": "POP_2019", "denominator": "SURF"}, {})


def test_the_main_legend_says_when_its_scale_is_shared():
    columns = {"A": [1.0, 2.0], "B": [3.0, 4.0]}
    classes = ClassificationResult("quantile", 1, [(1.0, 4.0)], [2, 0], ())
    d = Dashboard("t", sources=[Source("s1", "c")], map=MapSpec("choropleth", field="A"),
                  components=[Component("map", "map", {}), Component("map-2", "map", {"field": "B"})])
    payload = build_payload(d, columns, 2, classes)["dashboard"]
    assert payload["map"]["note"] == payload["maps"]["map-2"]["note"] == SHARED_NOTE
    d.components[1].options["shared"] = False
    own = {"map-2": classes}
    assert "note" not in build_payload(d, columns, 2, classes, own=own)["dashboard"]["map"]


def test_compared_maps_get_their_values_at_each_level():
    spec = {**SPEC, "levels": SPEC["levels"][:2], "paths": SPEC["paths"][:1]}
    levels = {"reg": {"code": ["R1", "R2"], "nom": ["Nord", "Sud"]},
              "dep": {"code": ["1", "2"], "nom": ["A", "B"], "reg": ["R1", "R2"]}}
    main = {"nom": ["a", "b", "c"], "dep": ["1", "1", "2"], "pop": [10, 20, 30], "surf": [1, 1, 3]}
    d = Dashboard("t", sources=[Source("s1", "c")], map=MapSpec("choropleth", field="pop", classes=2),
                  components=[Component("map", "map", {}),
                              Component("map-2", "map", {"field": "pop", "denominator": "surf",
                                                         "shared": False}),
                              Component("map-3", "map", {"field": "surf"})],
                  indicators=[Indicator("n", "N", "count")], hierarchy=spec)
    assert {"pop", "surf"} <= set(shared_fields(d))

    def classify(values, method, wanted, thresholds):
        present = [v for v in values if v is not None]
        middle = sum(present) / len(present)
        return ClassificationResult(method, 2, [(min(present), middle), (middle, max(present))], [0, 0, 0])

    tree = build_tree(spec, levels, main)
    block = hierarchy_block(d, tree, main, levels, {}, classify)["levels"]["dep"]
    assert block["map"]["values"] == [30, 30]
    assert block["maps"]["map-2"]["values"] == [15, 10]               # somme sur somme
    assert block["maps"]["map-3"]["values"] == [2, 3]
    assert block["maps"]["map-3"]["ranges"] == block["map"]["ranges"]      # même échelle
    assert block["map"]["ranges"][0][0] == 2                          # qui couvre aussi la carte comparée
    assert block["maps"]["map-2"]["ranges"][0][0] == 10
