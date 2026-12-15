"""Histogramme et boîtes à moustaches."""

import pytest

from qgis_geodashboard_builder.core.charts import (
    chart_fields,
    check_options,
    compute_chart,
    default_title,
    quantile,
)

COLUMNS = {"v": [0.0, 1.0, 2.0, 3.0, 4.0, 40.0, None], "d": [1.0, 1.0, 1.0, 1.0, 2.0, 0.0, 1.0],
           "c": ["a", "a", "a", "a", "a", "a", "b"], "n": list("ABCDEFG")}


def test_histogram_edges_come_from_all_rows():
    options = {"kind": "histogram", "x": "v", "bins": 4}
    data = compute_chart(options, COLUMNS)
    assert [row[0] for row in data.values] == [5, 0, 0, 1] and data.domain == (0.0, 40.0)
    assert data.categories[0] == "0,0 – 10,0" and data.categories[-1] == "30,0 – 40,0"
    filtered = compute_chart(options, COLUMNS, [0, 1])
    assert filtered.categories == data.categories and [r[0] for r in filtered.values] == [2, 0, 0, 0]
    shares = compute_chart({**options, "percent": True}, COLUMNS)
    assert shares.values[0][0] == pytest.approx(500 / 6)


def test_rate_distribution_ignores_zero_denominators():
    data = compute_chart({"kind": "histogram", "x": "v", "denominator": "d", "bins": 3}, COLUMNS)
    assert data.domain == (0.0, 3.0) and sum(r[0] for r in data.values) == 5      # 40/0 et None écartés
    assert default_title({"kind": "histogram", "x": "v", "denominator": "d"}) == "Distribution de v / d"


def test_box_quartiles_whiskers_and_named_extremes():
    assert quantile([1, 2, 3, 4], 0.25) == 1.75
    data = compute_chart({"kind": "box", "x": "v", "category": "c", "label": "n"}, COLUMNS)
    assert data.categories == ["a"]                       # « b » n'a aucune valeur
    assert data.values[0] == [0.0, 1.25, 2.5, 3.75, 4.0, 6.0]
    assert data.outliers == [[("F", 40.0)]]


def test_options_are_checked():
    assert not check_options({"kind": "box", "x": "v"}, set())
    assert check_options({"kind": "histogram", "x": "v", "bins": 100}, set())
    assert check_options({"kind": "histogram"}, set())
    assert chart_fields({"kind": "box", "x": "v", "denominator": "d", "category": "c"}) == ["c", "v", "d"]
