"""Cercles colorés, camemberts, barres, densité de points et aplats bivariés."""

import pytest

from qgis_geodashboard_builder.core import config, wizard
from qgis_geodashboard_builder.core.classification import ClassificationResult
from qgis_geodashboard_builder.core.model import Indicator, MapSpec, Source
from qgis_geodashboard_builder.core.templates import required_fields, territorial_dashboard
from qgis_geodashboard_builder.core.thematic import geometry_points, inside_rings, nice_value
from qgis_geodashboard_builder.exporters.manifest import (
    ExportError,
    build_payload,
    classification_needs,
)

COLUMNS = {"POP": [100.0, 400.0, None], "CHOM": [5.0, 40.0, 3.0], "ACT": [50.0, 200.0, 0.0],
           "A": [1.0, 0.0, None], "B": [3.0, 0.0, None]}


def dashboard(spec):
    return territorial_dashboard("t", Source("s1", "c"), spec, [Indicator("n", "N", "count")])


def classes(*ranges):
    return ClassificationResult("quantile", len(ranges), list(ranges), [0] * (len(ranges) + 1))


def test_coloured_circles_size_on_one_field_colour_on_a_rate():
    d = dashboard(MapSpec("colored_symbols", field="POP", color="CHOM", color_denominator="ACT"))
    assert classification_needs(d, COLUMNS) == {"map": [0.1, 0.2, None]}
    block = build_payload(d, COLUMNS, 3, classes((0.1, 0.15), (0.15, 0.2)))["dashboard"]["map"]
    assert block["values"] == [100.0, 400.0, None] and block["maxValue"] == 400
    assert block["colorValues"] == [0.1, 0.2, None] and block["counts"] == [1, 1, 1]
    assert set(required_fields(d)) >= {"POP", "CHOM", "ACT"}


def test_pies_need_two_fields_and_skip_empty_entities():
    d = dashboard(MapSpec("pie", series=["A", "B"]))
    block = build_payload(d, COLUMNS, 3)["dashboard"]["map"]
    assert block["parts"] == [[1.0, 3.0], None, None] and block["totals"] == [4.0, 0.0, 0.0]
    assert block["maxTotal"] == 4 and block["maxPart"] == 3 and len(block["colors"]) == 2
    with pytest.raises(ExportError, match="deux champs"):
        build_payload(dashboard(MapSpec("bars", series=["A"])), COLUMNS, 3)


def test_dot_density_rounds_and_bounds_the_number_of_dots():
    assert nice_value(1_000_000) == 500 and nice_value(10) == pytest.approx(0.005) and nice_value(0) == 1
    d = dashboard(MapSpec("dots", field="POP", dot_value=100))
    block = build_payload(d, COLUMNS, 3)["dashboard"]["map"]
    assert block["dots"] == [1, 4, 0] and block["dotValue"] == 100
    with pytest.raises(ExportError, match="points"):
        build_payload(dashboard(MapSpec("dots", field="POP", dot_value=0.001)), COLUMNS, 3)


def test_dots_stay_inside_the_polygon_and_outside_its_hole():
    ring = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
    hole = [[3, 3], [7, 3], [7, 7], [3, 7], [3, 3]]
    shape = {"type": "MultiPolygon", "coordinates": [[ring, hole], [[[20, 0], [21, 0], [21, 1], [20, 0]]]]}
    points = geometry_points(shape, 200, 7)
    assert len(points) == 200 and points == geometry_points(shape, 200, 7)
    big = [p for p in points if p[0] <= 10]
    assert len(big) > 190 and all(inside_rings([ring, hole], x, y) for x, y in big)


def test_bivariate_crosses_two_variables_in_nine_classes():
    d = dashboard(MapSpec("bivariate", field="POP", color="CHOM"))
    needs = classification_needs(d, COLUMNS)
    assert needs == {"map": [100.0, 400.0, None], "map:color": [5.0, 40.0, 3.0]}
    block = build_payload(d, COLUMNS, 3, classes((100, 200), (200, 300), (300, 400)),
                          own={"map:color": classes((3, 4), (4, 10), (10, 40))})["dashboard"]["map"]
    assert block["values"] == [3 * 1 + 0, 3 * 2 + 2, None] and block["missing"] == 1
    assert len(block["colors"]) == 9


def test_configuration_round_trip_and_checks():
    spec = MapSpec("pie", series=["A", "B"], fixed_size=True)
    d = dashboard(spec)
    again = config.from_dict(config.to_dict(d))
    assert again.map.series == ["A", "B"] and again.map.fixed_size
    saved = wizard.restore(again)
    assert saved.choice.template == "pie" and saved.choice.series == ["A", "B"]
    raw = config.to_dict(dashboard(MapSpec("colored_symbols", field="POP")))
    assert any(p.where == "$.map.color" for p in config.validate(raw))


def test_series_templates_keep_layer_colours_and_size():
    from qgis_geodashboard_builder.core.maps import check_thematic
    from qgis_geodashboard_builder.core.thematic import SERIES_TEMPLATES, min_series

    assert SERIES_TEMPLATES == ("pie", "bars", "stacked", "text")
    assert min_series("text") == 1 and min_series("stacked") == 2
    good = {"template": "stacked", "series": ["a", "b"], "seriesColors": ["#FF0000", "#0000ff"],
            "symbolSize": 40}
    assert check_thematic(good) == []
    assert check_thematic({"template": "text", "series": ["a"]}) == []
    bad = dict(good, seriesColors=["red"], symbolSize=4000)
    assert {key for key, _ in check_thematic(bad)} == {"seriesColors", "symbolSize"}


def test_flannery_compensation_changes_radii_and_is_saved():
    from qgis_geodashboard_builder.core.present import radius_of

    spec = MapSpec("colored_symbols", field="A", color="B", flannery=True)
    d = dashboard(spec)
    columns = {"A": [1.0, 3.0, 2.0], "B": [2.0, 4.0, 6.0]}
    result = ClassificationResult("quantile", 1, [(0, 10)], [3, 0])
    block = build_payload(d, columns, 3, result)["dashboard"]["map"]
    assert block["exponent"] == 0.5716
    sample = {"values": [25.0], "maxValue": 100.0, "maxRadius": 28}
    assert radius_of(sample, 0) == 14 and radius_of({**sample, "exponent": 0.5716}, 0) < 14
